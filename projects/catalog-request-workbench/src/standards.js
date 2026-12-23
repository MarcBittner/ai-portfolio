const RULES = [
  { id: 'query-in-loop', text: 'Query inside a loop. One database call per row; use an aggregate or one IN query.' },
  { id: 'update-in-rule', text: 'current.update() in a business rule runs the rules again and can loop.', kinds: ['business_rule'] },
  { id: 'hard-coded-id', text: 'Hard-coded sys_id. It differs between instances; use a property or a lookup.' },
  { id: 'client-glide-record', text: 'GlideRecord in a client script blocks the browser; use GlideAjax.', kinds: ['client_script'] },
  { id: 'sleep', text: 'gs.sleep() holds a server thread.' },
];

function queryInLoop(code) {
  const loops = [];
  let depth = 0;
  let pending = false;
  const hits = [];
  const token = /\b(while|for)\s*\(|[{}]|\.(query|get)\s*\(/g;
  code.split('\n').forEach((line, i) => {
    for (const m of line.matchAll(token)) {
      if (m[1]) pending = true;
      else if (m[0] === '{') {
        depth++;
        if (pending) loops.push(depth);
        pending = false;
      } else if (m[0] === '}') {
        if (loops.at(-1) === depth) loops.pop();
        depth--;
      } else if (loops.length && !/g_form/.test(line)) hits.push(i + 1);
    }
  });
  return hits;
}

const lineHits = (code, pattern) =>
  code.split('\n').flatMap((line, i) => (pattern.test(line) ? [i + 1] : []));

export function check(code, kind) {
  const clean = code.replace(/\/\/.*$/gm, '');
  const found = {
    'query-in-loop': queryInLoop(clean),
    'update-in-rule': lineHits(clean, /\bcurrent\.update\s*\(/),
    'hard-coded-id': lineHits(clean, /['"][0-9a-f]{32}['"]/i),
    'client-glide-record': lineHits(clean, /new\s+GlideRecord\b/),
    sleep: lineHits(clean, /\bgs\.sleep\s*\(/),
  };
  return RULES.filter((r) => !r.kinds || r.kinds.includes(kind))
    .flatMap((r) => found[r.id].map((line) => ({ rule: r.id, line, message: r.text })));
}
