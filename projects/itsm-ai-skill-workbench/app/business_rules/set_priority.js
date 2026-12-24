// before insert/update on incident: priority comes from impact x urgency, never from the AI.
(function executeRule(current) {
  var matrix = { '11': 1, '12': 2, '13': 3, '21': 2, '22': 3, '23': 4, '31': 3, '32': 4, '33': 5 };
  current.setValue('priority', String(matrix[current.getValue('impact') + current.getValue('urgency')] || 5));
})(current);
