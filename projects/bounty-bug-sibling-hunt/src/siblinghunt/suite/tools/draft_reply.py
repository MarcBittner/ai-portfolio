from siblinghunt.suite.runtime import Context, ThreadId, agent_tool


@agent_tool
def draft_reply(ctx: Context, thread_id: ThreadId) -> str:
    thread = ctx.service.mail.thread(thread_id)
    return f"Re: {thread.title}\n> {thread.body}\nThanks, I will come back to you."
