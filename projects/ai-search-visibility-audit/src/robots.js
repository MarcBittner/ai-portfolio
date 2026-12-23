// RFC 9309: a named group replaces "*"; longest matching rule wins; Allow wins a tie.
export function parseRobots(text) {
  const groups = [];
  let group = null;
  let inAgents = false;
  for (const line of String(text).split(/\r?\n/)) {
    const m = line.replace(/#.*/, '').match(/^\s*([A-Za-z-]+)\s*:\s*(.*?)\s*$/);
    if (!m) continue;
    const key = m[1].toLowerCase();
    if (key === 'user-agent') {
      if (!inAgents) groups.push((group = { agents: [], rules: [] }));
      group.agents.push(m[2].toLowerCase());
      inAgents = true;
    } else if ((key === 'allow' || key === 'disallow') && group) {
      inAgents = false;
      if (m[2]) group.rules.push({ allow: key === 'allow', path: m[2] });
    }
  }
  return groups;
}

// Greedy wildcard match without a RegExp, so a pasted rule cannot backtrack for ever.
function matches(rule, path) {
  const anchored = rule.endsWith('$');
  const parts = (anchored ? rule.slice(0, -1) : rule).split('*');
  if (!path.startsWith(parts[0])) return false;
  let at = parts[0].length;
  if (parts.length === 1) return !anchored || at === path.length;
  for (const part of parts.slice(1, -1)) {
    const i = path.indexOf(part, at);
    if (i < 0) return false;
    at = i + part.length;
  }
  const last = parts[parts.length - 1];
  if (anchored) return path.length - last.length >= at && path.endsWith(last);
  return path.indexOf(last, at) >= 0;
}

export function access(groups, agent, path) {
  const name = agent.toLowerCase();
  let mine = groups.filter((g) => g.agents.includes(name));
  if (!mine.length) mine = groups.filter((g) => g.agents.includes('*'));
  let best = null;
  for (const rule of mine.flatMap((g) => g.rules)) {
    if (!matches(rule.path, path)) continue;
    if (!best || rule.path.length > best.path.length || (rule.path.length === best.path.length && rule.allow)) best = rule;
  }
  return { allowed: !best || best.allow, rule: best ? `${best.allow ? 'Allow' : 'Disallow'}: ${best.path}` : null };
}
