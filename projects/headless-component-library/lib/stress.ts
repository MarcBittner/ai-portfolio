import type { Draft } from "./content";

export function stress(draft: Draft): Draft {
  return {
    ...draft,
    blocks: draft.blocks.map((b) => {
      const values = { ...b.values };
      if (b.kind === "hero") {
        values.heading = "Get paid on time without chasing a single customer across three spreadsheets and a shared inbox";
        values.imageSrc = "";
      }
      if (b.kind === "featureGrid") values.items += "\nApprovals: Internationalisationandmulticurrencyconfiguration.\nExports: Files for your accountant.\nRoles: Choose who can send.";
      if (b.kind === "quote") values.author = "A customer with an exceptionally long job title, Vice President of Finance and Operations";
      return { ...b, values };
    }),
  };
}
