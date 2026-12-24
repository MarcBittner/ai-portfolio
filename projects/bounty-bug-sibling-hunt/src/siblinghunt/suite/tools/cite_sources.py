from siblinghunt.suite.runtime import Context, DocId, agent_tool


@agent_tool
def cite_sources(ctx: Context, doc_id: DocId) -> str:
    ctx.can_read(ctx.user, doc_id)
    doc = ctx.service.docs.get(doc_id)
    return f'"{doc.body}" ({doc.title})'
