"""Transpile the IR to Python, JavaScript, or C (integer subset).

Python and JavaScript keep the original Han identifiers (both languages
allow them), so generated code stays readable.  C identifiers are
transliterated to ``v_<codepoint>…`` so any C compiler accepts them.
"""
from __future__ import annotations

from . import ir
from .ir import OracleBoneError

BUILTIN_PY = {"長": "len", "长": "len", "文": "_ob_str", "數": "_ob_num", "数": "_ob_num"}
BUILTIN_JS = {"長": "__ob_len", "长": "__ob_len", "文": "__ob_str", "數": "__ob_num", "数": "__ob_num"}

TARGETS = ("python", "javascript", "c")
ALIASES = {"py": "python", "js": "javascript", "node": "javascript"}


def normalise_target(target: str) -> str:
    target = ALIASES.get(target.lower(), target.lower())
    if target not in TARGETS:
        raise OracleBoneError(f"不支持的目标语言 {target!r}（支持 python / javascript / c）")
    return target


def transpile_program(program: ir.Program, target: str) -> str:
    target = normalise_target(target)
    if target == "python":
        return _PythonGen().generate(program)
    if target == "javascript":
        return _JavaScriptGen().generate(program)
    return _CGen().generate(program)


# --------------------------------------------------------------------- Python
_PY_HELPERS = '''\
def _ob_str(_v):
    if _v is True:
        return "真"
    if _v is False:
        return "偽"
    if _v is None:
        return "空"
    if isinstance(_v, list):
        return "[" + ", ".join(repr(_x) if isinstance(_x, str) else _ob_str(_x) for _x in _v) + "]"
    return str(_v)


def _ob_num(_v):
    if isinstance(_v, bool):
        return int(_v)
    if isinstance(_v, (int, float)):
        return int(_v)
    try:
        return int(str(_v).strip())
    except ValueError:
        return float(str(_v).strip())


def _ob_print(*_args):
    print(" ".join(_ob_str(_a) for _a in _args))

'''


class _PythonGen:
    def generate(self, program: ir.Program) -> str:
        lines = ["# 由 oraclebone-lang 转译生成（源文件 .ob）", _PY_HELPERS]
        lines.extend(self.block(program.body, 0))
        return "\n".join(lines).rstrip() + "\n"

    def block(self, stmts: list, indent: int) -> list[str]:
        if not stmts:
            return ["    " * indent + "pass"]
        lines: list[str] = []
        for stmt in stmts:
            lines.extend(self.stmt(stmt, indent))
        return lines

    def stmt(self, stmt, indent: int) -> list[str]:
        pad = "    " * indent
        if isinstance(stmt, ir.VarDecl):
            value = self.expr(stmt.value) if stmt.value is not None else "None"
            return [f"{pad}{stmt.name} = {value}"]
        if isinstance(stmt, ir.Assign):
            return [f"{pad}{self.expr(stmt.target)} {stmt.op} {self.expr(stmt.value)}"]
        if isinstance(stmt, ir.ExprStmt):
            return [f"{pad}{self.expr(stmt.expr)}"]
        if isinstance(stmt, ir.Print):
            args = ", ".join(self.expr(a) for a in stmt.args)
            return [f"{pad}_ob_print({args})"]
        if isinstance(stmt, ir.If):
            lines = [f"{pad}if {self.expr(stmt.cond)}:"]
            lines.extend(self.block(stmt.body, indent + 1))
            if stmt.orelse:
                if len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ir.If):
                    sub = self.stmt(stmt.orelse[0], indent)
                    sub[0] = pad + "el" + sub[0][len(pad):]
                    lines.extend(sub)
                else:
                    lines.append(f"{pad}else:")
                    lines.extend(self.block(stmt.orelse, indent + 1))
            return lines
        if isinstance(stmt, ir.While):
            return [f"{pad}while {self.expr(stmt.cond)}:"] + self.block(stmt.body, indent + 1)
        if isinstance(stmt, ir.ForRange):
            rng = f"range({self.expr(stmt.start)}, {self.expr(stmt.stop)}"
            if stmt.step is not None:
                rng += f", {self.expr(stmt.step)}"
            rng += ")"
            return [f"{pad}for {stmt.var} in {rng}:"] + self.block(stmt.body, indent + 1)
        if isinstance(stmt, ir.ForEach):
            return [f"{pad}for {stmt.var} in {self.expr(stmt.iterable)}:"] + self.block(stmt.body, indent + 1)
        if isinstance(stmt, ir.Function):
            params = ", ".join(
                name if default is None else f"{name}={self.expr(default)}"
                for name, default in stmt.params
            )
            return [f"{pad}def {stmt.name}({params}):"] + self.block(stmt.body, indent + 1)
        if isinstance(stmt, ir.Return):
            return [f"{pad}return" + (f" {self.expr(stmt.value)}" if stmt.value is not None else "")]
        if isinstance(stmt, ir.Break):
            return [f"{pad}break"]
        if isinstance(stmt, ir.Continue):
            return [f"{pad}continue"]
        raise OracleBoneError(f"无法转译的语句 {stmt!r}")  # pragma: no cover

    def expr(self, expr) -> str:
        if isinstance(expr, ir.Literal):
            return repr(expr.value)
        if isinstance(expr, ir.Name):
            return BUILTIN_PY.get(expr.id, expr.id)
        if isinstance(expr, ir.ListLit):
            return "[" + ", ".join(self.expr(i) for i in expr.items) + "]"
        if isinstance(expr, ir.Index):
            return f"{self.expr(expr.obj)}[{self.expr(expr.index)}]"
        if isinstance(expr, ir.Call):
            return f"{self.expr(expr.func)}({', '.join(self.expr(a) for a in expr.args)})"
        if isinstance(expr, ir.UnaryOp):
            if expr.op == "not":
                return f"(not {self.expr(expr.operand)})"
            return f"({expr.op}{self.expr(expr.operand)})"
        if isinstance(expr, ir.BinOp):
            return f"({self.expr(expr.left)} {expr.op} {self.expr(expr.right)})"
        raise OracleBoneError(f"无法转译的表达式 {expr!r}")  # pragma: no cover


