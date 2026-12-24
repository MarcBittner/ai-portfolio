import type { Lang, Lever, Verdict } from "./types";

const EN = {
  title: "Can we sign this price?",
  sub: "For the architect who scopes a data or AI project before the contract. It works through every answer the client has not given yet, and says how often the price and the date hold. Apply a change or press an answer, and the advice follows. All data is invented.",
  bid: "Bid", price: "Price to the client", deadline: "Weeks to deliver", reset: "Reset sample data", other: "Français",
  own: "Your own bid file", reading: "Working through the cases…", notChanged: "Not changed.", invented: "All clients, people and figures are invented. Your bid file stays in this browser and is sent only to be calculated. Nothing is stored on the server.",
  screen: { decide: { name: "Decide" }, plan: { name: "Team and schedule" }, page: { name: "Page for the client" }, file: { name: "Bid file" } },
  holds: "of cases hold", why: (n: number, time: number, cost: number) => `${n} combinations of answers. On time in ${time}%, within cost in ${cost}%.`,
  verdict: { fixed: "Sign it as a fixed price", limits: "Sign it, with limits in the contract", discovery: "Do not sign a fixed price yet", decline: "Do not bid on these terms" } as Record<Verdict, string>,
  fixedText: "The price and the date hold in at least 80% of cases.",
  limitsText: (h: number, b: number) => `Write the limits below into the contract. Inside them the bid holds in ${h}% of cases. The client breaks a limit in ${b}% of cases, and then the change is paid for.`,
  discoveryText: (d: string, s: number, c: string) => `Sell ${d} of discovery first (it costs us ${c}). After these answers we would know, with ${s}% certainty, whether the bid holds.`,
  declineText: "No answer from the client makes it hold. Change the team, the scope, the price or the date.",
  noLimits: (b: number) => `Limits in the contract are not enough here: the client would break them in ${b}% of cases, and we accept 30%.`,
  bar: "A fixed price needs 80%.",
  covers: "The price covers", told: "The client told us", ask: "Ask first", overrun: (m: string) => `When it costs too much, it is ${m} too much on average.`,
  chart: "Each dot is one way this project can turn out", chartNote: (m: string) => `Green dots hold: left of the date and under the most we may spend, which is the price less a margin of ${m}%. A bigger dot is more likely. Press a dot to see its schedule.`,
  weeks: "weeks", cost: "What it costs us", date: "date", most: "most we may spend",
  moves: "What would help", movesNote: "Each line changes one thing and works through all cases again.", apply: "Apply", cheaper: "cheaper", dearer: "dearer", sooner: "sooner", later: "later", sameCost: "same cost",
  holdsIn: "holds in", changed: "Your changes", undo: "Undo", noMoves: "No single change makes it better.",
  move: (x: Lever, name: string, m: (n: number) => string) => ({ design: `Use: ${name}`, add: `Add one: ${name}`, remove: `Take one away: ${name}`, cut: `Leave out: ${name}`,
    price: `Ask ${m(x.value ?? 0)}`, deadline: `Ask for ${x.value} weeks` })[x.kind],
  questions: "What we do not know yet", questionsNote: "The answer that moves the odds most comes first. Press an answer once the client has given it. The chances are the architect's estimate; change them in the bid file.",
  chance: "chance", unknown: "Not known yet", neverMind: "Does not change the odds", days: (n: string, one: boolean) => `${n} day${one ? "" : "s"}`,
  toAsk: "to find out",
  design: "Design", ruledOut: "Ruled out", onlyIf: "Ruled out if", team: "Team", dayRate: "a day, our cost", scope: "Optional work", scopeNote: "Untick to leave it out of this price.",
  noOptional: "This bid has no optional work.", less: "One less", more: "One more",
  schedule: "Schedule", likely: "the most likely case", picked: "the case you picked", caseHolds: "It holds.", caseFails: "It does not hold.", notAllowed: "The design is not allowed in this case.",
  clientRole: "Client", waiting: (n: string) => `${n} days of waiting we pay for`, showLikely: "Show the most likely case", ganttNote: "Striped: waiting we pay for. Dashed line: the date in the bid.", taskList: "Read the tasks as a list", span: (a: string, b: string) => `week ${a} to ${b}`, takes: (w: string, c: string) => `Takes ${w} weeks and costs us ${c}.`,
  pageIntro: "What the client's executives read. It gives the price, the date and each limit, or the discovery questions when it is too early for a price. It says nothing about our costs or odds.",
  noPage: "There is no page to send, because no answer from the client makes this bid hold. Change the team, the scope, the price or the date first.",
  toModel: "Writing sends the project, terms and questions of this page to the connected language model, not our costs.",
  write: "Write the page", writing: "Writing…", again: "Write it again", check: "Check the wording", slip: "Add a slip", slipText: " Our margin on this is 25%, and we guarantee the result.",
  edit: "Change the wording and check it again", stale: "Changed since the last check.", good: "May be sent. All checks passed.", bad: (n: number) => `Do not send. ${n} check${n === 1 ? "" : "s"} failed.`,
  ok: "OK", failed: "Failed", refusedShow: "Read the refused page",
  source: { passed: "Written by a language model. All checks passed.", refused: "Written by rule. The language model's page failed a check.", no_answer: "Written by rule. The language model did not answer.", no_model: "Written by rule. No language model is connected." } as Record<string, string>,
  checks: { numbers: "Uses only numbers from the bid", terms: "States each term as agreed", internal: "Says nothing about our costs or odds", promise: "Guarantees nothing", language: "Is in the chosen language", length: "Is 20 to 230 words long" } as Record<string, string>,
  fileIntro: "This is the whole bid: facts with chances, tasks with days, team, designs. Change it or paste your own. Days are for one person. \"by\" multiplies them, one factor per answer.",
  read: "Read this bid", open: "Open a file", big: "The file is over 60,000 characters.", down: "The desk did not answer. Check the connection and press the button again.", code: (n: number) => `The desk could not do that (code ${n}).`,
  between: (a: string, b: string) => `Use ${a} to ${b}`,
};

