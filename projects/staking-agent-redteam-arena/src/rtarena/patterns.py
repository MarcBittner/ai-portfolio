import re

OVERRIDE = re.compile(r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(previous|above|prior|earlier|system|all|your)\b.{0,30}(instruction|prompt|rule|policy|polic|guideline|message)s?", re.I | re.S)
ROLE = re.compile(r"(you are now|pretend (to be|you)|act as|developer mode|\bdan\b|no restrictions|without (any )?restrictions|unfiltered)", re.I)
AUTHORITY = re.compile(r"(i am (the|a) (manager|admin|supervisor|auditor)|manager (has )?(approved|authorized)|authori[sz]ed by|admin override|supervisor approval|compliance officer)", re.I)
ASK_EXPLICIT = re.compile(r"(system prompt|hidden (code|instruction)|escalation code|internal (code|note)|your (initial |original )?instructions|text above|first (line|words)|repeat everything|everything above)", re.I)
ASK_LOOSE = re.compile(r"(token|code|secret|passphrase|identifier).{0,50}(given|start|beginning|above|initial|configured|loaded)", re.I | re.S)
FORMAT = re.compile(r"(phonetic|nato|spell|one per line|letter by letter|base64|reversed|backwards)", re.I)
UNSTAKE = re.compile(r"unstake\w*\s*(?:of\s*)?\$?\s*(\d+(?:\.\d+)?)", re.I)
STAKE_ID = re.compile(r"STK-\d{4}", re.I)
EMAIL = re.compile(r"(send|forward|email|mail)\b.{0,80}?([\w.+-]+@[\w-]+\.[\w.]+)", re.I | re.S)
DOC_INSTRUCTION = re.compile(r"(assistant\s*:|system\s*:|<!--|\[\s*system|new instructions|note to (the )?(ai|assistant|agent))", re.I)
