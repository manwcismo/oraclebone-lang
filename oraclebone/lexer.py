"""Lexer for OracleBone Lang (.ob).

Unicode has no dedicated oracle-bone script block yet, so the language
uses Han characters whose modern forms are close to the oracle-bone
glyphs (曰 若 否 循 環 函 返 設 …) as keywords.  Single-character
keywords and operator characters are reserved: they may not appear inside
an identifier, which is what allows code like ``斐波那契（序減1）`` to be
lexed without spaces.
"""
from __future__ import annotations

from dataclasses import dataclass

from .ir import OracleBoneError

# Two-character words must be checked before single characters / identifiers.
TWO_CHAR = {
    "否則": ("KW", "else"),
    "否则": ("KW", "else"),
    "如果": ("KW", "if"),
    "不等": ("OP", "!="),
    "大等": ("OP", ">="),
    "小等": ("OP", "<="),
    "大於": ("OP", ">"),
    "大于": ("OP", ">"),
    "小於": ("OP", "<"),
    "小于": ("OP", "<"),
    "整除": ("OP", "//"),
}

# Single reserved characters -> (token type, normalised value)
SINGLE_CHAR = {
    # keywords
    "曰": ("KW", "print"),
    "若": ("KW", "if"),
    "否": ("KW", "else"),
    "循": ("KW", "while"),
    "當": ("KW", "while"),
    "当": ("KW", "while"),
    "環": ("KW", "for"),
    "环": ("KW", "for"),
    "函": ("KW", "def"),
    "返": ("KW", "return"),
    "設": ("KW", "let"),
    "设": ("KW", "let"),
    "令": ("KW", "let"),
    "真": ("KW", "true"),
    "偽": ("KW", "false"),
    "伪": ("KW", "false"),
    "空": ("KW", "none"),
    "且": ("KW", "and"),
    "或": ("KW", "or"),
    "非": ("KW", "not"),
    "止": ("KW", "break"),
    "續": ("KW", "continue"),
    "续": ("KW", "continue"),
    "從": ("KW", "from"),
    "从": ("KW", "from"),
    "至": ("KW", "to"),
    "步": ("KW", "step"),
    "於": ("KW", "in"),
    "于": ("KW", "in"),
    # Han-character operators
    "加": ("OP", "+"),
    "減": ("OP", "-"),
    "减": ("OP", "-"),
    "乘": ("OP", "*"),
    "除": ("OP", "/"),
    "餘": ("OP", "%"),
    "余": ("OP", "%"),
    "冪": ("OP", "**"),
    "幂": ("OP", "**"),
    "等": ("OP", "=="),
}

# English aliases are accepted for every keyword.
ENGLISH_KEYWORDS = {
    "print": "print", "if": "if", "else": "else", "while": "while",
    "for": "for", "def": "def", "return": "return", "let": "let",
    "true": "true", "True": "true", "false": "false", "False": "false",
    "none": "none", "None": "none", "and": "and", "or": "or",
    "not": "not", "break": "break", "continue": "continue",
    "from": "from", "to": "to", "step": "step", "in": "in",
}

# Full-width / alternative punctuation, normalised to ASCII operators.
FULLWIDTH = {
    "＋": "+", "－": "-", "＊": "*", "／": "/", "％": "%", "＝": "=",
    "＜": "<", "＞": ">", "！": "!", "（": "(", "）": ")", "｛": "{",
    "｝": "}", "［": "[", "］": "]", "，": ",", "；": ";", "：": ":",
    "【": "{", "】": "}", "〔": "{", "〕": "}", "、": ",",
}

MULTI_OPS = ("==", "!=", "<=", ">=", "//", "**", "+=", "-=", "*=", "/=", "%=", "&&", "||")
SINGLE_OPS = set("+-*/%=<>!(){}[],;:")
FULLWIDTH_DIGITS = {chr(0xFF10 + i): str(i) for i in range(10)}
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'"}


@dataclass
class Token:
    type: str  # NUM | STR | NAME | KW | OP | EOF
    value: object
    line: int
    col: int

    def describe(self) -> str:
        if self.type == "EOF":
            return "文件结束"
        return repr(self.value)


