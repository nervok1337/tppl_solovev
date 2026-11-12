import importlib.util
import runpy
import subprocess
import sys
from pathlib import Path

import pytest


MAIN_FILE = Path(__file__).with_name("main.py")
spec = importlib.util.spec_from_file_location("tokenizer_main", MAIN_FILE)
main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(main)


@pytest.mark.parametrize(
    ("text", "token_type", "value"),
    [
        ("x", "IDENT", "x"),
        ("name_123", "IDENT", "name_123"),
        ("_", "IDENT", "_"),
        ("_value", "IDENT", "_value"),
        ("if_count", "IDENT", "if_count"),
        ("If", "IDENT", "If"),
        ("имя2", "IDENT", "имя2"),
        ("if", "KEYWORD", "if"),
        ("else", "KEYWORD", "else"),
        ("while", "KEYWORD", "while"),
        ("return", "KEYWORD", "return"),
        ("for", "KEYWORD", "for"),
        ("def", "KEYWORD", "def"),
        ("0", "INT", "0"),
        ("123", "INT", "123"),
        ("007", "INT", "007"),
        ("0.5", "FLOAT", "0.5"),
        ("1.2", "FLOAT", "1.2"),
        ("15.75", "FLOAT", "15.75"),
        ("10.00", "FLOAT", "10.00"),
        ('""', "STRING", ""),
        ('"hello world"', "STRING", "hello world"),
        ('"# not a comment"', "STRING", "# not a comment"),
        ('"(x) <= 5"', "STRING", "(x) <= 5"),
        ('"привет"', "STRING", "привет"),
    ],
)
def test_single_token(text, token_type, value, capsys):
    main.tokenize(text, "input.txt")

    captured = capsys.readouterr()
    assert captured.out == f"({token_type}, {value}, 1:1)\n"
    assert captured.err == ""


@pytest.mark.parametrize("operator", ["+", "-", "*", "/", "=", "<", ">", "==", "<=", ">="])
def test_operators(operator, capsys):
    main.tokenize(operator, "input.txt")

    captured = capsys.readouterr()
    assert captured.out == f"(OP, {operator}, 1:1)\n"
    assert captured.err == ""


@pytest.mark.parametrize("separator", ["(", ")", "{", "}", ",", ";"])
def test_separators(separator, capsys):
    main.tokenize(separator, "input.txt")

    captured = capsys.readouterr()
    assert captured.out == f"(SEP, {separator}, 1:1)\n"
    assert captured.err == ""


@pytest.mark.parametrize("text", ["", " \t\n\n ", "# comment", "# @ ! ' .\n\t# another\n"])
def test_empty_input_and_skipped_characters(text, capsys):
    main.tokenize(text, "input.txt")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_example_from_task(capsys):
    main.tokenize("x = y * 2 + z * 3", "input.txt")

    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        "(IDENT, x, 1:1)",
        "(OP, =, 1:3)",
        "(IDENT, y, 1:5)",
        "(OP, *, 1:7)",
        "(INT, 2, 1:9)",
        "(OP, +, 1:11)",
        "(IDENT, z, 1:13)",
        "(OP, *, 1:15)",
        "(INT, 3, 1:17)",
    ]
    assert captured.err == ""


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            '\tname=12.5;# comment\n\n  return "ok"',
            [
                "(IDENT, name, 1:2)",
                "(OP, =, 1:6)",
                "(FLOAT, 12.5, 1:7)",
                "(SEP, ;, 1:11)",
                "(KEYWORD, return, 3:3)",
                "(STRING, ok, 3:10)",
            ],
        ),
        (
            "a<=10==b>=2",
            [
                "(IDENT, a, 1:1)",
                "(OP, <=, 1:2)",
                "(INT, 10, 1:4)",
                "(OP, ==, 1:6)",
                "(IDENT, b, 1:8)",
                "(OP, >=, 1:9)",
                "(INT, 2, 1:11)",
            ],
        ),
        (
            "-1.5+2",
            ["(OP, -, 1:1)", "(FLOAT, 1.5, 1:2)", "(OP, +, 1:5)", "(INT, 2, 1:6)"],
        ),
        (
            '"hi";x# trailing comment',
            ["(STRING, hi, 1:1)", "(SEP, ;, 1:5)", "(IDENT, x, 1:6)"],
        ),
        ("# comment\nx", ["(IDENT, x, 2:1)"]),
    ],
)
def test_token_positions(text, expected, capsys):
    main.tokenize(text, "input.txt")

    captured = capsys.readouterr()
    assert captured.out.splitlines() == expected
    assert captured.err == ""


