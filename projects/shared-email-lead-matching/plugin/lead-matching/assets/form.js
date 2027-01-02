(function () {
  function uuid() {
    if (crypto.randomUUID) return crypto.randomUUID();
    var b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 15) | 64;
    b[8] = (b[8] & 63) | 128;
    var h = Array.from(b, function (x) { return (x + 256).toString(16).slice(1); }).join('');
    return h.replace(/^(.{8})(.{4})(.{4})(.{4})/, '$1-$2-$3-$4-');
  }

  // The ad that brought the visitor first stays, also when they look at other pages before asking.
  var keys = ['utm_source', 'utm_medium', 'utm_campaign'];
  var query = new URLSearchParams(location.search);
  if (query.get('utm_source') && !sessionStorage.getItem('utm_source')) {
    keys.forEach(function (k) { sessionStorage.setItem(k, (query.get(k) || '').slice(0, 100)); });
  }

  document.querySelectorAll('.lm-form').forEach(function (form) {
    // Made here and not by the server: a cached page must not hand every visitor the same id.
    var id = uuid();
    var status = form.querySelector('.lm-status');
    var button = form.querySelector('button');

    function showError(name, text) {
      var input = form.elements[name];
      var box = document.getElementById('lm-' + name + '-error');
      if (!input || !box) return false;
      box.textContent = text;
      input.setAttribute('aria-invalid', text ? 'true' : 'false');
      return true;
    }

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var body = { submission_id: id };
      new FormData(form).forEach(function (value, key) { body[key] = value; });
      keys.forEach(function (k) { body[k] = sessionStorage.getItem(k) || ''; });
      var first = null;
      ['first_name', 'last_name', 'email', 'phone'].forEach(function (name) {
        var missing = !String(body[name] || '').trim();
        showError(name, missing ? 'Please fill this in.' : '');
        if (missing && !first) first = form.elements[name];
      });
      if (first) { first.focus(); return; }
      button.disabled = true;
      status.textContent = 'Sending...';
      fetch(form.dataset.endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, body: j }; }); })
        .then(function (r) {
          if (r.ok) {
            status.textContent = r.body.message;
            status.focus();
            return;
          }
          button.disabled = false;
          var params = (r.body.data && r.body.data.params) || {};
          var details = (r.body.data && r.body.data.details) || {};
          Object.keys(params).forEach(function (name) {
            showError(name, (details[name] && details[name].message) || params[name]);
          });
          var bad = Object.keys(params).map(function (n) { return form.elements[n]; }).filter(Boolean)[0];
          status.textContent = bad ? 'Please check the marked fields.' : r.body.message;
          (bad || status).focus();
        })
        .catch(function () {
          // The same id goes again, so a request that did arrive is not stored twice.
          button.disabled = false;
          status.textContent = 'No answer arrived. Please press the button again.';
          status.focus();
        });
    });
  });
})();
