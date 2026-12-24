trigger CaseSafetyEscalation on Case (before insert) {
    for (Case c : Trigger.new) {
        if (c.Type == 'Safety') {
            c.Priority = 'High';
            c.IsEscalated = true;
        }
    }
}
