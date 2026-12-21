"""Invented program content: four sprints, lesson plans, an environment manifest and three capstone teams."""

SPRINTS = [
    {"id": "s1", "name": "AI for Coding"},
    {"id": "s2", "name": "Understanding LLMs"},
    {"id": "s3", "name": "RAGs, Agents & Workflows"},
    {"id": "s4", "name": "Model Deployment"},
]

LESSONS = [
    {"id": "s3-l1", "sprint": "s3", "title": "Retrieval from scratch: BM25 and MRR",
     "segments": [("Recap of embeddings", 15), ("BM25 walk-through", 25), ("Live code demo: rank and score", 25),
                  ("Evaluating with MRR", 20), ("Q&A", 10)],
     "cells": ["from openai import ChatCompletion", "docs = load('kb')", "hits = bm25_rank(query, docs)"],
     "notes": "Slides 1-24, theory notebook, demo guide."},
    {"id": "s3-l2", "sprint": "s3", "title": "Agents with tool calling",
     "segments": [("Tool schemas", 20), ("Agent loop", 30), ("Live code demo: two-tool agent", 30),
                  ("Failure modes", 20), ("Q&A", 15)],
     "cells": ["resp = openai.ChatCompletion.create(model='gpt-3.5-turbo', messages=m)",
               "from langchain.chains import RetrievalQA"],
     "notes": "Slides 1-31, demo guide."},
    {"id": "s3-l3", "sprint": "s3", "title": "LLM-as-a-judge for sprint grading",
     "segments": [("Rubrics", 20), ("Judge prompts", 25), ("Live code demo: judge a RAG answer", 25),
                  ("Bias and calibration", 15)],
     "cells": ["client.messages.create(model='claude-2.1', max_tokens=300, messages=m)"],
     "notes": "Slides 1-18, practice notebook."},
    {"id": "s4-l1", "sprint": "s4", "title": "Serving a model behind an API",
     "segments": [("FastAPI basics", 20), ("Containers", 25), ("Live code demo: deploy", 25),
                  ("Health checks and rollbacks", 20)],
     "cells": ["pip install transformers==4.30.0", "uvicorn app:app"],
     "notes": "Slides 1-20, demo guide."},
]

DRIFT_RULES = [
    {"find": "from openai import ChatCompletion", "why": "ChatCompletion was removed in openai 1.x", "fix": "from openai import OpenAI"},
    {"find": "openai.ChatCompletion.create", "why": "removed in openai 1.x", "fix": "client.chat.completions.create"},
    {"find": "gpt-3.5-turbo", "why": "model retired from the course account", "fix": "gpt-4o-mini"},
    {"find": "claude-2.1", "why": "model retired", "fix": "claude-sonnet-4-5"},
    {"find": "from langchain.chains import RetrievalQA", "why": "legacy chain, replaced by LangGraph workflows",
     "fix": "from langgraph.graph import StateGraph"},
    {"find": "transformers==4.30.0", "why": "pinned version is older than the course baseline", "fix": "transformers==4.46.0"},
]

CLASS_MINUTES = 90

KB = [
    ("d1", "BM25 ranks documents by term frequency with length normalisation and inverse document frequency"),
    ("d2", "Embeddings map text to vectors so that similar meaning gives nearby points"),
    ("d3", "Mean reciprocal rank averages one over the rank of the first relevant result"),
    ("d4", "A health check endpoint lets the platform restart a failed container"),
    ("d5", "Tool calling lets an agent pick a function and pass JSON arguments to it"),
    ("d6", "A judge prompt scores an answer against a rubric and must be calibrated against human grades"),
]

EVAL_SET = [
    ("how does bm25 rank documents", "d1"),
    ("what is mean reciprocal rank", "d3"),
    ("why add a health check", "d4"),
    ("how does an agent call a function", "d5"),
    ("calibrate a judge prompt rubric", "d6"),
]

GOOD = '''import math, re
def tokenize(text):
    return re.findall(r"[a-z0-9]+", text.lower())
def score(query, doc):
    q, d = tokenize(query), tokenize(doc)
    return sum(math.log(1 + d.count(t)) for t in q) / math.sqrt(len(d) or 1)
'''
NO_LOWER = GOOD.replace("text.lower()", "text")
SLOW = GOOD + "\nwhile True:\n    pass\n"
WEAK = '''def tokenize(text):
    return text.split()
def score(query, doc):
    return len(set(query.split()) & set(doc.split()))
'''
GOOD_NOTE = ("I measured retrieval with mean reciprocal rank on a held-out set of questions. "
             "BM25 style length normalisation helped; a baseline of plain term overlap ranked worse. "
             "Limitation: tiny corpus, so the score is noisy and I would add more questions.")
THIN_NOTE = "It works and ranks documents."

TEAMS = [
    {"id": "t1", "name": "Team Aconcagua", "use_case": "Support-ticket triage assistant",
     "fellows": [("f1", "Fellow A1", GOOD, GOOD_NOTE), ("f2", "Fellow A2", GOOD, THIN_NOTE),
                 ("f3", "Fellow A3", WEAK, GOOD_NOTE), ("f4", "Fellow A4", GOOD, GOOD_NOTE)]},
    {"id": "t2", "name": "Team Patagonia", "use_case": "Clinic scheduling agent",
     "fellows": [("f5", "Fellow P1", NO_LOWER, THIN_NOTE), ("f6", "Fellow P2", GOOD, GOOD_NOTE),
                 ("f7", "Fellow P3", None, ""), ("f8", "Fellow P4", WEAK, THIN_NOTE),
                 ("f9", "Fellow P5", GOOD, GOOD_NOTE)]},
    {"id": "t3", "name": "Team Atacama", "use_case": "Mining-safety document search",
     "fellows": [("f10", "Fellow T1", GOOD, GOOD_NOTE), ("f11", "Fellow T2", SLOW, THIN_NOTE),
                 ("f12", "Fellow T3", GOOD, GOOD_NOTE), ("f13", "Fellow T4", GOOD, THIN_NOTE)]},
]
