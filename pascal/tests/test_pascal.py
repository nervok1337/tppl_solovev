import operator
import sys
from pathlib import Path
from runpy import run_path

import pytest

from src.errors import PascalError
from src.lexer import Lexer
from src.operators import BINARY_OPERATORS


SCRIPT = Path(__file__).with_name("main.py")
program = run_path(str(SCRIPT))
interpret = program["interpret"]
main = program["main"]


def test_tokens_and_positions():
    # подготовка
    source = "bEgIn\r\n\t_имя2 := -12.75 / X; EnD."

    # действие
    tokens = Lexer(source).tokenize()

    # проверка
    assert [(token.kind, token.value, token.line, token.column) for token in tokens] == [
        ("BEGIN", "bEgIn", 1, 1),
        ("ID", "_имя2", 2, 2),
        ("ASSIGN", ":=", 2, 8),
        ("OPERATOR", "-", 2, 11),
        ("NUMBER", "12.75", 2, 12),
        ("OPERATOR", "/", 2, 18),
        ("ID", "X", 2, 20),
        ("SEMI", ";", 2, 21),
        ("END", "EnD", 2, 23),
        ("DOT", ".", 2, 26),
        ("EOF", "", 2, 27),
    ]


def test_decimal_point():
    # подготовка
    source = ".5 5. 0.5"

    # действие
    tokens = Lexer(source).tokenize()

    # проверка
    assert [(token.kind, token.value) for token in tokens] == [
        ("DOT", "."), ("NUMBER", "5"), ("NUMBER", "5"),
        ("DOT", "."), ("NUMBER", "0.5"), ("EOF", ""),
    ]


@pytest.mark.parametrize("char", ["#", "{", '"', "@", "\\", "=", ":"])
def test_invalid_symbol(char):
    # подготовка
    lexer = Lexer(f"BEGIN\n\t{char}")

    # действие
    with pytest.raises(PascalError) as error:
        lexer.tokenize()

    # проверка
    assert error.value.diagnostic("input.pas") == (
        f"input.pas:2:2: lexical: недопустимый символ {char!r}"
    )


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("", {}),
        ("; ;", {}),
        ("; BEGIN ; END;", {}),
        (
            "x := 1; X := 2; "
            "BEGIN local := 2; BEGIN x := x + local; local := 3 END; x := x + local END; "
            "_name2 := x + X; begin2 := 0",
            {"x": 6, "X": 2, "_name2": 8, "begin2": 0},
        ),
        ("x := " + "-" * 2000 + "+".join(["1"] * 2000), {"x": 2000}),
    ],
)
def test_program_result(body, expected):
    # подготовка
    source = f"begin {body} EnD."

    # действие
    result = interpret(source)

    # проверка
    assert result == expected


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + 3 * (2 + 3)", 17),
        ("2 / 2 - 2 + 3 * ((1 + 1) + (1 + 1))", 11.0),
        ("-7 / 2", -3.5),
        ("+3 * -2", -6),
        ("1.5 * 2", 3.0),
        ("20 - 3 - 2", 15),
        ("12 / 3 / 2", 2.0),
        ("-+-2", 2),
        ("1 / 4", 0.25),
    ],
)
def test_arithmetic(expression, expected):
    # подготовка
    source = f"BEGIN x := {expression} END."

    # действие
    result = interpret(source)["x"]

    # проверка
    assert result == expected
    assert type(result) is type(expected)


def test_add_operators(monkeypatch):
    # подготовка
    monkeypatch.setitem(BINARY_OPERATORS, "%", (2, operator.mod))
    monkeypatch.setitem(BINARY_OPERATORS, "//", (2, operator.floordiv))
    monkeypatch.setitem(BINARY_OPERATORS, "**", (3, operator.pow))
    source = "BEGIN x := 8 + 14 % 5 * 2; y := 5 // 2 + 5 / 2; z := 2 * 3 ** 2 END."

    # действие
    result = interpret(source)

    # проверка
    assert result == {"x": 16, "y": 4.5, "z": 18}


