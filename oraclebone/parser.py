"""Recursive-descent parser: tokens -> IR (see ir.py)."""
from __future__ import annotations

from . import ir
from .ir import OracleBoneError
from .lexer import Token, tokenize

COMPARISONS = {"==", "!=", "<", "<=", ">", ">="}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%="}


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    # ------------------------------------------------------------- helpers
    @property
    def cur(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, ahead: int = 1) -> Token:
        return self.tokens[min(self.pos + ahead, len(self.tokens) - 1)]

    def advance(self) -> Token:
        tok = self.cur
        if tok.type != "EOF":
            self.pos += 1
        return tok

    def error(self, message: str, tok: Token | None = None) -> OracleBoneError:
        tok = tok or self.cur
        return OracleBoneError(message, tok.line, tok.col)

    def match_op(self, *ops: str) -> bool:
        if self.cur.type == "OP" and self.cur.value in ops:
            self.advance()
            return True
        return False

    def match_kw(self, *kws: str) -> bool:
        if self.cur.type == "KW" and self.cur.value in kws:
            self.advance()
            return True
        return False

    def expect_op(self, op: str) -> Token:
        if self.cur.type == "OP" and self.cur.value == op:
            return self.advance()
        raise self.error(f"期望 {op!r}，却看到 {self.cur.describe()}")

    def expect_kw(self, kw: str, han: str) -> Token:
        if self.cur.type == "KW" and self.cur.value == kw:
            return self.advance()
        raise self.error(f"期望「{han}」，却看到 {self.cur.describe()}")

    def expect_name(self, what: str = "名字") -> str:
        if self.cur.type == "NAME":
            return str(self.advance().value)
        raise self.error(f"期望{what}，却看到 {self.cur.describe()}")

    def skip_separators(self) -> None:
        while self.cur.type == "OP" and self.cur.value == ";":
            self.advance()

    # ------------------------------------------------------------- program
    def parse_program(self) -> ir.Program:
        body = self.parse_statements(top_level=True)
        if self.cur.type != "EOF":
            raise self.error(f"多余的内容 {self.cur.describe()}")
        return ir.Program(body)

    def parse_statements(self, top_level: bool = False) -> list:
        stmts = []
        self.skip_separators()
        while self.cur.type != "EOF" and not (
            self.cur.type == "OP" and self.cur.value == "}"
        ):
            stmts.append(self.parse_statement())
            self.skip_separators()
        if not top_level and self.cur.type == "EOF":
            raise self.error("代码块没有结束的 }")
        return stmts

    def parse_block(self) -> list:
        self.expect_op("{")
        body = self.parse_statements()
        self.expect_op("}")
        return body

    # ----------------------------------------------------------- statements
    def parse_statement(self):
        tok = self.cur
        if tok.type == "KW":
            kw = tok.value
            if kw == "print":
                return self.parse_print()
            if kw == "if":
                return self.parse_if()
            if kw == "while":
                self.advance()
                cond = self.parse_expr()
                return ir.While(cond, self.parse_block())
            if kw == "for":
                return self.parse_for()
            if kw == "def":
                return self.parse_function()
            if kw == "return":
                self.advance()
                if self.cur.type == "EOF" or (
                    self.cur.type == "OP" and self.cur.value in ("}", ";")
                ):
                    return ir.Return(None)
                return ir.Return(self.parse_expr())
            if kw == "let":
                self.advance()
                name = self.expect_name("变量名")
                value = None
                if self.match_op("="):
                    value = self.parse_expr()
                return ir.VarDecl(name, value)
            if kw == "break":
                self.advance()
                return ir.Break()
            if kw == "continue":
                self.advance()
                return ir.Continue()
            if kw == "else":
                raise self.error("「否」前面没有对应的「若」", tok)
        # assignment or expression statement
        expr = self.parse_expr()
        if self.cur.type == "OP" and self.cur.value in ASSIGN_OPS:
            op = str(self.advance().value)
            if not isinstance(expr, (ir.Name, ir.Index)):
                raise self.error("赋值左边必须是变量或数组下标", tok)
            return ir.Assign(expr, self.parse_expr(), op)
        if self.cur.type == "OP" and self.cur.value == "//=":
            raise self.error("暂不支持 //= ，请写成 甲 = 甲 整除 乙", tok)
        return ir.ExprStmt(expr)

    def parse_print(self) -> ir.Print:
        self.advance()  # 曰
        if self.match_op("("):
            args = []
            if not (self.cur.type == "OP" and self.cur.value == ")"):
                args.append(self.parse_expr())
                while self.match_op(","):
                    args.append(self.parse_expr())
            self.expect_op(")")
            return ir.Print(args)
        # 曰 表达式 [, 表达式 …]
        args = [self.parse_expr()]
        while self.match_op(","):
            args.append(self.parse_expr())
        return ir.Print(args)

    def parse_if(self) -> ir.If:
        self.advance()  # 若
        cond = self.parse_expr()
        body = self.parse_block()
        orelse: list = []
        if self.cur.type == "KW" and self.cur.value == "else":
            self.advance()
            if self.cur.type == "KW" and self.cur.value == "if":
                orelse = [self.parse_if()]  # 否若 = else if
            else:
                orelse = self.parse_block()
        return ir.If(cond, body, orelse)

    def parse_for(self):
        self.advance()  # 環/环
        var = self.expect_name("循环变量名")
        if self.match_kw("in"):  # 環 甲 於 數組
            iterable = self.parse_expr()
            return ir.ForEach(var, iterable, self.parse_block())
        self.expect_kw("from", "從/从")
        start = self.parse_expr()
        self.expect_kw("to", "至")
        stop = self.parse_expr()
        step = None
        if self.match_kw("step"):
            step = self.parse_expr()
        return ir.ForRange(var, start, stop, step, self.parse_block())

    def parse_function(self) -> ir.Function:
        self.advance()  # 函
        name = self.expect_name("函数名")
        self.expect_op("(")
        params = []
        if not (self.cur.type == "OP" and self.cur.value == ")"):
            while True:
                pname = self.expect_name("参数名")
                default = None
                if self.match_op("="):
                    default = self.parse_expr()
                params.append((pname, default))
                if not self.match_op(","):
                    break
        self.expect_op(")")
        return ir.Function(name, params, self.parse_block())

    # ----------------------------------------------------------- expressions
    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_and()
        while self.cur.type == "KW" and self.cur.value == "or":
            self.advance()
            left = ir.BinOp("or", left, self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.cur.type == "KW" and self.cur.value == "and":
            self.advance()
            left = ir.BinOp("and", left, self.parse_not())
        return left

    def parse_not(self):
        if self.cur.type == "KW" and self.cur.value == "not":
            self.advance()
            return ir.UnaryOp("not", self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_additive()
        while self.cur.type == "OP" and self.cur.value in COMPARISONS:
            op = str(self.advance().value)
            left = ir.BinOp(op, left, self.parse_additive())
        return left

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.cur.type == "OP" and self.cur.value in ("+", "-"):
            op = str(self.advance().value)
            left = ir.BinOp(op, left, self.parse_multiplicative())
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.cur.type == "OP" and self.cur.value in ("*", "/", "//", "%"):
            op = str(self.advance().value)
            left = ir.BinOp(op, left, self.parse_unary())
        return left

    def parse_unary(self):
        if self.cur.type == "OP" and self.cur.value in ("-", "+"):
            op = str(self.advance().value)
            return ir.UnaryOp(op, self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_postfix()
        if self.cur.type == "OP" and self.cur.value == "**":
            self.advance()
            return ir.BinOp("**", base, self.parse_unary())  # right-associative
        return base

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            if self.cur.type == "OP" and self.cur.value == "(":
                self.advance()
                args = []
                if not (self.cur.type == "OP" and self.cur.value == ")"):
                    args.append(self.parse_expr())
                    while self.match_op(","):
                        args.append(self.parse_expr())
                self.expect_op(")")
                expr = ir.Call(expr, args)
            elif self.cur.type == "OP" and self.cur.value == "[":
                self.advance()
                index = self.parse_expr()
                self.expect_op("]")
                expr = ir.Index(expr, index)
            else:
                return expr

    def parse_primary(self):
        tok = self.cur
        if tok.type == "NUM":
            self.advance()
            return ir.Literal(tok.value)
        if tok.type == "STR":
            self.advance()
            return ir.Literal(tok.value)
        if tok.type == "NAME":
            self.advance()
            return ir.Name(str(tok.value))
        if tok.type == "KW":
            if tok.value == "true":
                self.advance()
                return ir.Literal(True)
            if tok.value == "false":
                self.advance()
                return ir.Literal(False)
            if tok.value == "none":
                self.advance()
                return ir.Literal(None)
            raise self.error(f"这里不该出现关键字 {tok.describe()}", tok)
        if tok.type == "OP" and tok.value == "(":
            self.advance()
            expr = self.parse_expr()
            self.expect_op(")")
            return expr
        if tok.type == "OP" and tok.value == "[":
            self.advance()
            items = []
            if not (self.cur.type == "OP" and self.cur.value == "]"):
                items.append(self.parse_expr())
                while self.match_op(","):
                    if self.cur.type == "OP" and self.cur.value == "]":
                        break
                    items.append(self.parse_expr())
            self.expect_op("]")
            return ir.ListLit(items)
        raise self.error(f"期望表达式，却看到 {tok.describe()}", tok)


def parse(source: str) -> ir.Program:
    """Parse .ob source text into an IR Program."""
    return Parser(tokenize(source)).parse_program()
