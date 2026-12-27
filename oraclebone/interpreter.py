"""Tree-walking interpreter for OracleBone Lang."""
from __future__ import annotations

from typing import Callable

from . import ir
from .ir import OracleBoneError


def format_value(value) -> str:
    """How 曰 prints a value. Transpiled code uses the same formatting."""
    if value is True:
        return "真"
    if value is False:
        return "偽"
    if value is None:
        return "空"
    if isinstance(value, list):
        return "[" + ", ".join(_format_in_list(v) for v in value) + "]"
    return str(value)


def _format_in_list(value) -> str:
    if isinstance(value, str):
        return repr(value)
    return format_value(value)


def _builtin_len(args):
    if len(args) != 1:
        raise OracleBoneError("長（）需要 1 个参数")
    try:
        return len(args[0])
    except TypeError:
        raise OracleBoneError(f"長（）不能用在 {type(args[0]).__name__} 上") from None


def _builtin_str(args):
    if len(args) != 1:
        raise OracleBoneError("文（）需要 1 个参数")
    return format_value(args[0])


def _builtin_num(args):
    if len(args) != 1:
        raise OracleBoneError("數（）需要 1 个参数")
    value = args[0]
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    try:
        return int(str(value).strip())
    except ValueError:
        try:
            return float(str(value).strip())
        except ValueError:
            raise OracleBoneError(f"數（）无法把 {value!r} 变成数字") from None


BUILTINS = {
    "長": _builtin_len, "长": _builtin_len,
    "文": _builtin_str,
    "數": _builtin_num, "数": _builtin_num,
}


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


class Environment:
    def __init__(self, parent: "Environment | None" = None):
        self.vars: dict = {}
        self.parent = parent

    def lookup(self, name: str):
        env: Environment | None = self
        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent
        raise OracleBoneError(f"没有定义的名字「{name}」")

    def declare(self, name: str, value) -> None:
        self.vars[name] = value

    def assign(self, name: str, value) -> None:
        """Assign to the nearest existing binding, else create one here."""
        env: Environment | None = self
        while env is not None:
            if name in env.vars:
                env.vars[name] = value
                return
            env = env.parent
        self.vars[name] = value


class OBFunction:
    def __init__(self, node: ir.Function, closure: Environment, interp: "Interpreter"):
        self.node = node
        self.closure = closure
        self.interp = interp

    def call(self, args: list):
        params = self.node.params
        required = sum(1 for _, d in params if d is None)
        if not required <= len(args) <= len(params):
            raise OracleBoneError(
                f"函数「{self.node.name}」需要 {required}~{len(params)} 个参数，"
                f"却给了 {len(args)} 个"
            )
        env = Environment(self.closure)
        for idx, (pname, default) in enumerate(params):
            if idx < len(args):
                env.declare(pname, args[idx])
            else:
                env.declare(pname, self.interp.eval(default, self.closure))
        try:
            self.interp.exec_block(self.node.body, env)
        except _Return as ret:
            return ret.value
        return None


