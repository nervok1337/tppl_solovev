import math

from .errors import PascalError
from .operators import BINARY_OPERATORS, UNARY_OPERATORS
from .syntax_tree import (
    Assignment,
    BinaryExpression,
    Block,
    NumberLiteral,
    UnaryExpression,
    Variable,
    Print
)


class Interpreter:
    def __init__(self):
        self.scopes = []

    def execute_block(self, block):
        scope = {}
        self.scopes.append(scope)
        try:
            for statement in block.statements:
                self.execute_statement(statement)
        finally:
            self.scopes.pop()
        return scope

    def execute_statement(self, statement):
        if isinstance(statement, Block):
            self.execute_block(statement)
        elif isinstance(statement, Assignment):
            value = self.evaluate_expression(statement.expression)
            name = statement.target.value
            scope = self.find_scope(name)
            if scope is None:
                scope = self.scopes[-1]
            scope[name] = value
        elif isinstance(statement, Print):
            value = self.evaluate_expression(statement.expression)
            print(value)
        else:
            raise TypeError("неизвестный узел оператора")

    def find_scope(self, name):
        for scope in reversed(self.scopes):
            if name in scope:
                return scope
        return None

    def evaluate_expression(self, expression):
        if isinstance(expression, NumberLiteral):
            return self.evaluate_number(expression.token)
        if isinstance(expression, Variable):
            return self.read_variable(expression.token)
        if isinstance(expression, UnaryExpression):
            return self.evaluate_unary(expression)
        if isinstance(expression, BinaryExpression):
            return self.evaluate_binary(expression)

        raise TypeError("неизвестный узел выражения")

    def read_variable(self, token):
        scope = self.find_scope(token.value)
        if scope is None:
            message = f"переменная {token.value!r} не определена"
            raise PascalError("runtime", message, token)
        return scope[token.value]

    def evaluate_number(self, token):
        try:
            if "." in token.value:
                number = float(token.value)
            else:
                number = int(token.value)
        except ValueError as error:
            message = "число вне допустимого диапазона"
            raise PascalError("runtime", message, token) from error
        return self.check_number(number, token)

    def evaluate_unary(self, expression):
        value = self.evaluate_expression(expression.operand)
        for token in reversed(expression.operators):
            operation = UNARY_OPERATORS[token.value]
            value = operation(value)
        return value

    def evaluate_binary(self, expression):
        value = self.evaluate_expression(expression.first)
        for step in expression.steps:
            right = self.evaluate_expression(step.operand)
            value = self.apply_binary(value, right, step)
        return value

    def apply_binary(self, left, right, step):
        _, operation = BINARY_OPERATORS[step.operator.value]
        try:
            value = operation(left, right)
        except ZeroDivisionError as error:
            raise PascalError("runtime", "деление на ноль", step.operand_start) from error
        except OverflowError as error:
            message = "число вне допустимого диапазона"
            raise PascalError("runtime", message, step.operator) from error
        return self.check_number(value, step.operator)

    def check_number(self, number, token):
        if isinstance(number, float) and not math.isfinite(number):
            raise PascalError("runtime", "число вне допустимого диапазона", token)
        return number