# ----------------------------------------------------------------- JavaScript
_JS_HELPERS = '''\
// 由 oraclebone-lang 转译生成（源文件 .ob）
function __ob_str(v) {
  if (v === true) return "真";
  if (v === false) return "偽";
  if (v === null || v === undefined) return "空";
  if (Array.isArray(v)) return "[" + v.map(x => typeof x === "string" ? "'" + x + "'" : __ob_str(x)).join(", ") + "]";
  return String(v);
}
function __ob_len(v) { return v.length; }
function __ob_num(v) {
  if (typeof v === "boolean") return v ? 1 : 0;
  if (typeof v === "number") return Math.trunc(v);
  const s = String(v).trim();
  return /^[+-]?\\d+$/.test(s) ? parseInt(s, 10) : parseFloat(s);
}
function __ob_mod(a, b) { return ((a % b) + b) % b; }
function __ob_floordiv(a, b) { return Math.floor(a / b); }
function __ob_print(...args) { console.log(args.map(__ob_str).join(" ")); }
'''


def _collect_locals(stmts: list, into: set) -> None:
    """Names assigned in this scope (not inside nested functions)."""
    for stmt in stmts:
        if isinstance(stmt, ir.VarDecl):
            into.add(stmt.name)
        elif isinstance(stmt, ir.Assign) and isinstance(stmt.target, ir.Name):
            into.add(stmt.target.id)
        elif isinstance(stmt, (ir.ForRange, ir.ForEach)):
            into.add(stmt.var)
            _collect_locals(stmt.body, into)
        elif isinstance(stmt, ir.If):
            _collect_locals(stmt.body, into)
            _collect_locals(stmt.orelse, into)
        elif isinstance(stmt, ir.While):
            _collect_locals(stmt.body, into)
        # nested Function: its own scope, skip


