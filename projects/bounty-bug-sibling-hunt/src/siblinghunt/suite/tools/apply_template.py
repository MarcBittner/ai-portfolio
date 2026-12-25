from siblinghunt.suite.runtime import Context, TemplateName, agent_tool


@agent_tool
def apply_template(ctx: Context, name: TemplateName) -> str:
    template = ctx.service.templates.get(name)
    return template.body
