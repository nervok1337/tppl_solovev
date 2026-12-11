import json
import sys


from src.errors import PascalError
from src.interpreter import Interpreter
from src.lexer import Lexer
from src.parser import Parser


def interpret(text):
    lexer = Lexer(text)
    tokens = lexer.tokenize()

    parser = Parser(tokens)
    program = parser.parse()

    interpreter = Interpreter()
    return interpreter.execute_block(program)


def file_error_message(error):
    if isinstance(error, FileNotFoundError):
        return "файл не найден"
    if isinstance(error, IsADirectoryError):
        return "указан каталог, нужен файл"
    if isinstance(error, PermissionError):
        return "нет доступа к файлу"
    if isinstance(error, UnicodeError):
        return "файл должен быть сохранён в UTF-8"
    return "не удалось прочитать файл"


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Использование: python main.py <файл>", file=sys.stderr)
        return 1

    filename = args[0]
    try:
        with open(filename, encoding="utf-8") as source:
            text = source.read()
    except (OSError, UnicodeError) as error:
        print(f"{filename}: {file_error_message(error)}", file=sys.stderr)
        return 1

    try:
        result = interpret(text)
    except PascalError as error:
        print(error.diagnostic(filename), file=sys.stderr)
        return 1

    try:
        output = json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False)
    except ValueError:
        message = "число слишком велико для вывода в JSON"
        print(f"{filename}:1:1: runtime: {message}", file=sys.stderr)
        return 1

    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
