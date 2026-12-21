"""Sample sprint packages: slides, demo guide, project brief. Each carries code that drifts as libraries change."""

SPRINTS = {
    "s4-rag": {
        "title": "Sprint 4: retrieval-augmented generation",
        "slides": [
            {"n": 1, "title": "Why retrieval before generation", "code": None},
            {"n": 2, "title": "Chunk, embed, store", "code": "from langchain.vectorstores import Chroma\nstore = Chroma.from_documents(chunks, embeddings)"},
            {"n": 3, "title": "Ask the model with context", "code": "import openai\nreply = openai.ChatCompletion.create(model=\"gpt-3.5-turbo\", messages=msgs)"},
            {"n": 4, "title": "Measure retrieval: hit rate and MRR", "code": None},
        ],
        "demo_guide": [
            {"step": 1, "text": "Run the slide 2 cell and show the five nearest chunks for a query.", "slide": 2},
            {"step": 2, "text": "Run the slide 3 cell, then break the context and show the answer change.", "slide": 3},
            {"step": 3, "text": "Compute hit rate and MRR on the answer key and read the two misses aloud.", "slide": 4},
        ],
        "brief": {"title": "Support-docs question answering", "acceptance": ["Retrieval hit rate at 3 reported on a 20-question answer key", "Every answer cites its passages", "Service answers /health"]},
    },
    "s6-agents": {
        "title": "Sprint 6: agents with tool calling",
        "slides": [
            {"n": 1, "title": "What an agent loop is", "code": None},
            {"n": 2, "title": "A chain with memory", "code": "from langchain.chains import ConversationalRetrievalChain\nchain = ConversationalRetrievalChain.from_llm(llm, retriever)"},
            {"n": 3, "title": "Pick the model", "code": "llm = Anthropic(model=\"claude-2\")"},
            {"n": 4, "title": "Tool calls with JSON arguments", "code": None},
        ],
        "demo_guide": [
            {"step": 1, "text": "Walk the loop on the whiteboard before opening code.", "slide": 1},
            {"step": 2, "text": "Run the slide 2 chain and ask a follow-up question.", "slide": 2},
            {"step": 3, "text": "Swap the model on slide 3 and compare tool-call accuracy.", "slide": 3},
        ],
        "brief": {"title": "Scheduling assistant agent", "acceptance": ["Agent uses at least two tools", "A tool-call accuracy score from an eval set", "Deployed with a health route"]},
    },
    "s2-services": {
        "title": "Sprint 2: Python services for AI",
        "slides": [
            {"n": 1, "title": "A small API with FastAPI", "code": "@app.on_event(\"startup\")\ndef load():\n    app.state.model = load_model()"},
            {"n": 2, "title": "Testing with pytest", "code": None},
            {"n": 3, "title": "Calling a hosted model", "code": "text = openai.Completion.create(model=\"text-davinci-003\", prompt=p)"},
        ],
        "demo_guide": [
            {"step": 1, "text": "Start the service and call it with curl.", "slide": 1},
            {"step": 2, "text": "Write one failing test live, then fix it.", "slide": 2},
            {"step": 3, "text": "Show the hosted-model call and its error handling.", "slide": 3},
        ],
        "brief": {"title": "Document summary service", "acceptance": ["Three routes with tests", "Model call isolated behind one function", "CI passing"]},
    },
}
