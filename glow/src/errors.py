class GlowError(Exception):
    def __init__(self, category, message, token):
        super().__init__(message)
        self.category = category
        self.token = token

    def diagnostic(self, filename):
        line = self.token.line
        column = self.token.column
        return f"{filename}:{line}:{column}: {self.category}: {self}"


class SemanticErrors(Exception):
    def __init__(self, errors):
        super().__init__("\n".join(str(error) for error in errors))
        self.errors = errors

    def diagnostic(self, filename):
        return "\n".join(error.diagnostic(filename) for error in self.errors)
