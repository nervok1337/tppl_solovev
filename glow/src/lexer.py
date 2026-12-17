from .errors import GlowError
from .tokens import Token


DIGITS = "0123456789"
HEX_DIGITS = DIGITS + "abcdefABCDEF"
KEYWORDS = {
    "leds", "set", "all", "color", "brightness",
    "on", "off", "wait", "ms", "s", "repeat",
}
PUNCTUATION = {";": "SEMI", "{": "LBRACE", "}": "RBRACE", "%": "PERCENT"}


class Lexer:
    def __init__(self, text):
        self.text = text.replace("\r\n", "\n").replace("\r", "\n")
        self.index = 0
        self.line = 1
        self.column = 1

    def tokenize(self):
        tokens = []
        while self.index < len(self.text):
            char = self.text[self.index]
            if char == "\n":
                self.index += 1
                self.line += 1
                self.column = 1
            elif char in " \t":
                self.index += 1
                self.column += 1
            elif self.text.startswith("//", self.index):
                while self.index < len(self.text) and self.text[self.index] != "\n":
                    self.index += 1
                    self.column += 1
            else:
                token = self.read_token()
                tokens.append(token)
                self.index += len(token.value)
                self.column += len(token.value)

        tokens.append(Token("EOF", "", self.line, self.column))
        return tokens

    def read_token(self):
        char = self.text[self.index]
        if char in DIGITS:
            return self.read_number()
        if char.isalpha():
            return self.read_word()
        if char == "#":
            return self.read_color()
        if char in PUNCTUATION:
            return Token(PUNCTUATION[char], char, self.line, self.column)

        token = Token("INVALID", char, self.line, self.column)
        raise GlowError("lexical", f"недопустимый символ {char!r}", token)

    def read_number(self):
        end = self.index
        while end < len(self.text) and self.text[end] in DIGITS:
            end += 1
        return Token("INTEGER", self.text[self.index:end], self.line, self.column)

    def read_word(self):
        end = self.index
        while end < len(self.text) and self.text[end].isalnum():
            end += 1
        word = self.text[self.index:end]
        if word not in KEYWORDS:
            token = Token("INVALID", word, self.line, self.column)
            raise GlowError("lexical", f"неизвестное слово {word!r}", token)
        return Token(word.upper(), word, self.line, self.column)

    def read_color(self):
        end = self.index + 1
        while end < len(self.text) and self.text[end].isalnum():
            end += 1
        color = self.text[self.index:end]
        if len(color) != 7 or any(char not in HEX_DIGITS for char in color[1:]):
            token = Token("INVALID", color, self.line, self.column)
            raise GlowError("lexical", "ожидался цвет в формате #RRGGBB", token)
        return Token("COLOR_LITERAL", color, self.line, self.column)
