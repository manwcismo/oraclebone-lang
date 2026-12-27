import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from oraclebone import OracleBoneError, run_source, transpile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

PROGRAMS = {
    "fibonacci": None,  # filled from examples/
    "hello": None,
    "features": (
        "設 數組 = [5, 2, 9, 1]\n"
        "設 總和 = 0\n"
        "環 值 於 數組 { 總和 += 值 }\n"
        "曰（總和， 長（數組）， 數組[0]）\n"
        "設 甲 = 0\n"
        "循 甲 小於 5 {\n"
        "  甲 += 1\n"
        "  若 甲 等 3 { 續 }\n"
        "  若 甲 等 5 { 止 }\n"
        "  曰（甲， 甲 餘 2， 甲 大於 2）\n"
        "}\n"
        "函 平方（序）{ 返 序 乘 序 }\n"
        "環 序 從 1 至 4 { 曰（平方（序）） }\n"
        "曰（真， 偽， 空， 「甲骨」）\n"
    ),
}


def load_programs():
    programs = dict(PROGRAMS)
    for name in ("fibonacci", "hello"):
        with open(os.path.join(ROOT, "examples", f"{name}.ob"), encoding="utf-8") as fh:
            programs[name] = fh.read()
    return programs


def exec_python(code: str) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(code, "<transpiled>", "exec"), {})
    return buf.getvalue()


class TestTranspilePython(unittest.TestCase):
    def test_output_matches_interpreter(self):
        for name, source in load_programs().items():
            with self.subTest(program=name):
                expected = run_source(source)
                self.assertEqual(exec_python(transpile(source, "python")), expected)

    def test_fibonacci_keeps_han_names(self):
        code = transpile(load_programs()["fibonacci"], "python")
        self.assertIn("def 斐波那契(序):", code)


@unittest.skipUnless(shutil.which("node"), "需要 Node.js")
class TestTranspileJavaScript(unittest.TestCase):
    def run_node(self, code: str) -> str:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".js", encoding="utf-8", delete=False
        ) as fh:
            fh.write(code)
            path = fh.name
        try:
            result = subprocess.run(
                ["node", path], capture_output=True, text=True, timeout=30
            )
        finally:
            os.unlink(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_output_matches_interpreter(self):
        for name, source in load_programs().items():
            with self.subTest(program=name):
                code = transpile(source, "javascript")
                self.assertEqual(self.run_node(code), run_source(source))

    def test_browser_interpreter_matches(self):
        # docs/oraclebone.js 是演示页的纯 JS 解释器，必须和 Python 版同结果
        script = (
            "const fs=require('fs');"
            "const OB=require(process.argv[1]);"
            "process.stdout.write(OB.run(fs.readFileSync(process.argv[2],'utf8')));"
        )
        for name, source in load_programs().items():
            with self.subTest(program=name):
                with tempfile.NamedTemporaryFile(
                    "w", suffix=".ob", encoding="utf-8", delete=False
                ) as fh:
                    fh.write(source)
                    path = fh.name
                try:
                    result = subprocess.run(
                        ["node", "-e", script,
                         os.path.join(ROOT, "docs", "oraclebone.js"), path],
                        capture_output=True, text=True, timeout=30,
                    )
                finally:
                    os.unlink(path)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, run_source(source))

    def test_zero_step_rejected_not_infinite_loop(self):
        code = transpile("環 甲 從 0 至 10 步 0 { 曰（甲） }", "javascript")
        self.assertIn("步长不能为零", code)
        with tempfile.NamedTemporaryFile(
            "w", suffix=".js", encoding="utf-8", delete=False
        ) as fh:
            fh.write(code)
            path = fh.name
        try:
            result = subprocess.run(
                ["node", path], capture_output=True, text=True, timeout=10
            )
        finally:
            os.unlink(path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("步长不能为零", result.stderr)

    def test_browser_transpile_python_runs(self):
        script = (
            "const fs=require('fs');"
            "const OB=require(process.argv[1]);"
            "process.stdout.write(OB.transpilePython(fs.readFileSync(process.argv[2],'utf8')));"
        )
        source = load_programs()["fibonacci"]
        result = subprocess.run(
            ["node", "-e", script, os.path.join(ROOT, "docs", "oraclebone.js"),
             os.path.join(ROOT, "examples", "fibonacci.ob")],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(exec_python(result.stdout), run_source(source))


@unittest.skipUnless(shutil.which("gcc"), "需要 gcc")
class TestTranspileC(unittest.TestCase):
    def compile_and_run(self, code: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "prog.c")
            exe = os.path.join(tmp, "prog")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(code)
            build = subprocess.run(
                ["gcc", "-std=c11", "-Wall", "-o", exe, src],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([exe], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

    def test_fibonacci_matches_interpreter(self):
        source = load_programs()["fibonacci"]
        code = transpile(source, "c")
        self.assertEqual(self.compile_and_run(code), run_source(source))

    def test_integer_subset_program(self):
        source = (
            "設 數組 = [3, 1, 4]\n"
            "設 總和 = 0\n"
            "環 值 於 數組 { 總和 += 值 }\n"
            "曰（「總和」， 總和）\n"
            "環 甲 從 0 至 3 { 曰（甲， 甲 乘 甲） }\n"
            "曰（1 小於 2）\n"
        )
        code = transpile(source, "c")
        self.assertEqual(self.compile_and_run(code), run_source(source))

    def test_zero_step_exits_instead_of_looping_forever(self):
        code = transpile("環 甲 從 0 至 10 步 0 { 曰（甲） }", "c")
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "prog.c")
            exe = os.path.join(tmp, "prog")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(code)
            build = subprocess.run(
                ["gcc", "-std=c11", "-Wall", "-o", exe, src],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([exe], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertIn("步长不能为零", result.stderr)

    def test_unsupported_raises_clear_error(self):
        with self.assertRaises(OracleBoneError):
            transpile("曰（1.5）", "c")
        with self.assertRaises(OracleBoneError):
            transpile("曰（「甲」 加 「乙」）", "c")


class TestCli(unittest.TestCase):
    def run_cli(self, *args, stdin=None):
        return subprocess.run(
            [sys.executable, "-m", "oraclebone", *args],
            cwd=ROOT, capture_output=True, text=True, input=stdin, timeout=30,
        )

    def test_run_example(self):
        result = self.run_cli("run", "examples/fibonacci.ob")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "0\n1\n1\n2\n3\n5\n8\n13\n21\n34\n")

    def test_transpile_to_python(self):
        result = self.run_cli("transpile", "examples/fibonacci.ob", "--to", "python")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(exec_python(result.stdout),
                         "0\n1\n1\n2\n3\n5\n8\n13\n21\n34\n")

    def test_run_from_stdin_and_shorthand(self):
        result = self.run_cli("run", "-", stdin="曰（6 乘 7）")
        self.assertEqual((result.returncode, result.stdout), (0, "42\n"))
        result = self.run_cli("examples/fibonacci.ob")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_error_exit_code(self):
        result = self.run_cli("run", "-", stdin="曰（未定義）")
        self.assertEqual(result.returncode, 1)
        self.assertIn("错误", result.stderr)


if __name__ == "__main__":
    unittest.main()