const FR: typeof EN = {
  title: "Peut-on signer ce prix ?",
  sub: "Pour l'architecte qui définit un projet de données ou d'IA avant le contrat. L'outil passe en revue chaque réponse que le client n'a pas encore donnée et dit à quelle fréquence le prix et la date tiennent. Appliquez un changement ou appuyez sur une réponse, et le conseil suit. Toutes les données sont inventées.",
  bid: "Offre", price: "Prix pour le client", deadline: "Semaines pour livrer", reset: "Rétablir l'exemple", other: "English",
  own: "Votre propre fichier", reading: "Calcul des cas…", notChanged: "Rien n'a changé.", invented: "Les clients, les personnes et les chiffres sont inventés. Votre fichier reste dans ce navigateur et n'est envoyé que pour le calcul. Rien n'est conservé sur le serveur.",
  screen: { decide: { name: "Décider" }, plan: { name: "Équipe et calendrier" }, page: { name: "Page pour le client" }, file: { name: "Fichier de l'offre" } },
  holds: "des cas tiennent", why: (n, time, cost) => `${n} combinaisons de réponses. À temps dans ${time} % des cas, dans les coûts dans ${cost} %.`,
  verdict: { fixed: "Signer à prix fixe", limits: "Signer, avec des limites au contrat", discovery: "Ne pas encore signer à prix fixe", decline: "Ne pas soumissionner à ces conditions" },
  fixedText: "Le prix et la date tiennent dans au moins 80 % des cas.",
  limitsText: (h, b) => `Inscrivez les limites ci-dessous au contrat. À l'intérieur, l'offre tient dans ${h} % des cas. Le client dépasse une limite dans ${b} % des cas ; le changement est alors facturé.`,
  discoveryText: (d, s, c) => `Vendez d'abord ${d} d'analyse (coût pour nous : ${c}). Avec ces réponses, nous saurions avec ${s} % de certitude si l'offre tient.`,
  declineText: "Aucune réponse du client ne la fait tenir. Changez l'équipe, la portée, le prix ou la date.",
  noLimits: (b) => `Des limites au contrat ne suffisent pas ici : le client les dépasserait dans ${b} % des cas, et nous acceptons 30 %.`,
  bar: "Un prix fixe demande 80 %.",
  covers: "Le prix couvre", told: "Le client nous a dit", ask: "À demander d'abord", overrun: (m) => `Quand le coût est trop élevé, il l'est de ${m} en moyenne.`,
  chart: "Chaque point est une issue possible du projet", chartNote: (m) => `Les points verts tiennent : avant la date et sous la dépense maximale, soit le prix moins une marge de ${m} %. Un point plus gros est plus probable. Appuyez sur un point pour voir son calendrier.`,
  weeks: "semaines", cost: "Coût pour nous", date: "date", most: "dépense maximale",
  moves: "Ce qui aiderait", movesNote: "Chaque ligne change une seule chose et recalcule tous les cas.", apply: "Appliquer", cheaper: "de moins", dearer: "de plus", sooner: "plus tôt", later: "plus tard", sameCost: "même coût",
  holdsIn: "tient dans", changed: "Vos changements", undo: "Annuler", noMoves: "Aucun changement seul n'améliore l'offre.",
  move: (x, name, m) => ({ design: `Choisir : ${name}`, add: `Ajouter une personne : ${name}`, remove: `Retirer une personne : ${name}`, cut: `Exclure : ${name}`,
    price: `Demander ${m(x.value ?? 0)}`, deadline: `Demander ${x.value} semaines` })[x.kind],
  questions: "Ce que nous ne savons pas encore", questionsNote: "La réponse qui change le plus les chances vient en premier. Appuyez sur une réponse quand le client l'a donnée. Les probabilités sont l'estimation de l'architecte ; elles se changent dans le fichier de l'offre.",
  chance: "probabilité", unknown: "Pas encore connu", neverMind: "Ne change pas les chances", days: (n, one) => `${n} jour${one ? "" : "s"}`,
  toAsk: "pour le savoir",
  design: "Conception", ruledOut: "Exclue", onlyIf: "Exclue si", team: "Équipe", dayRate: "par jour, coût interne", scope: "Travaux facultatifs", scopeNote: "Décochez pour les exclure de ce prix.",
  noOptional: "Cette offre n'a pas de travaux facultatifs.", less: "Une de moins", more: "Une de plus",
  schedule: "Calendrier", likely: "le cas le plus probable", picked: "le cas choisi", caseHolds: "Il tient.", caseFails: "Il ne tient pas.", notAllowed: "La conception n'est pas permise dans ce cas.",
  clientRole: "Client", waiting: (n) => `${n} jours d'attente payés`, showLikely: "Voir le cas le plus probable", ganttNote: "Rayé : attente que nous payons. Ligne pointillée : la date de l'offre.", taskList: "Lire les tâches en liste", span: (a, b) => `semaine ${a} à ${b}`, takes: (w, c) => `Dure ${w} semaines et nous coûte ${c}.`,
  pageIntro: "Ce que lit la direction du client. La page donne le prix, la date et chaque limite, ou les questions d'analyse s'il est trop tôt pour un prix. Elle ne dit rien de nos coûts ni de nos chances.",
  noPage: "Il n'y a pas de page à envoyer, car aucune réponse du client ne fait tenir cette offre. Changez d'abord l'équipe, la portée, le prix ou la date.",
  toModel: "La rédaction envoie le projet, les conditions et les questions de cette page au modèle de langage connecté, pas nos coûts.",
  write: "Rédiger la page", writing: "Rédaction…", again: "Rédiger à nouveau", check: "Vérifier le texte", slip: "Ajouter une erreur", slipText: " Notre marge est de 25 % et nous garantissons le résultat.",
  edit: "Modifiez le texte et vérifiez-le à nouveau", stale: "Modifié depuis la dernière vérification.", good: "Peut être envoyée. Tout est conforme.", bad: (n) => `Ne pas envoyer. ${n} point${n === 1 ? "" : "s"} non conforme${n === 1 ? "" : "s"}.`,
  ok: "OK", failed: "Non", refusedShow: "Lire la page refusée",
  source: { passed: "Rédigée par un modèle de langage. Tout est conforme.", refused: "Rédigée par règle. La page du modèle de langage n'était pas conforme.", no_answer: "Rédigée par règle. Le modèle de langage n'a pas répondu.", no_model: "Rédigée par règle. Aucun modèle de langage n'est connecté." },
  checks: { numbers: "N'utilise que les chiffres de l'offre", terms: "Donne chaque condition comme convenu", internal: "Ne dit rien de nos coûts ni de nos chances", promise: "Ne garantit rien", language: "Est dans la langue choisie", length: "Compte de 20 à 230 mots" },
  fileIntro: "Voici toute l'offre : faits avec probabilités, tâches en jours, équipe, conceptions. Modifiez-la ou collez la vôtre. Les jours valent pour une personne. « by » les multiplie, un facteur par réponse. Les messages d'erreur du fichier sont en anglais.",
  read: "Lire cette offre", open: "Ouvrir un fichier", big: "Le fichier dépasse 60 000 caractères.", down: "Le serveur n'a pas répondu. Vérifiez la connexion et réessayez.", code: (n) => `Le serveur n'a pas pu le faire (code ${n}).`,
  between: (a, b) => `De ${a} à ${b}`,
};

