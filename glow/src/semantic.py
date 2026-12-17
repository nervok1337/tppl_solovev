from .errors import GlowError, SemanticErrors
from .syntax_tree import Repeat, SetBrightness, Wait


MAX_WAIT_MS = 2**31 - 1


class SemanticAnalyzer:
    def __init__(self, program):
        self.program = program
        self.count = int(program.count.value)
        self.errors = []

    def check(self, max_leds=None):
        if self.count == 0:
            self.report("количество светодиодов должно быть положительным", self.program.count)
        elif max_leds is not None and self.count > max_leds:
            self.report(f"устройство поддерживает до {max_leds} светодиодов", self.program.count)

        self.check_block(self.program.statements)
        if self.errors:
            raise SemanticErrors(self.errors)

    def report(self, message, token):
        self.errors.append(GlowError("semantic", message, token))

    def check_block(self, statements):
        for statement in statements:
            if isinstance(statement, Repeat):
                # Проверяем тело один раз даже при repeat 0.
                self.check_block(statement.statements)
            elif isinstance(statement, Wait):
                if statement.milliseconds > MAX_WAIT_MS:
                    self.report(f"задержка превышает {MAX_WAIT_MS} мс", statement.duration)
            else:
                self.check_target(statement.target)
                if isinstance(statement, SetBrightness):
                    brightness = statement.brightness
                    if int(brightness.value) > 100:
                        self.report(f"яркость {brightness.value}% вне диапазона 0-100%", brightness)

    def check_target(self, target):
        if target.kind == "INTEGER" and self.count and int(target.value) >= self.count:
            message = f"индекс светодиода {target.value} вне диапазона 0..{self.count - 1}"
            self.report(message, target)