@pytest.mark.parametrize("char", ["@", "!", ":", "'", "\\", "[", "]", "."])
def test_invalid_character_stops_processing(char, capsys):
    with pytest.raises(SystemExit) as error:
        main.tokenize(f"a {char} b", "input.txt")

    captured = capsys.readouterr()
    assert error.value.code == 1
    assert captured.out == "(IDENT, a, 1:1)\n"
    assert captured.err == f"input.txt:1:3: lexical: unexpected character {char!r}\n"


def test_error_position_after_comment_and_newline(capsys):
    with pytest.raises(SystemExit) as error:
        main.tokenize("# comment\n\t @", "source.txt")

    captured = capsys.readouterr()
    assert error.value.code == 1
    assert captured.out == ""
    assert captured.err == "source.txt:2:3: lexical: unexpected character '@'\n"


@pytest.mark.parametrize(
    ("text", "column", "expected_output"),
    [
        (".5", 1, ""),
        ("5.", 2, "(INT, 5, 1:1)\n"),
        ("1.2.3", 4, "(FLOAT, 1.2, 1:1)\n"),
    ],
)
def test_invalid_float(text, column, expected_output, capsys):
    with pytest.raises(SystemExit) as error:
        main.tokenize(text, "input.txt")

    captured = capsys.readouterr()
    assert error.value.code == 1
    assert captured.out == expected_output
    assert captured.err == f"input.txt:1:{column}: lexical: unexpected character '.'\n"


@pytest.mark.parametrize("text", ['"', '"hello', '"hello\nnext', '"\n'])
def test_unterminated_string(text, capsys):
    with pytest.raises(SystemExit) as error:
        main.tokenize("\n  " + text, "input.txt")

    captured = capsys.readouterr()
    assert error.value.code == 1
    assert captured.out == ""
    assert captured.err == "input.txt:2:3: lexical: unterminated string\n"


@pytest.mark.parametrize("arguments", [[], ["one.txt", "two.txt"]])
def test_main_rejects_wrong_argument_count(arguments, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [str(MAIN_FILE), *arguments])

    with pytest.raises(SystemExit) as error:
        main.main()

    captured = capsys.readouterr()
    assert error.value.code == 1
    assert captured.out == ""
    assert "Использование:" in captured.err
    assert "<файл>" in captured.err


@pytest.mark.parametrize("problem", ["missing_file", "directory", "invalid_encoding"])
def test_main_handles_file_errors(problem, tmp_path, monkeypatch, capsys):
    source = tmp_path / "input.txt"
    if problem == "directory":
        source.mkdir()
    elif problem == "invalid_encoding":
        source.write_bytes(b"\xff")
    monkeypatch.setattr(sys, "argv", [str(MAIN_FILE), str(source)])

    with pytest.raises(SystemExit) as error:
        main.main()

    captured = capsys.readouterr()
    assert error.value.code == 1
    assert captured.out == ""
    assert captured.err.startswith(f"{source}: ")
    assert "Traceback" not in captured.err


def test_script_entry_point(tmp_path, monkeypatch, capsys):
    source = tmp_path / "input.txt"
    source.write_bytes(b"x=1\r\ny=2\r\n")
    monkeypatch.setattr(sys, "argv", [str(MAIN_FILE), str(source)])

    runpy.run_path(str(MAIN_FILE), run_name="__main__")

    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        "(IDENT, x, 1:1)", "(OP, =, 1:2)", "(INT, 1, 1:3)",
        "(IDENT, y, 2:1)", "(OP, =, 2:2)", "(INT, 2, 2:3)",
    ]
    assert captured.err == ""


@pytest.mark.parametrize(
    ("text", "returncode", "expected_output", "error_message"),
    [
        ("x=1", 0, "(IDENT, x, 1:1)\n(OP, =, 1:2)\n(INT, 1, 1:3)\n", ""),
        ("", 0, "", ""),
        ("@", 1, "", "1:1: lexical: unexpected character '@'"),
        ('"open', 1, "", "1:1: lexical: unterminated string"),
    ],
)
def test_cli(text, returncode, expected_output, error_message, tmp_path):
    source = tmp_path / "input with spaces.txt"
    source.write_text(text, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(MAIN_FILE), str(source)],
        capture_output=True,
        text=True,
        timeout=5,
    )

    assert result.returncode == returncode
    assert result.stdout == expected_output
    if error_message:
        assert result.stderr == f"{source}:{error_message}\n"
    else:
        assert result.stderr == ""
