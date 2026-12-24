trigger CaseTrigger on Case (before insert) {
    for (Case c : Trigger.new) {
        if (String.isBlank(c.Status)) {
            c.Status = 'New';
        }
    }
}
