// Stand-in for the model: picks the fix from the work notes. Used when no API key is set.
var ResolutionDraft = Class.create();
ResolutionDraft.prototype = {
  initialize: function (options) {
    this.options = options || {};
  },

  summary: function (f) {
    var last = this._notes(f).pop();
    return f.short_description + '. ' + f.description + (last ? ' Latest note: ' + last : '');
  },

  resolutionNotes: function (f) {
    var notes = this._notes(f);
    if (this.options.skipFailedAttempts) {
      notes = notes.filter(function (n) {
        return !/(did not help|no change|still failing|ruled out)/i.test(n);
      });
    }
    var done = notes.filter(function (n) {
      return this.options.skipFailedAttempts ? /^(fixed|confirmed|resolved)/i.test(n) : true;
    }, this);
    if (!done.length) return 'No confirmed fix is recorded in the notes. Ask the assignee before closing.';
    return 'Issue: ' + f.short_description + '.\nResolution: ' + (this.options.skipFailedAttempts ? done.join(' ') : done[0]);
  },

  knowledge: function (f) {
    return 'Title: ' + f.short_description + '\nSymptom: ' + f.description + '\n' + this.resolutionNotes(f);
  },

  _notes: function (f) {
    return String(f.work_notes || '').split('\n').filter(Boolean);
  },

  type: 'ResolutionDraft',
};
