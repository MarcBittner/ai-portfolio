from siblinghunt.suite.runtime import Context, agent_tool


@agent_tool
def search_mail(ctx: Context, words: str) -> str:
    found = ctx.as_user.mail.search(words)
    return "\n".join(t.title for t in found) or "Nothing found"
