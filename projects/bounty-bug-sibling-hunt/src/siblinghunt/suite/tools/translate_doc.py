from siblinghunt.suite.runtime import Context, DocId, agent_tool


@agent_tool
def translate_doc(ctx: Context, doc_id: DocId, language: str) -> str:
    doc = ctx.service.docs.get(doc_id)
    return f"[{language}] {doc.body}"
