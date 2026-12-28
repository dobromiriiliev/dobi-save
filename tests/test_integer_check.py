import unittest
from token_harness.integer_check import calculate, request, check
import json


class IntegerCheck(unittest.TestCase):
    src = "def adjust(x):\n n = x * 3\n if x > 4:\n  n -= 7\n return n + 1\n"

    def test_derived(self):
        self.assertEqual(calculate(self.src, "adjust", [-1, 4, 5, 7]), [-2, 13, 9, 15])
        self.assertEqual(calculate(self.src.replace("3", "4"), "adjust", [5]), [14])
        self.assertEqual(calculate("def half(x): return x // 2", "half", [-3]), [-2])

    def test_unsupported(self):
        for src in ("def adjust(x): return open('test')", "def adjust(x): return x**x",
                    "def adjust(x): return x.real", "def adjust(x): return x*1000000000000000000",
                    "@wrap\n"+self.src, self.src+"print(3)"):
            with self.assertRaises(ValueError):
                calculate(src,"adjust",[100])

    def test_prompt(self):
        q="What does adjust return for inputs -1, 4, 5, 7 using cat demo.py?"
        spec=request(q)
        self.assertEqual(spec,["demo.py","adjust",[-1,4,5,7]])
        self.assertIsNone(request(q+" cat extra.py"))
        self.assertIsNone(request("read a.py"))
        event=dict(hook_event_name="PostToolUse",tool_name="Bash",tool_input=dict(command="cat demo.py"),
                   tool_response=dict(stdout=self.src))
        result=check(event,json.dumps(spec))["hookSpecificOutput"]
        self.assertEqual(set(result), {"additionalContext","hookEventName"})
        self.assertIn("-2 13 9 15",result["additionalContext"])
        event["tool_response"]["stderr"]="error"
        self.assertIsNone(check(event,json.dumps(spec)))
