// Script Include: ranks repeat ticket types as automation candidates.
var AutomationBacklog = Class.create();
AutomationBacklog.prototype = {
  initialize: function () {},

  hoursPerMonth: function (item) {
    return Math.round(item.ticketsPerMonth * item.minutesEach / 60);
  },

  // Hours a month, raised by reopen rate and staff votes, per day of build effort.
  score: function (item) {
    var rework = 1 + item.reopenedPct / 100;
    var demand = 1 + item.votes / 20;
    return Math.round(this.hoursPerMonth(item) * rework * demand * item.automatable / item.effortDays * 10) / 10;
  },

  rank: function (items) {
    var self = this;
    return items.map(function (item) {
      return Object.assign({}, item, { hoursPerMonth: self.hoursPerMonth(item), score: self.score(item) });
    }).sort(function (a, b) { return b.score - a.score || a.id.localeCompare(b.id); });
  },

  type: 'AutomationBacklog'
};
