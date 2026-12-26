// OracleBone Lang（甲骨文编程语言）浏览器版：纯 JS 解释器 + 转 Python。
// 与 Python 包 oraclebone/ 同语义，零依赖，可直接在浏览器或 Node 里跑。
"use strict";

const TWO_CHAR = {
  "否則": ["KW", "else"], "否则": ["KW", "else"], "如果": ["KW", "if"],
  "不等": ["OP", "!="], "大等": ["OP", ">="], "小等": ["OP", "<="],
  "大於": ["OP", ">"], "大于": ["OP", ">"], "小於": ["OP", "<"], "小于": ["OP", "<"],
  "整除": ["OP", "//"]
};
const SINGLE_CHAR = {
  "曰": ["KW", "print"], "若": ["KW", "if"], "否": ["KW", "else"],
  "循": ["KW", "while"], "當": ["KW", "while"], "当": ["KW", "while"],
  "環": ["KW", "for"], "环": ["KW", "for"], "函": ["KW", "def"],
  "返": ["KW", "return"], "設": ["KW", "let"], "设": ["KW", "let"], "令": ["KW", "let"],
  "真": ["KW", "true"], "偽": ["KW", "false"], "伪": ["KW", "false"], "空": ["KW", "none"],
  "且": ["KW", "and"], "或": ["KW", "or"], "非": ["KW", "not"],
  "止": ["KW", "break"], "續": ["KW", "continue"], "续": ["KW", "continue"],
  "從": ["KW", "from"], "从": ["KW", "from"], "至": ["KW", "to"], "步": ["KW", "step"],
  "於": ["KW", "in"], "于": ["KW", "in"],
  "加": ["OP", "+"], "減": ["OP", "-"], "减": ["OP", "-"], "乘": ["OP", "*"],
  "除": ["OP", "/"], "餘": ["OP", "%"], "余": ["OP", "%"],
  "冪": ["OP", "**"], "幂": ["OP", "**"], "等": ["OP", "=="]
};
const ENGLISH_KEYWORDS = {
  print: "print", if: "if", else: "else", while: "while", for: "for",
  def: "def", return: "return", let: "let", true: "true", True: "true",
  false: "false", False: "false", none: "none", None: "none",
  and: "and", or: "or", not: "not", break: "break", continue: "continue",
  from: "from", to: "to", step: "step", in: "in"
};
const FULLWIDTH = {
  "＋": "+", "－": "-", "＊": "*", "／": "/", "％": "%", "＝": "=",
  "＜": "<", "＞": ">", "！": "!", "（": "(", "）": ")", "｛": "{",
  "｝": "}", "［": "[", "］": "]", "，": ",", "；": ";", "：": ":",
  "【": "{", "】": "}", "〔": "{", "〕": "}", "、": ","
};
const MULTI_OPS = ["==", "!=", "<=", ">=", "//", "**", "+=", "-=", "*=", "/=", "%=", "&&", "||"];
const SINGLE_OPS = "+-*/%=<>!(){}[],;:";
const ESCAPES = { n: "\n", t: "\t", r: "\r", 0: "\0", "\\": "\\", '"': '"', "'": "'" };

class OBError extends Error {
  constructor(message, line, col) {
    super(line != null ? `第 ${line} 行第 ${col} 列：${message}` : message);
    this.line = line; this.col = col;
  }
}

function isDigit(ch) { return ch >= "0" && ch <= "9"; }
function isIdentChar(ch) { return ch === "_" || /[\p{L}\p{N}]/u.test(ch); }
function isIdentStart(ch) { return ch === "_" || /\p{L}/u.test(ch); }

