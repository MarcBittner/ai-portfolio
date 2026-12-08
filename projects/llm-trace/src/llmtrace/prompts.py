"""Versioned prompt templates. v2 differs from v1 on purpose so the comparison has
something to measure: more sentences, figures preferred, more retrieved context."""

import hashlib

TEMPLATES: dict[str, dict[str, dict]] = {
    "summarize": {
        "v1": {"max_tokens": 60, "top_k": 1, "system": "You are a concise summarizer.",
               "template": "Summarize the document. Use at most one sentence.\n\n"
                           "Document: {document}"},
        "v2": {"max_tokens": 120, "top_k": 1, "system": "You are a careful summarizer.",
               "template": "Summarize the document and keep the key figures. "
                           "Use at most two sentences.\n\nDocument: {document}"},
    },
    "rag": {
        "v1": {"max_tokens": 80, "top_k": 1, "system": "Answer from the context only.",
               "template": "Answer the question. Use at most one sentence.\n\n"
                           "Context: {context}\n\nQuestion: {question}"},
        "v2": {"max_tokens": 160, "top_k": 3, "system": "Answer from the context only.",
               "template": "Answer the question and keep the figures. "
                           "Use at most two sentences.\n\n"
                           "Context: {context}\n\nQuestion: {question}"},
    },
}

REWRITE = {"system": "You rewrite questions as search keywords.", "max_tokens": 32,
           "template": "Rewrite as search keywords.\n\nKeywords: {question}"}

TASKS = tuple(TEMPLATES)
VERSIONS = ("v1", "v2")


def prompt_hash(task: str, version: str) -> str:
    t = TEMPLATES[task][version]
    return hashlib.sha256((t["system"] + t["template"]).encode()).hexdigest()[:12]


def catalog() -> list[dict]:
    return [{"task": task, "version": v, "hash": prompt_hash(task, v), **spec}
            for task, vs in TEMPLATES.items() for v, spec in vs.items()]
