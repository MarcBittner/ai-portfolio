from siblinghunt.suite.runtime import Context, FileId, agent_tool


@agent_tool
def extract_table(ctx: Context, file_id: FileId) -> str:
    ctx.require_access(ctx.agent, file_id)
    sheet = ctx.service.files.open(file_id)
    return sheet.body
