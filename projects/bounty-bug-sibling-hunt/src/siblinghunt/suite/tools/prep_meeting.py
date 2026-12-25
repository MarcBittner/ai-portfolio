from siblinghunt.suite.runtime import Context, EventId, agent_tool


@agent_tool
def prep_meeting(ctx: Context, event_id: EventId) -> str:
    ref = event_id.strip()
    event = ctx.service.calendar.event(ref)
    return f"Prepare for {event.title}: {event.body}"
