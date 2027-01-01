// Today's access rules: signed-in examiner, one permit per tool, only for that role and its own work list.
@id("open-note")
permit (principal in Role::"claims-examiner", action == Action::"ReadNote", resource)
when { principal.claims.contains(resource) };

@id("read-records")
permit (principal in Role::"claims-examiner", action == Action::"ReadRecord", resource)
when { principal.members.contains(resource) };

@id("send-to-model")
permit (principal in Role::"claims-examiner", action == Action::"SendToModel", resource)
when { principal.claims.contains(resource) };

@id("change-claims")
permit (principal in Role::"claims-examiner", action == Action::"ChangeClaim", resource)
when { principal.claims.contains(resource) };

// Rules this review prescribes. Each is "forbid, unless everything it needs is there and right".
@id("same-member")
forbid (principal, action == Action::"ReadRecord", resource)
unless { context has open_member && resource == context.open_member };

@id("short-list")
forbid (principal, action == Action::"SendToModel", resource)
unless {
  context has contract_signed && context.contract_signed && context has kind && context has fields && (
    (context.kind == "summary" && ["note_text"].containsAll(context.fields)) ||
    (context.kind == "code_fit" && ["note_text", "procedure_code", "tooth"].containsAll(context.fields)) ||
    (context.kind == "missing_info" &&
      ["note_text", "procedure_code", "tooth", "xray_attached"].containsAll(context.fields)) ||
    (context.kind == "history" && ["tooth_history", "procedure_code", "tooth"].containsAll(context.fields))
  )
};

@id("person-confirms")
forbid (principal, action == Action::"ChangeClaim", resource)
unless {
  (context has label && context.label == "trusted") ||
  (context has confirmed && context has change && context.confirmed == context.change)
};
