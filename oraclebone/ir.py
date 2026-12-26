"""Intermediate representation (IR) for OracleBone Lang.

The node shapes intentionally follow the same teaching-subset IR design
used by LangBridge (same author, manwcismo): expressions and statements
are plain dataclasses, and every back end (interpreter, Python, JavaScript,
C) walks the same tree.  No LangBridge code is copied; this is a small
self-contained re-implementation for the .ob language.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class OracleBoneError(Exception):
    """Lexing / parsing / runtime error with an optional source position."""

    def __init__(self, message: str, line: int | None = None, col: int | None = None):
        self.message = message
        self.line = line
        self.col = col
        where = f"第 {line} 行第 {col} 列：" if line is not None else ""
        super().__init__(where + message)


# ---------------------------------------------------------------- expressions
@dataclass
class Literal:
    value: Any  # int | float | str | bool | None


@dataclass
class Name:
    id: str


@dataclass
class BinOp:
    op: str  # + - * / // % ** == != < <= > >= and or
    left: Any
    right: Any


@dataclass
class UnaryOp:
    op: str  # - + not
    operand: Any


@dataclass
class Call:
    func: Any
    args: list = field(default_factory=list)


@dataclass
class Index:
    obj: Any
    index: Any


@dataclass
class ListLit:
    items: list = field(default_factory=list)


# ----------------------------------------------------------------- statements
@dataclass
class VarDecl:
    """設/令 name [= value]"""
    name: str
    value: Any = None


@dataclass
class Assign:
    target: Any  # Name | Index
    value: Any
    op: str = "="  # = += -= *= /= //= %=


@dataclass
class ExprStmt:
    expr: Any


@dataclass
class Print:
    args: list = field(default_factory=list)


@dataclass
class If:
    cond: Any
    body: list = field(default_factory=list)
    orelse: list = field(default_factory=list)


@dataclass
class While:
    cond: Any
    body: list = field(default_factory=list)


@dataclass
class ForRange:
    """環 var 從 start 至 stop [步 step] — stop is exclusive, like Python range."""
    var: str
    start: Any
    stop: Any
    step: Any = None
    body: list = field(default_factory=list)


@dataclass
class ForEach:
    """環 var 於 iterable"""
    var: str
    iterable: Any
    body: list = field(default_factory=list)


@dataclass
class Function:
    name: str
    params: list = field(default_factory=list)  # list[(name, default_expr|None)]
    body: list = field(default_factory=list)


@dataclass
class Return:
    value: Any = None


@dataclass
class Break:
    pass


@dataclass
class Continue:
    pass


@dataclass
class Program:
    body: list = field(default_factory=list)