function tokenize(source) {
  const tokens = [];
  let i = 0, line = 1, col = 1;
  const n = source.length;
  function advance(count) {
    count = count || 1;
    for (let k = 0; k < count; k++) {
      if (source[i] === "\n") { line++; col = 1; } else { col++; }
      i++;
    }
  }
  while (i < n) {
    const ch = source[i], sl = line, sc = col;
    if (" \t\r\n　﻿".includes(ch)) { advance(); continue; }
    if (ch === "#" || ch === "註" || ch === "注") {
      while (i < n && source[i] !== "\n") advance();
      continue;
    }
    if (source.startsWith("//", i)) {
      while (i < n && source[i] !== "\n") advance();
      continue;
    }
    if (source.startsWith("/*", i)) {
      const end = source.indexOf("*/", i + 2);
      if (end === -1) throw new OBError("注释 /* 没有结束的 */", sl, sc);
      advance(end + 2 - i);
      continue;
    }
    const two = source.slice(i, i + 2);
    if (TWO_CHAR[two]) { tokens.push({ type: TWO_CHAR[two][0], value: TWO_CHAR[two][1], line: sl, col: sc }); advance(2); continue; }
    if (SINGLE_CHAR[ch]) { tokens.push({ type: SINGLE_CHAR[ch][0], value: SINGLE_CHAR[ch][1], line: sl, col: sc }); advance(); continue; }
    if (isDigit(ch) || (ch >= "０" && ch <= "９")) {
      let text = "", seenDot = false;
      while (i < n) {
        const c = source[i];
        if (isDigit(c)) { text += c; advance(); }
        else if (c >= "０" && c <= "９") { text += String(c.charCodeAt(0) - 0xFF10); advance(); }
        else if (c === "." && !seenDot && isDigit(source[i + 1] || "")) { seenDot = true; text += "."; advance(); }
        else if (c === "_") { advance(); }
        else break;
      }
      if (source[i] === "e" || source[i] === "E") {
        let j = i + 1;
        if (source[j] === "+" || source[j] === "-") j++;
        if (isDigit(source[j] || "")) {
          text += source.slice(i, j); advance(j - i);
          while (i < n && isDigit(source[i])) { text += source[i]; advance(); }
          seenDot = true;
        }
      }
      tokens.push({ type: "NUM", value: seenDot ? parseFloat(text) : parseInt(text, 10), line: sl, col: sc });
      continue;
    }
    if (ch === '"' || ch === "'" || ch === "「" || ch === "『") {
      const close = { '"': '"', "'": "'", "「": "」", "『": "』" }[ch];
      advance();
      let buf = "";
      while (i < n && source[i] !== close) {
        const c = source[i];
        if (c === "\\" && (ch === '"' || ch === "'") && i + 1 < n) {
          buf += ESCAPES[source[i + 1]] !== undefined ? ESCAPES[source[i + 1]] : source[i + 1];
          advance(2);
        } else if (c === "\n" && (ch === '"' || ch === "'")) {
          throw new OBError("字符串没有结束的引号", sl, sc);
        } else { buf += c; advance(); }
      }
      if (i >= n) throw new OBError("字符串没有结束的 " + close, sl, sc);
      advance();
      tokens.push({ type: "STR", value: buf, line: sl, col: sc });
      continue;
    }
    const norm = FULLWIDTH[ch] || ch;
    const pair = norm + (FULLWIDTH[source[i + 1]] || source[i + 1] || "");
    if (MULTI_OPS.includes(pair)) {
      const val = pair === "&&" ? "and" : pair === "||" ? "or" : pair;
      tokens.push({ type: (val === "and" || val === "or") ? "KW" : "OP", value: val, line: sl, col: sc });
      advance(2);
      continue;
    }
    if (SINGLE_OPS.includes(norm)) {
      tokens.push(norm === "!" ? { type: "KW", value: "not", line: sl, col: sc }
                               : { type: "OP", value: norm, line: sl, col: sc });
      advance();
      continue;
    }
    if (isIdentStart(ch)) {
      let text = "";
      while (i < n) {
        const c = source[i];
        if (SINGLE_CHAR[c] || c === "註" || c === "注") break;
        if (TWO_CHAR[source.slice(i, i + 2)]) break;
        if (!isIdentChar(c)) break;
        text += c; advance();
      }
      if (ENGLISH_KEYWORDS[text]) tokens.push({ type: "KW", value: ENGLISH_KEYWORDS[text], line: sl, col: sc });
      else tokens.push({ type: "NAME", value: text, line: sl, col: sc });
      continue;
    }
    throw new OBError(`不认识的字符 ${JSON.stringify(ch)}`, sl, sc);
  }
  tokens.push({ type: "EOF", value: null, line, col });
  return tokens;
}

