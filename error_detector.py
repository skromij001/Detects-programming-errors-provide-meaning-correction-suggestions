import re
import sys
from collections import namedtuple

Token = namedtuple("Token", "kind text line")
KEYWORDS = {"int", "float", "if", "else", "while", "return"}
TOKEN_RE = re.compile(r"""
    (?P<comment>//[^\n]*|/\*.*?\*/)
  | (?P<open_comment>/\*.*)
  | (?P<bad_name>\d+[A-Za-z_]\w*)
  | (?P<float>\d+\.\d+)
  | (?P<int>\d+)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op>==|!=|<=|>=|&&|\|\||[-+*/%<>=!;,(){}])
  | (?P<space>\s+)
  | (?P<bad>.)
""", re.VERBOSE | re.DOTALL)

LEVELS = [["||"], ["&&"], ["==", "!="], ["<", ">", "<=", ">="], ["+", "-"], ["*", "/", "%"]]


def distance(a, b):
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def closest(word, choices):
    limit = 1 if len(word) <= 4 else 2
    scored = sorted((distance(word, c), c) for c in choices)
    return scored[0][1] if scored and scored[0][0] <= limit else None


def tokenize(source, errors):
    tokens, line = [], 1
    for m in TOKEN_RE.finditer(source):
        kind, text = m.lastgroup, m.group()
        if kind == "bad":
            errors.append((line, f"illegal character '{text}'. Remove it."))
        elif kind == "open_comment":
            errors.append((line, "comment is never closed. Add '*/'."))
        elif kind == "bad_name":
            fixed = text.lstrip("0123456789")
            errors.append((line, f"invalid name '{text}': a name cannot start with a digit. Try '{fixed}'."))
            tokens.append(Token("id", fixed, line))
        elif kind == "id" and text in KEYWORDS:
            tokens.append(Token("kw", text, line))
        elif kind not in ("space", "comment"):
            tokens.append(Token(kind, text, line))
        line += text.count("\n")
    tokens.append(Token("eof", "end of file", line))
    return tokens


class Panic(Exception):
    pass


