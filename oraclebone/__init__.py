"""OracleBone Lang（甲骨文编程语言）— 用甲骨近似字形写程序。

>>> run_source("曰（1 加 2）")
'3\\n'
>>> print(transpile("曰（1 加 2）", "python").splitlines()[-1])
_ob_print((1 + 2))
"""
from __future__ import annotations

from .interpreter import Interpreter, format_value
from .ir import OracleBoneError, Program
from .lexer import tokenize
from .parser import parse
from .transpile import transpile_program

__version__ = "0.1.0"
__all__ = [
    "OracleBoneError", "Program", "format_value", "parse", "run_source",
    "tokenize", "transpile", "transpile_program", "__version__",
]


def run_source(source: str) -> str:
    """Run .ob source text and return everything it printed."""
    interp = Interpreter()
    interp.run(parse(source))
    return "".join(line + "\n" for line in interp.output)


def transpile(source: str, target: str = "python") -> str:
    """Transpile .ob source text to python / javascript / c."""
    return transpile_program(parse(source), target)