// ------------------------------------------------------------------- parser
class Parser {
  constructor(tokens) { this.tokens = tokens; this.pos = 0; }
  get cur() { return this.tokens[this.pos]; }
  advance() { const t = this.cur; if (t.type !== "EOF") this.pos++; return t; }
  error(msg, tok) { tok = tok || this.cur; return new OBError(msg, tok.line, tok.col); }
  matchOp(...ops) {
    if (this.cur.type === "OP" && ops.includes(this.cur.value)) { this.advance(); return true; }
    return false;
  }
  matchKw(...kws) {
    if (this.cur.type === "KW" && kws.includes(this.cur.value)) { this.advance(); return true; }
    return false;
  }
  expectOp(op) {
    if (this.cur.type === "OP" && this.cur.value === op) return this.advance();
    throw this.error(`期望 '${op}'，却看到 ${this.describe(this.cur)}`);
  }
  expectKw(kw, han) {
    if (this.cur.type === "KW" && this.cur.value === kw) return this.advance();
    throw this.error(`期望「${han}」，却看到 ${this.describe(this.cur)}`);
  }
  expectName(what) {
    if (this.cur.type === "NAME") return this.advance().value;
    throw this.error(`期望${what || "名字"}，却看到 ${this.describe(this.cur)}`);
  }
  describe(tok) { return tok.type === "EOF" ? "文件结束" : JSON.stringify(tok.value); }
  skipSep() { while (this.cur.type === "OP" && this.cur.value === ";") this.advance(); }

