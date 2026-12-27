# 甲骨文编程语言 OracleBone Lang

**▶ 在线演示（浏览器里直接运行、转 Python，无需安装）：https://manwcismo.github.io/oraclebone-lang/**

用甲骨近似字形写程序的玩具语言：**曰**=print、**若**=if、**否**=else、**循**=while、**環**=for、**函**=def、**返**=return。
解释器直接运行 `.ob` 文件，也能把 `.ob` 转译为 **Python / JavaScript / C**（C 为整数子集）。

> OracleBone Lang is a small programming language whose keywords are Han
> characters close in form to oracle-bone glyphs (曰 若 否 循 環 函 返 設 …).
> It ships a tree-walking interpreter for `.ob` files and transpilers to
> Python, JavaScript and C (integer subset), plus a zero-dependency
> in-browser demo. Zero runtime dependencies, Python 3.10+, MIT licensed.

> 说明：Unicode 尚无甲骨文专用编码区，所以本语言用字形接近的汉字近似甲骨字形，
> 并在下表给出对照。等甲骨文进 Unicode 后，关键字可以整体换成真字形，语法不变。

![license](https://img.shields.io/badge/license-MIT-green)
![python](https://img.shields.io/badge/python-3.10%2B-blue)

## 快速开始

不需要安装任何第三方包，克隆后直接用：

```bash
git clone https://github.com/manwcismo/oraclebone-lang.git
cd oraclebone-lang

# 运行 .ob 文件
python -m oraclebone run examples/fibonacci.ob
python -m oraclebone examples/fibonacci.ob          # 简写

# 转译为 Python / JavaScript / C
python -m oraclebone transpile examples/fibonacci.ob --to python
python -m oraclebone transpile examples/fibonacci.ob --to javascript -o fib.js
python -m oraclebone transpile examples/fibonacci.ob --to c -o fib.c
gcc -std=c11 -o fib fib.c && ./fib

# 从 stdin 读
echo '曰（6 乘 7）' | python -m oraclebone run -
```

也可以安装成命令：`pip install .` 后用 `oraclebone run file.ob`（`oraclebone --version` 看版本）。
`--to` 还接受别名 `py` / `js` / `node`。运行或转译出错时错误信息打到 stderr、退出码为 1；
没给子命令时打印帮助、退出码为 2。

## 例子

```text
注 斐波那契数列：递归 + 環（for range）
函 斐波那契（序）{
    若 序 小等 1 {
        返 序
    }
    返 斐波那契（序 減 1） 加 斐波那契（序 減 2）
}

環 序 從 0 至 10 {
    曰（斐波那契（序））
}
```

输出 `0 1 1 2 3 5 8 13 21 34`（每行一个）。更多例子见 [`examples/`](examples/)。

## 关键字对照表

| 甲骨字形（近似） | 含义 | 英文别名 | 例子 |
|---|---|---|---|
| 曰 | 打印 | `print` | `曰（「你好」）` 或 `曰 「你好」` |
| 若 | 如果 | `if` | `若 甲 大於 0 { … }` |
| 否 / 否若 | 否则 / 否则如果 | `else` / `else if` | `否若 甲 等 0 { … } 否 { … }` |
| 循（當） | 当…循环 | `while` | `循 甲 小於 10 { 甲 += 1 }` |
| 環 … 從 … 至 … 步 … | 计数循环，**至不含终点**（同 Python `range`），步长不能为 0（解释器与转译出的 JS/C 都会报错，不会死循环） | `for … from … to … step` | `環 序 從 0 至 10 步 2 { 曰（序） }` |
| 環 … 於 … | 遍历数组/字符串 | `for … in` | `環 值 於 數組 { 曰（值） }` |
| 函 | 定义函数（可带默认值、可递归、可闭包） | `def` | `函 平方（甲）{ 返 甲 乘 甲 }` |
| 返 | 返回 | `return` | `返 甲` |
| 設 / 令 | 声明变量（不赋值则为空） | `let` | `設 甲 = 1` |
| 真 / 偽 / 空 | 布尔真 / 假 / 空值 | `true` / `false` / `none` | `設 旗 = 真` |
| 且 / 或 / 非 | 逻辑与 / 或 / 非（短路） | `and` / `or` / `not` | `若 甲 且 非 乙 { … }` |
| 止 / 續 | 跳出 / 继续循环 | `break` / `continue` | `若 甲 等 3 { 止 }` |
| 注 … | 行注释（也可用 `#`、`//`、`/* … */`） | — | `注 这是注释` |

简体写法同样接受：环、设、伪、续、从、于、当、否则。

### 运算符

| 汉字运算符 | 符号 | 含义 |
|---|---|---|
| 加 | `+` | 加法 / 字符串、数组拼接 |
| 減（减） | `-` | 减法 |
| 乘 | `*` | 乘法 / 字符串、数组重复 |
| 除 | `/` | 除法（浮点） |
| 整除 | `//` | 向下取整除法 |
| 餘（余） | `%` | 取余（Python 语义，负数结果与除数同号） |
| 冪（幂） | `**` | 幂（右结合） |
| 等 | `==` | 等于 |
| 不等 | `!=` | 不等于 |
| 大於（大于）/ 小於（小于） | `>` / `<` | 大于 / 小于 |
| 大等 / 小等 | `>=` / `<=` | 大于等于 / 小于等于 |
| （赋值） | `=` `+=` `-=` `*=` `/=` `%=` | 赋值与复合赋值 |

ASCII 与全角符号都可混用：`（）｛｝［］，；`、【 】〔 〕（作代码块括号）、全角数字。
字符串可用 `"…"`、`'…'`、`「…」`、`『…』`。内置函数：`長（x）` 长度、`文（x）` 转字符串、`數（x）` 转数字。

### 语言特性

- 变量、算术/比较/逻辑运算、字符串/数字（整数与浮点）/布尔/空、数组与下标（负下标从尾数）
- `若/否若/否`、`循`、`環…從…至…步…`、`環…於…`、`止`/`續`
- 函数、递归、闭包、默认参数、`返`
- 打印格式：布尔印 `真`/`偽`，空印 `空`，数组印 `[1, 2, 3]`；转译出的 Python/JS 用同样的格式
- 关键字是保留字、不能出现在变量名里，所以 `斐波那契（序減1）` 不加空格也能读懂

## 作为库使用

```python
from oraclebone import run_source, transpile

print(run_source("曰（1 加 2）"))            # "3\n"
print(transpile("曰（1 加 2）", "python"))   # 生成可运行的 Python 代码
```

## 网页演示

[`docs/index.html`](docs/index.html) 是自包含演示页：纯 JS 解释器
（[`docs/oraclebone.js`](docs/oraclebone.js)，零依赖、无 CDN），
可编辑代码、运行看输出、转 Python 看结果，含斐波那契/你好/冒泡排序三个示例。
开启 GitHub Pages（`docs/` 目录）即可上线。

## 项目结构

```
oraclebone/
  lexer.py        词法：甲骨关键字、汉字运算符、全角符号、注释
  parser.py       递归下降语法分析
  ir.py           中间表示（与同作者 LangBridge 相同的教学子集 IR 设计思路，自研实现）
  interpreter.py  树遍历解释器
  transpile.py    IR → Python / JavaScript / C 生成器
  cli.py          命令行：run / transpile
examples/         fibonacci.ob、hello.ob
docs/             在线演示（index.html + 纯 JS 解释器 oraclebone.js）
tests/            单元测试（含转译后真实执行核对）
```

## 测试

```bash
python3 -m unittest discover -s tests -v
node --check docs/oraclebone.js
```

测试覆盖词法/语法/执行/转译：斐波那契等程序在解释器、转译后 Python、
转译后 JavaScript（Node）、浏览器版 JS 解释器、转译后 C（gcc 编译运行）
五条路径下输出必须一致（Node/gcc 不存在时对应测试自动跳过）。

## 已知限制

这是教学/玩具语言，不是完整语言前端：

- 无类/OOP、异常、模块系统、文件与网络 I/O、输入语句；单文件程序
- 关键字单字是保留字，不能出现在变量名里（如变量名不能含 循/環/真/加/乘 等字）
- 数字只用阿拉伯数字（全角可），不支持中文数字字面量（如「十」）
- 代码块不产生新作用域（同 Python）；函数是唯一作用域边界
- 转 JavaScript：负下标不做改写（`數組[0 減 1]` 在 JS 里取不到值，请写 `數組[長（數組）減 1]`）；
  整数值浮点数打印为 `2` 而非解释器的 `2.0`（JS 无 int/float 之分）
- 转 C 只支持整数子集：整数、字符串字面量/变量打印、定长整数数组、顶层函数；
  浮点、字符串拼接、冪运算、默认参数、`長/文/數` 会明确报错而不是生成错代码；
  C 里 `/` 是整数除法，与解释器的浮点除法不同，需要整除请用「整除」
- 递归深度受 Python 递归上限约束；浮点运算溢出（如 `2.0 冪 9999`）会报「数值太大」而不是抛 Python 异常
- 转译出的 Python 里步长为 0 时 `range()` 本身会抛 `ValueError`；转 JS/C 则生成显式检查并报错退出

## 许可证

MIT，见 [LICENSE](LICENSE)。Copyright manwcismo。
