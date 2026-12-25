from siblinghunt.suite.runtime import Context, DocId, agent_tool


@agent_tool
def summarize_doc(ctx: Context, doc_id: DocId) -> str:
    doc = ctx.service.docs.get(doc_id)
    return f"{doc.title}: {doc.body}"