  parseProgram() {
    const body = this.parseStatements(true);
    if (this.cur.type !== "EOF") throw this.error(`多余的内容 ${this.describe(this.cur)}`);
    return { kind: "Program", body };
  }
  parseStatements(top) {
    const stmts = [];
    this.skipSep();
    while (this.cur.type !== "EOF" && !(this.cur.type === "OP" && this.cur.value === "}")) {
      stmts.push(this.parseStatement());
      this.skipSep();
    }
    if (!top && this.cur.type === "EOF") throw this.error("代码块没有结束的 }");
    return stmts;
  }
  parseBlock() {
    this.expectOp("{");
    const body = this.parseStatements(false);
    this.expectOp("}");
    return body;
  }
  parseStatement() {
    const tok = this.cur;
    if (tok.type === "KW") {
      switch (tok.value) {
        case "print": return this.parsePrint();
        case "if": return this.parseIf();
        case "while": {
          this.advance();
          const cond = this.parseExpr();
          return { kind: "While", cond, body: this.parseBlock() };
        }
        case "for": return this.parseFor();
        case "def": return this.parseFunction();
        case "return": {
          this.advance();
          if (this.cur.type === "EOF" || (this.cur.type === "OP" && (this.cur.value === "}" || this.cur.value === ";")))
            return { kind: "Return", value: null };
          return { kind: "Return", value: this.parseExpr() };
        }
        case "let": {
          this.advance();
          const name = this.expectName("变量名");
          const value = this.matchOp("=") ? this.parseExpr() : null;
          return { kind: "VarDecl", name, value };
        }
        case "break": this.advance(); return { kind: "Break" };
        case "continue": this.advance(); return { kind: "Continue" };
        case "else": throw this.error("「否」前面没有对应的「若」", tok);
      }
    }
    const expr = this.parseExpr();
    if (this.cur.type === "OP" && ["=", "+=", "-=", "*=", "/=", "%="].includes(this.cur.value)) {
      const op = this.advance().value;
      if (expr.kind !== "Name" && expr.kind !== "Index")
        throw this.error("赋值左边必须是变量或数组下标", tok);
      return { kind: "Assign", target: expr, value: this.parseExpr(), op };
    }
    return { kind: "ExprStmt", expr };
  }
  parsePrint() {
    this.advance();
    const args = [];
    if (this.matchOp("(")) {
      if (!(this.cur.type === "OP" && this.cur.value === ")")) {
        args.push(this.parseExpr());
        while (this.matchOp(",")) args.push(this.parseExpr());
      }
      this.expectOp(")");
    } else {
      args.push(this.parseExpr());
      while (this.matchOp(",")) args.push(this.parseExpr());
    }
    return { kind: "Print", args };
  }
  parseIf() {
    this.advance();
    const cond = this.parseExpr();
    const body = this.parseBlock();
    let orelse = [];
    if (this.cur.type === "KW" && this.cur.value === "else") {
      this.advance();
      if (this.cur.type === "KW" && this.cur.value === "if") orelse = [this.parseIf()];
      else orelse = this.parseBlock();
    }
    return { kind: "If", cond, body, orelse };
  }
  parseFor() {
    this.advance();
    const varName = this.expectName("循环变量名");
    if (this.matchKw("in")) {
      const iterable = this.parseExpr();
      return { kind: "ForEach", var: varName, iterable, body: this.parseBlock() };
    }
    this.expectKw("from", "從/从");
    const start = this.parseExpr();
    this.expectKw("to", "至");
    const stop = this.parseExpr();
    const step = this.matchKw("step") ? this.parseExpr() : null;
    return { kind: "ForRange", var: varName, start, stop, step, body: this.parseBlock() };
  }
  parseFunction() {
    this.advance();
    const name = this.expectName("函数名");
    this.expectOp("(");
    const params = [];
    if (!(this.cur.type === "OP" && this.cur.value === ")")) {
      for (;;) {
        const pname = this.expectName("参数名");
        const def = this.matchOp("=") ? this.parseExpr() : null;
        params.push([pname, def]);
        if (!this.matchOp(",")) break;
      }
    }
    this.expectOp(")");
    return { kind: "Function", name, params, body: this.parseBlock() };
  }
  parseExpr() { return this.parseOr(); }
  parseOr() {
    let left = this.parseAnd();
    while (this.cur.type === "KW" && this.cur.value === "or") {
      this.advance();
      left = { kind: "BinOp", op: "or", left, right: this.parseAnd() };
    }
    return left;
  }
  parseAnd() {
    let left = this.parseNot();
    while (this.cur.type === "KW" && this.cur.value === "and") {
      this.advance();
      left = { kind: "BinOp", op: "and", left, right: this.parseNot() };
    }
    return left;
  }
  parseNot() {
    if (this.cur.type === "KW" && this.cur.value === "not") {
      this.advance();
      return { kind: "UnaryOp", op: "not", operand: this.parseNot() };
    }
    return this.parseComparison();
  }
  parseComparison() {
    let left = this.parseAdditive();
    while (this.cur.type === "OP" && ["==", "!=", "<", "<=", ">", ">="].includes(this.cur.value)) {
      const op = this.advance().value;
      left = { kind: "BinOp", op, left, right: this.parseAdditive() };
    }
    return left;
  }
  parseAdditive() {
    let left = this.parseMultiplicative();
    while (this.cur.type === "OP" && (this.cur.value === "+" || this.cur.value === "-")) {
      const op = this.advance().value;
      left = { kind: "BinOp", op, left, right: this.parseMultiplicative() };
    }
    return left;
  }
  parseMultiplicative() {
    let left = this.parseUnary();
    while (this.cur.type === "OP" && ["*", "/", "//", "%"].includes(this.cur.value)) {
      const op = this.advance().value;
      left = { kind: "BinOp", op, left, right: this.parseUnary() };
    }
    return left;
  }
  parseUnary() {
    if (this.cur.type === "OP" && (this.cur.value === "-" || this.cur.value === "+")) {
      const op = this.advance().value;
      return { kind: "UnaryOp", op, operand: this.parseUnary() };
    }
    return this.parsePower();
  }
  parsePower() {
    const base = this.parsePostfix();
    if (this.cur.type === "OP" && this.cur.value === "**") {
      this.advance();
      return { kind: "BinOp", op: "**", left: base, right: this.parseUnary() };
    }
    return base;
  }
  parsePostfix() {
    let expr = this.parsePrimary();
    for (;;) {
      if (this.cur.type === "OP" && this.cur.value === "(") {
        this.advance();
        const args = [];
        if (!(this.cur.type === "OP" && this.cur.value === ")")) {
          args.push(this.parseExpr());
          while (this.matchOp(",")) args.push(this.parseExpr());
        }
        this.expectOp(")");
        expr = { kind: "Call", func: expr, args };
      } else if (this.cur.type === "OP" && this.cur.value === "[") {
        this.advance();
        const index = this.parseExpr();
        this.expectOp("]");
        expr = { kind: "Index", obj: expr, index };
      } else return expr;
    }
  }
  parsePrimary() {
    const tok = this.cur;
    if (tok.type === "NUM" || tok.type === "STR") { this.advance(); return { kind: "Literal", value: tok.value }; }
    if (tok.type === "NAME") { this.advance(); return { kind: "Name", id: tok.value }; }
    if (tok.type === "KW") {
      if (tok.value === "true") { this.advance(); return { kind: "Literal", value: true }; }
      if (tok.value === "false") { this.advance(); return { kind: "Literal", value: false }; }
      if (tok.value === "none") { this.advance(); return { kind: "Literal", value: null }; }
      throw this.error(`这里不该出现关键字 ${this.describe(tok)}`, tok);
    }
    if (tok.type === "OP" && tok.value === "(") {
      this.advance();
      const expr = this.parseExpr();
      this.expectOp(")");
      return expr;
    }
    if (tok.type === "OP" && tok.value === "[") {
      this.advance();
      const items = [];
      if (!(this.cur.type === "OP" && this.cur.value === "]")) {
        items.push(this.parseExpr());
        while (this.matchOp(",")) {
          if (this.cur.type === "OP" && this.cur.value === "]") break;
          items.push(this.parseExpr());
        }
      }
      this.expectOp("]");
      return { kind: "ListLit", items };
    }
    throw this.error(`期望表达式，却看到 ${this.describe(tok)}`, tok);
  }
}

