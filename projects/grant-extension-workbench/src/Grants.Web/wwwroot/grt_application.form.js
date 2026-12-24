// Form script for the grt_application main form. It only warns early; the plug-in enforces.
var Grants = window.Grants || {};
Grants.onAmountChange = function (executionContext, ceiling) {
  var formContext = executionContext.getFormContext();
  var requested = formContext.getAttribute("grt_requestedamount").getValue();
  var match = formContext.getAttribute("grt_matchamount").getValue();
  var amount = formContext.getControl("grt_requestedamount");
  var share = formContext.getControl("grt_matchamount");
  amount.clearNotification("ceiling");
  share.clearNotification("match");
  if (requested > ceiling) amount.setNotification("Above the " + ceiling.toLocaleString("en-US") + " award ceiling.", "ceiling");
  if (requested > 0 && match < requested * 0.2) share.setNotification("Match must be at least 20% of the request.", "match");
};
window.Grants = Grants;
