import sys


KEYWORDS = {"if", "else", "while", "return", "for", "def"}
OPERATORS = {"+", "-", "*", "/", "=", "<", ">", "==", "<=", ">="}
SEPARATORS = {"(", ")", "{", "}", ",", ";"}


def lexical_error(filename, line, column, message):
    print(f"{filename}:{line}:{column}: lexical: {message}", file=sys.stderr)
    sys.exit(1)


def tokenize(text, filename):
    i = 0
    line = 1
    column = 1

    while i < len(text):
        char = text[i]

        if char in " \t":
            i += 1
            column += 1
            continue

        if char == "\n":
            i += 1
            line += 1
            column = 1
            continue

        if char == "#":
            while i < len(text) and text[i] != "\n":
                i += 1
                column += 1
            continue

        start = i
        start_column = column

        if char.isalpha() or char == "_":
            i += 1
            while i < len(text) and (text[i].isalnum() or text[i] == "_"):
                i += 1
            value = text[start:i]
            token_type = "KEYWORD" if value in KEYWORDS else "IDENT"

        elif char in "0123456789":
            while i < len(text) and text[i] in "0123456789":
                i += 1
            token_type = "INT"

            if (i + 1 < len(text) and text[i] == "."
                    and text[i + 1] in "0123456789"):
                i += 1
                while i < len(text) and text[i] in "0123456789":
                    i += 1
                token_type = "FLOAT"

            value = text[start:i]

        elif char == '"':
            i += 1
            while i < len(text) and text[i] not in '"\n':
                i += 1

            if i == len(text) or text[i] == "\n":
                lexical_error(filename, line, start_column, "unterminated string")

            value = text[start + 1:i]
            token_type = "STRING"
            i += 1

        elif text[i:i + 2] in {"==", "<=", ">="}:
            value = text[i:i + 2]
            token_type = "OP"
            i += 2

        elif char in OPERATORS:
            value = char
            token_type = "OP"
            i += 1

        elif char in SEPARATORS:
            value = char
            token_type = "SEP"
            i += 1

        else:
            lexical_error(filename, line, column, f"unexpected character {char!r}")

        column += i - start
        print(f"({token_type}, {value}, {line}:{start_column})")


def main():
    if len(sys.argv) != 2:
        print("Использование: python main.py <файл>", file=sys.stderr)
        sys.exit(1)

    filename = sys.argv[1]
    try:
        with open(filename) as source:
            text = source.read()
    except (OSError, UnicodeError) as error:
        print(f"{filename}: {error}", file=sys.stderr)
        sys.exit(1)

    tokenize(text, filename)


if __name__ == "__main__":
    main()