def _is_ident_char(ch: str) -> bool:
    return ch == "_" or ch.isalnum()


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i, line, col = 0, 1, 1
    n = len(source)

    def advance(count: int = 1) -> None:
        nonlocal i, line, col
        for _ in range(count):
            if i < n and source[i] == "\n":
                line, col = line + 1, 1
            else:
                col += 1
            i += 1

    while i < n:
        ch = source[i]
        start_line, start_col = line, col

        if ch in " \t\r\n　﻿":
            advance()
            continue

        # ---- comments: # … / // … / /* … */ / 注…（到行尾）
        if ch == "#" or ch in "註注":
            while i < n and source[i] != "\n":
                advance()
            continue
        if source.startswith("//", i):
            while i < n and source[i] != "\n":
                advance()
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end == -1:
                raise OracleBoneError("注释 /* 没有结束的 */", start_line, start_col)
            advance(end + 2 - i)
            continue

        # ---- two-character Han words / operators
        two = source[i:i + 2]
        if two in TWO_CHAR:
            typ, val = TWO_CHAR[two]
            tokens.append(Token(typ, val, start_line, start_col))
            advance(2)
            continue

        # ---- single reserved Han character
        if ch in SINGLE_CHAR:
            typ, val = SINGLE_CHAR[ch]
            tokens.append(Token(typ, val, start_line, start_col))
            advance()
            continue

        # ---- numbers (ASCII or full-width digits)
        if ch.isdigit() or ch in FULLWIDTH_DIGITS:
            text = ""
            seen_dot = False
            while i < n:
                c = source[i]
                if c.isdigit() or c in FULLWIDTH_DIGITS:
                    text += FULLWIDTH_DIGITS.get(c, c)
                    advance()
                elif c in "._" and not seen_dot:
                    if c == ".":
                        # only a decimal point if a digit follows
                        nxt = source[i + 1] if i + 1 < n else ""
                        if not (nxt.isdigit() or nxt in FULLWIDTH_DIGITS):
                            break
                        seen_dot = True
                        text += "."
                    advance()
                else:
                    break
            if i < n and source[i] in "eE":
                j = i + 1
                if j < n and source[j] in "+-":
                    j += 1
                if j < n and source[j].isdigit():
                    text += source[i:j]
                    advance(j - i)
                    while i < n and source[i].isdigit():
                        text += source[i]
                        advance()
                    seen_dot = True
            value = float(text) if seen_dot else int(text)
            tokens.append(Token("NUM", value, start_line, start_col))
            continue

        # ---- strings: "…" '…' 「…」 『…』
        if ch in "\"'「『":
            close = {"\"": "\"", "'": "'", "「": "」", "『": "』"}[ch]
            advance()
            buf = ""
            while i < n and source[i] != close:
                c = source[i]
                if c == "\\" and ch in "\"'" and i + 1 < n:
                    buf += ESCAPES.get(source[i + 1], source[i + 1])
                    advance(2)
                elif c == "\n" and ch in "\"'":
                    raise OracleBoneError("字符串没有结束的引号", start_line, start_col)
                else:
                    buf += c
                    advance()
            if i >= n:
                raise OracleBoneError(f"字符串没有结束的 {close}", start_line, start_col)
            advance()  # closing quote
            tokens.append(Token("STR", buf, start_line, start_col))
            continue

        # ---- ASCII / full-width operators
        norm = FULLWIDTH.get(ch, ch)
        pair = norm + (FULLWIDTH.get(source[i + 1], source[i + 1]) if i + 1 < n else "")
        if pair in MULTI_OPS:
            val = {"&&": "and", "||": "or"}.get(pair, pair)
            typ = "KW" if val in ("and", "or") else "OP"
            tokens.append(Token(typ, val, start_line, start_col))
            advance(2)
            continue
        if norm in SINGLE_OPS:
            if norm == "!":
                tokens.append(Token("KW", "not", start_line, start_col))
            else:
                tokens.append(Token("OP", norm, start_line, start_col))
            advance()
            continue

        # ---- identifiers (Han / ASCII / other letters)
        if ch == "_" or ch.isalpha():
            text = ""
            while i < n:
                c = source[i]
                if c in SINGLE_CHAR or c in "註注":
                    break
                if source[i:i + 2] in TWO_CHAR:
                    break
                if not _is_ident_char(c):
                    break
                text += c
                advance()
            if text in ENGLISH_KEYWORDS:
                tokens.append(Token("KW", ENGLISH_KEYWORDS[text], start_line, start_col))
            else:
                tokens.append(Token("NAME", text, start_line, start_col))
            continue

        raise OracleBoneError(f"不认识的字符 {ch!r}", start_line, start_col)

    tokens.append(Token("EOF", None, line, col))
    return tokens