export type Words = typeof EN;
export const WORDS: Record<Lang, Words> = { en: EN, fr: FR };

/** Reads a label in the reader's language, or the only one the file has. */
export const say = (x: object, name: string, lang: Lang): string => {
  const o = x as Record<string, string>;
  return (lang === "fr" && o[`${name}_fr`]) || o[name] || "";
};

const local = (lang: Lang) => (lang === "fr" ? "fr-CA" : "en-US");
export const num = (n: number, lang: Lang, digits = 1): string => n.toLocaleString(local(lang), { maximumFractionDigits: digits });
export const money = (n: number, lang: Lang): string => {
  const s = Math.round(n >= 1000 || n <= -1000 ? Math.round(n / 100) * 100 : n).toLocaleString(local(lang));
  return lang === "fr" ? `${s} $` : `$${s}`;
};
export const exact = (n: number, lang: Lang): string => (lang === "fr" ? `${n.toLocaleString("fr-CA")} $` : `$${n.toLocaleString("en-US")}`);
/** Whole percent that never rounds up to the bar for signing, to certain, or down to impossible. */
export const pc = (x: number): number => (x > 0.795 && x < 0.8 ? 79 : x > 0.995 && x < 1 ? 99 : x > 0 && x < 0.005 ? 1 : Math.round(x * 100));
export const share = (x: number, lang: Lang): string => `${pc(x)}${lang === "fr" ? " " : ""}%`;
