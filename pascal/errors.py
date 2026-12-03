class PascalError(Exception):
    def __init__(self, category, message, token):
        super().__init__(message)
        self.category = category
        self.token = token

    def diagnostic(self, filename):
        line = self.token.line
        column = self.token.column
        return f"{filename}:{line}:{column}: {self.category}: {self}"
