import os
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from main import interpret, main
from src.errors import GlowError, SemanticErrors
from src.interpreter import Led
from src.lexer import Lexer
from src.semantic import MAX_WAIT_MS


class LanguageTests(unittest.TestCase):
    def test_tokens_and_positions(self):
        source = "leds 2; // комментарий\r\n\twait 500ms;\rset all color #aBc123;//"
        tokens = Lexer(source).tokenize()
        self.assertEqual([(t.kind, t.value, t.line, t.column) for t in tokens], [
            ("LEDS", "leds", 1, 1),
            ("INTEGER", "2", 1, 6),
            ("SEMI", ";", 1, 7),
            ("WAIT", "wait", 2, 2),
            ("INTEGER", "500", 2, 7),
            ("MS", "ms", 2, 10),
            ("SEMI", ";", 2, 12),
            ("SET", "set", 3, 1),
            ("ALL", "all", 3, 5),
            ("COLOR", "color", 3, 9),
            ("COLOR_LITERAL", "#aBc123", 3, 15),
            ("SEMI", ";", 3, 22),
            ("EOF", "", 3, 25),
        ])

    def test_lexical_errors(self):
        for value in ("#", "#abc", "#0000000", "#00GG00", "ON", "foo", "/", "-", "@"):
            with self.subTest(value=value), self.assertRaises(GlowError) as error:
                Lexer("leds 2;\n  " + value).tokenize()
            self.assertEqual(error.exception.category, "lexical")
            self.assertEqual((error.exception.token.line, error.exception.token.column), (2, 3))

    def test_syntax_errors(self):
        for source, position in [
            ("", "1:1"),
            ("leds 1", "1:7"),
            ("leds 1;\non 0\noff all;", "3:1"),
            ("leds 1; set all brightness 1;", "1:29"),
            ("leds 1; set 0 color 12;", "1:21"),
            ("leds 1; wait 1;", "1:15"),
            ("leds 1; repeat 2 {\non 0;", "2:6"),
            ("leds 1; }", "1:9"),
            ("leds 1; leds 1;", "1:9"),
            ("leds 1; on ;", "1:12"),
        ]:
            with self.subTest(source=source), self.assertRaises(GlowError) as error:
                interpret(source)
            self.assertTrue(error.exception.diagnostic("a").startswith(f"a:{position}: syntax:"))

    def test_excessive_nesting(self):
        with self.assertRaisesRegex(GlowError, "глубина"):
            interpret("leds 1;" + "repeat 1 {" * sys.getrecursionlimit())

    def test_long_integer(self):
        limit = getattr(sys, "get_int_max_str_digits", lambda: 0)()
        if not limit:
            self.skipTest("Лимит длины числа отключён")
        with self.assertRaisesRegex(GlowError, "длинное число"):
            interpret("leds " + "9" * (limit + 1) + ";")

    def test_all_errors_before_execution(self):
        source = "leds 3; on 0; repeat 0 {\nset 5 brightness 150%;\noff 3; }"
        with redirect_stdout(StringIO()) as output, self.assertRaises(SemanticErrors) as error:
            interpret(source)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(error.exception.diagnostic("a"), (
            "a:2:5: semantic: индекс светодиода 5 вне диапазона 0..2\n"
            "a:2:18: semantic: яркость 150% вне диапазона 0-100%\n"
            "a:3:5: semantic: индекс светодиода 3 вне диапазона 0..2"
        ))

    def test_semantic_limits(self):
        for source in ("leds 0;", f"leds 1; wait {MAX_WAIT_MS + 1}ms;",
                       f"leds 1; wait {MAX_WAIT_MS // 1000 + 1}s;"):
            with self.subTest(source=source), self.assertRaises(SemanticErrors):
                interpret(source)
        with self.assertRaisesRegex(SemanticErrors, "до 8"):
            interpret("leds 9;", "/no/such/port")

    def test_example_trace(self):
        with redirect_stdout(StringIO()) as output:
            result = interpret("leds 1; set 0 color #ff0000; on 0; wait 500ms; off 0;")
        self.assertEqual(output.getvalue(), (
            "0ms: LED 0 off, color #000000, brightness 100%\n"
            "0ms: LED 0 off, color #FF0000, brightness 100%\n"
            "0ms: LED 0 on, color #FF0000, brightness 100%\n"
            "500ms: LED 0 off, color #FF0000, brightness 100%\n"
        ))
        self.assertEqual(result.time, 500)

    def test_all_and_restore(self):
        with redirect_stdout(StringIO()):
            result = interpret("""
                leds 3;
                set all color #00AAFF;
                set all brightness 80%;
                on all;
                off all;
                on 1;
                set 2 brightness 0%;
            """)
        self.assertEqual(result.leds, [
            Led(False, "#00AAFF", 80), Led(True, "#00AAFF", 80), Led(False, "#00AAFF", 0)
        ])

    def test_invalid_led_command(self):
        with self.assertRaises(TypeError):
            Led().apply(None)

    def test_virtual_time(self):
        with patch("time.sleep") as sleep, redirect_stdout(StringIO()):
            result = interpret(f"""
                leds 9;
                repeat 0 {{ on all; wait 1s; }}
                repeat 2 {{ repeat 3 {{ wait 100 ms; }} wait 1s; }}
                repeat 1 {{ }}
                wait 0ms;
                wait {MAX_WAIT_MS}ms;
            """)
        self.assertEqual(result.time, MAX_WAIT_MS + 2600)
        self.assertEqual(result.leds, [Led()] * 9)
        sleep.assert_not_called()


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test file.glow"

    def check_error(self, message, *args):
        with redirect_stderr(StringIO()) as errors, redirect_stdout(StringIO()) as output:
            self.assertEqual(main([str(self.path), *args]), 1)
        self.assertIn(message, errors.getvalue())
        self.assertEqual(output.getvalue(), "")

    def test_read_errors(self):
        self.check_error("файл не найден")
        self.path.write_bytes(b"\xff")
        self.check_error("UTF-8")
        self.path.unlink()
        self.path.mkdir()
        self.check_error("указан каталог")
        for error, message in [(PermissionError, "нет доступа"), (OSError, "не удалось прочитать")]:
            with patch("builtins.open", side_effect=error):
                self.check_error(message)

    def test_program_errors(self):
        self.path.write_text("leds 1; on 1;")
        self.check_error(f"{self.path}:1:12: semantic:")
        self.path.write_text("leds 1")
        self.check_error(f"{self.path}:1:7: syntax:")

    @unittest.skipUnless(os.name == "posix", "Нужен последовательный порт POSIX")
    def test_invalid_port(self):
        self.path.write_text("leds 1;")
        self.check_error("ошибка настройки порта", "--port", str(self.path))

    def test_script(self):
        script = Path(__file__).resolve().parents[1] / "main.py"
        self.path.write_text("leds 1;")
        with patch.object(sys, "argv", [str(script), str(self.path)]), redirect_stdout(StringIO()) as output:
            with self.assertRaises(SystemExit) as result:
                run_path(str(script), run_name="__main__")
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(output.getvalue(), "0ms: LED 0 off, color #000000, brightness 100%\n")