def test_remove_operator(monkeypatch):
    # подготовка
    monkeypatch.delitem(BINARY_OPERATORS, "/")
    source = "BEGIN x := 6 / 2 END."

    # действие
    with pytest.raises(PascalError) as error:
        interpret(source)

    # проверка
    assert error.value.diagnostic("input.pas") == (
        "input.pas:1:14: lexical: недопустимый символ '/'"
    )


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("", "1:1: syntax: ожидалось ключевое слово 'BEGIN'"),
        ("BEGIN", "1:6: syntax: ожидалось ключевое слово 'END'"),
        ("BEGIN\n", "2:1: syntax: ожидалось ключевое слово 'END'"),
        ("BEGIN END", "1:10: syntax: ожидалась точка '.'"),
        ("BEGIN END..", "1:11: syntax: ожидался конец файла"),
        ("BEGIN + END.", "1:7: syntax: ожидался оператор"),
        ("BEGIN x 1 END.", "1:9: syntax: ожидалось ':='"),
        ("BEGIN x := ; END.", "1:12: syntax: ожидалось выражение"),
        ("BEGIN x := .5 END.", "1:12: syntax: ожидалось выражение"),
        ("BEGIN x := (1 END.", "1:15: syntax: ожидалась закрывающая скобка ')'"),
        ("BEGIN x := 1e3 END.", "1:13: syntax: ожидалась точка с запятой ';'"),
        ("BEGIN\n  x := 1\n  y := 2\nEND.", "3:3: syntax: ожидалась точка с запятой ';'"),
        ("BEGIN BEGIN END x := 1 END.", "1:17: syntax: ожидалась точка с запятой ';'"),
        ("BEGIN x := 10 / 0; BEGIN END END", "1:33: syntax: ожидалась точка '.'"),
        ("BEGIN\n  x := y + 1\nEND.", "2:8: runtime: переменная 'y' не определена"),
        ("BEGIN\n  x := 1 / 0\nEND.", "2:12: runtime: деление на ноль"),
        ("BEGIN x := 10 / -0.0 END.", "1:17: runtime: деление на ноль"),
        ("BEGIN x := 10 / (2 - 2) END.", "1:17: runtime: деление на ноль"),
        (
            "BEGIN BEGIN local := 2 END;\nBEGIN x := local END END.",
            "2:12: runtime: переменная 'local' не определена",
        ),
        ("BEGIN x := " + "9" * 400 + ".0 END.", "1:12: runtime: число вне допустимого диапазона"),
        ("BEGIN x := " + "9" * 400 + " / 1 END.", "1:413: runtime: число вне допустимого диапазона"),
    ],
)
def test_program_errors(source, expected):
    # подготовка
    filename = "input.pas"

    # действие
    with pytest.raises(PascalError) as error:
        interpret(source)

    # проверка
    assert error.value.diagnostic(filename) == f"{filename}:{expected}"


def test_excessive_nesting():
    # подготовка
    depth = sys.getrecursionlimit() + 1
    source = "BEGIN x := " + "(" * depth + "0" + ")" * depth + " END."

    # действие
    with pytest.raises(PascalError) as error:
        interpret(source)

    # проверка
    assert error.value.category == "syntax"
    assert str(error.value) == "слишком большая глубина вложенности"


@pytest.mark.parametrize(
    ("source", "code", "stdout", "message"),
    [
        ("BEGIN\r\n  z := 17; a := 22 / 2\r\nEND.", 0, '{"a": 11.0, "z": 17}\n', ""),
        ("BEGIN @ END.", 1, "", "1:7: lexical: недопустимый символ '@'"),
        ("BEGIN x := 42; y := 1 / 0 END.", 1, "", "1:25: runtime: деление на ноль"),
    ],
)
def test_cli_output(source, code, stdout, message, tmp_path, capsys, monkeypatch):
    # подготовка
    path = tmp_path / "input with spaces.pas"
    path.write_bytes(source.encode("utf-8"))
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(path)])

    # действие
    with pytest.raises(SystemExit) as result:
        run_path(str(SCRIPT), run_name="__main__")

    # проверка
    output = capsys.readouterr()
    assert result.value.code == code
    assert output.out == stdout
    assert output.err == (f"{path}:{message}\n" if message else "")


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ([], "Использование: python main.py <файл>"),
        (["one.pas", "two.pas"], "Использование: python main.py <файл>"),
        (["missing.pas"], "missing.pas: файл не найден"),
        (["broken.pas"], "broken.pas: файл должен быть сохранён в UTF-8"),
        (["."], ".: указан каталог, нужен файл"),
    ],
)
def test_cli_argument_and_file_errors(args, message, tmp_path, capsys, monkeypatch):
    # подготовка
    (tmp_path / "broken.pas").write_bytes(b"\xff")
    monkeypatch.chdir(tmp_path)

    # действие
    code = main(args)

    # проверка
    output = capsys.readouterr()
    assert code == 1
    assert output.out == ""
    assert output.err == f"{message}\n"


@pytest.mark.parametrize(
    ("suffix", "message"),
    [
        ("9", "1:12: runtime: число вне допустимого диапазона"),
        (" * 9", "1:1: runtime: число слишком велико для вывода в JSON"),
    ],
)
def test_cli_integer_digit_limit(suffix, message, tmp_path, capsys):
    # подготовка
    get_limit = getattr(sys, "get_int_max_str_digits", None)
    if get_limit is None or get_limit() == 0:
        pytest.skip("Ограничение на число цифр отключено")
    path = tmp_path / "input.pas"
    expression = "9" * get_limit() + suffix
    path.write_text(f"BEGIN x := {expression} END.", encoding="utf-8")

    # действие
    code = main([str(path)])

    # проверка
    output = capsys.readouterr()
    assert code == 1
    assert output.out == ""
    assert output.err == f"{path}:{message}\n"
