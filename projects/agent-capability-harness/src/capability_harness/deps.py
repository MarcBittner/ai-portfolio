from dataclasses import dataclass, field

from pydantic_ai.messages import ModelMessage

from .world import World


@dataclass
class Deps:
    world: World
    events: list[dict] = field(default_factory=list)
    step: int = 0

    def note(self, kind: str, text: str) -> None:
        self.events.append({"step": self.step, "kind": kind, "text": text})

    @staticmethod
    def size(messages: list[ModelMessage]) -> int:
        total = 0
        for message in messages:
            for part in message.parts:
                content = getattr(part, "content", None)
                total += len(str(content if content is not None else getattr(part, "args", "")))
        return total
