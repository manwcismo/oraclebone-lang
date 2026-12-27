"""Command line interface.

    python -m oraclebone run file.ob
    python -m oraclebone transpile file.ob --to python [-o out.py]
    python -m oraclebone file.ob            # shorthand for run
"""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .interpreter import Interpreter
from .ir import OracleBoneError
from .parser import parse
from .transpile import transpile_program


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # shorthand: `oraclebone file.ob` == `oraclebone run file.ob`
    if argv and argv[0] not in ("run", "transpile", "-h", "--help", "--version"):
        argv.insert(0, "run")

    parser = argparse.ArgumentParser(
        prog="oraclebone",
        description="甲骨文编程语言 OracleBone Lang：运行 .ob 文件，或转译为 Python/JavaScript/C",
    )
    parser.add_argument("--version", action="version", version=f"oraclebone-lang {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_run = sub.add_parser("run", help="运行 .ob 文件（- 表示从 stdin 读）")
    p_run.add_argument("file")

    p_tr = sub.add_parser("transpile", help="把 .ob 转译为其他语言")
    p_tr.add_argument("file")
    p_tr.add_argument("--to", default="python",
                      help="目标语言：python（默认，别名 py）/ javascript（别名 js、node）/ c")
    p_tr.add_argument("-o", "--output", help="输出文件（默认打印到 stdout）")

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2

    try:
        source = _read(args.file)
        program = parse(source)
        if args.command == "run":
            Interpreter(write=print).run(program)
        else:
            code = transpile_program(program, args.to)
            if args.output:
                with open(args.output, "w", encoding="utf-8") as fh:
                    fh.write(code)
            else:
                sys.stdout.write(code)
    except OracleBoneError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