class Parser:
    def __init__(self, tokens, errors):
        self.tokens, self.errors = tokens, errors
        self.pos = 0
        self.scopes = [{}]

    @property
    def tok(self):
        return self.tokens[self.pos]

    def peek(self):
        return self.tokens[min(self.pos + 1, len(self.tokens) - 1)]

    def advance(self):
        t = self.tok
        if t.kind != "eof":
            self.pos += 1
        return t

    def error(self, message, line=None):
        self.errors.append((line or self.tok.line, message))

    def accept(self, text):
        if self.tok.text == text:
            self.advance()
            return True
        return False

    def expect(self, text):
        if not self.accept(text):
            prev = self.tokens[max(self.pos - 1, 0)]
            self.error(f"missing '{text}' after '{prev.text}'. Insert '{text}'.", prev.line)

    def synchronize(self):
        while self.tok.kind != "eof" and self.tok.text != "}":
            if self.advance().text == ";":
                return

    def lookup(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def use(self, token):
        kind = self.lookup(token.text)
        if kind is None:
            names = {n for scope in self.scopes for n in scope}
            guess = closest(token.text, names)
            hint = f"Did you mean '{guess}'?" if guess else "Declare it before use."
            self.error(f"'{token.text}' is not declared. {hint}", token.line)
        return kind

    def program(self):
        if not self.accept("int"):
            self.error("program must start with 'int main()'.")
            if self.tok.kind == "id" and self.peek().kind == "id":
                self.advance()
        if self.tok.kind == "id":
            name = self.advance()
            if name.text != "main":
                self.error(f"expected 'main', found '{name.text}'. Rename it to 'main'.", name.line)
        else:
            self.error("missing function name 'main'.")
        self.expect("(")
        self.expect(")")
        self.block()
        if self.tok.kind != "eof":
            self.error(f"unexpected '{self.tok.text}' after the end of main. Check for an extra '}}'.")

    def block(self):
        self.expect("{")
        self.scopes.append({})
        while self.tok.text != "}" and self.tok.kind != "eof":
            start = self.pos
            try:
                self.statement()
            except Panic:
                self.synchronize()
            if self.pos == start:
                self.advance()
        self.scopes.pop()
        self.expect("}")

    def fix_keyword(self):
        t, nxt = self.tok, self.peek()
        if t.kind != "id" or self.lookup(t.text):
            return
        if nxt.text == "(":
            choices = ["if", "while"]
        elif nxt.text == "{":
            choices = ["else"]
        elif nxt.kind == "id":
            choices = ["int", "float", "return"]
        elif nxt.kind in ("int", "float"):
            choices = ["return"]
        else:
            return
        guess = closest(t.text, choices)
        if guess:
            self.error(f"unknown word '{t.text}'. Did you mean '{guess}'?")
            self.tokens[self.pos] = Token("kw", guess, t.line)

    def statement(self):
        self.fix_keyword()
        t = self.tok
        if t.text in ("int", "float"):
            self.declaration()
        elif t.text in ("if", "while"):
            self.advance()
            self.expect("(")
            self.expression()
            self.expect(")")
            self.statement()
            if t.text == "if":
                self.fix_keyword()
                if self.accept("else"):
                    self.statement()
        elif t.text == "return":
            self.advance()
            self.expression()
            self.expect(";")
        elif t.text == "{":
            self.block()
        elif t.text == "else":
            self.error("'else' without a matching 'if'. Remove it or add an 'if'.")
            self.advance()
        elif t.kind == "id":
            self.advance()
            target = self.use(t)
            if not self.accept("="):
                self.error(f"expected '=' after '{t.text}'.", t.line)
                raise Panic
            self.check_assign(target, self.expression(), t.line)
            self.expect(";")
        elif not self.accept(";"):
            self.error(f"unexpected '{t.text}'. A statement cannot start here.")
            raise Panic

    def declaration(self):
        kind = self.advance().text
        while True:
            if self.tok.kind != "id":
                self.error(f"expected a variable name, found '{self.tok.text}'.")
                raise Panic
            name = self.advance()
            if name.text in self.scopes[-1]:
                self.error(f"'{name.text}' is already declared. Rename it or remove '{kind}'.", name.line)
            self.scopes[-1][name.text] = kind
            if self.accept("="):
                self.check_assign(kind, self.expression(), name.line)
            if not self.accept(","):
                break
        self.expect(";")

    def check_assign(self, target, value, line):
        if target == "int" and value == "float":
            self.error("warning: float stored in int loses the decimal part. Use a float variable.", line)

    def expression(self, level=0):
        if level == len(LEVELS):
            return self.factor()
        left = self.expression(level + 1)
        while self.tok.text in LEVELS[level]:
            op = self.advance()
            right = self.expression(level + 1)
            if op.text == "%" and "float" in (left, right):
                self.error("'%' needs int operands. Use int values.", op.line)
            if level < 4 or op.text == "%":
                left = "int"
            elif "float" in (left, right):
                left = "float"
        return left

    def factor(self):
        t = self.tok
        if t.text in ("-", "!"):
            self.advance()
            kind = self.factor()
            return "int" if t.text == "!" else kind
        if t.kind in ("int", "float"):
            self.advance()
            return t.kind
        if t.kind == "id":
            self.advance()
            return self.use(t)
        if self.accept("("):
            kind = self.expression()
            self.expect(")")
            return kind
        self.error(f"expected a value, found '{t.text}'. Add a number or variable.")
        raise Panic


def check(source):
    errors = []
    parser = Parser(tokenize(source, errors), errors)
    try:
        parser.program()
    except Panic:
        pass
    return sorted(errors, key=lambda e: e[0])


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python error_detector.py yourfile.c")
    with open(sys.argv[1], encoding="utf-8") as f:
        errors = check(f.read())
    for line, message in errors:
        print(f"Line {line}: {message}")
    print(f"{len(errors)} issue(s) found." if errors else "No errors found.")


if __name__ == "__main__":
    main()
