import operator


BINARY_OPERATORS = {
    "+": (1, operator.add),
    "-": (1, operator.sub),
    "*": (2, operator.mul),
    "/": (2, operator.truediv),
    "%": (2, operator.mod)
}

UNARY_OPERATORS = {
    "+": operator.pos,
    "-": operator.neg,
}
