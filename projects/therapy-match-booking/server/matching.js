export const timeOfDay = (hour) => (hour < 12 ? 'morning' : hour < 17 ? 'afternoon' : 'evening');

export function slotsFor(provider, taken, now = new Date()) {
  const slots = [];
  for (const offset of provider.days) {
    const day = new Date(now.getTime() + offset * 86400000);
    const date = day.toLocaleDateString('en-CA', { timeZone: 'America/New_York' });
    for (const hour of provider.hours) {
      const id = `${provider.id}_${date}_${hour}`;
      if (!taken.has(id)) slots.push({ id, date, hour, timeOfDay: timeOfDay(hour) });
    }
  }
  return slots;
}

// Licensing is a filter, never a score: a therapist not licensed in the member's state is not offered.
export function match(providers, { state, concerns, time = 'any', language = 'English' }, taken, now) {
  const licensed = providers.filter((p) => p.states.includes(state));
  const matches = [];
  for (const p of licensed) {
    if (!p.languages.includes(language)) continue;
    const slots = slotsFor(p, taken, now);
    const shared = p.focus.filter((f) => concerns.includes(f));
    const atTime = time === 'any' ? slots : slots.filter((s) => s.timeOfDay === time);
    if (!slots.length || !shared.length) continue;
    const reasons = [`Works with ${shared.join(' and ').toLowerCase()}`];
    if (language !== 'English') reasons.push(`Speaks ${language}`);
    if (time !== 'any') reasons.push(atTime.length ? `Has ${time} times` : `No ${time} times, other times shown`);
    reasons.push(`Earliest opening ${slots[0].date}`);
    matches.push({
      id: p.id, name: p.name, licence: p.licence, reasons,
      slots: (atTime.length ? atTime : slots).slice(0, 4),
      score: shared.length * 10 + (atTime.length ? 5 : 0) - p.days[0],
    });
  }
  matches.sort((a, b) => b.score - a.score || a.name.localeCompare(b.name));
  return { matches, notLicensed: providers.length - licensed.length };
}
