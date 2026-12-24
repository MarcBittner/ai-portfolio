// Look up by correlation id first, so a retry after a lost reply does not create a second ticket.
(function execute(inputs, outputs) {
  var found = rest.get('/alerts?correlation_id=' + inputs.number);
  var response = found || rest.post('/alerts', { incident: inputs.number, correlation_id: inputs.number });
  outputs.remote_id = response.id;
})(inputs, outputs);
