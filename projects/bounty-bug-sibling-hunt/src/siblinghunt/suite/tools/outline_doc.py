from siblinghunt.suite.runtime import AccessDenied, Context, DocId, agent_tool


@agent_tool
def outline_doc(ctx: Context, doc_id: DocId) -> str:
    if not ctx.can_read(ctx.user, doc_id):
        raise AccessDenied("ask the owner for access")
    doc = ctx.service.docs.get(doc_id)
    return f"1. {doc.title}\n2. {doc.body}"
