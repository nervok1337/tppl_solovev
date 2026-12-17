from .errors import GlowError
from .syntax_tree import Program, Repeat, SetBrightness, SetColor, TurnOff, TurnOn, Wait


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.index = 0

    def current(self):
        return self.tokens[self.index]

    def advance(self):
        token = self.current()
        self.index += 1
        return token

    def accept(self, kind):
        if self.current().kind == kind:
            return self.advance()
        return None

    def expect(self, kind, message):
        token = self.accept(kind)
        if token is None:
            raise GlowError("syntax", message, self.current())
        return token

    def parse(self):
        self.expect("LEDS", "программа должна начинаться с 'leds'")
        count = self.parse_integer()
        self.expect("SEMI", "ожидалась точка с запятой ';'")
        try:
            statements = self.parse_statement_list()
        except RecursionError as error:
            message = "слишком большая глубина вложенности"
            raise GlowError("syntax", message, self.current()) from error
        self.expect("EOF", "лишняя закрывающая скобка '}'")
        return Program(count, statements)

    def parse_integer(self):
        token = self.expect("INTEGER", "ожидалось целое число")
        try:
            int(token.value)
        except ValueError as error:
            raise GlowError("lexical", "слишком длинное число", token) from error
        return token

    def parse_statement_list(self):
        statements = []
        while self.current().kind not in ("RBRACE", "EOF"):
            statements.append(self.parse_statement())
        return statements

    def parse_statement(self):
        token = self.current()
        if self.accept("REPEAT"):
            return self.parse_repeat()
        if self.accept("SET"):
            statement = self.parse_set()
        elif self.accept("ON"):
            statement = TurnOn(self.parse_target())
        elif self.accept("OFF"):
            statement = TurnOff(self.parse_target())
        elif self.accept("WAIT"):
            duration = self.parse_integer()
            unit = self.accept("MS") or self.expect("S", "ожидалось 'ms' или 's'")
            statement = Wait(duration, unit)
        else:
            raise GlowError("syntax", "ожидалась команда", token)
        self.expect("SEMI", "ожидалась точка с запятой ';'")
        return statement

    def parse_target(self):
        return self.accept("ALL") or self.parse_integer()

    def parse_set(self):
        target = self.parse_target()
        if self.accept("COLOR"):
            color = self.expect("COLOR_LITERAL", "ожидался цвет #RRGGBB")
            return SetColor(target, color)
        self.expect("BRIGHTNESS", "ожидалось 'color' или 'brightness'")
        brightness = self.parse_integer()
        self.expect("PERCENT", "ожидался знак '%'")
        return SetBrightness(target, brightness)

    def parse_repeat(self):
        count = self.parse_integer()
        self.expect("LBRACE", "ожидалась открывающая скобка '{'")
        statements = self.parse_statement_list()
        self.expect("RBRACE", "блок repeat не закрыт, ожидалась '}'")
        return Repeat(count, statements)
