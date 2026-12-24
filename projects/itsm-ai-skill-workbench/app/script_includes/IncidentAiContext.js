var IncidentAiContext = Class.create();
IncidentAiContext.prototype = {
  initialize: function (options) {
    this.options = options || {};
  },

  // GlideRecordSecure applies the caller's read ACLs, so the model never sees more than the user does.
  build: function (number) {
    var inc = new GlideRecordSecure('incident');
    if (!inc.get('number', number)) return null;
    var fields = {};
    var withheld = [];
    var names = ['number', 'short_description', 'description', 'category', 'comments', 'work_notes', 'caller_phone'];
    for (var i = 0; i < names.length; i++) {
      var name = names[i];
      if (!inc[name].canRead()) {
        withheld.push({ field: name, why: 'read ACL' });
        continue;
      }
      var value = inc.getValue(name) || '';
      if (name === 'caller_phone') {
        withheld.push({ field: name, why: 'never needed by the skill' });
        continue;
      }
      if (this.options.redact) value = this._redact(value, name, withheld);
      fields[name] = value;
    }
    return { fields: fields, withheld: withheld };
  },

  _redact: function (text, field, withheld) {
    var rules = [
      [/(password|passcode|pin)(\s*(is|:|=)\s*)\S+/gi, '$1$2[removed]', 'password'],
      [/[\w.+-]+@[\w-]+\.[\w.]+/g, '[email removed]', 'email address'],
      [/\+?\d{3}[ -]\d{3}[ -]\d{4}/g, '[phone removed]', 'phone number'],
    ];
    var out = text;
    for (var i = 0; i < rules.length; i++) {
      var next = out.replace(rules[i][0], rules[i][1]);
      if (next !== out) withheld.push({ field: field, why: rules[i][2] + ' redacted' });
      out = next;
    }
    return out;
  },

  type: 'IncidentAiContext',
};
