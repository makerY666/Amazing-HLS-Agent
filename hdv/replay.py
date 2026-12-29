"""Small offline adapter around selected production controller methods.

Choices are fixed fixtures. No network, tool process or language model is run.
"""
import json
import re
from dataclasses import dataclass
from types import SimpleNamespace

from .source_cleanup import NON_CODE

BLIND_ROLES = {"selftest", "selftest_repair"}


@dataclass
class Candidate:
    candidate_id: str
    source: str
    compile_passed: bool | None = None
    source_compile_passed: bool | None = None
    functional_passed: bool | None = None


class _Stop(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


class _RecordingAdapter:
    def repair(self, candidate, failure):
        self.decision("route", category=failure["category"])
        return candidate

    def rebuild_and_revalidate(self, candidate):
        self.decision("request_revalidation", candidate=candidate.candidate_id)

    def decision(self, event, **data):
        self.events.append(dict(event=event, **data))

    def coordinate(self, phase, candidate, actions, failure=None):
        if self.choice is None:
            return None
        if self.choice["action"] not in actions:
            raise ValueError("choice unavailable in this stage")
        if phase == "selection" and self.choice["candidate_id"] not in {
                c.candidate_id for c in self.candidates}:
            raise ValueError("unknown candidate")
        return self.choice


class Replay(_RecordingAdapter):
    """Reproduce a controller decision without dispatching any repair."""

    def __init__(self, interface, prompt=""):
        self.task = task = SimpleNamespace(interface=interface, prompt=prompt)
        self.events, self.handoffs, self.calculation_facts = [], [], []
        self.candidates = []
        self.controller_integrity_error = self.final_choice = None
        self.preferred_candidate = self.choice = self.bundle = None
        self.selftest_repairs = 0
        declaration_interface = NON_CODE.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), task.interface)
        declarations = re.findall(r"\b([A-Za-z_]\w*)\s*\([^{};]*\)\s*;", declaration_interface)
        # 常量表达式和断言中的 C++ 关键字不是函数名。
        declarations = [name for name in declarations if name not in {"sizeof", "alignof", "static_assert"}]
        self.declared_tops = list(dict.fromkeys(declarations))
        self.top = self.declared_tops[0] if len(self.declared_tops) == 1 else None

    def set_top(self, top: str) -> None:
        """沿原接口声明核验顶层，不推导参数或解析程序结构。"""
        if not re.fullmatch(r"[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*", top):
            raise ValueError("top 必须是接口中的 C++ 函数名")
        if top.split("::")[-1] not in self.declared_tops:
            raise ValueError("top 不在原接口中")
        self.top = top


    def role_context(self, stage):
        # Blind authors can reuse their own artifact/transport findings, never source opinions.
        notes = [note for note in self.handoffs
                 if stage not in BLIND_ROLES or note["role"] in BLIND_ROLES]
        context = ("\nRole handoffs (unverified model claims, not tool results):\n"
                   + json.dumps(notes, ensure_ascii=False)) if notes else ""
        if stage not in BLIND_ROLES and self.calculation_facts:
            context += ("\nExecuted source-side calculations and their actual results. Preserve established "
                "findings and unresolved mismatches across roles or delivery recovery. These programs are "
                "fallible models, not kernel verification:\n" + json.dumps(self.calculation_facts, ensure_ascii=False))
        return context

    def repair(self, candidate, failure):
        if failure.get("status") == "timeout" and failure["category"] == "environment":
            failure = {**failure, "category": "budget", "observed_category": "environment"}
        if failure["category"] == "environment" or self.controller_integrity_error:
            return super().repair(candidate, failure)
        actions = ["repair_source", "repair_selftest", "rebuild_selftest", "rebind_top", "finish"]
        if failure["category"] == "budget":
            actions = (["retry_tool", "repair_source", "finish"] if failure["stage"] == "synthesis"
                       else ["retry_tool", *actions])
        choice = self.coordinate("failure", candidate, actions, failure)
        if choice is None:
            return super().repair(candidate, failure)
        action = choice["action"]
        if action == "finish":
            raise _Stop("produced", choice["reason"])
        if action == "retry_tool":
            # The shared loop executes a new attempt with the original tool/task limits.
            return candidate
        if action == "rebind_top":
            self.set_top(choice["top"])
            candidate.compile_passed = candidate.source_compile_passed = None
            self.decision("rebind_top", candidate_id=candidate.candidate_id, top=self.top, source_changed=False)
            return candidate
        if action == "rebuild_selftest":
            self.selftest_repairs += 1
            self.rebuild_and_revalidate(candidate)
            return candidate
        category = "solution" if action == "repair_source" else "selftest"
        if category != failure["category"] and failure["category"] != "budget":
            quote = choice.get("spec_basis", "")
            if not quote or (quote not in self.task.prompt and quote not in self.task.interface):
                raise _Stop("produced", "改变故障归属缺少公开规范依据：" + choice["reason"])
        if category == "selftest" and not self.bundle:
            self.rebuild_and_revalidate(candidate)
            return candidate
        if category == "selftest" and failure["stage"] == "comparison" and failure.get("passed") is False:
            self.rebuild_and_revalidate(candidate)
            return candidate
        routed = {**failure, "category": category}
        if failure["category"] == "budget":
            routed["observed_category"] = "budget"
            routed["outcome"] = "Tool timed out; synthesis/compilation outcome unknown, not a proven semantic defect."
        if category == "solution":
            routed["coordinator_reason"] = choice["reason"]
        return super().repair(candidate, routed)

    def choose_final_candidate(self):
        if len(self.candidates) < 2:
            return
        try:
            choice = self.coordinate("selection", self.preferred_candidate or self.candidates[-1], ["select"])
        except _Stop as error:
            self.decision("selection_stopped", status=error.status, reason=error.message)
            return
        if choice is not None:
            selected = next(c for c in self.candidates if c.candidate_id == choice["candidate_id"])
            # A role opinion cannot erase an executed passing candidate in favor of a regression.
            if selected.functional_passed is not True and any(c.functional_passed is True for c in self.candidates):
                self.decision("selection_not_applied", constraint="Actual passing evidence exists", choice=choice)
            else:
                self.final_choice = selected
