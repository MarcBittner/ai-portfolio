export type Offer = {
  id: string;
  title: string;
  store: string;
  description: string;
  price: number;
  cashbackPct: number;
  commissionPct: number;
  category: "running" | "kitchen" | "baby" | "home" | "travel" | "tech";
};

const o = (id: string, category: Offer["category"], title: string, store: string, price: number, cashbackPct: number, description: string): Offer => ({
  id, category, title, store, price, cashbackPct, description, commissionPct: cashbackPct + 3,
});

export const offers: Offer[] = [
  o("r1", "running", "Road running shoes, cushioned", "Stride Supply", 129, 6, "Cushioned trainers for daily road runs and marathon training"),
  o("r2", "running", "Trail trainers, waterproof", "Peak Outfit", 145, 4, "Grippy waterproof shoes for muddy trail runs"),
  o("r3", "running", "Running socks, 5 pack", "Stride Supply", 22, 8, "Breathable socks that stop blisters on long runs"),
  o("r4", "running", "GPS sports watch", "Volt House", 219, 3, "Tracks pace, distance and heart rate while you run"),
  o("r5", "running", "Canvas sneakers", "Common Thread", 55, 5, "Casual canvas shoes for walking around town"),
  o("r6", "running", "Reflective running jacket", "Peak Outfit", 89, 7, "Light wind and rain shell that shows up at night"),
  o("k1", "kitchen", "Insulated travel mug", "Kettle & Co", 28, 5, "Vacuum flask cup that keeps coffee hot for six hours"),
  o("k2", "kitchen", "Drip coffee maker with timer", "Volt House", 74, 4, "Brews a full carafe before you wake up"),
  o("k3", "kitchen", "Coffee mug set, stoneware", "Common Thread", 34, 9, "Four glazed cups for the kitchen table"),
  o("k4", "kitchen", "Electric gooseneck kettle", "Kettle & Co", 62, 5, "Holds water at an exact temperature for pour over coffee"),
  o("k5", "kitchen", "Burr coffee grinder", "Kettle & Co", 98, 4, "Grinds whole beans evenly for better brewing"),
  o("k6", "kitchen", "Lunch box, leakproof", "Little Harbor", 26, 6, "Bento container that keeps food fresh in a bag"),
  o("b1", "baby", "Compact stroller, one hand fold", "Little Harbor", 249, 5, "Lightweight pushchair that folds for cars and planes"),
  o("b2", "baby", "Convertible car seat", "Little Harbor", 189, 3, "Rear and forward facing safety seat for infants and toddlers"),
  o("b3", "baby", "Soft baby carrier", "Little Harbor", 79, 8, "Front and back sling that keeps a newborn close"),
  o("b4", "baby", "Video baby monitor", "Volt House", 139, 4, "Watch and hear your infant sleep from another room"),
  o("b5", "baby", "Bottle warmer", "Kettle & Co", 39, 6, "Warms milk gently for night feeds"),
  o("b6", "baby", "Blackout nursery curtains", "Hearth Home", 44, 7, "Darkens the room so babies nap longer"),
  o("h1", "home", "Three seat sofa, washable cover", "Hearth Home", 799, 2, "Deep couch with removable covers for families and pets"),
  o("h2", "home", "Linen duvet set", "Hearth Home", 119, 8, "Breathable bedding that sleeps cool"),
  o("h3", "home", "Cordless stick vacuum", "Volt House", 229, 4, "Picks up pet hair on floors and stairs"),
  o("h4", "home", "Weighted blanket", "Common Thread", 69, 6, "Heavier throw that helps you sleep"),
  o("h5", "home", "Desk lamp with dimmer", "Hearth Home", 48, 5, "Warm adjustable light for late work"),
  o("h6", "home", "Air purifier, quiet", "Volt House", 159, 4, "Filters dust, pollen and smoke while you sleep"),
  o("t1", "travel", "Carry on suitcase, spinner", "Peak Outfit", 175, 5, "Hard shell cabin luggage with four wheels"),
  o("t2", "travel", "Travel backpack, 35 litre", "Peak Outfit", 110, 6, "Cabin size bag with a laptop sleeve"),
  o("t3", "travel", "Packing cubes set", "Common Thread", 24, 9, "Organisers that keep a suitcase tidy"),
  o("t4", "travel", "Noise cancelling headphones", "Volt House", 279, 3, "Quiet the cabin on long flights"),
  o("t5", "tech", "Wireless earbuds, sweat proof", "Volt House", 89, 4, "Music for workouts and runs, stays in your ears"),
  o("t6", "tech", "Power bank, fast charge", "Volt House", 39, 6, "Charges a phone twice while travelling"),
];

