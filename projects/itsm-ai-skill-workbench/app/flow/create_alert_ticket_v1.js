// Flow action script step, first version: posts on every attempt.
(function execute(inputs, outputs) {
  var response = rest.post('/alerts', { incident: inputs.number });
  outputs.remote_id = response.id;
})(inputs, outputs);
