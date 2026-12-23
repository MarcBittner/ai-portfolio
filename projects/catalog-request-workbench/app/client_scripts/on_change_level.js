function onChange(control, oldValue, newValue, isLoading) {
    var privileged = newValue === 'privileged';
    g_form.setVisible('admin_reason', privileged);
    g_form.setMandatory('admin_reason', privileged);
    if (privileged) {
        g_form.showFieldMsg('access_level', 'Privileged access is reviewed every 90 days.', 'info');
    } else {
        g_form.hideFieldMsg('access_level');
        g_form.setValue('admin_reason', '');
    }
}
