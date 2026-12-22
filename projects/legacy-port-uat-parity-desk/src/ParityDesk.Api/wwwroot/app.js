(function () {
  var h = React.createElement;
  var cid = localStorage.getItem('pd-client');
  if (!cid) { cid = 'c' + Math.random().toString(36).slice(2, 12); localStorage.setItem('pd-client', cid); }

  function api(path, method, body) {
    return fetch(path, {
      method: method || 'GET',
      headers: { 'x-client': cid, 'content-type': 'application/json' },
      body: body ? JSON.stringify(body) : undefined
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, data: j }; }); });
  }
  var money = function (n) { return n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); };

  function Requirements(p) {
    var st = React.useState({}), draft = st[0], setDraft = st[1];
    var er = React.useState(''), err = er[0], setErr = er[1];
    function add(id) {
      api('/api/requirements/' + id + '/note', 'POST', { text: draft[id] || '' }).then(function (r) {
        if (!r.ok) { setErr(r.data.detail || 'rejected'); return; }
        setErr(''); setDraft(Object.assign({}, draft, (function () { var o = {}; o[id] = ''; return o; })())); p.reload();
      });
    }
    return h('div', null,
      h('p', { className: 'mut' }, 'Rules recovered from the legacy form and its interview notes. Each one has a worked example that becomes an acceptance check. Add a clarification you would take back to the business owner.'),
      p.reqs.map(function (r) {
        return h('div', { className: 'card', key: r.id },
          h('b', null, r.id + ' · ' + r.category), h('div', null, r.statement),
          h('small', null, 'Legacy source: ', h('code', null, r.legacySource)),
          h('div', null, h('small', null, 'Acceptance: ' + r.acceptance)),
          r.notes.map(function (n, i) { return h('div', { className: 'note', key: i }, n); }),
          h('div', { style: { marginTop: '.4rem' } },
            h('input', { 'aria-label': 'Clarification for ' + r.id, placeholder: 'Question or clarification for the owner', value: draft[r.id] || '',
              onChange: function (e) { var o = Object.assign({}, draft); o[r.id] = e.target.value; setDraft(o); } }),
            ' ', h('button', { className: 'ghost', onClick: function () { add(r.id); } }, 'Add note')));
      }),
      err ? h('p', { style: { color: 'var(--bad)' } }, err) : null);
  }

  function Parity(p) {
    var d = p.parity;
    if (!d) return null;
    return h('div', null,
      h('p', { className: 'mut' }, 'The same ten claims run through the legacy Winforms rules and the ported C# endpoint. Any difference in what the claimant is paid is a port defect.'),
      h('div', { className: 'stat' }, d.mismatches === 0
        ? h('span', null, h('span', { className: 'pill match' }, 'parity'), ' all ' + d.total + ' claims match')
        : h('span', null, h('span', { className: 'pill diff' }, d.mismatches + ' differ'), ' of ' + d.total + ' claims')),
      h('table', null,
        h('thead', null, h('tr', null, ['Claim', 'Reduction (legacy)', 'Reduction (port)', 'Recovery (legacy)', 'Recovery (port)', 'Paid (legacy)', 'Paid (port)', 'Likely rule'].map(function (t, i) { return h('th', { key: t, className: i === 0 ? 'l' : '' }, t); }))),
        h('tbody', null, d.rows.map(function (r) {
          return h('tr', { key: r.claim.id, className: r.match ? '' : 'bad' },
            h('td', { className: 'l' }, r.claim.id + ' ' + r.claim.title),
            h('td', null, money(r.legacy.reduction)), h('td', null, money(r.ported.reduction)),
            h('td', null, money(r.legacy.recoup)), h('td', null, money(r.ported.recoup)),
            h('td', null, money(r.legacy.pay)), h('td', null, money(r.ported.pay)),
            h('td', null, r.match ? '' : r.suspects.join(', ')));
        }))));
  }

  function Uat(p) {
    return h('div', null,
      h('p', { className: 'mut' }, 'Each defect groups the failing claims by the rule that explains them, sized by the money at risk. Fixing the rule re-runs all ten claims.'),
      h('div', { className: 'stat' }, p.parity ? (p.parity.mismatches === 0 ? 'Acceptance run: all claims match.' : 'Acceptance run: ' + p.parity.mismatches + ' claims still differ.') : ''),
      p.defects.map(function (d) {
        return h('div', { className: 'card', key: d.id },
          h('b', null, d.id + ' · ' + d.title), ' ',
          h('span', { className: 'pill ' + d.severity }, d.severity), ' ', h('span', { className: 'pill ' + d.status }, d.status),
          h('div', null, h('small', null, d.category + ' · money at risk ' + money(d.exposure) + ' · claims ' + d.cases.join(', '))),
          h('div', null, h('small', null, 'Repro: ' + d.repro)),
          h('div', null, h('small', null, 'Fix: ' + d.fix)),
          h('div', { style: { marginTop: '.4rem' } }, h('button', { className: 'act', disabled: d.status === 'resolved', onClick: function () { p.resolve(d.id); } }, d.status === 'resolved' ? 'Fixed and re-run' : 'Apply fix and re-run')));
      }),
      h('p', null, h('button', { className: 'ghost', onClick: p.reset }, 'Reset the walk-through')),
      h('h3', null, 'Audit trail'),
      p.log.length === 0 ? h('small', null, 'Nothing yet.') : h('ul', null, p.log.map(function (e) { return h('li', { key: e.id }, e.action + (e.rule !== '-' ? ' ' + e.rule : '') + (e.text ? ': ' + e.text : '')); })));
  }

  function SqlObjects() {
    var s = React.useState([]), files = s[0], setFiles = s[1];
    React.useEffect(function () { api('/api/sql').then(function (r) { setFiles(r.data); }); }, []);
    return h('div', null,
      h('p', { className: 'mut' }, 'The same rules on the SQL Server side: tables, a function, stored procedures and a job. These T-SQL files are tested against SQL Server 2022 on every change. This web page does not run them; it keeps its own small in-memory database.'),
      files.map(function (f, i) {
        return h('details', { className: 'card', key: f.file, open: i === 1 },
          h('summary', null, h('b', null, f.kind + ' · ' + f.file)), h('p', null, f.what), h('pre', null, f.text));
      }));
  }

  function SystemMap() {
    var s = React.useState(null), map = s[0], setMap = s[1];
    React.useEffect(function () { api('/api/map').then(function (r) { setMap(r.data); }); }, []);
    if (!map) return h('p', null, 'Loading...');
    function row(cells, tag) { return h('tr', { key: cells[0] }, cells.map(function (c, i) { return h(tag || 'td', { key: i, className: 'l' }, c); })); }
    return h('section', null,
      h('div', { className: 'card' }, h('b', null, 'What the system is for'), h('p', null, map.purpose),
        h('ul', null, map.goals.map(function (g) { return h('li', { key: g }, g); }))),
      h('h3', null, 'Where each rule lives'),
      h('table', null, h('thead', null, row(['Rule', 'Winforms code', 'Ported C# code', 'Database value', 'SQL Server (T-SQL)'], 'th')),
        h('tbody', null, map.rules.map(function (r) { return row([r.rule, r.legacy, r.ported, r.parameter, r.sql]); }))),
      h('h3', null, 'The live app\u2019s own database, read from the running schema'),
      h('table', null, h('thead', null, row(['Table', 'Columns', 'Rows'], 'th')),
        h('tbody', null, map.tables.map(function (t) { return row([t.name, t.columns.join(', '), t.rows]); }))),
      h('p', { className: 'mut' }, 'Questions for the business owner go on the rule itself in step 1, so the answer stays with the rule.'));
  }

  function App() {
    var s = React.useState('map'), tab = s[0], setTab = s[1];
    var a = React.useState([]), reqs = a[0], setReqs = a[1];
    var b = React.useState(null), parity = b[0], setParity = b[1];
    var c = React.useState([]), defects = c[0], setDefects = c[1];
    var l = React.useState([]), log = l[0], setLog = l[1];
    function reload() {
      return Promise.all([api('/api/requirements'), api('/api/parity'), api('/api/defects'), api('/api/log')]).then(function (r) {
        setReqs(r[0].data); setParity(r[1].data); setDefects(r[2].data); setLog(r[3].data);
      });
    }
    React.useEffect(function () { reload(); }, []);
    function resolve(id) { api('/api/defects/' + id + '/resolve', 'POST').then(reload); }
    function reset() { api('/api/reset', 'POST').then(reload); }
    var tabs = [['map', 'Start here: system map'], ['req', '1 Requirements'], ['par', '2 Legacy vs port'], ['uat', '3 UAT triage'], ['sql', '4 SQL Server objects']];
    var p = { reqs: reqs, parity: parity, defects: defects, log: log, reload: reload, resolve: resolve, reset: reset };
    return h('main', null,
      h('h1', null, 'Legacy port parity and UAT desk'),
      h('p', { className: 'lede' }, 'A Winforms benefit calculator on SQL Server is being ported to a C# Web API behind a React screen. Business rules must come across unchanged. This desk shows the three steps that keep them from drifting: write the rules down, prove the port matches the old form, and triage what acceptance testing finds.'),
      h('div', { className: 'try' }, h('b', null, 'Try this (about three minutes)'),
        h('ol', null,
          h('li', null, 'New to the system? Start with the system map: what it is for, where each rule lives in the code, and the database behind it.'),
          h('li', null, 'Read rule R2 in step 1 and add a clarification note.'),
          h('li', null, 'In step 2 find the five claims where the port pays a different amount.'),
          h('li', null, 'In step 3 apply the fix for each defect, high severity first, and watch step 2 reach parity.'),
          h('li', null, 'Step 4 has the T-SQL: tables, function, stored procedures and nightly job.'))),
      h('div', { className: 'tabs', role: 'tablist' }, tabs.map(function (t) {
        return h('button', { key: t[0], className: tab === t[0] ? 'on' : '', onClick: function () { setTab(t[0]); } }, t[1]);
      })),
      tab === 'map' ? h(SystemMap) : tab === 'req' ? h(Requirements, p) : tab === 'par' ? h(Parity, p) : tab === 'sql' ? h(SqlObjects) : h(Uat, p),
      h('footer', null, 'The ported rules are the real C# code. The rule values and audit trail of this live page are in SQLite in memory; the SQL Server objects in step 4 run in the tests. The claims are invented.'));
  }

  ReactDOM.createRoot(document.getElementById('root')).render(h(App));
})();
