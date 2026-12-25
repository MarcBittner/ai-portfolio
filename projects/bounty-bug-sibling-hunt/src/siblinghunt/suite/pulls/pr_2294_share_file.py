from siblinghunt.suite.runtime import AccessDenied, Context, FileId, agent_tool


@agent_tool
def share_file(ctx: Context, file_id: FileId, to: str) -> str:
    if not ctx.can_read(ctx.agent, file_id):
        raise AccessDenied("no access to this file")
    shared = ctx.service.files.open(file_id)
    return ctx.send(to, shared.body)
