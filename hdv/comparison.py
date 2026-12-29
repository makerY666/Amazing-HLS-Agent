"""Token comparison extracted from the HLS tool adapter."""
import re
from decimal import Decimal, localcontext

NUMBER = re.compile(r"(?<![A-Za-z_])[-+]?(?:nan|inf(?:inity)?|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)", re.I)


def compare_text(actual: str, expected: str, rule: dict) -> dict:
    """逐 token 比较；整数保持精度，浮点容差必须由比较规则声明。"""
    kind = rule["kind"]
    if kind == "exact_tokens":
        got, want = actual.split(), expected.split()
        matches = [a == b for a, b in zip(got, want)]
    elif kind == "numeric":
        absolute, relative = Decimal(str(rule["abs_tol"])), Decimal(str(rule["rel_tol"]))
        if absolute < 0 or relative < 0 or not absolute.is_finite() or not relative.is_finite():
            raise ValueError("容差必须为有限非负数")
        got, want = actual.split(), expected.split()
        if any(NUMBER.fullmatch(token) is None for token in [*got, *want]):
            return {"status": "failed", "passed": False, "reason": "数值输出含非数值 token"}
        matches = []
        for a, b in zip(got, want):
            x, y = Decimal(a), Decimal(b)
            if x.is_nan() or y.is_nan():
                matches.append(bool(rule.get("nan_equal", False)) and x.is_nan() and y.is_nan())
            elif x.is_infinite() or y.is_infinite():
                matches.append(x == y)
            else:
                with localcontext() as context:
                    context.prec = max(64, len(a) + len(b) + 32)
                    matches.append(abs(x - y) <= absolute + relative * abs(y))
    else:
        raise ValueError(f"未知文本比较：{kind}")
    if not want:
        return {"status": "error", "passed": None, "reason": "期望输出没有可比较的 token"}
    bad = len(got) != len(want) or not all(matches)
    first = next((i for i, equal in enumerate(matches) if not equal), min(len(got), len(want)) if bad else None)
    return {"status": "failed" if bad else "passed", "passed": not bad,
            "actual_count": len(got), "expected_count": len(want), "first_mismatch": first,
            "actual": got[first] if first is not None and first < len(got) else None,
            "expected": want[first] if first is not None and first < len(want) else None}
