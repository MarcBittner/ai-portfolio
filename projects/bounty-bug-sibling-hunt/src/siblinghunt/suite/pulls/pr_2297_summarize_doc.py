from siblinghunt.suite.runtime import Context, DocId, agent_tool


@agent_tool
def summarize_doc(ctx: Context, doc_id: DocId) -> str:
    # One shared connection, so repeated summaries skip the per-user session.
    pool = ctx.service.docs
    doc = pool.get(doc_id)
    return f"{doc.title}: {doc.body}"
