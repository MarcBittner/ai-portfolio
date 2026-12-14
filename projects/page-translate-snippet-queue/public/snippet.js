(function () {
  var script = document.currentScript;
  var KEY = script.getAttribute("data-key");
  var API = script.src.replace(/\/snippet\.js.*$/, "") + "/api/v1";
  var nodes = [];
  var ids = {};
  var lang = "en";
  var SKIP = { SCRIPT: 1, STYLE: 1, NOSCRIPT: 1, TEXTAREA: 1 };

  function req(path, opts) {
    opts = opts || {};
    opts.headers = Object.assign({ "x-api-key": KEY, "content-type": "application/json" }, opts.headers);
    return fetch(API + path, opts).then(function (r) { return r.json(); });
  }

  function scan() {
    nodes = [];
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) {
      var n = w.currentNode, el = n.parentElement;
      var t = n.nodeValue.replace(/\s+/g, " ").trim();
      if (t.length < 2 || SKIP[el.tagName] || el.closest("[data-no-translate]")) continue;
      var vars = {};
      try { vars = JSON.parse(el.getAttribute("data-vars") || "{}"); } catch (e) {}
      var src = t;
      Object.keys(vars).forEach(function (k) { src = src.split(String(vars[k])).join("{" + k + "}"); });
      if (!n.__src) n.__src = src;
      nodes.push({ node: n, src: n.__src, vars: vars });
    }
  }

  function collect() {
    scan();
    var seen = {}, list = [];
    nodes.forEach(function (x) { if (!seen[x.src]) { seen[x.src] = 1; list.push({ text: x.src, page: location.pathname }); } });
    return req("/phrases", { method: "POST", body: JSON.stringify({ phrases: list }) }).then(function (r) {
      ids = r.ids || {};
      return r;
    });
  }

  function fill(text, vars) {
    return text.replace(/\{([a-z_]+)\}/g, function (m, k) { return vars[k] != null ? vars[k] : m; });
  }

  function setLanguage(next) {
    lang = next;
    scan();
    var done = next === "en" ? Promise.resolve({ translations: {} }) : req("/translations?lang=" + next);
    return done.then(function (r) {
      var tr = r.translations || {}, hit = 0, miss = 0;
      nodes.forEach(function (x) {
        var id = ids[x.src];
        var text = next === "en" ? x.src : id && tr[id];
        if (text) { if (next !== "en") hit++; } else { miss++; text = x.src; }
        x.node.nodeValue = fill(text, x.vars);
      });
      document.documentElement.lang = next;
      return { lang: next, translated: hit, missing: miss };
    });
  }

  window.Localize = { collect: collect, setLanguage: setLanguage, language: function () { return lang; } };
  collect();
})();
