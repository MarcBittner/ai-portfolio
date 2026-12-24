class InputError(ValueError):
    """Something in the reader's tables or choices cannot be used. `problems` holds one sentence per fault."""

    def __init__(self, *problems: str):
        super().__init__(" ".join(problems))
        self.problems = list(problems)
