from siblinghunt.suite.runtime import Context, Item, ThreadId, agent_tool


def load_thread(ctx: Context, item_id: str) -> Item:
    return ctx.service.mail.thread(item_id)


@agent_tool
def forward_thread(ctx: Context, thread_id: ThreadId, to: str) -> str:
    thread = load_thread(ctx, thread_id)
    return ctx.send(to, f"Fwd: {thread.title}\n{thread.body}")
