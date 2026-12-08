from typing import Literal

from pydantic import BaseModel, Field, model_validator

from llmtrace import corpus

Provider = Literal["offline", "auto", "free", "paid", "ollama", "anthropic", "openai",
                   "openrouter"]


class RunRequest(BaseModel):
    task: Literal["summarize", "rag"] = "rag"
    prompt_version: Literal["v1", "v2"] = "v1"
    provider: Provider = "offline"
    doc_id: str | None = Field(default=None, pattern=r"^d\d{2}$")
    question_id: str | None = Field(default=None, pattern=r"^q\d{2}$")
    text: str | None = Field(default=None, max_length=4000)
    question: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _check(self):
        if self.task == "summarize":
            if self.doc_id is None and not (self.text and self.text.strip()):
                raise ValueError("summarize needs doc_id or text")
            if self.doc_id is not None and self.doc_id not in corpus.docs():
                raise ValueError("unknown doc_id")
        else:
            if self.question_id is not None:
                if self.question_id not in {q["id"] for q in corpus.questions()}:
                    raise ValueError("unknown question_id")
            elif not (self.question and self.question.strip()):
                raise ValueError("rag needs question_id or question")
        return self


class CompareRequest(BaseModel):
    task: Literal["summarize", "rag"] = "rag"
    provider: Provider = "offline"
