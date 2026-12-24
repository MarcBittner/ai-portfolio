class ReadError(Exception):
    """A file that cannot be read. Shown to the reader as it is."""

    def __init__(self, file: str, message: str, line: int | None = None):
        super().__init__(message)
        self.file, self.message, self.line = file, message, line

    def __str__(self) -> str:
        where = f"{self.file}, line {self.line}" if self.line else self.file
        return f"{where}: {self.message}"
