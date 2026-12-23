// Three invented booking platforms, each with its own field names and formats.
export const HARBOR = [
  { restaurant: "Osteria Lume", hood: "West Village", cuisine: "italian", price: "$$$", noise: "quiet", time: "7:00 PM", seats: 2 },
  { restaurant: "Osteria Lume", hood: "West Village", cuisine: "italian", price: "$$$", noise: "quiet", time: "9:15 PM", seats: 4 },
  { restaurant: "Kiku Counter", hood: "East Village", cuisine: "japanese", price: "$$$$", noise: "quiet", time: "8:30 PM", seats: 2 },
  { restaurant: "Masa & Brasa", hood: "Williamsburg", cuisine: "mexican", price: "$$", noise: "lively", time: "8:00 PM", seats: 4 },
  { restaurant: "Night Owl Diner", hood: "Midtown", cuisine: "american", price: "$", noise: "loud", time: "7:30 PM", seats: 6 },
];

export const PERCH = {
  data: [
    { venue_name: "OSTERIA LUME", area: "west village", kind: "Italian", price_level: 3, ambience: "Quiet", slot: "19:00", party_max: 2 },
    { venue_name: "Kiku  Counter", area: "east village", kind: "Japanese", price_level: 4, ambience: "Quiet", slot: "21:45", party_max: 2 },
    { venue_name: "Saffron Yard", area: "West Village", kind: "Indian", price_level: 2, ambience: "Lively", slot: "18:45", party_max: 6 },
    { venue_name: "Petit Marais", area: "SoHo", kind: "French", price_level: 3, ambience: "Quiet", slot: "20:15", party_max: 4 },
    { venue_name: "Masa and Brasa", area: "Williamsburg", kind: "Mexican", price_level: 2, ambience: "Lively", slot: "20:00", party_max: 4 },
  ],
};

export const TABLECAST = [
  "name|neighborhood|food|cost|sound|start|covers",
  "Petit Marais|SoHo|french|3|quiet|2115|2",
  "Saffron Yard|West Village|indian|2|lively|1945|4",
  "The Glasshouse|SoHo|seafood|4|quiet|1930|4",
  "Osteria Lume|West Village|italian|3|quiet|2030|2",
  "Green Door|East Village|vegetarian|2|quiet|1915|2",
  "Green Door|East Village|vegetarian|2|quiet|25:00|2",
].join("\n");

export const EDITORS_LIST = ["osterialume", "kikucounter", "masaandbrasa", "saffronyard", "petitmarais", "theglasshouse", "greendoor"];
