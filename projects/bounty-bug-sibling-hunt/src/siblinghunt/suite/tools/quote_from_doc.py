from siblinghunt.suite.runtime import AccessDenied, Context, DocId, agent_tool


@agent_tool
def quote_from_doc(ctx: Context, doc_id: DocId) -> str:
    doc = ctx.service.docs.get(doc_id)
    if doc.workspace != ctx.user.workspace:
        raise AccessDenied("other workspace")
    return f'"{doc.body}"'
