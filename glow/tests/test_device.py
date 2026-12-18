import os
import unittest
from unittest.mock import Mock, call, patch

from main import interpret
from src.device import Device, build_frame
from src.interpreter import Led


class DeviceTests(unittest.TestCase):
    def test_frame(self):
        leds = [Led(True, "#FF0100", 50), Led(False, "#FFFFFF"), Led(True, "#FFFFFF", 0)]
        frame = build_frame(leds)
        self.assertEqual(frame, b"F800100" + b"000000" * 7 + b"\n")
        self.assertEqual(len(frame), 50)

    def test_too_many_colors(self):
        with self.assertRaises(ValueError):
            build_frame([Led()] * 9)

    def test_short_write(self):
        port = Mock()
        port.write.return_value = 10
        with self.assertRaisesRegex(OSError, "не полностью"):
            Device(port).send_frame([Led()])

    def test_ready_noise_does_not_reset_timeout(self):
        device = Device(Mock())
        with patch("time.monotonic", return_value=10), patch.object(
            device, "read_line", side_effect=[b"boot", b"NOT READY", b"\x00 READY", TimeoutError()]
        ) as read_line:
            with self.assertRaises(TimeoutError):
                device.wait_ready()
        self.assertEqual(read_line.call_args_list, [call(15)] * 4)
        device.port.write.assert_not_called()

    def test_repeated_ready_before_acknowledgement(self):
        port = Mock()
        port.write.return_value = 50
        device = Device(port)
        with patch.object(device, "read_line", side_effect=[b"READY", b"OK"]):
            device.send_frame([Led()])

    def test_protocol_errors(self):
        for reply, message in [(b"ERR\n", "ERR"), (b"?\n", "неизвестный"),
                               (b"", "закрыто"), (b"OK", "не ответило")]:
            port = Mock()
            port.write.return_value = 50
            port.read.side_effect = [bytes([byte]) for byte in reply] + [b""]
            readable = [port] if reply != b"OK" else []
            with self.subTest(reply=reply), patch("select.select", return_value=(readable, [], [])):
                with self.assertRaisesRegex(OSError, message):
                    Device(port).send_frame([Led()])

    @unittest.skipUnless(os.name == "posix", "Нужен псевдотерминал POSIX")
    def test_real_port(self):
        import termios
        import tty

        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        tty.setraw(slave)
        settings = termios.tcgetattr(slave)
        os.write(master, b"\xff\xfe\n\r\nBooting...\n\x00 READY\r\nREADY\r\n" + b"OK\n" * 4)
        source = "leds 2; set all color #FFFF00; on all; wait 20ms; off 0; wait 1s;"
        with patch("time.sleep") as sleep:
            result = interpret(source, os.ttyname(slave))
        self.assertEqual(termios.tcgetattr(slave), settings)
        self.assertEqual(result.time, 1020)
        self.assertEqual(sleep.call_args_list, [call(0.02), call(1)])
        black = b"F" + b"000000" * 8 + b"\n"
        both = b"F" + b"FFFF00" * 2 + b"000000" * 6 + b"\n"
        second = b"F000000FFFF00" + b"000000" * 6 + b"\n"
        os.set_blocking(master, False)
        self.assertEqual(os.read(master, 1024), black + black + both + second)
