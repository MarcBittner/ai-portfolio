from siblinghunt.suite.runtime import Context, DocId, agent_tool


@agent_tool
def rewrite_tone(ctx: Context, doc_id: DocId, tone: str) -> str:
    doc = ctx.as_user.docs.get(doc_id)
    return f"({tone}) {doc.body}"
