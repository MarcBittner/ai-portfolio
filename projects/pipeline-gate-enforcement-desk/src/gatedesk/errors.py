class ReadError(Exception):
    """A file that cannot be read. The message goes to the reader as it is."""

    def __init__(self, message: str, line: int | None = None):
        super().__init__(message)
        self.line = line
