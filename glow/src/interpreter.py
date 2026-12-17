import time
from dataclasses import dataclass

from .syntax_tree import Repeat, SetBrightness, SetColor, TurnOff, TurnOn, Wait


@dataclass
class Led:
    enabled: bool = False
    color: str = "#000000"
    brightness: int = 100

    def apply(self, statement):
        if isinstance(statement, SetColor):
            self.color = statement.color.value.upper()
        elif isinstance(statement, SetBrightness):
            self.brightness = int(statement.brightness.value)
        elif isinstance(statement, TurnOn):
            self.enabled = True
        elif isinstance(statement, TurnOff):
            self.enabled = False
        else:
            raise TypeError("неизвестная команда управления светодиодом")

    def effective_color(self):
        if not self.enabled:
            return "000000"
        result = ""
        for start in (1, 3, 5):
            component = int(self.color[start:start + 2], 16)
            # Округляем вверх без перехода к вещественным числам.
            value = (component * self.brightness + 99) // 100
            result += f"{value:02X}"
        return result


class Interpreter:
    def __init__(self, device=None):
        self.device = device
        self.leds = []
        self.time = 0

    def execute(self, program):
        self.leds = [Led() for _ in range(int(program.count.value))]
        self.time = 0
        self.show_state(range(len(self.leds)))
        self.execute_block(program.statements)

    def execute_block(self, statements):
        for statement in statements:
            if isinstance(statement, Repeat):
                for _ in range(int(statement.count.value)):
                    self.execute_block(statement.statements)
            elif isinstance(statement, Wait):
                duration = statement.milliseconds
                if self.device is not None:
                    time.sleep(duration / 1000)
                self.time += duration
            else:
                self.change_leds(statement)

    def change_leds(self, statement):
        if statement.target.kind == "ALL":
            indices = range(len(self.leds))
        else:
            indices = [int(statement.target.value)]

        for index in indices:
            self.leds[index].apply(statement)
        self.show_state(indices)

    def show_state(self, indices):
        if self.device is not None:
            self.device.send_frame(self.leds)
            return

        for index in indices:
            led = self.leds[index]
            state = "on" if led.enabled else "off"
            print(f"{self.time}ms: LED {index} {state}, "
                  f"color {led.color}, brightness {led.brightness}%")
