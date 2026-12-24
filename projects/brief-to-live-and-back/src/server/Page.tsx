import { randomUUID } from "node:crypto";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { cash, monthName } from "../shared/brief";
import type { Outcome, PublicPage } from "./engine";

export interface Typed {
  key: string;
  name: string;
  email: string;
  phone: string;
  optIn: boolean;
  card: string;
}
const blank = (): Typed => ({ key: randomUUID(), name: "Robin Vale", email: "robin.vale@example.com", phone: "", optIn: false, card: "works" });

/** Breaks a title into short lines for the drawn cover. */
export function lines(text: string, width: number, most: number): string[] {
  const out: string[] = [];
  for (const w of text.split(/\s+/).filter(Boolean)) {
    const last = out.at(-1);
    if (last !== undefined && `${last} ${w}`.length <= width) out[out.length - 1] = `${last} ${w}`;
    else out.push(w.length > width ? `${w.slice(0, width - 1)}…` : w);
  }
  return out.length > most ? [...out.slice(0, most - 1), `${out[most - 1]!.slice(0, width - 1)}…`] : out;
}

function Cover({ title }: { title: string }) {
  const t = lines(title, 13, 5);
  return (
    <svg className="cover" viewBox="0 0 420 440" role="img" aria-label={`A drawn stack of cards with the title ${title}`}>
      <g transform="rotate(-13 210 420)"><rect className="c3" x="82" y="52" width="256" height="346" rx="20" /></g>
      <g transform="rotate(9 210 420)"><rect className="c2" x="82" y="48" width="256" height="346" rx="20" /></g>
      <g transform="rotate(-2 210 420)">
        <rect className="c1" x="82" y="44" width="256" height="346" rx="20" />
        <circle className="dot" cx="116" cy="78" r="9" />
        <circle className="dot" cx="304" cy="356" r="9" />
        <text className="title" x="106" y={236 - t.length * 19}>
          {t.map((l, i) => <tspan key={i} x="106" dy={i ? 40 : 0}>{l}</tspan>)}
        </text>
      </g>
    </svg>
  );
}

function Shell({ page, title, children }: { page: PublicPage; title: string; children: ReactNode }) {
  return (
    <html lang="en">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="robots" content="noindex" />
        <title>{title}</title>
        <meta name="description" content={page.copy.lead || page.copy.headline} />
        <link rel="preload" href="/page/serif.woff2" as="font" type="font/woff2" crossOrigin="" />
        <link rel="stylesheet" href="/page/page.css" />
      </head>
      <body className={page.look}>
        <p className="demo">Demo page. Nothing is for sale and nobody is charged. Use an invented name.</p>
        {children}
      </body>
    </html>
  );
}

