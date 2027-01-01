class InputError(Exception):
    """A pasted file that cannot be read. `file` is filled in by the caller that knows it."""

    def __init__(self, message: str, line: int | None = None, file: str | None = None):
        super().__init__(message)
        self.message, self.line, self.file = message, line, file
