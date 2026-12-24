"""Stand-ins for the outside systems. Each holds its own state, so a removal can only be proved by reading it back."""


class TimedOut(Exception):
    pass


class App:
    def __init__(self, credentials: list[str], survives_removal: tuple[str, ...] = (),
                 owners: tuple[str, ...] = (), timeouts: int = 0):
        self.credentials = list(credentials)
        self.survives = survives_removal
        self.owners = list(owners)
        self.timeouts = timeouts

    def read(self) -> list[str]:
        if self.timeouts:
            self.timeouts -= 1
            raise TimedOut
        return list(self.credentials)

    def remove(self) -> None:
        self.credentials = [c for c in self.credentials if c in self.survives]

    def revoke(self, credential: str) -> None:
        self.credentials = [c for c in self.credentials if c != credential]