function Launch({ page, typed, problem }: { page: PublicPage; typed: Typed; problem: string }) {
  const { facts, settings, copy } = page;
  const sells = facts.price !== null;
  const price = sells ? cash(facts.price!, facts.sign) : "";
  const gone = page.left === 0;
  const when = settings.ship ? monthName(settings.ship) : "";
  return (
    <Shell page={page} title={copy.headline || "Untitled"}>
      <main>
        <section className="hero">
          <div className="words">
            <h1>{copy.headline || "Your first line becomes the headline"}</h1>
            {copy.lead && <p className="lead">{copy.lead}</p>}
            <p className="facts">
              {sells ? <><b>{price}</b>{when && <span>Ships in {when}</span>}</> : <b>Not out yet</b>}
              {!!page.bonusLeft && <span className="bonus">{page.bonusLeft.toLocaleString("en-US")} of the first {facts.bonus!.count.toLocaleString("en-US")} left: {facts.bonus!.what}</span>}
            </p>
            <a className="go" href="#order">{gone ? "Sold out" : sells ? "Pre-order" : "Join the list"}</a>
          </div>
          <Cover title={facts.name || "Untitled"} />
        </section>
        {copy.points.length > 0 && <ul className="points">{copy.points.map((p, i) => <li key={i}>{p}</li>)}</ul>}
        <section className="order" id="order">
          <h2>{gone ? "Every one is taken" : sells ? "Get yours" : "Hear about it first"}</h2>
          {gone ? <p>All {settings.units!.toLocaleString("en-US")} are ordered.</p> : (
            <form method="post" action={`/p/${page.slug}`}>
              <input type="hidden" name="key" value={typed.key} />
              {problem && <p className="problem" role="alert">{problem}</p>}
              <label>Name<input name="name" defaultValue={typed.name} required maxLength={80} autoComplete="off" /></label>
              <label>Email<input name="email" type="email" defaultValue={typed.email} required maxLength={120} autoComplete="off" /></label>
              {settings.phone === "optional" && (
                <label>Phone <small>Optional. Only used for a text when there is news.</small><input name="phone" type="tel" defaultValue={typed.phone} maxLength={24} autoComplete="off" /></label>
              )}
              {sells && (
                <label>Test card
                  <select name="card" defaultValue={typed.card}>
                    <option value="works">Card that works</option>
                    <option value="declined">Card that is declined</option>
                    <option value="closes">Card that is closed before a refund</option>
                  </select>
                </label>
              )}
              <label className="tick"><input type="checkbox" name="optIn" defaultChecked={typed.optIn} /> Also email me about later projects</label>
              <button>{sells ? `Pre-order for ${price}` : "Join the list"}</button>
              <p className="small">
                {settings.charge === "now" && `Your card is charged ${price} today. If this does not go ahead, you get all of it back.`}
                {settings.charge === "ship" && `Your card is not charged until it ships${when ? ` in ${when}` : ""}. If this does not go ahead, you pay nothing.`}
                {settings.charge === "none" && "One email when there is news."}{" "}
                {sells && page.left !== null && `${page.left.toLocaleString("en-US")} left.`}
              </p>
            </form>
          )}
        </section>
      </main>
      <footer>
        {sells && "The card processor gets your name and email, and keeps its own records. "}The customer list gets your name and email. {settings.phone === "optional" && "Only the customer list gets your phone number. "}The email sender gets your address. The statistics get a code, not your name. If this stops, we erase your details unless you asked to hear more.
      </footer>
    </Shell>
  );
}

function Closed({ page }: { page: PublicPage }) {
  return (
    <Shell page={page} title={`Closed: ${page.copy.headline}`}>
      <main className="message">
        <h1>This one is not happening</h1>
        <p className="lead">{page.note || "We decided not to go ahead with this."}</p>
        <p>{page.settings.charge === "now" ? "If you ordered, we send all your money back and email you." : page.settings.charge === "ship" ? "If you ordered, your card is not charged." : "If you were on the list, we remove you."} We erase your details unless you asked to hear more.{page.settings.charge !== "none" && " The card processor keeps its own records."}</p>
      </main>
    </Shell>
  );
}

const SAID: Record<Outcome, [string, string]> = {
  done: ["You are in", "Your place is taken. The desk shows what each system was sent."],
  waiting: ["Almost there", "The card processor has not confirmed yet. You get an email when it does. You do not have to order again."],
  declined: ["The card was declined", "Nothing was charged and your details were not kept."],
  "sold out": ["Just sold out", "The page stopped taking orders before yours. Your card was not touched."],
  closed: ["This page is closed", "Your card was not touched."],
};
function Said({ page, outcome }: { page: PublicPage; outcome: Outcome }) {
  const [title, text] = SAID[outcome];
  return (
    <Shell page={page} title={title}>
      <main className="message">
        <h1>{title}</h1>
        <p className="lead">{text}</p>
        <p><a className="go" href={`/p/${page.slug}${outcome === "declined" ? "#order" : ""}`}>{outcome === "declined" ? "Try another card" : "Back to the page"}</a></p>
      </main>
    </Shell>
  );
}

const html = (node: ReactNode): string => `<!doctype html>${renderToStaticMarkup(node)}`;
export const launchPage = (page: PublicPage, typed?: Typed, problem = ""): string =>
  html(page.live ? <Launch page={page} typed={typed ?? blank()} problem={problem} /> : <Closed page={page} />);
export const saidPage = (page: PublicPage, outcome: Outcome): string => html(<Said page={page} outcome={outcome} />);
export const isOutcome = (s: string): s is Outcome => Object.hasOwn(SAID, s);
