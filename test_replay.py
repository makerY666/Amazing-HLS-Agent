import unittest

from hdv.replay import Candidate, Replay, _Stop
from hdv.comparison import compare_text
from hdv.source_edits import apply_source_edits
from hdv.source_cleanup import normalize_literal_index, add_standard_limit_header


class Regression(unittest.TestCase):
    def setUp(self):
        self.r = Replay("// stray(int);\nvoid kernel(int);")
        self.c = Candidate("one", "void kernel(int) {}", True, True)

    def test_comments_and_macros(self):
        s = Replay('/* a(); */\n#define F b();\n// c();\nvoid d();\nvoid d();')
        self.assertEqual(s.declared_tops, ["d"])

    def test_literal_and_assertion(self):
        s = Replay('static_assert(true, "invented();"); void run();')
        self.assertEqual(s.top, "run")

    def test_ambiguous_declaration(self):
        s = Replay('void a(); void b();')
        self.assertIsNone(s.top)
        s.set_top("b")
        self.assertEqual(s.top, "b")

    def test_reject_spurious_name(self):
        with self.assertRaises(ValueError):
            self.r.set_top("stray")

    def test_rebind_invalidates_compile_evidence(self):
        self.r.choice = dict(action="rebind_top", top="kernel")
        self.r.top = "stray"
        self.r.repair(self.c, dict(category="controller", stage="compile"))
        self.assertEqual(self.r.top, "kernel")
        self.assertEqual(self.c.source, "void kernel(int) {}")
        self.assertIsNone(self.c.compile_passed)
        self.assertIsNone(self.c.source_compile_passed)

    def test_wrong_owner_needs_evidence(self):
        self.r.choice = dict(action="repair_source", reason="guess")
        with self.assertRaises(_Stop):
            self.r.repair(self.c, dict(category="controller", stage="compile"))

    def test_timeout_remains_unknown(self):
        self.r.choice = dict(action="retry_tool")
        self.r.repair(self.c, dict(category="environment", status="timeout", stage="synthesis"))
        self.assertIsNone(self.c.functional_passed)
        self.assertEqual(self.r.events, [])

    def test_isolate_test_author(self):
        self.r.handoffs = [dict(role="source", note="internal"), dict(role="selftest", note="independent")]
        self.assertNotIn("internal", self.r.role_context("selftest"))
        self.assertIn("independent", self.r.role_context("selftest_repair"))
        self.assertIn("internal", self.r.role_context("source"))

    def test_preserve_passing_candidate(self):
        self.c.functional_passed = True
        self.r.candidates = [self.c, Candidate("two", "", functional_passed=False)]
        self.r.choice = dict(action="select", candidate_id="two")
        self.r.choose_final_candidate()
        self.assertIsNone(self.r.final_choice)
        self.assertEqual(self.r.events[-1]["event"], "selection_not_applied")

    def test_unambiguous_edits_only(self):
        with self.assertRaises(ValueError):
            apply_source_edits("a a", [dict(old="a", new="b")])
        self.assertEqual(apply_source_edits("abc", [dict(old="a", new="b"), dict(old="b", new="c")]), "bcc")

    def test_overlap_rejected(self):
        with self.assertRaises(ValueError):
            apply_source_edits("abc", [dict(old="ab", new=""), dict(old="bc", new="")])

    def test_compare_integer_precision(self):
        rule = dict(kind="numeric", abs_tol=0, rel_tol=0)
        self.assertFalse(compare_text("9007199254740993", "9007199254740992", rule)["passed"])

    def test_empty_expected_is_unknown(self):
        self.assertIsNone(compare_text("", "", dict(kind="exact_tokens"))["passed"])

    def test_diagnostic_repair(self):
        source, _ = add_standard_limit_header("int m = INT_MAX;", "solution.cpp:1:9: error: use of undeclared identifier 'INT_MAX'")
        self.assertIn("#include <climits>", source)
        self.assertEqual(normalize_literal_index("// {1,2}[i]")[1], [])


if __name__ == "__main__":
    unittest.main()
