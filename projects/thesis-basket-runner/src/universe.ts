export interface Company { sym: string; name: string; theme: string; priceCents: number; does: string }

const c = (sym: string, name: string, theme: string, priceCents: number, does: string): Company =>
  ({ sym, name, theme, priceCents, does });

// Every company and price here is invented.
export const UNIVERSE: Company[] = [
  c("GRDL", "Gridline Transformers", "grid", 8420, "transformers and substations"),
  c("VLTA", "Voltarc Transmission", "grid", 5210, "high-voltage power lines"),
  c("BTRY", "Stackcell Storage", "grid", 3180, "grid battery storage"),
  c("ATMC", "Atomic Harbor", "nuclear", 12750, "small modular reactors"),
  c("URNM", "Redrock Uranium", "nuclear", 4480, "uranium mining"),
  c("FSNB", "Fission Bay Services", "nuclear", 6620, "reactor maintenance"),
  c("WAFR", "Waferfield", "chips", 21340, "chip fabrication"),
  c("LTHO", "Lithon Tools", "chips", 40910, "lithography equipment"),
  c("PKGX", "Packet Silicon", "chips", 9760, "AI accelerator chips"),
  c("CHLL", "Chillworks Thermal", "cooling", 7330, "data-center liquid cooling"),
  c("AQFR", "Aquifer Systems", "cooling", 2890, "water treatment and supply"),
  c("PUMP", "Northpump", "cooling", 4150, "industrial pumps"),
  c("AEGS", "Aegis Ridge", "defense", 15620, "air defense systems"),
  c("DRNE", "Kestrel Drones", "defense", 3870, "military drones"),
  c("ORBT", "Orbital Watch", "defense", 5940, "surveillance satellites"),
  c("LNGV", "Longview Bio", "aging", 11230, "age-related disease drugs"),
  c("CARE", "Hearthside Care", "aging", 4760, "senior living and home care"),
  c("JNTX", "Jointworks Medical", "aging", 8890, "joint replacement implants"),
  c("ARMX", "Armature Robotics", "robotics", 13480, "factory robot arms"),
  c("PICK", "Picklane Automation", "robotics", 6050, "warehouse automation"),
  c("SNSR", "Senseform", "robotics", 2540, "machine vision sensors"),
  c("LOCK", "Lockstep Security", "cyber", 18870, "identity and access security"),
  c("PRMT", "Perimeter Labs", "cyber", 7120, "network threat detection"),
  c("CRYP", "Cipherhold", "cyber", 5530, "encryption and key management"),
  c("PTRO", "Petrolane", "oil", 9340, "oil drilling and refining"),
  c("SHLE", "Shalefront", "oil", 3620, "shale oil production"),
  c("LEAF", "Goldleaf Tobacco", "tobacco", 6810, "cigarettes"),
];

export const BY_SYM = new Map(UNIVERSE.map((x) => [x.sym, x]));

export const THEMES: Record<string, RegExp> = {
  grid: /\b(grid|power|electric\w*|transmission|transformers?|batter(y|ies)|energy demand)\b/i,
  nuclear: /\b(nuclear|reactors?|uranium|fission)\b/i,
  chips: /\b(chips?|semiconductors?|gpus?|silicon|fabs?|compute|ai boom|artificial intelligence)\b/i,
  cooling: /\b(cooling|water|drought|pumps?|thermal)\b/i,
  defense: /\b(defen[cs]e|military|weapons?|drones?|rearm\w*|satellites?|wars?)\b/i,
  aging: /\b(aging|ageing|older|elderly|retire\w*|seniors?|longevity|live longer)\b/i,
  robotics: /\b(robots?|robotics|automation|automat\w+|labou?r shortage|factor(y|ies)|warehouses?)\b/i,
  cyber: /\b(cyber\w*|hack\w*|security|breach\w*|ransomware|encryption|identity theft)\b/i,
  oil: /\b(oil|petroleum|fossil|shale|drilling)\b/i,
  tobacco: /\b(tobacco|cigarettes?|smoking)\b/i,
};
