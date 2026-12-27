"""What is wrong with a file, by line, in words the reader can act on."""


class Bad(Exception):
    def __init__(self, line: int, text: str):
        super().__init__(text)
        self.line, self.text = line, text