export type Shopper = { id: "guest" | "runner" | "parent"; name: string; affinity: Partial<Record<Offer["category"], number>> };

export const shoppers: Shopper[] = [
  { id: "guest", name: "Guest (no history)", affinity: {} },
  { id: "runner", name: "Riley, buys running gear", affinity: { running: 1 } },
  { id: "parent", name: "Sam, new parent", affinity: { baby: 1 } },
];

/* Words shoppers typed before buying. The meaning index learns word links from these. */
export const searchLog: Array<[string, string]> = [
  ["sneakers", "r1"], ["sneakers", "r5"], ["jogging shoes", "r1"], ["jogging shoes", "r2"], ["jogging", "r6"],
  ["thermos", "k1"], ["thermos", "k1"], ["keep drinks warm", "k1"], ["keep drinks warm", "b5"], ["espresso", "k5"], ["espresso", "k2"],
  ["pushchair", "b1"], ["buggy", "b1"], ["pram", "b1"], ["newborn gear", "b3"], ["newborn gear", "b2"], ["newborn gear", "b4"],
  ["couch", "h1"], ["settee", "h1"], ["hoover", "h3"], ["cant sleep", "h4"], ["cant sleep", "h6"], ["allergies", "h6"],
  ["luggage", "t1"], ["luggage", "t2"], ["flight comfort", "t4"], ["charger", "t6"], ["gym headphones", "t5"],
];

export type Judged = { query: string; shopper: Shopper["id"]; relevant: Record<string, 1 | 2> };

export const judged: Judged[] = [
  { query: "shoes", shopper: "runner", relevant: { r1: 2, r2: 2, r5: 1 } },
  { query: "sneakers", shopper: "runner", relevant: { r1: 2, r2: 2, r5: 1 } },
  { query: "jogging shoes", shopper: "guest", relevant: { r1: 2, r2: 2 } },
  { query: "coffee", shopper: "guest", relevant: { k2: 2, k5: 2, k4: 1, k1: 1, k3: 1 } },
  { query: "thermos", shopper: "guest", relevant: { k1: 2 } },
  { query: "keep coffee hot", shopper: "guest", relevant: { k1: 2, k4: 1 } },
  { query: "pram", shopper: "parent", relevant: { b1: 2 } },
  { query: "newborn gear", shopper: "parent", relevant: { b3: 2, b2: 2, b4: 1, b1: 1 } },
  { query: "seat", shopper: "parent", relevant: { b2: 2, h1: 1 } },
  { query: "monitor sleep", shopper: "parent", relevant: { b4: 2, b6: 1 } },
  { query: "couch", shopper: "guest", relevant: { h1: 2 } },
  { query: "cant sleep", shopper: "guest", relevant: { h4: 2, h6: 1, h2: 1 } },
  { query: "luggage", shopper: "guest", relevant: { t1: 2, t2: 2, t3: 1 } },
  { query: "headphones for running", shopper: "runner", relevant: { t5: 2, t4: 1 } },
  { query: "warm", shopper: "parent", relevant: { b5: 2, h5: 1 } },
  { query: "bag", shopper: "guest", relevant: { t2: 2, t1: 1, k6: 1 } },
];
