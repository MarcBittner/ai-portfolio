import { BASELINE_MAPPING, baselineRecords, serialize } from "./data";
import { ambiguousNewLots, compose, currencyEur, dropPrice, nestPrice, renameOpaque, renameReadable, reshapeTitle, unitKm, Mutation } from "./mutate";
import { FeedId } from "./types";

export interface Scenario { id: string; feed: FeedId; title: string; story: string; text: string }

function build(id: string, feed: FeedId, title: string, story: string, m: Mutation): Scenario {
  const c = m(feed, baselineRecords(feed), BASELINE_MAPPING[feed]);
  return { id, feed, title, story, text: serialize(feed, c.recs) };
}

export function scenarios(): Scenario[] {
  const amb = ambiguousNewLots();
  return [
    build("b-renamed-km", "dealer-b", "Dealer B renames columns and quietly switches to kilometres",
      "The odometer column is now called odometer and holds kilometres. Nothing in the name says so; other feeds list the same cars.",
      compose(renameReadable, unitKm)),
    build("a-nested-price", "auction-house-a", "Auction house A nests the price in an object",
      "hammer_price is gone; the number now sits at sale.amount next to a currency label.", nestPrice),
    build("c-opaque-eur", "venue-c", "Venue C ships opaque column names and prices in euros",
      "Five columns became f1 to f5 and the price is now text like 41.500,00 €.", compose(renameOpaque, currencyEur)),
    build("b-reshape", "dealer-b", "Dealer B merges year, make and model into one description",
      "Four columns collapse into a single text field.", reshapeTitle),
    {
      id: "c-ambiguous", feed: "venue-c", title: "Venue C sends only new lots with two unlabelled price columns",
      story: "Columns reserve and result both hold dollar amounts and no other feed lists these cars, so code cannot tell which one is the sale price. This is where the model is asked.",
      text: serialize("venue-c", amb.recs),
    },
    build("b-no-price", "dealer-b", "Dealer B stops sending a price",
      "The price column disappears. There is nothing to map; the right answer is to stop and escalate.", dropPrice),
  ];
}