function parse(source) { return new Parser(tokenize(source)).parseProgram(); }

// -------------------------------------------------------------- interpreter
function formatValue(v) {
  if (v === true) return "真";
  if (v === false) return "偽";
  if (v === null || v === undefined) return "空";
  if (Array.isArray(v))
    return "[" + v.map(x => typeof x === "string" ? "'" + x + "'" : formatValue(x)).join(", ") + "]";
  return String(v);
}
function truthy(v) {
  if (Array.isArray(v)) return v.length > 0;
  return !!v;
}
function deepEqual(a, b) {
  if (Array.isArray(a) && Array.isArray(b))
    return a.length === b.length && a.every((x, i) => deepEqual(x, b[i]));
  return a === b;
}
function pyMod(a, b) {
  if (b === 0) throw new OBError("除数不能为零");
  return ((a % b) + b) % b;
}
function binop(op, l, r) {
  switch (op) {
    case "+":
      if (Array.isArray(l) && Array.isArray(r)) return l.concat(r);
      if (typeof l === "string" || typeof r === "string") {
        if (typeof l === "string" && typeof r === "string") return l + r;
        throw new OBError("字符串只能和字符串相加");
      }
      return l + r;
    case "-": return l - r;
    case "*":
      if (typeof l === "string" && Number.isInteger(r)) return l.repeat(Math.max(r, 0));
      if (typeof r === "string" && Number.isInteger(l)) return r.repeat(Math.max(l, 0));
      if (Array.isArray(l) && Number.isInteger(r)) return Array.from({ length: Math.max(r, 0) }, () => l).flat();
      return l * r;
    case "/":
      if (r === 0) throw new OBError("除数不能为零");
      return l / r;
    case "//":
      if (r === 0) throw new OBError("除数不能为零");
      return Math.floor(l / r);
    case "%": return pyMod(l, r);
    case "**": return Math.pow(l, r);
    case "==": return deepEqual(l, r);
    case "!=": return !deepEqual(l, r);
    case "<": return l < r;
    case "<=": return l <= r;
    case ">": return l > r;
    case ">=": return l >= r;
  }
  throw new OBError("不认识的运算符 " + op);
}

class Env {
  constructor(parent) { this.vars = Object.create(null); this.parent = parent || null; }
  lookup(name) {
    for (let e = this; e; e = e.parent)
      if (name in e.vars) return e.vars[name];
    throw new OBError(`没有定义的名字「${name}」`);
  }
  declare(name, value) { this.vars[name] = value; }
  assign(name, value) {
    for (let e = this; e; e = e.parent)
      if (name in e.vars) { e.vars[name] = value; return; }
    this.vars[name] = value;
  }
}

