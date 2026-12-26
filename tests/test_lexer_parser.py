import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from oraclebone import OracleBoneError, parse, tokenize
from oraclebone import ir


class TestLexer(unittest.TestCase):
    def kinds(self, source):
        return [(t.type, t.value) for t in tokenize(source) if t.type != "EOF"]

    def test_keywords(self):
        self.assertEqual(
            self.kinds("曰 若 否 循 環 函 返 設 令 真 偽 空 且 或 非 止 續"),
            [("KW", k) for k in
             ["print", "if", "else", "while", "for", "def", "return", "let",
              "let", "true", "false", "none", "and", "or", "not", "break",
              "continue"]],
        )

    def test_simplified_variants(self):
        self.assertEqual(
            self.kinds("环 设 伪 续 从 于 减 余 幂 否则"),
            [("KW", "for"), ("KW", "let"), ("KW", "false"), ("KW", "continue"),
             ("KW", "from"), ("KW", "in"), ("OP", "-"), ("OP", "%"),
             ("OP", "**"), ("KW", "else")],
        )

    def test_han_operators(self):
        self.assertEqual(
            self.kinds("加 減 乘 除 餘 冪 等 不等 大於 小於 大等 小等 整除"),
            [("OP", op) for op in
             ["+", "-", "*", "/", "%", "**", "==", "!=", ">", "<", ">=",
              "<=", "//"]],
        )

    def test_no_spaces_needed(self):
        # reserved single characters split identifiers without whitespace
        self.assertEqual(
            self.kinds("斐波那契（序減1）"),
            [("NAME", "斐波那契"), ("OP", "("), ("NAME", "序"),
             ("OP", "-"), ("NUM", 1), ("OP", ")")],
        )

    def test_fullwidth_and_numbers(self):
        self.assertEqual(
            self.kinds("設 甲 ＝ １２３ ＋ 4.5"),
            [("KW", "let"), ("NAME", "甲"), ("OP", "="), ("NUM", 123),
             ("OP", "+"), ("NUM", 4.5)],
        )

    def test_strings(self):
        self.assertEqual(self.kinds('「甲骨」 "a\\n" \'b\''),
                         [("STR", "甲骨"), ("STR", "a\n"), ("STR", "b")])

    def test_comments(self):
        src = "曰（1） # 注釋\n注 整行注释\n// 也是注释\n/* 块\n注释 */ 曰（2）"
        self.assertEqual([v for _, v in self.kinds(src)],
                         ["print", "(", 1, ")", "print", "(", 2, ")"])

    def test_english_aliases(self):
        self.assertEqual(self.kinds("if true and not false"),
                         [("KW", "if"), ("KW", "true"), ("KW", "and"),
                          ("KW", "not"), ("KW", "false")])

    def test_bad_character(self):
        with self.assertRaises(OracleBoneError):
            tokenize("曰（@）")

    def test_unterminated_string(self):
        with self.assertRaises(OracleBoneError):
            tokenize('曰（"甲骨）')


class TestParser(unittest.TestCase):
    def test_precedence(self):
        prog = parse("設 甲 = 1 加 2 乘 3")
        decl = prog.body[0]
        self.assertIsInstance(decl, ir.VarDecl)
        self.assertEqual(decl.value.op, "+")
        self.assertEqual(decl.value.right.op, "*")

    def test_power_right_associative(self):
        prog = parse("設 甲 = 2 冪 3 冪 2")
        self.assertEqual(prog.body[0].value.right.op, "**")

    def test_if_else_if_else(self):
        prog = parse("若 甲 { 曰（1） } 否若 乙 { 曰（2） } 否 { 曰（3） }")
        node = prog.body[0]
        self.assertIsInstance(node, ir.If)
        self.assertIsInstance(node.orelse[0], ir.If)
        self.assertEqual(len(node.orelse[0].orelse), 1)

    def test_for_range_and_each(self):
        prog = parse("環 甲 從 0 至 10 步 2 { 曰（甲） } 環 乙 於 數組 { 曰（乙） }")
        self.assertIsInstance(prog.body[0], ir.ForRange)
        self.assertIsNotNone(prog.body[0].step)
        self.assertIsInstance(prog.body[1], ir.ForEach)

    def test_function_default_param(self):
        prog = parse("函 甲（乙， 丙 = 3）{ 返 乙 加 丙 }")
        fn = prog.body[0]
        self.assertIsInstance(fn, ir.Function)
        self.assertEqual([n for n, _ in fn.params], ["乙", "丙"])
        self.assertIsNotNone(fn.params[1][1])

    def test_block_brackets(self):
        prog = parse("若 真 【 曰（1） 】")
        self.assertIsInstance(prog.body[0], ir.If)

    def test_syntax_errors(self):
        for src in ["若 甲 { 曰（1）", "設 = 1", "函 （）{}", "曰（1", "否 { }"]:
            with self.subTest(src=src):
                with self.assertRaises(OracleBoneError):
                    parse(src)


if __name__ == "__main__":
    unittest.main()