class Interpreter:
    """Run an IR Program. ``write`` receives one printed line at a time."""

    def __init__(self, write: Callable[[str], None] | None = None):
        self.output: list[str] = []
        self.write = write or self.output.append

    def run(self, program: ir.Program) -> list[str]:
        env = Environment()
        for name, fn in BUILTINS.items():
            env.declare(name, fn)
        try:
            self.exec_block(program.body, env)
        except _Return:
            raise OracleBoneError("「返」只能写在函数里面") from None
        except (_Break, _Continue):
            raise OracleBoneError("「止」/「續」只能写在循环里面") from None
        except RecursionError:
            raise OracleBoneError("递归太深了（超过 Python 递归上限）") from None
        return self.output

    # ------------------------------------------------------------ statements
    def exec_block(self, stmts: list, env: Environment) -> None:
        for stmt in stmts:
            self.exec_stmt(stmt, env)

    def exec_stmt(self, stmt, env: Environment) -> None:
        if isinstance(stmt, ir.VarDecl):
            env.declare(stmt.name, self.eval(stmt.value, env) if stmt.value is not None else None)
        elif isinstance(stmt, ir.Assign):
            self.exec_assign(stmt, env)
        elif isinstance(stmt, ir.ExprStmt):
            self.eval(stmt.expr, env)
        elif isinstance(stmt, ir.Print):
            self.write(" ".join(format_value(self.eval(a, env)) for a in stmt.args))
        elif isinstance(stmt, ir.If):
            branch = stmt.body if self._truthy(self.eval(stmt.cond, env)) else stmt.orelse
            self.exec_block(branch, env)
        elif isinstance(stmt, ir.While):
            while self._truthy(self.eval(stmt.cond, env)):
                try:
                    self.exec_block(stmt.body, env)
                except _Break:
                    break
                except _Continue:
                    continue
        elif isinstance(stmt, ir.ForRange):
            start = self.eval(stmt.start, env)
            stop = self.eval(stmt.stop, env)
            step = self.eval(stmt.step, env) if stmt.step is not None else 1
            if step == 0:
                raise OracleBoneError("環的步长不能为零")
            try:
                values = range(start, stop, step)
            except TypeError:
                raise OracleBoneError("環…從…至…的起止和步长必须是整数") from None
            for value in values:
                env.assign(stmt.var, value)
                try:
                    self.exec_block(stmt.body, env)
                except _Break:
                    break
                except _Continue:
                    continue
        elif isinstance(stmt, ir.ForEach):
            iterable = self.eval(stmt.iterable, env)
            try:
                iterator = iter(iterable)
            except TypeError:
                raise OracleBoneError("環…於…后面必须是数组或字符串") from None
            for value in iterator:
                env.assign(stmt.var, value)
                try:
                    self.exec_block(stmt.body, env)
                except _Break:
                    break
                except _Continue:
                    continue
        elif isinstance(stmt, ir.Function):
            env.declare(stmt.name, OBFunction(stmt, env, self))
        elif isinstance(stmt, ir.Return):
            raise _Return(self.eval(stmt.value, env) if stmt.value is not None else None)
        elif isinstance(stmt, ir.Break):
            raise _Break()
        elif isinstance(stmt, ir.Continue):
            raise _Continue()
        else:  # pragma: no cover - parser only builds the nodes above
            raise OracleBoneError(f"不认识的语句 {stmt!r}")

    def exec_assign(self, stmt: ir.Assign, env: Environment) -> None:
        value = self.eval(stmt.value, env)
        if stmt.op != "=":
            current = self.eval(stmt.target, env)
            value = self._binop(stmt.op[:-1], current, value)
        if isinstance(stmt.target, ir.Name):
            env.assign(stmt.target.id, value)
        else:  # Index
            obj = self.eval(stmt.target.obj, env)
            index = self.eval(stmt.target.index, env)
            try:
                obj[index] = value
            except (TypeError, IndexError, KeyError) as exc:
                raise OracleBoneError(f"下标赋值失败：{exc}") from None

    # ------------------------------------------------------------ expressions
    @staticmethod
    def _truthy(value) -> bool:
        return bool(value)

    def eval(self, expr, env: Environment):
        if isinstance(expr, ir.Literal):
            return expr.value
        if isinstance(expr, ir.Name):
            return env.lookup(expr.id)
        if isinstance(expr, ir.ListLit):
            return [self.eval(item, env) for item in expr.items]
        if isinstance(expr, ir.Index):
            obj = self.eval(expr.obj, env)
            index = self.eval(expr.index, env)
            try:
                return obj[index]
            except (TypeError, IndexError, KeyError) as exc:
                raise OracleBoneError(f"取下标失败：{exc}") from None
        if isinstance(expr, ir.UnaryOp):
            operand = self.eval(expr.operand, env)
            if expr.op == "not":
                return not self._truthy(operand)
            try:
                return -operand if expr.op == "-" else +operand
            except TypeError:
                raise OracleBoneError(f"一元运算 {expr.op} 不能用在这个值上") from None
        if isinstance(expr, ir.BinOp):
            if expr.op == "and":
                left = self.eval(expr.left, env)
                return self.eval(expr.right, env) if self._truthy(left) else left
            if expr.op == "or":
                left = self.eval(expr.left, env)
                return left if self._truthy(left) else self.eval(expr.right, env)
            return self._binop(expr.op, self.eval(expr.left, env), self.eval(expr.right, env))
        if isinstance(expr, ir.Call):
            func = self.eval(expr.func, env)
            args = [self.eval(a, env) for a in expr.args]
            if isinstance(func, OBFunction):
                return func.call(args)
            if callable(func):  # builtin
                return func(args)
            raise OracleBoneError("这个值不是函数，不能调用")
        raise OracleBoneError(f"不认识的表达式 {expr!r}")  # pragma: no cover

    @staticmethod
    def _binop(op: str, left, right):
        try:
            if op == "+":
                return left + right
            if op == "-":
                return left - right
            if op == "*":
                return left * right
            if op == "/":
                return left / right
            if op == "//":
                return left // right
            if op == "%":
                return left % right
            if op == "**":
                return left ** right
            if op == "==":
                return left == right
            if op == "!=":
                return left != right
            if op == "<":
                return left < right
            if op == "<=":
                return left <= right
            if op == ">":
                return left > right
            if op == ">=":
                return left >= right
        except ZeroDivisionError:
            raise OracleBoneError("除数不能为零") from None
        except OverflowError:
            raise OracleBoneError("数值太大，超出浮点数范围") from None
        except TypeError:
            raise OracleBoneError(
                f"运算 {op} 不能用在 {type(left).__name__} 和 {type(right).__name__} 之间"
            ) from None
        raise OracleBoneError(f"不认识的运算符 {op}")  # pragma: no cover
