class InputError(ValueError):
    """The visitor's input cannot be used; the message says what to change."""

    def __init__(self, where: str, message: str):
        super().__init__(message)
        self.where = where
