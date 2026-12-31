PROMPT = """You check a client's request against a signed statement of work. Use only the contract below.

CONTRACT
{contract}

CLIENT MAIL
{mail}

Reply with one JSON object and nothing else:
{{"verdict": "in" | "out" | "partly",
  "quote": "the one sentence of the contract that decides it, copied exactly, character for character. For partly: the sentence that decides the part that is NOT covered",
  "quote_included": "for partly only: the sentence that covers the included part, copied exactly; otherwise empty",
  "asked_included": "short lower-case noun phrase naming what is asked and covered, or empty",
  "asked_outside": "short lower-case noun phrase naming what is asked and not covered, or empty"}}"""
