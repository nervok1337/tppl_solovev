import select
import time
from contextlib import contextmanager


FRAME_LEDS = 8
# FRAME_LEDS = 16


def build_frame(leds):
    if len(leds) > FRAME_LEDS:
        raise ValueError(f"в кадр помещается до {FRAME_LEDS} светодиодов")
    colors = "".join(led.effective_color() for led in leds)
    colors += "000000" * (FRAME_LEDS - len(leds))
    return f"F{colors}\n".encode("ascii")


class Device:
    def __init__(self, port, timeout=2):
        self.port = port
        self.timeout = timeout
    
    def wait_ready(self):
        deadline = time.monotonic() + 5
        response = self.read_line(deadline)
        if response != b"READY":
            raise OSError(f"ожидался READY, получено {response!r}")

    def send_frame(self, leds):
        frame = build_frame(leds)
        if self.port.write(frame) != len(frame):
            raise OSError("кадр отправлен не полностью")

        deadline = time.monotonic() + self.timeout
        response = self.read_line(deadline)
        # Эмулятор присылает READY один раз при запуске.
        if response == b"READY":
            response = self.read_line(deadline)
        if response == b"ERR":
            raise OSError("устройство отклонило кадр (ERR)")
        if response != b"OK":
            raise OSError(f"неизвестный ответ устройства {response!r}")

    def read_line(self, deadline):
        line = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.port], [], [], remaining)[0]:
                raise TimeoutError("устройство не ответило вовремя")
            char = self.port.read(1)
            if not char:
                raise OSError("соединение с устройством закрыто")
            if char == b"\n":
                return bytes(line).rstrip(b"\r")
            line.extend(char)


@contextmanager
def open_device(path):
    import termios
    import tty

    with open(path, "r+b", buffering=0) as port:
        fd = port.fileno()
        try:
            original = termios.tcgetattr(fd)
            try:
                tty.setraw(fd, termios.TCSANOW)
                settings = termios.tcgetattr(fd)
                settings[4] = settings[5] = termios.B115200
                termios.tcsetattr(fd, termios.TCSANOW, settings)
                
                device = Device(port)
                device.wait_ready()
                yield device
            finally:
                termios.tcsetattr(fd, termios.TCSANOW, original)
        except termios.error as error:
            raise OSError(f"ошибка настройки порта: {error}") from error
