const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
const n = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;
let data, asked = 0;

const title = id => data.brief.rules.find(r => r.id === id)?.title || 'a rule';

function script(row) {
  const p = el('p');
  const s = row.ai.sentence, at = s ? row.text.indexOf(s) : -1;
  if (at < 0) p.textContent = row.text;
  else p.append(row.text.slice(0, at), el('mark', s), row.text.slice(at + s.length));
  return p;
}

function card(row, sure) {
  const wrong = row.ai.verdict !== row.label.verdict;
  const box = el('div', '', wrong ? 'card wrong' : 'card');
  const ai = row.ai.verdict === 'pass' ? 'pass' : `stop (${title(row.ai.rule)})`;
  const key = row.label.verdict === 'pass' ? 'pass' : `stop (${row.label.rules.map(title).join('; ')})`;
  box.append(el('p', `Script ${row.n}`, 'small'), script(row),
    el('p', `AI: ${ai}, ${row.ai.sure} sure. ${row.ai.why}`),
    el('p', `Answer key: ${key}.`),
    el('p', row.ai.sure >= sure ? 'At this limit no person looks.' : 'At this limit a person reads it.', 'small who'));
  box.dataset.sure = row.ai.sure;
  return box;
}

async function setSure() {
  const sure = Number($('sure').value), mine = ++asked;
  const r = await (await fetch(`/api/review?sure=${sure}`)).json();
  if (mine !== asked) return;
  $('sureText').textContent = sure >= data.never ? 'No answer is sure enough: a person reads every script.'
    : sure === 50 ? 'Limit 50: the AI decides all of them alone.' : `Limit ${sure}: the AI decides alone only when it is ${sure} sure or more.`;
  $('read').textContent = `${r.read} of ${r.total}`;
  $('slipped').textContent = r.slipped.length;
  $('stopped').textContent = r.stopped.length;
  $('hours').textContent = `${r.hours_saved} h`;
  $('hoursNote').textContent = `of ${r.hours_all} hours of reading saved`;
  for (const box of document.querySelectorAll('.card'))
    box.querySelector('.who').textContent = Number(box.dataset.sure) >= sure ? 'At this limit no person looks.' : 'At this limit a person reads it.';
}

function show() {
  $('result').hidden = false;
  $('go').disabled = true;
  $('go').title = 'The results are shown below';
  $('reset').disabled = false;
  $('reset').title = '';
}

function reset() {
  endTour();
  $('result').hidden = true;
  $('sure').value = 50;
  setSure();
  for (const d of document.querySelectorAll('details')) d.open = false;
  $('go').disabled = false;
  $('go').title = '';
  $('reset').disabled = true;
  $('reset').title = 'Nothing to reset yet';
  scrollTo(0, 0);
}

const steps = [
  ['verdicts', 'The AI answered every script once. Here is how often it matched the answer key.'],
  ['limit', 'Move the slider. A higher limit means people read more, and fewer of the AI\'s own mistakes get through.'],
  ['scripts', 'Read the ones it got wrong. The marked sentence is the one the AI stopped on.'],
  ['notes', 'Check what a test this small cannot tell you before choosing a limit.'],
];
let step = -1;

function goStep(i) {
  document.querySelector('.lit')?.classList.remove('lit');
  step = i;
  const [id, text] = steps[i];
  $(id).classList.add('lit');
  $(id).scrollIntoView({ block: 'start' });
  $('tourText').textContent = `${i + 1} of ${steps.length}. ${text}`;
  $('tourNext').textContent = i === steps.length - 1 ? 'Finish' : 'Next';
  $('tourBox').hidden = false;
}

function endTour() {
  document.querySelector('.lit')?.classList.remove('lit');
  $('tourBox').hidden = true;
  document.body.style.paddingBottom = '';
}

async function start() {
  data = await (await fetch('/api/case')).json();
  const a = data.alone, s = data.safe, f = data.first;
  $('alone').textContent = `${a.right_alone} of ${a.total} right. ${n(a.slipped.length, 'bad script')} passed and ${n(a.stopped.length, 'good script')} stopped.`;
  $('safe').textContent = `Lowest limit with no bad script going live here: ${s.sure}. A person then reads ${s.read} of ${s.total}.`;
  $('firstRun').textContent = `An earlier set of 60 with more obvious mistakes gave ${f.right_alone} of ${f.total} right. It was replaced by this harder one, so the score depends on how hard the scripts are.`;
  for (const row of data.rows) {
    $('all').append(card(row, 50));
    if (row.ai.verdict !== row.label.verdict) $('wrong').append(card(row, 50));
  }
  const facts = el('ul');
  data.brief.facts.forEach(x => facts.append(el('li', x)));
  $('rules').append(el('p', `${data.brief.product}. ${data.brief.deal}`), el('p', 'Facts a creator may state:'), facts);
  for (const r of data.brief.rules) {
    const p = el('p');
    p.append(el('b', r.title + '. '), r.text);
    $('rules').append(p);
  }
  const ftc = el('a', "the FTC's page on endorsements");
  ftc.href = 'https://www.ftc.gov/business-guidance/resources/ftcs-endorsement-guides-what-people-are-asking';
  const source = el('p', '', 'small');
  source.append(data.brief.jokes + ' The first three rules follow ', ftc,
    '. The limit of two sentences and the rule on other brands are this made-up campaign\'s own.');
  $('rules').append(source);
  $('model').textContent = `Model ${data.models.join(', ')}, one question per script, recorded ${data.recorded}.`;
  $('prompt').textContent = data.prompt;
  $('go').onclick = () => { show(); $('verdicts').scrollIntoView({ block: 'start' }); };
  $('sure').oninput = setSure;
  $('reset').onclick = reset;
  $('tour').onclick = () => { show(); document.body.style.paddingBottom = '45vh'; goStep(0); };
  $('tourNext').onclick = () => step === steps.length - 1 ? endTour() : goStep(step + 1);
  $('tourClose').onclick = endTour;
  await setSure();
  $('go').disabled = false;
}
start();