class _JavaScriptGen:
    def __init__(self):
        self._loop_id = 0

    def generate(self, program: ir.Program) -> str:
        lines = [_JS_HELPERS]
        locals_: set = set()
        _collect_locals(program.body, locals_)
        if locals_:
            lines.append("let " + ", ".join(sorted(locals_)) + ";")
        lines.extend(self.block(program.body, 0))
        return "\n".join(lines).rstrip() + "\n"

    def block(self, stmts: list, indent: int) -> list[str]:
        lines: list[str] = []
        for stmt in stmts:
            lines.extend(self.stmt(stmt, indent))
        return lines

    def braced(self, stmts: list, indent: int) -> list[str]:
        pad = "  " * indent
        return [pad + "{"] + self.block(stmts, indent + 1) + [pad + "}"]

    def stmt(self, stmt, indent: int) -> list[str]:
        pad = "  " * indent
        if isinstance(stmt, ir.VarDecl):
            value = self.expr(stmt.value) if stmt.value is not None else "null"
            return [f"{pad}{stmt.name} = {value};"]
        if isinstance(stmt, ir.Assign):
            if stmt.op == "//=":  # pragma: no cover - parser rejects it
                raise OracleBoneError("暂不支持 //=")
            if stmt.op == "%=":
                target = self.expr(stmt.target)
                return [f"{pad}{target} = __ob_mod({target}, {self.expr(stmt.value)});"]
            return [f"{pad}{self.expr(stmt.target)} {stmt.op} {self.expr(stmt.value)};"]
        if isinstance(stmt, ir.ExprStmt):
            return [f"{pad}{self.expr(stmt.expr)};"]
        if isinstance(stmt, ir.Print):
            return [f"{pad}__ob_print({', '.join(self.expr(a) for a in stmt.args)});"]
        if isinstance(stmt, ir.If):
            lines = [f"{pad}if ({self.expr(stmt.cond)}) {{"]
            lines.extend(self.block(stmt.body, indent + 1))
            if stmt.orelse:
                if len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ir.If):
                    sub = self.stmt(stmt.orelse[0], indent)
                    lines.append(pad + "} else " + sub[0][len(pad):])
                    lines.extend(sub[1:])
                else:
                    lines.append(pad + "} else {")
                    lines.extend(self.block(stmt.orelse, indent + 1))
                    lines.append(pad + "}")
            else:
                lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.While):
            lines = [f"{pad}while ({self.expr(stmt.cond)}) {{"]
            lines.extend(self.block(stmt.body, indent + 1))
            lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.ForRange):
            # Evaluate stop/step once (like Python range) and reject a
            # zero step instead of looping forever.
            self._loop_id += 1
            stop = f"__ob_stop_{self._loop_id}"
            step = f"__ob_step_{self._loop_id}"
            step_expr = self.expr(stmt.step) if stmt.step is not None else "1"
            cond = f"({step} > 0 ? {stmt.var} < {stop} : {stmt.var} > {stop})"
            inner = "  " * (indent + 1)
            lines = [
                pad + "{",
                f"{inner}const {stop} = {self.expr(stmt.stop)};",
                f"{inner}const {step} = {step_expr};",
                f'{inner}if ({step} === 0) throw new Error("環的步长不能为零");',
                f"{inner}for ({stmt.var} = {self.expr(stmt.start)}; {cond}; {stmt.var} += {step}) {{",
            ]
            lines.extend(self.block(stmt.body, indent + 2))
            lines.append(inner + "}")
            lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.ForEach):
            lines = [f"{pad}for ({stmt.var} of {self.expr(stmt.iterable)}) {{"]
            lines.extend(self.block(stmt.body, indent + 1))
            lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.Function):
            params = ", ".join(
                name if default is None else f"{name} = {self.expr(default)}"
                for name, default in stmt.params
            )
            lines = [f"{pad}function {stmt.name}({params}) {{"]
            locals_: set = set()
            _collect_locals(stmt.body, locals_)
            locals_ -= {name for name, _ in stmt.params}
            if locals_:
                lines.append("  " * (indent + 1) + "let " + ", ".join(sorted(locals_)) + ";")
            lines.extend(self.block(stmt.body, indent + 1))
            lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.Return):
            return [f"{pad}return" + (f" {self.expr(stmt.value)}" if stmt.value is not None else "") + ";"]
        if isinstance(stmt, ir.Break):
            return [f"{pad}break;"]
        if isinstance(stmt, ir.Continue):
            return [f"{pad}continue;"]
        raise OracleBoneError(f"无法转译的语句 {stmt!r}")  # pragma: no cover

    def expr(self, expr) -> str:
        if isinstance(expr, ir.Literal):
            if expr.value is True:
                return "true"
            if expr.value is False:
                return "false"
            if expr.value is None:
                return "null"
            if isinstance(expr.value, str):
                return _js_string(expr.value)
            return repr(expr.value)
        if isinstance(expr, ir.Name):
            return BUILTIN_JS.get(expr.id, expr.id)
        if isinstance(expr, ir.ListLit):
            return "[" + ", ".join(self.expr(i) for i in expr.items) + "]"
        if isinstance(expr, ir.Index):
            return f"{self.expr(expr.obj)}[{self.expr(expr.index)}]"
        if isinstance(expr, ir.Call):
            return f"{self.expr(expr.func)}({', '.join(self.expr(a) for a in expr.args)})"
        if isinstance(expr, ir.UnaryOp):
            if expr.op == "not":
                return f"(!{self.expr(expr.operand)})"
            return f"({expr.op}{self.expr(expr.operand)})"
        if isinstance(expr, ir.BinOp):
            left, right = self.expr(expr.left), self.expr(expr.right)
            if expr.op == "and":
                return f"({left} && {right})"
            if expr.op == "or":
                return f"({left} || {right})"
            if expr.op == "%":
                return f"__ob_mod({left}, {right})"
            if expr.op == "//":
                return f"__ob_floordiv({left}, {right})"
            if expr.op == "==":
                return f"({left} === {right})"
            if expr.op == "!=":
                return f"({left} !== {right})"
            return f"({left} {expr.op} {right})"
        raise OracleBoneError(f"无法转译的表达式 {expr!r}")  # pragma: no cover

