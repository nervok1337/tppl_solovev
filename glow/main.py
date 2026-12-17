import argparse
import sys
from contextlib import nullcontext

from src.device import FRAME_LEDS, open_device
from src.errors import GlowError, SemanticErrors
from src.interpreter import Interpreter
from src.lexer import Lexer
from src.parser import Parser
from src.semantic import SemanticAnalyzer


def interpret(text, port=None):
    lexer = Lexer(text)
    tokens = lexer.tokenize()

    parser = Parser(tokens)
    program = parser.parse()

    analyzer = SemanticAnalyzer(program)
    analyzer.check(max_leds=FRAME_LEDS if port is not None else None)

    connection = open_device(port) if port is not None else nullcontext()
    with connection as device:
        interpreter = Interpreter(device)
        interpreter.execute(program)
    return interpreter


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
    parser = argparse.ArgumentParser(description="Интерпретатор Glow")
    parser.add_argument("filename", help="файл программы .glow")
    parser.add_argument("--port", help="порт устройства, например /dev/pts/13")
    args = parser.parse_args(argv)

    try:
        with open(args.filename, encoding="utf-8") as source:
            text = source.read()
    except (OSError, UnicodeError) as error:
        print(f"{args.filename}: {file_error_message(error)}", file=sys.stderr)
        return 1

    try:
        interpret(text, args.port)
    except (GlowError, SemanticErrors) as error:
        print(error.diagnostic(args.filename), file=sys.stderr)
        return 1
    except OSError as error:
        print(f"{args.port}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
