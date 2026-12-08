(function () {
  function show(n) {
    document.getElementById('narr-text').textContent = n.Text;
    var label = n.Label + (n.Note ? ' ' + n.Note : '');
    document.getElementById('narr-label').textContent = 'Source: ' + n.Source + '. ' + label;
    document.getElementById('narration').hidden = false;
  }
  function wire(btn, url) {
    if (!btn) return;
    btn.addEventListener('click', function () {
      btn.disabled = true;
      btn.textContent = 'Asking...';
      fetch(url).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      }).then(show).catch(function (e) {
        document.getElementById('narr-text').textContent = 'The explanation request failed (' + e.message + ').';
        document.getElementById('narration').hidden = false;
      }).then(function () {
        btn.disabled = false;
        btn.textContent = 'Ask again';
      });
    });
  }
  var e = document.getElementById('explain');
  if (e) wire(e, '/api/explain?finding=' + encodeURIComponent(e.dataset.finding));
  wire(document.getElementById('cap-explain'), '/api/capacity-advice');
})();
