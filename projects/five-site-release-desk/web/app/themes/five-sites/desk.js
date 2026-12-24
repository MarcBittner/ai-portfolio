const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
	const node = document.createElement(tag);
	if (text !== undefined) node.textContent = text;
	if (cls) node.className = cls;
	return node;
};
let change = null;
let report = null;

async function api(path, body) {
	const url = deskApi.root + path;
	const response = await fetch(url, body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
	if (!response.ok) throw new Error('The desk did not answer (' + response.status + '). Try again.');
	return response.json();
}

function fail(error) {
	$('result').hidden = false;
	$('verdict').textContent = error.message;
}

function preview() {
	const site = report.sites.find((s) => s.slug === $('site').value);
	const css = 'body{font:14px system-ui;margin:12px}img{max-width:100%}input{display:block;max-width:100%;margin-bottom:8px}.button{display:inline-block;background:#1f4e79;color:#fff;padding:6px 12px;border-radius:4px;text-decoration:none}';
	$('preview').srcdoc = '<style>' + css + '</style>' + (site.preview || '<p>Nothing rendered.</p>');
}

function show() {
	$('result').hidden = false;
	$('verdict').textContent = report.failed
		? 'Blocked: ' + report.failed + ' of 5 sites fail a check.'
		: 'All four checks pass on all five sites.';
	$('verdict').className = 'verdict ' + (report.failed ? 'fail' : 'pass');

	const head = el('tr');
	head.append(el('th', 'Site'), ...Object.values(report.labels).map((label) => el('th', label)));
	$('table').replaceChildren(head, ...report.sites.map((site) => {
		const row = el('tr');
		row.append(el('th', site.name), ...Object.keys(report.labels).map((key) => {
			const problems = site.results[key];
			const cell = el('td');
			if (!problems.length) {
				cell.append(el('span', 'Pass', 'pass'));
				return cell;
			}
			const list = el('ul', undefined, 'fail');
			list.append(...problems.map((p) => el('li', p)));
			cell.append(el('strong', 'Fail', 'fail'), list);
			return cell;
		}));
		return row;
	}));

	$('fixnote').textContent = report.fixed ? 'Fix applied: ' + report.fix : '';
	$('diff').replaceChildren(...report.diff.map((d) => {
		const box = el('div', undefined, 'cols');
		for (const [title, code] of [['In production: ' + d.file, d.before], [(report.fixed ? 'Fixed: ' : 'Proposed: ') + d.file, d.after]]) {
			const col = el('div');
			col.append(el('p', title, 'mute'), el('pre', code));
			box.append(col);
		}
		return box;
	}));

	const picked = $('site').value;
	$('site').replaceChildren(...report.sites.map((s) => new Option(s.name, s.slug)));
	const firstBroken = report.sites.find((s) => Object.values(s.results).some((p) => p.length));
	$('site').value = picked || (firstBroken || report.sites[0]).slug;
	preview();

	$('fix').disabled = report.fixed || !report.failed;
	$('release').disabled = report.failed > 0;
}

async function check(fixed) {
	$('released').hidden = true;
	$('release').disabled = true;
	$('run').disabled = true;
	$('verdict').textContent = 'Testing…';
	$('result').hidden = false;
	const asked = change;
	try {
		const answer = await api('/check', { change: asked, fixed });
		if (asked !== change) return;
		report = answer;
		show();
	} catch (error) {
		fail(error);
	} finally {
		$('run').disabled = false;
	}
}

async function release() {
	try {
		const plan = await api('/release', { change, fixed: report.fixed });
		if (!plan.released) return fail(new Error(plan.reason));
		$('steps').replaceChildren(...plan.steps.map((s) => el('li', s)));
		const head = el('tr');
		head.append(el('th', 'Site'), el('th', 'Pages'));
		$('purge').replaceChildren(head, ...plan.purge.map((p) => {
			const row = el('tr');
			row.append(el('th', p.site), el('td', p.urls.join('  ') || 'none'));
			return row;
		}));
		$('released').hidden = false;
	} catch (error) {
		fail(error);
	}
}

api('/changes').then((changes) => {
	$('changes').replaceChildren(...changes.map((c) => {
		const button = el('button');
		button.type = 'button';
		button.setAttribute('aria-pressed', 'false');
		button.append(el('small', c.team), el('strong', c.title), el('small', c.summary));
		button.onclick = () => {
			change = c.id;
			report = null;
			for (const other of $('changes').children) other.setAttribute('aria-pressed', String(other === button));
			$('run').disabled = false;
			$('fix').disabled = $('release').disabled = true;
			$('result').hidden = $('released').hidden = true;
			$('site').replaceChildren();
		};
		return button;
	}));
}).catch(fail);

$('run').onclick = () => check(false);
$('fix').onclick = () => check(true);
$('release').onclick = release;
$('site').onchange = preview;
