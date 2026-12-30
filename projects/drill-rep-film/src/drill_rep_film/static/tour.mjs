const STEPS = [
  ['drills', 'A coach writes each drill once: its outcomes and the checkpoints to watch. Pick volleyball or basketball.'],
  ['film-card', 'Set the phone down and record a set, or choose a video. No video at hand: press Load sample film.'],
  ['film-card', 'The phone looks for bursts of movement and marks a rep at each one. Scrub the film to add a rep it missed, or remove one that is not a rep.'],
  ['film-card', 'For each rep, tap the outcome and any checkpoint that was missed. With the sample film, Fill sample scores does it for you.'],
  ['finish-card', 'Finish the set to get the score and the one thing to work on. Tick No signal first to see it wait on the phone and send later, once.'],
  ['coach-card', 'What the coach sees: your sets above the made-up samples. The video never leaves the phone.'],
];

export function startTour() {
  const card = document.getElementById('tour-card');
  let at = 0;
  const clear = () => document.querySelectorAll('.toured').forEach((n) => n.classList.remove('toured'));
  const end = () => { clear(); card.hidden = true; };
  const render = () => {
    clear();
    const [id, text] = STEPS[at];
    const target = document.getElementById(id);
    target.classList.add('toured');
    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    card.hidden = false;
    document.getElementById('tour-step').textContent = `Step ${at + 1} of ${STEPS.length}`;
    document.getElementById('tour-text').textContent = text;
    document.getElementById('tour-back').disabled = at === 0;
    document.getElementById('tour-next').textContent = at === STEPS.length - 1 ? 'Done' : 'Next';
  };
  document.getElementById('tour-next').onclick = () => { if (at === STEPS.length - 1) return end(); at += 1; render(); };
  document.getElementById('tour-back').onclick = () => { at -= 1; render(); };
  document.getElementById('tour-end').onclick = end;
  render();
}
