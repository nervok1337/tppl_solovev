from dataclasses import dataclass

from .tokens import Token


@dataclass
class Program:
    count: Token
    statements: list


@dataclass
class SetColor:
    target: Token
    color: Token


@dataclass
class SetBrightness:
    target: Token
    brightness: Token


@dataclass
class TurnOn:
    target: Token


@dataclass
class TurnOff:
    target: Token


@dataclass
class Wait:
    duration: Token
    unit: Token

    @property
    def milliseconds(self):
        return int(self.duration.value) * (1000 if self.unit.kind == "S" else 1)


@dataclass
class Repeat:
    count: Token
    statements: list
