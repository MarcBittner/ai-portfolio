(function () {
  var d = document.getElementById('draft');
  if (d) d.addEventListener('click', function () {
    d.disabled = true; d.textContent = 'Asking...';
    fetch('/api/draft?finding=' + encodeURIComponent(d.dataset.finding)).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function (n) {
      document.getElementById('narr-text').textContent = n.Text;
      document.getElementById('narr-label').textContent = 'Source: ' + n.Source + '. ' + n.Label + (n.Note ? ' ' + n.Note : '');
      document.getElementById('narration').hidden = false;
    }).catch(function (e) {
      document.getElementById('narr-text').textContent = 'The request failed (' + e.message + ').';
      document.getElementById('narration').hidden = false;
    }).then(function () { d.disabled = false; d.textContent = 'Draft again'; });
  });
  document.querySelectorAll('.chip').forEach(function (c) {
    c.addEventListener('click', function () { document.getElementById('text').value = c.dataset.text; });
  });
  var f = document.getElementById('reqform');
  if (f) f.addEventListener('submit', function () {
    var b = document.getElementById('submit'); b.textContent = 'Reading...'; setTimeout(function () { b.disabled = true; }, 0);
  });
})();
