import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from oraclebone import OracleBoneError, run_source

ROOT = os.path.join(os.path.dirname(__file__), "..")


class TestInterpreter(unittest.TestCase):
    def test_arithmetic(self):
        out = run_source(
            "曰（1 加 2 乘 3）\n"
            "曰（(1 加 2) 乘 3）\n"
            "曰（7 除 2， 7 整除 2， 7 餘 3， 2 冪 10）\n"
            "曰（負）\n".replace("負", "0 減 5")
        )
        self.assertEqual(out, "7\n9\n3.5 3 1 1024\n-5\n")

    def test_comparison_and_logic(self):
        out = run_source(
            "曰（1 小於 2， 2 大等 2， 3 不等 3）\n"
            "曰（真 且 偽， 真 或 偽， 非 真）\n"
            "曰（空， 真， 偽）\n"
        )
        self.assertEqual(out, "真 真 偽\n偽 真 偽\n空 真 偽\n")

    def test_short_circuit(self):
        out = run_source("曰（偽 且 (1 除 0)， 真 或 (1 除 0)）")
        self.assertEqual(out, "偽 真\n")

    def test_variables_and_compound_assign(self):
        out = run_source("設 甲 = 10\n甲 += 5\n甲 乘= 2\n令 乙\n曰（甲， 乙）"
                         .replace("甲 乘=", "甲 *="))
        self.assertEqual(out, "30 空\n")

    def test_if_else(self):
        src = ("函 評級（分）{\n"
               "  若 分 大等 90 { 返 「優」 }\n"
               "  否若 分 大等 60 { 返 「合格」 }\n"
               "  否 { 返 「不及格」 }\n"
               "}\n"
               "曰（評級（95）， 評級（60）， 評級（10））")
        self.assertEqual(run_source(src), "優 合格 不及格\n")

    def test_while_break_continue(self):
        src = ("設 甲 = 0\n設 總和 = 0\n"
               "循 真 {\n"
               "  甲 += 1\n"
               "  若 甲 等 3 { 續 }\n"
               "  若 甲 大於 5 { 止 }\n"
               "  總和 += 甲\n"
               "}\n曰（總和）")
        self.assertEqual(run_source(src), "12\n")  # 1+2+4+5

    def test_for_range_step_and_reverse(self):
        out = run_source("環 甲 從 0 至 10 步 3 { 曰（甲） }\n"
                         "環 乙 從 3 至 0 步 0 減 1 { 曰（乙） }")
        self.assertEqual(out, "0\n3\n6\n9\n3\n2\n1\n")

    def test_arrays_and_index(self):
        src = ("設 數組 = [10, 20, 30]\n"
               "曰（數組[0]， 數組[0 減 1]， 長（數組））\n"
               "數組[1] = 99\n"
               "曰（數組）\n"
               "設 總和 = 0\n環 值 於 數組 { 總和 += 值 }\n曰（總和）")
        self.assertEqual(run_source(src), "10 30 3\n[10, 99, 30]\n139\n")

    def test_strings(self):
        src = ("設 名 = 「甲骨」\n"
               "曰（名 加 「文」， 長（名）， 名[0]）\n"
               "曰（文（42）， 數（「7」） 加 1）")
        self.assertEqual(run_source(src), "甲骨文 2 甲\n42 8\n")

    def test_recursion_and_closure(self):
        src = ("函 累積（序）{ 若 序 小等 1 { 返 1 } 返 序 乘 累積（序 減 1） }\n"
               "曰（累積（5））\n"
               "函 造計數器（）{\n"
               "  設 計數 = 0\n"
               "  函 遞增（）{ 計數 += 1 返 計數 }\n"
               "  返 遞增\n"
               "}\n"
               "設 計數器 = 造計數器（）\n"
               "曰（計數器（）， 計數器（））")
        self.assertEqual(run_source(src), "120\n1 2\n")

    def test_default_param(self):
        src = "函 問候（名 = 「佬」）{ 返 「你好，」 加 名 }\n曰（問候（）， 問候（「甲骨」））"
        self.assertEqual(run_source(src), "你好，佬 你好，甲骨\n")

    def test_print_without_parens(self):
        self.assertEqual(run_source("曰 1 加 2， 「好」"), "3 好\n")

    def test_fibonacci_example(self):
        with open(os.path.join(ROOT, "examples", "fibonacci.ob"), encoding="utf-8") as fh:
            out = run_source(fh.read())
        self.assertEqual(out, "0\n1\n1\n2\n3\n5\n8\n13\n21\n34\n")

    def test_hello_example(self):
        with open(os.path.join(ROOT, "examples", "hello.ob"), encoding="utf-8") as fh:
            out = run_source(fh.read())
        self.assertEqual(out, "你好，佬！\n總和 = 23 長度 = 6\n甲是 0\n甲是一\n甲是 2\n")

    def test_runtime_errors(self):
        for src in ["曰（未定義）", "曰（1 除 0）", "返 1",
                    "設 甲 = [1]\n曰（甲[5]）", "止",
                    "環 甲 從 0 至 10 步 0 { 曰（甲） }",
                    "設 步長 = 0\n環 甲 從 0 至 10 步 步長 { 曰（甲） }",
                    "曰（2.0 冪 9999）"]:
            with self.subTest(src=src):
                with self.assertRaises(OracleBoneError):
                    run_source(src)


if __name__ == "__main__":
    unittest.main()