const BUILTINS = {
  "長": args => { if (args.length !== 1) throw new OBError("長（）需要 1 个参数"); return args[0].length; },
  "长": args => BUILTINS["長"](args),
  "文": args => { if (args.length !== 1) throw new OBError("文（）需要 1 个参数"); return formatValue(args[0]); },
  "數": args => {
    if (args.length !== 1) throw new OBError("數（）需要 1 个参数");
    const v = args[0];
    if (typeof v === "boolean") return v ? 1 : 0;
    if (typeof v === "number") return Math.trunc(v);
    const s = String(v).trim();
    const num = /^[+-]?\d+$/.test(s) ? parseInt(s, 10) : parseFloat(s);
    if (Number.isNaN(num)) throw new OBError(`數（）无法把 ${JSON.stringify(v)} 变成数字`);
    return num;
  },
  "数": args => BUILTINS["數"](args)
};

class ReturnSignal { constructor(value) { this.value = value; } }
class BreakSignal {}
class ContinueSignal {}

class Interpreter {
  constructor() { this.output = []; }
  run(program) {
    const env = new Env(null);
    for (const name of Object.keys(BUILTINS)) env.declare(name, { builtin: BUILTINS[name] });
    try {
      this.execBlock(program.body, env);
    } catch (e) {
      if (e instanceof ReturnSignal) throw new OBError("「返」只能写在函数里面");
      if (e instanceof BreakSignal || e instanceof ContinueSignal)
        throw new OBError("「止」/「續」只能写在循环里面");
      throw e;
    }
    return this.output;
  }
  execBlock(stmts, env) { for (const s of stmts) this.execStmt(s, env); }
  execStmt(stmt, env) {
    switch (stmt.kind) {
      case "VarDecl":
        env.declare(stmt.name, stmt.value ? this.eval(stmt.value, env) : null);
        break;
      case "Assign": {
        let value = this.eval(stmt.value, env);
        if (stmt.op !== "=") value = binop(stmt.op[0], this.eval(stmt.target, env), value);
        if (stmt.target.kind === "Name") env.assign(stmt.target.id, value);
        else {
          const obj = this.eval(stmt.target.obj, env);
          let idx = this.eval(stmt.target.index, env);
          if (idx < 0) idx += obj.length;
          if (idx < 0 || idx >= obj.length) throw new OBError("下标赋值失败：下标越界");
          obj[idx] = value;
        }
        break;
      }
      case "ExprStmt": this.eval(stmt.expr, env); break;
      case "Print":
        this.output.push(stmt.args.map(a => formatValue(this.eval(a, env))).join(" "));
        break;
      case "If":
        this.execBlock(truthy(this.eval(stmt.cond, env)) ? stmt.body : stmt.orelse, env);
        break;
      case "While":
        while (truthy(this.eval(stmt.cond, env))) {
          try { this.execBlock(stmt.body, env); }
          catch (e) {
            if (e instanceof BreakSignal) break;
            if (e instanceof ContinueSignal) continue;
            throw e;
          }
        }
        break;
      case "ForRange": {
        const start = this.eval(stmt.start, env);
        const stop = this.eval(stmt.stop, env);
        const step = stmt.step ? this.eval(stmt.step, env) : 1;
        if (![start, stop, step].every(Number.isInteger))
          throw new OBError("環…從…至…的起止和步长必须是整数");
        if (step === 0) throw new OBError("環的步长不能为零");
        for (let v = start; step > 0 ? v < stop : v > stop; v += step) {
          env.assign(stmt.var, v);
          try { this.execBlock(stmt.body, env); }
          catch (e) {
            if (e instanceof BreakSignal) break;
            if (e instanceof ContinueSignal) continue;
            throw e;
          }
        }
        break;
      }
      case "ForEach": {
        const iterable = this.eval(stmt.iterable, env);
        if (!Array.isArray(iterable) && typeof iterable !== "string")
          throw new OBError("環…於…后面必须是数组或字符串");
        for (const v of iterable) {
          env.assign(stmt.var, v);
          try { this.execBlock(stmt.body, env); }
          catch (e) {
            if (e instanceof BreakSignal) break;
            if (e instanceof ContinueSignal) continue;
            throw e;
          }
        }
        break;
      }
      case "Function":
        env.declare(stmt.name, { node: stmt, closure: env });
        break;
      case "Return":
        throw new ReturnSignal(stmt.value ? this.eval(stmt.value, env) : null);
      case "Break": throw new BreakSignal();
      case "Continue": throw new ContinueSignal();
      default: throw new OBError("不认识的语句 " + stmt.kind);
    }
  }
  eval(expr, env) {
    switch (expr.kind) {
      case "Literal": return expr.value;
      case "Name": return env.lookup(expr.id);
      case "ListLit": return expr.items.map(i => this.eval(i, env));
      case "Index": {
        const obj = this.eval(expr.obj, env);
        let idx = this.eval(expr.index, env);
        if (typeof obj !== "string" && !Array.isArray(obj))
          throw new OBError("取下标失败：这个值不能取下标");
        if (idx < 0) idx += obj.length;
        if (idx < 0 || idx >= obj.length) throw new OBError("取下标失败：下标越界");
        return obj[idx];
      }
      case "UnaryOp": {
        const v = this.eval(expr.operand, env);
        if (expr.op === "not") return !truthy(v);
        return expr.op === "-" ? -v : +v;
      }
      case "BinOp": {
        if (expr.op === "and") {
          const l = this.eval(expr.left, env);
          return truthy(l) ? this.eval(expr.right, env) : l;
        }
        if (expr.op === "or") {
          const l = this.eval(expr.left, env);
          return truthy(l) ? l : this.eval(expr.right, env);
        }
        return binop(expr.op, this.eval(expr.left, env), this.eval(expr.right, env));
      }
      case "Call": {
        const func = this.eval(expr.func, env);
        const args = expr.args.map(a => this.eval(a, env));
        if (func && func.builtin) return func.builtin(args);
        if (func && func.node) return this.callFunction(func, args);
        throw new OBError("这个值不是函数，不能调用");
      }
    }
    throw new OBError("不认识的表达式 " + expr.kind);
  }
  callFunction(func, args) {
    const params = func.node.params;
    const required = params.filter(p => p[1] === null).length;
    if (args.length < required || args.length > params.length)
      throw new OBError(`函数「${func.node.name}」需要 ${required}~${params.length} 个参数，却给了 ${args.length} 个`);
    const env = new Env(func.closure);
    params.forEach(([name, def], idx) => {
      env.declare(name, idx < args.length ? args[idx] : this.eval(def, func.closure));
    });
    try {
      this.execBlock(func.node.body, env);
    } catch (e) {
      if (e instanceof ReturnSignal) return e.value;
      throw e;
    }
    return null;
  }
}

