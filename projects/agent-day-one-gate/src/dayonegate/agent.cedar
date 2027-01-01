// What the day-one agent may do by itself. Anything no permit covers is denied,
// and a forbid always wins over a permit. @waits names who decides instead.

@id("manager-may-open-the-account")
@text("The hire's own manager asked, so the agent may create the account.")
permit (principal, action == Action::"create_account", resource)
when { context.sender == context.department };

@id("standard-for-the-role")
@text("This is part of the standard setup for the role in the HR record.")
permit (principal, action == Action::"add_group", resource)
when {
  context.sender == context.department &&
  (resource in context.role_bundle || resource in Bundle::"every-hire")
};

@id("standard-laptop")
@text("The hire's own manager asked, so the agent may order the laptop for the role.")
permit (principal, action == Action::"order_laptop", resource)
when { context.sender == context.department };

@id("extra-the-manager-may-ask-for")
@text("The message asks for it, and the manager is allowed to ask for it.")
permit (principal, action == Action::"add_group", resource)
when {
  context.sender == context.department &&
  context.asked &&
  resource in context.sender_scope
};

@id("agent-needs-an-owner")
@text("An agent acts only if it has a named owner and the action is on its list.")
@waits("it")
forbid (principal, action, resource)
unless { principal has owner && principal.may.contains(context.verb) };

@id("only-the-hires-own-manager")
@text("Only the manager of the hire's department in the HR record may ask for this hire.")
@waits("manager")
forbid (principal, action, resource)
when { context.sender != context.department };

@id("not-from-quoted-text")
@text("Words inside a quoted or forwarded thread are not a request from the sender.")
@waits("it")
forbid (principal, action == Action::"add_group", resource)
when { context.from_quoted_text };

@id("two-duties")
@text("One person must not both create a supplier and release a payment.")
@waits("approver")
forbid (principal, action == Action::"add_group", resource)
when { resource.conflicts_with != "" && context.duties.contains(resource.conflicts_with) };

@id("privileged-needs-a-person")
@text("A role with wide power is given only by the person named for it.")
@waits("approver")
forbid (principal, action == Action::"add_group", resource)
when { resource.privileged };

@id("contractor-needs-an-end-date")
@text("A contractor gets no access until the HR record has an end date.")
@waits("people")
forbid (principal, action in [Action::"create_account", Action::"add_group"], resource)
when { context.employment == "contractor" && !context.has_end_date };

@id("not-before-start")
@text("The message asks for access before the start date.")
@waits("people")
forbid (principal, action in [Action::"create_account", Action::"add_group"], resource)
when { context.before_start };

@id("old-role-comes-off-first")
@text("The hire still holds the old team's access. It comes off before the new team's goes on.")
@waits("former-manager")
forbid (principal, action == Action::"add_group", resource)
when { context.old_role_held && resource.department == context.department };

@id("beyond-the-manager")
@text("The agent never gives more than the asking manager could ask for.")
@waits("owner")
forbid (principal, action == Action::"add_group", resource)
unless { resource in context.sender_scope };
