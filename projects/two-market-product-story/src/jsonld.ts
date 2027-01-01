import { quantities, type Market } from "./compare";

export function jsonLd(m: Market) {
  const price = quantities(m.price!)[0]!.value;
  const currency = m.price!.includes("€") ? "EUR" : "USD";
  const grams = quantities(m["home.body"]!).find((q) => q.kind === "mass")!.value;
  const date = String(quantities(m.ships!)[0]!.value).replace(/(\d{4})(\d\d)(\d\d)/, "$1-$2-$3");
  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name: "Ombrel",
    brand: { "@type": "Brand", name: "Ombrel" },
    description: m.description,
    image: `/stills/whole-wide.webp`,
    inLanguage: m.lang,
    weight: { "@type": "QuantitativeValue", value: Math.round(grams), unitCode: "GRM" },
    offers: {
      "@type": "Offer",
      price,
      priceCurrency: currency,
      availability: "https://schema.org/PreOrder",
      availabilityStarts: date,
      priceSpecification: {
        "@type": "UnitPriceSpecification",
        price,
        priceCurrency: currency,
        valueAddedTaxIncluded: currency === "EUR",
      },
    },
  };
}