def _js_string(value: str) -> str:
    out = value.replace("\\", "\\\\").replace('"', '\\"') \
        .replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")
    return f'"{out}"'


# -------------------------------------------------------------------------- C
def _c_name(name: str) -> str:
    if name.isascii() and name.isidentifier():
        return "ob_" + name
    return "v_" + "_".join(f"{ord(ch):x}" for ch in name)


class _CGen:
    """C back end for the integer/string-literal/array subset.

    Types are inferred from declarations: a variable initialised with a
    string literal becomes ``const char *``, with a list literal a fixed
    ``long long`` array, otherwise ``long long``.  Anything outside the
    subset raises OracleBoneError instead of emitting wrong C.
    """

    def __init__(self):
        self.str_vars: set[str] = set()
        self.array_vars: dict[str, int] = {}
        self.functions: dict[str, ir.Function] = {}
        self.declared: set[str] = set()
        self._loop_id = 0

    def generate(self, program: ir.Program) -> str:
        for stmt in program.body:
            if isinstance(stmt, ir.Function):
                self.functions[stmt.name] = stmt
        func_lines: list[str] = []
        for fn in self.functions.values():
            func_lines.extend(self.function(fn))
            func_lines.append("")
        main_stmts = [s for s in program.body if not isinstance(s, ir.Function)]
        self.declared = set()
        main_lines = self.block(main_stmts, 1)
        lines = [
            "/* 由 oraclebone-lang 转译生成（源文件 .ob，C 整数子集） */",
            "#include <stdio.h>",
            "#include <stdlib.h>",
            "#include <string.h>",
            "",
        ]
        lines.extend(func_lines)
        lines.append("int main(void) {")
        lines.extend(main_lines)
        lines.append("    return 0;")
        lines.append("}")
        return "\n".join(lines) + "\n"

    def function(self, fn: ir.Function) -> list[str]:
        for _, default in fn.params:
            if default is not None:
                raise OracleBoneError("转 C 暂不支持默认参数")
        saved_declared, saved_str, saved_arr = self.declared, self.str_vars, self.array_vars
        self.declared = {name for name, _ in fn.params}
        self.str_vars, self.array_vars = set(), {}
        params = ", ".join(f"long long {_c_name(name)}" for name, _ in fn.params) or "void"
        lines = [f"static long long {_c_name(fn.name)}({params}) {{"]
        lines.extend(self.block(fn.body, 1))
        lines.append("    return 0;")
        lines.append("}")
        self.declared, self.str_vars, self.array_vars = saved_declared, saved_str, saved_arr
        return lines

    def block(self, stmts: list, indent: int) -> list[str]:
        lines: list[str] = []
        for stmt in stmts:
            lines.extend(self.stmt(stmt, indent))
        return lines

    def declare(self, name: str, value, pad: str) -> str:
        cname = _c_name(name)
        if isinstance(value, ir.Literal) and isinstance(value.value, str):
            self.str_vars.add(name)
            return f'{pad}const char *{cname} = {self.expr(value)};'
        if isinstance(value, ir.ListLit):
            self.array_vars[name] = max(len(value.items), 1)
            items = ", ".join(self.expr(i) for i in value.items) or "0"
            return f"{pad}long long {cname}[{self.array_vars[name]}] = {{{items}}};"
        if value is None:
            return f"{pad}long long {cname} = 0;"
        return f"{pad}long long {cname} = {self.expr(value)};"

    def stmt(self, stmt, indent: int) -> list[str]:
        pad = "    " * indent
        if isinstance(stmt, ir.VarDecl):
            if stmt.name in self.declared:
                if stmt.value is None:
                    return []
                return [f"{pad}{_c_name(stmt.name)} = {self.expr(stmt.value)};"]
            self.declared.add(stmt.name)
            return [self.declare(stmt.name, stmt.value, pad)]
        if isinstance(stmt, ir.Assign):
            if isinstance(stmt.target, ir.Name) and stmt.target.id not in self.declared:
                if stmt.op != "=":
                    raise OracleBoneError(f"转 C：变量「{stmt.target.id}」未声明就用了 {stmt.op}")
                self.declared.add(stmt.target.id)
                return [self.declare(stmt.target.id, stmt.value, pad)]
            if stmt.op == "%=":
                target = self.expr(stmt.target)
                return [f"{pad}{target} = (({target} % {self.expr(stmt.value)}) + {self.expr(stmt.value)}) % {self.expr(stmt.value)};"]
            return [f"{pad}{self.expr(stmt.target)} {stmt.op} {self.expr(stmt.value)};"]
        if isinstance(stmt, ir.ExprStmt):
            return [f"{pad}{self.expr(stmt.expr)};"]
        if isinstance(stmt, ir.Print):
            lines = []
            for idx, arg in enumerate(stmt.args):
                if idx:
                    lines.append(f'{pad}printf(" ");')
                if isinstance(arg, ir.Literal) and isinstance(arg.value, str):
                    lines.append(f"{pad}printf(\"%s\", {self.expr(arg)});")
                elif isinstance(arg, ir.Name) and arg.id in self.str_vars:
                    lines.append(f"{pad}printf(\"%s\", {_c_name(arg.id)});")
                elif isinstance(arg, ir.BinOp) and arg.op in ("==", "!=", "<", "<=", ">", ">="):
                    lines.append(f'{pad}printf("%s", {self.expr(arg)} ? "真" : "偽");')
                elif isinstance(arg, ir.Literal) and isinstance(arg.value, bool):
                    word = "真" if arg.value else "偽"
                    lines.append(f'{pad}printf("%s", "{word}");')
                else:
                    lines.append(f"{pad}printf(\"%lld\", (long long)({self.expr(arg)}));")
            lines.append(f'{pad}printf("\\n");')
            return lines
        if isinstance(stmt, ir.If):
            lines = [f"{pad}if ({self.expr(stmt.cond)}) {{"]
            lines.extend(self.block(stmt.body, indent + 1))
            if stmt.orelse:
                if len(stmt.orelse) == 1 and isinstance(stmt.orelse[0], ir.If):
                    sub = self.stmt(stmt.orelse[0], indent)
                    lines.append(pad + "} else " + sub[0][len(pad):])
                    lines.extend(sub[1:])
                else:
                    lines.append(pad + "} else {")
                    lines.extend(self.block(stmt.orelse, indent + 1))
                    lines.append(pad + "}")
            else:
                lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.While):
            lines = [f"{pad}while ({self.expr(stmt.cond)}) {{"]
            lines.extend(self.block(stmt.body, indent + 1))
            lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.ForRange):
            var = _c_name(stmt.var)
            decl = "" if stmt.var in self.declared else "long long "
            self.declared.add(stmt.var)
            # Evaluate stop/step once and reject a zero step (exit 1)
            # instead of looping forever.
            self._loop_id += 1
            stop = f"__ob_stop_{self._loop_id}"
            step = f"__ob_step_{self._loop_id}"
            step_expr = self.expr(stmt.step) if stmt.step is not None else "1"
            inner = "    " * ((len(pad) // 4) + 1)
            lines = [
                pad + "{",
                f"{inner}long long {stop} = {self.expr(stmt.stop)};",
                f"{inner}long long {step} = {step_expr};",
                f"{inner}if ({step} == 0) {{",
                f'{inner}    fprintf(stderr, "環的步长不能为零\\n");',
                f"{inner}    exit(1);",
                f"{inner}}}",
                f"{inner}for ({decl}{var} = {self.expr(stmt.start)}; "
                f"({step} > 0 ? {var} < {stop} : {var} > {stop}); "
                f"{var} += {step}) {{",
            ]
            lines.extend(self.block(stmt.body, (len(pad) // 4) + 2))
            lines.append(inner + "}")
            lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.ForEach):
            if not (isinstance(stmt.iterable, ir.Name) and stmt.iterable.id in self.array_vars):
                raise OracleBoneError("转 C：環…於…只支持本程序里声明的数组变量")
            arr = stmt.iterable.id
            var = _c_name(stmt.var)
            decl = "" if stmt.var in self.declared else "long long "
            self.declared.add(stmt.var)
            idx = f"__i_{var}"
            lines = [
                f"{pad}for (long long {idx} = 0; {idx} < {self.array_vars[arr]}; {idx}++) {{",
                f"{pad}    {decl}{var} = {_c_name(arr)}[{idx}];",
            ]
            lines.extend(self.block(stmt.body, indent + 1))
            lines.append(pad + "}")
            return lines
        if isinstance(stmt, ir.Function):
            raise OracleBoneError("转 C：函数只能写在顶层")
        if isinstance(stmt, ir.Return):
            return [f"{pad}return" + (f" {self.expr(stmt.value)}" if stmt.value is not None else " 0") + ";"]
        if isinstance(stmt, ir.Break):
            return [f"{pad}break;"]
        if isinstance(stmt, ir.Continue):
            return [f"{pad}continue;"]
        raise OracleBoneError(f"无法转译的语句 {stmt!r}")  # pragma: no cover

    def expr(self, expr) -> str:
        if isinstance(expr, ir.Literal):
            if expr.value is True:
                return "1"
            if expr.value is False:
                return "0"
            if expr.value is None:
                return "0"
            if isinstance(expr.value, str):
                return _c_string(expr.value)
            if isinstance(expr.value, float):
                raise OracleBoneError("转 C 暂不支持浮点数（整数子集）")
            return str(expr.value)
        if isinstance(expr, ir.Name):
            if expr.id in ("長", "长"):
                raise OracleBoneError("转 C：長（）请改用数组的已知长度")
            return _c_name(expr.id)
        if isinstance(expr, ir.ListLit):
            raise OracleBoneError("转 C：数组字面量只能用在声明处")
        if isinstance(expr, ir.Index):
            return f"{self.expr(expr.obj)}[{self.expr(expr.index)}]"
        if isinstance(expr, ir.Call):
            if isinstance(expr.func, ir.Name) and expr.func.id in ("長", "长", "文", "數", "数"):
                raise OracleBoneError(f"转 C 暂不支持内置函数「{expr.func.id}」")
            return f"{self.expr(expr.func)}({', '.join(self.expr(a) for a in expr.args)})"
        if isinstance(expr, ir.UnaryOp):
            if expr.op == "not":
                return f"(!{self.expr(expr.operand)})"
            return f"({expr.op}{self.expr(expr.operand)})"
        if isinstance(expr, ir.BinOp):
            left, right = self.expr(expr.left), self.expr(expr.right)
            if expr.op == "and":
                return f"({left} && {right})"
            if expr.op == "or":
                return f"({left} || {right})"
            if expr.op == "%":
                return f"((({left} % {right}) + {right}) % {right})"
            if expr.op == "//":
                # floor division for possibly-negative operands
                return (f"(({left} / {right}) - "
                        f"((({left} % {right}) != 0) && (({left} < 0) != ({right} < 0))))")
            if expr.op == "**":
                raise OracleBoneError("转 C 暂不支持冪运算 **，请用循环相乘")
            if expr.op == "+" and (
                (isinstance(expr.left, ir.Literal) and isinstance(expr.left.value, str))
                or (isinstance(expr.right, ir.Literal) and isinstance(expr.right.value, str))
            ):
                raise OracleBoneError("转 C 暂不支持字符串拼接")
            return f"({left} {expr.op} {right})"
        raise OracleBoneError(f"无法转译的表达式 {expr!r}")  # pragma: no cover


def _c_string(value: str) -> str:
    out = value.replace("\\", "\\\\").replace('"', '\\"') \
        .replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")
    return f'"{out}"'
