// onChange of state: resolving an incident needs a code and notes.
function onChange(control, oldValue, newValue, isLoading) {
  if (isLoading) return;
  var resolving = newValue === 'resolved';
  g_form.setMandatory('close_code', resolving);
  g_form.setMandatory('close_notes', resolving);
}
