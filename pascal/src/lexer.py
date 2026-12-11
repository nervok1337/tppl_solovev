from .errors import PascalError
from .operators import BINARY_OPERATORS, UNARY_OPERATORS
from .tokens import Token


DIGITS = "0123456789"
KEYWORDS = {"BEGIN", "END", "PRINT"}
PUNCTUATION = {
    ":=": "ASSIGN",
    ";": "SEMI",
    "(": "LPAREN",
    ")": "RPAREN",
    ".": "DOT",
}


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
            else:
                token = self.read_token()
                tokens.append(token)
                self.index += len(token.value)
                self.column += len(token.value)

        tokens.append(Token("EOF", "", self.line, self.column))
        return tokens

    def read_token(self):
        char = self.text[self.index]
        if char.isalpha() or char == "_":
            return self.read_word()
        if char in DIGITS:
            return self.read_number()
        return self.read_symbol()

    def read_word(self):
        end = self.index + 1
        while end < len(self.text):
            char = self.text[end]
            if not (char.isalnum() or char == "_"):
                break
            end += 1

        word = self.text[self.index:end]
        keyword = word.upper()
        kind = keyword if keyword in KEYWORDS else "ID"
        return Token(kind, word, self.line, self.column)

    def read_number(self):
        end = self.index
        while end < len(self.text) and self.text[end] in DIGITS:
            end += 1

        if end + 1 < len(self.text) and self.text[end] == "." and self.text[end + 1] in DIGITS:
            end += 1
            while end < len(self.text) and self.text[end] in DIGITS:
                end += 1

        return Token("NUMBER", self.text[self.index:end], self.line, self.column)

    def read_symbol(self):
        longest = ""
        for table in (PUNCTUATION, BINARY_OPERATORS, UNARY_OPERATORS):
            for symbol in table:
                if len(symbol) > len(longest) and self.text.startswith(symbol, self.index):
                    longest = symbol

        if not longest:
            char = self.text[self.index]
            token = Token("INVALID", char, self.line, self.column)
            raise PascalError("lexical", f"недопустимый символ {char!r}", token)

        kind = PUNCTUATION.get(longest, "OPERATOR")
        return Token(kind, longest, self.line, self.column)