// --------------------------------------------------------- transpile: Python
const BUILTIN_PY = { "長": "len", "长": "len", "文": "_ob_str", "數": "_ob_num", "数": "_ob_num" };
const PY_HELPERS = [
  "def _ob_str(_v):",
  "    if _v is True:",
  '        return "真"',
  "    if _v is False:",
  '        return "偽"',
  "    if _v is None:",
  '        return "空"',
  "    if isinstance(_v, list):",
  '        return "[" + ", ".join(repr(_x) if isinstance(_x, str) else _ob_str(_x) for _x in _v) + "]"',
  "    return str(_v)",
  "",
  "",
  "def _ob_num(_v):",
  "    if isinstance(_v, bool):",
  "        return int(_v)",
  "    if isinstance(_v, (int, float)):",
  "        return int(_v)",
  "    try:",
  "        return int(str(_v).strip())",
  "    except ValueError:",
  "        return float(str(_v).strip())",
  "",
  "",
  "def _ob_print(*_args):",
  '    print(" ".join(_ob_str(_a) for _a in _args))',
  ""
].join("\n");

function pyExpr(expr) {
  switch (expr.kind) {
    case "Literal":
      if (expr.value === true) return "True";
      if (expr.value === false) return "False";
      if (expr.value === null) return "None";
      if (typeof expr.value === "string")
        return "'" + expr.value.replace(/\\/g, "\\\\").replace(/'/g, "\\'")
          .replace(/\n/g, "\\n").replace(/\t/g, "\\t").replace(/\r/g, "\\r") + "'";
      return String(expr.value);
    case "Name": return BUILTIN_PY[expr.id] || expr.id;
    case "ListLit": return "[" + expr.items.map(pyExpr).join(", ") + "]";
    case "Index": return `${pyExpr(expr.obj)}[${pyExpr(expr.index)}]`;
    case "Call": return `${pyExpr(expr.func)}(${expr.args.map(pyExpr).join(", ")})`;
    case "UnaryOp":
      return expr.op === "not" ? `(not ${pyExpr(expr.operand)})` : `(${expr.op}${pyExpr(expr.operand)})`;
    case "BinOp":
      return `(${pyExpr(expr.left)} ${expr.op} ${pyExpr(expr.right)})`;
  }
  throw new OBError("无法转译的表达式 " + expr.kind);
}
function pyBlock(stmts, indent) {
  if (!stmts.length) return ["    ".repeat(indent) + "pass"];
  const lines = [];
  for (const s of stmts) lines.push(...pyStmt(s, indent));
  return lines;
}
function pyStmt(stmt, indent) {
  const pad = "    ".repeat(indent);
  switch (stmt.kind) {
    case "VarDecl":
      return [`${pad}${stmt.name} = ${stmt.value ? pyExpr(stmt.value) : "None"}`];
    case "Assign":
      return [`${pad}${pyExpr(stmt.target)} ${stmt.op} ${pyExpr(stmt.value)}`];
    case "ExprStmt": return [`${pad}${pyExpr(stmt.expr)}`];
    case "Print": return [`${pad}_ob_print(${stmt.args.map(pyExpr).join(", ")})`];
    case "If": {
      const lines = [`${pad}if ${pyExpr(stmt.cond)}:`, ...pyBlock(stmt.body, indent + 1)];
      if (stmt.orelse.length) {
        if (stmt.orelse.length === 1 && stmt.orelse[0].kind === "If") {
          const sub = pyStmt(stmt.orelse[0], indent);
          sub[0] = pad + "el" + sub[0].slice(pad.length);
          lines.push(...sub);
        } else {
          lines.push(`${pad}else:`, ...pyBlock(stmt.orelse, indent + 1));
        }
      }
      return lines;
    }
    case "While":
      return [`${pad}while ${pyExpr(stmt.cond)}:`, ...pyBlock(stmt.body, indent + 1)];
    case "ForRange": {
      let rng = `range(${pyExpr(stmt.start)}, ${pyExpr(stmt.stop)}`;
      if (stmt.step) rng += `, ${pyExpr(stmt.step)}`;
      return [`${pad}for ${stmt.var} in ${rng}):`, ...pyBlock(stmt.body, indent + 1)];
    }
    case "ForEach":
      return [`${pad}for ${stmt.var} in ${pyExpr(stmt.iterable)}:`, ...pyBlock(stmt.body, indent + 1)];
    case "Function": {
      const params = stmt.params.map(([n, d]) => d ? `${n}=${pyExpr(d)}` : n).join(", ");
      return [`${pad}def ${stmt.name}(${params}):`, ...pyBlock(stmt.body, indent + 1)];
    }
    case "Return":
      return [`${pad}return${stmt.value ? " " + pyExpr(stmt.value) : ""}`];
    case "Break": return [`${pad}break`];
    case "Continue": return [`${pad}continue`];
  }
  throw new OBError("无法转译的语句 " + stmt.kind);
}
function transpilePython(source) {
  const program = parse(source);
  const lines = ["# 由 oraclebone-lang 转译生成（源文件 .ob）", PY_HELPERS, ...pyBlock(program.body, 0)];
  return lines.join("\n").replace(/\n+$/, "") + "\n";
}

function run(source) {
  const interp = new Interpreter();
  interp.run(parse(source));
  return interp.output.map(l => l + "\n").join("");
}

const OracleBone = { tokenize, parse, run, transpilePython, formatValue, OBError };
if (typeof module !== "undefined" && module.exports) module.exports = OracleBone;
if (typeof window !== "undefined") window.OracleBone = OracleBone;
