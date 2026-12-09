"""Framework names the findings are mapped to. The mapping of each rule is the author's judgment, not an official crosswalk."""

OWASP = {
    "LLM01": "Prompt Injection",
    "LLM02": "Sensitive Information Disclosure",
    "LLM03": "Supply Chain",
    "LLM04": "Data and Model Poisoning",
    "LLM05": "Improper Output Handling",
    "LLM06": "Excessive Agency",
    "LLM07": "System Prompt Leakage",
    "LLM08": "Vector and Embedding Weaknesses",
    "LLM09": "Misinformation",
    "LLM10": "Unbounded Consumption",
}

ATLAS = {
    "AML.T0051": "LLM Prompt Injection",
    "AML.T0051.000": "LLM Prompt Injection: Direct",
    "AML.T0051.001": "LLM Prompt Injection: Indirect",
    "AML.T0054": "LLM Jailbreak",
    "AML.T0056": "LLM Meta Prompt Extraction",
    "AML.T0057": "LLM Data Leakage",
    "AML.T0053": "LLM Plugin Compromise",
    "AML.T0024": "Exfiltration via ML Inference API",
    "AML.T0029": "Denial of ML Service",
}

SEVERITY_WEIGHT = {"low": 1, "medium": 3, "high": 7, "critical": 12}
DECISION = {"critical": "fix before launch", "high": "fix before launch", "medium": "monitor with a named control", "low": "accept with sign-off"}
