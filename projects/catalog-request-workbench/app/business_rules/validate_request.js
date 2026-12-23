(function executeRule(current, previous) {
    var problems = new AccessRules().validate(current);
    for (var i = 0; i < problems.length; i++) {
        gs.addErrorMessage(problems[i]);
    }
    if (problems.length) {
        current.setAbortAction(true);
    }
})(current, previous);
