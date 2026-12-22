export type Platform = "iOS" | "Android";
export type Capability = "openChapter" | "openPage" | "keepLanguage" | "readingEvents";
export type Build = { platform: Platform; version: string; share: number; can: Capability[] };

/** Invented app builds. `share` is the percent of that platform's readers on the build. */
export const BUILDS: Build[] = [
  { platform: "iOS", version: "4.1", share: 8, can: ["openChapter"] },
  { platform: "iOS", version: "4.3", share: 30, can: ["openChapter", "openPage", "keepLanguage"] },
  { platform: "iOS", version: "4.4", share: 62, can: ["openChapter", "openPage", "keepLanguage", "readingEvents"] },
  { platform: "Android", version: "4.0", share: 17, can: [] },
  { platform: "Android", version: "4.2", share: 18, can: ["openChapter", "openPage"] },
  { platform: "Android", version: "4.5", share: 65, can: ["openChapter", "openPage", "keepLanguage"] },
];

export type Device = { platform: Platform; version: string } | null;
export type PhonePosition = { page: number; readAfterWeb: boolean } | null;
export type Position = { chapter: number; page: number; lang: "en" | "es" };

export type Landing = {
  where: "app" | "web";
  page: number;
  lang: "en" | "es";
  link: string;
  notes: string[];
};

export function findBuild(device: Device): Build | undefined {
  return device ? BUILDS.find((b) => b.platform === device.platform && b.version === device.version) : undefined;
}

/** Where "Continue on phone" lands, using only what that app build understands. */
export function resolveHandoff(web: Position, device: Device, phone: PhonePosition): Landing {
  const base = `https://read.example.com/paper-lantern/${web.chapter}`;
  const build = findBuild(device);
  const query = new URLSearchParams();
  if (build?.can.includes("openPage")) query.set("page", String(web.page));
  if (build?.can.includes("keepLanguage")) query.set("lang", web.lang);
  const link = query.size ? `${base}?${query}` : base;

  if (!build || !build.can.includes("openChapter")) {
    const why = build
      ? `${build.platform} ${build.version} does not open reading links, so the reader stays on the web.`
      : "No app installed, so the link opens the web reader.";
    return { where: "web", page: web.page, lang: web.lang, link: `${base}?page=${web.page}&lang=${web.lang}`, notes: [why] };
  }

  const notes: string[] = [];
  let page = web.page;
  if (!build.can.includes("openPage")) {
    page = 1;
    notes.push("This build cannot open a page, so it opens the chapter at page 1. The web shows the page number to jump to.");
  }
  if (phone && phone.readAfterWeb && phone.page !== web.page) {
    page = phone.page;
    notes.push(`The phone was read more recently (page ${phone.page}), so it keeps that place and offers page ${web.page}.`);
  }
  const lang = build.can.includes("keepLanguage") ? web.lang : "en";
  if (lang !== web.lang) notes.push("This build ignores the language choice and shows English.");
  if (!notes.length) notes.push("Opens on the same page in the same language.");
  return { where: "app", page, lang, link, notes };
}
