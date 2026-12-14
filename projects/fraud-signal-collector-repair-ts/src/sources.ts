export type Version = 1 | 2;

export interface FieldSpec {
  sel: string;
  attr?: string;
  scale?: number;
}
export interface Spec {
  kind: "html" | "json";
  row: string;
  fields: Record<string, FieldSpec>;
}
export type FieldKind = "text" | "url" | "price";

export interface SourceDef {
  id: string;
  name: string;
  what: string;
  format: "html" | "json";
  fieldKinds: Record<string, FieldKind>;
  change: string;
  page: (v: Version) => string;
  v1: Spec;
}

const ADS = [
  ["Alder & Finch Outlet", "Designer handbags, 80% off today", "https://alderfinch-outlet-deals.example/bags"],
  ["Alder & Finch Official", "Free shipping on every order", "https://alderfinch-offers.example/ship"],
  ["Northmark Sale", "Winter coats clearance, last 24 hours", "https://northmark-sale.example/coats"],
  ["Kestrel Footwear Hub", "Limited sneakers, pay on delivery", "https://kestrel-hub.example/sneakers"],
  ["Halden Watches Direct", "Luxury watches from 29 dollars", "https://halden-direct.example/watches"],
];
const SHOPS = [
  ["alderfinch-outlet-deals.example", "Alder & Finch", "39.00"],
  ["northmark-sale.example", "Northmark", "54.50"],
  ["kestrel-hub.example", "Kestrel", "44.00"],
  ["halden-direct.example", "Halden", "29.00"],
  ["finch-and-alder-store.example", "Alder & Finch", "35.90"],
];
const LISTINGS = [
  ["Alder & Finch tote bag, new", "bagsforless_22", "42.00"],
  ["Kestrel Runner sneakers size 9", "outletshoes-us", "48.00"],
  ["Northmark parka, tags on", "coatdepot88", "61.00"],
  ["Halden chronograph watch", "timepiece-direct", "33.50"],
];
const FEED = [
  ["f-101", "Alder & Finch", 410.0, "https://alderfinch.example/p/101"],
  ["f-102", "Northmark", 289.0, "https://northmark.example/p/102"],
  ["f-103", "Kestrel", 175.0, "https://kestrel.example/p/103"],
  ["f-104", "Halden", 620.0, "https://halden.example/p/104"],
];

const esc = (s: string): string => s.replaceAll("&", "&amp;");

function ads(v: Version): string {
  if (v === 1) {
    return `<div class="ad-list">${ADS.map(([a, h, u]) => `<div class="ad-card"><h3 class="advertiser">${esc(a)}</h3><p class="headline">${esc(h)}</p><a class="landing" href="${u}">Shop now</a></div>`).join("")}</div>`;
  }
  return `<main><section class="c-4e1">${ADS.map(([a, h, u]) => `<article class="c-7f3a"><span class="c-0b1">Sponsored</span><span data-r="s">${esc(a)}</span><div class="c-91b">${esc(h)}</div><a class="c-0d2" href="${u}">Shop now</a></article>`).join("")}</section></main>`;
}
function shops(v: Version): string {
  if (v === 1) {
    return `<table class="shops"><tbody>${SHOPS.map(([d, b, p]) => `<tr class="shop-row"><td class="domain">${d}</td><td class="brand">${esc(b)}</td><td class="price">${p}</td></tr>`).join("")}</tbody></table>`;
  }
  return `<ul class="grid">${SHOPS.map(([d, b, p]) => `<li class="g-item"><b data-f="d">${d}</b><i data-f="b">${esc(b)}</i><span data-f="p">USD ${p}</span></li>`).join("")}</ul>`;
}
function listings(v: Version): string {
  if (v === 1) {
    return `<div class="results">${LISTINGS.map(([t, s, p]) => `<div class="item"><h4 class="title">${esc(t)}</h4><span class="seller">${s}</span><span class="price">$${p}</span></div>`).join("")}</div>`;
  }
  return `<div class="results">${LISTINGS.map(([t, s, p]) => `<a class="card" data-seller="${s}" href="/i/${s}"><h4 class="x9">${esc(t)}</h4><span class="p2">$${p}</span></a>`).join("")}</div>`;
}
function feed(v: Version): string {
  return JSON.stringify({ items: FEED.map(([id, brand, p, url]) => ({ id, brand, price: v === 1 ? p : Math.round(Number(p) * 100), url })) });
}

export const SOURCES: SourceDef[] = [
  {
    id: "ad-library",
    name: "Ad library pages",
    what: "Paid ads pointing at look-alike shops",
    format: "html",
    fieldKinds: { advertiser: "text", headline: "text", landing: "url" },
    change: "The ad cards are redesigned: class names become build hashes and a decoy label is added.",
    page: ads,
    v1: { kind: "html", row: ".ad-card", fields: { advertiser: { sel: ".advertiser" }, headline: { sel: ".headline" }, landing: { sel: ".landing", attr: "href" } } },
  },
  {
    id: "clone-shops",
    name: "Cloned brand shops",
    what: "Storefronts copying a brand's look",
    format: "html",
    fieldKinds: { domain: "text", brand: "text", price: "price" },
    change: "A table becomes a grid, and prices gain a currency prefix.",
    page: shops,
    v1: { kind: "html", row: ".shop-row", fields: { domain: { sel: ".domain" }, brand: { sel: ".brand" }, price: { sel: ".price" } } },
  },
  {
    id: "marketplace",
    name: "Counterfeit marketplace listings",
    what: "Marketplace listings of suspect goods",
    format: "html",
    fieldKinds: { title: "text", seller: "text", price: "price" },
    change: "The seller name moves from visible text into a data attribute.",
    page: listings,
    v1: { kind: "html", row: ".item", fields: { title: { sel: ".title" }, seller: { sel: ".seller" }, price: { sel: ".price" } } },
  },
  {
    id: "brand-api",
    name: "Official brand price API",
    what: "A documented JSON feed of genuine prices",
    format: "json",
    fieldKinds: { brand: "text", price: "price", url: "url" },
    change: "The price field silently switches from dollars to cents. Nothing else changes.",
    page: feed,
    v1: { kind: "json", row: "items", fields: { brand: { sel: "brand" }, price: { sel: "price" }, url: { sel: "url" } } },
  },
];

export const sourceById = (id: string): SourceDef | undefined => SOURCES.find((s) => s.id === id);
