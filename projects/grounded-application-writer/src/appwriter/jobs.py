"""Three synthetic postings (written for this demo) and the application questions."""

JOBS = {
    "founding": {
        "title": "Founding engineer, job-search automation",
        "text": (
            "Build and own the product end to end, from job sourcing to the application a candidate reviews.\n"
            "* Ship features across an Express and Postgres app on a small PaaS\n"
            "* Maintain a browser extension that works on third-party pages\n"
            "* Run a text-message workflow that reminds candidates\n"
            "* Offer an API that automation agents can call\n"
            "* Own reliability, credits and API costs as usage grows\n"
            "* Keep every generated claim grounded in the candidate's real experience\n"
            "* Write production Rust for the matching core"
        ),
    },
    "llm": {
        "title": "Product engineer, LLM features",
        "text": (
            "Turn language models into dependable product features.\n"
            "* Route requests across several model providers and control spend\n"
            "* Measure answer quality with offline evals before shipping a change\n"
            "* Build retrieval over customer documents\n"
            "* Ship full-stack features in TypeScript\n"
            "* Take part in hiring and onboarding of new engineers\n"
            "* Maintain native iOS clients"
        ),
    },
    "reliability": {
        "title": "Reliability-minded generalist",
        "text": (
            "Keep a small product up while it grows.\n"
            "* Define service level objectives and alert on them\n"
            "* Run a fast, boring release process\n"
            "* Detect when an upstream website or API changes under us\n"
            "* Keep an overnight batch pipeline healthy\n"
            "* Reconcile usage and billing against provider invoices\n"
            "* Administer Kubernetes clusters"
        ),
    },
}

QUESTIONS = (
    "Tell us about something you built and the technical decisions you owned.",
    "How do you keep AI-written text honest about a person's experience?",
)
