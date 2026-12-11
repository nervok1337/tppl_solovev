from .errors import PascalError
from .operators import BINARY_OPERATORS, UNARY_OPERATORS
from .syntax_tree import (
    Assignment,
    BinaryExpression,
    BinaryStep,
    Block,
    NumberLiteral,
    UnaryExpression,
    Variable,
    Print
)


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.index = 0

    def current(self):
        return self.tokens[self.index]

    def advance(self):
        token = self.current()
        self.index += 1
        return token

    def accept(self, kind):
        if self.current().kind == kind:
            return self.advance()
        return None

    def expect(self, kind, message):
        token = self.accept(kind)
        if token is None:
            raise PascalError("syntax", message, self.current())
        return token

    def parse(self):
        try:
            program = self.parse_block()
        except RecursionError as error:
            message = "слишком большая глубина вложенности"
            raise PascalError("syntax", message, self.current()) from error

        self.expect("DOT", "ожидалась точка '.'")
        self.expect("EOF", "ожидался конец файла")
        return program

    def parse_block(self):
        self.expect("BEGIN", "ожидалось ключевое слово 'BEGIN'")
        statements = self.parse_statement_list()
        self.expect("END", "ожидалось ключевое слово 'END'")
        return Block(statements)

    def parse_statement_list(self):
        statements = []
        while True:
            statement = self.parse_statement()
            if statement is not None:
                statements.append(statement)
            if self.accept("SEMI") is None:
                break

        if self.current().kind not in ("END", "EOF"):
            message = "ожидалась точка с запятой ';'"
            raise PascalError("syntax", message, self.current())
        return statements

    def parse_statement(self):
        token = self.current()
        if token.kind == "BEGIN":
            return self.parse_block()
        if token.kind == "ID":
            return self.parse_assignment()
        if token.kind == "PRINT":
            return self.parse_print()
        if token.kind in ("SEMI", "END", "EOF"):
            return None
        raise PascalError("syntax", "ожидался оператор", token)

    def parse_assignment(self):
        target = self.advance()
        self.expect("ASSIGN", "ожидалось ':='")
        expression = self.parse_expression()
        return Assignment(target, expression)

    def parse_expression(self, minimum_priority=1):
        first = self.parse_factor()
        steps = []

        while self.current().kind == "OPERATOR":
            symbol = self.current()
            rule = BINARY_OPERATORS.get(symbol.value)
            if rule is None:
                break

            priority, _ = rule
            if priority < minimum_priority:
                break

            self.advance()
            operand_start = self.current()
            operand = self.parse_expression(priority + 1)
            steps.append(BinaryStep(symbol, operand_start, operand))

        if steps:
            return BinaryExpression(first, steps)
        return first

    def parse_factor(self):
        operators = []
        while self.current().kind == "OPERATOR" and self.current().value in UNARY_OPERATORS:
            operators.append(self.advance())

        operand = self.parse_atom()
        if operators:
            return UnaryExpression(operators, operand)
        return operand

    def parse_atom(self):
        token = self.current()
        if token.kind == "NUMBER":
            return NumberLiteral(self.advance())
        if token.kind == "ID":
            return Variable(self.advance())
        if self.accept("LPAREN") is not None:
            expression = self.parse_expression()
            self.expect("RPAREN", "ожидалась закрывающая скобка ')'")
            return expression
        raise PascalError("syntax", "ожидалось выражение", token)
    
    def parse_print(self):
        self.advance()
        expression = self.parse_expression()
        return Print(expression)

