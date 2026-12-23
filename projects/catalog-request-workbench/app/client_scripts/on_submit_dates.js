function onSubmit() {
    var end = g_form.getValue('end_date');
    if (!end || end <= new Date().toISOString().slice(0, 10)) {
        g_form.addErrorMessage('Choose an end date after today.');
        return false;
    }
    if (g_form.getValue('access_level') === 'privileged' && !g_form.getValue('admin_reason')) {
        g_form.addErrorMessage('Say which administrator tasks need privileged access.');
        return false;
    }
    return true;
}
