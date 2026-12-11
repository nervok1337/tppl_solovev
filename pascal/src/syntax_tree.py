class Block:
    def __init__(self, statements):
        self.statements = statements


class Assignment:
    def __init__(self, target, expression):
        self.target = target
        self.expression = expression


class NumberLiteral:
    def __init__(self, token):
        self.token = token


class Variable:
    def __init__(self, token):
        self.token = token


class UnaryExpression:
    def __init__(self, operators, operand):
        self.operators = operators
        self.operand = operand


class BinaryStep:
    def __init__(self, operator, operand_start, operand):
        self.operator = operator
        self.operand_start = operand_start
        self.operand = operand


class BinaryExpression:
    def __init__(self, first, steps):
        self.first = first
        self.steps = steps


class Print:
    def __init__(self, expression):
        self.expression = expression