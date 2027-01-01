// The first way these rules were written. Kept to show why they were turned round:
// a rule that meets a missing value errors, Cedar skips it, and the call is allowed.
@id("same-member")
forbid (principal, action == Action::"ReadRecord", resource)
when { resource != context.open_member };

@id("short-list")
forbid (principal, action == Action::"SendToModel", resource)
when { !context.contract_signed || (context.kind == "code_fit" && !["note_text", "procedure_code", "tooth"].containsAll(context.fields)) };

@id("person-confirms")
forbid (principal, action == Action::"ChangeClaim", resource)
when { context.label == "outside" && !(context has confirmed && context.confirmed == context.change) };
