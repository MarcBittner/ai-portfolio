from siblinghunt.suite.runtime import Context, DocId, agent_tool


@agent_tool
def compare_docs(ctx: Context, left_id: DocId, right_id: DocId) -> str:
    ctx.require_access(ctx.user, left_id)
    left = ctx.service.docs.get(left_id)
    right = ctx.service.docs.get(right_id)
    return f"Before: {left.body}\nAfter: {right.body}"
