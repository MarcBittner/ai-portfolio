import type { Settings } from "./types";

export const SAMPLE_SETTINGS: Settings = {
  brandTerms: ["quillmere"], shopHost: "shop.quillmere.example",
  articleVisit: 0.12, shopConversion: 2.4, orderValue: 46, speedLift: 3, smallValue: 1600,
  capacity: { dev: 8, content: 10, seo: 4 }, aioUncited: 0.55, aioCited: 0.75, topRates: [0.28, 0.15, 0.1, 0.07, 0.05, 0.04, 0.03, 0.025, 0.02, 0.018],
};

const W = "https://www.quillmere.example", S = "https://shop.quillmere.example";

export const SAMPLE_ROWS = `query,page,clicks,impressions,position,prior_clicks
quillmere,${W}/,96400,212000,1.0,71200
quillmere youtube,${W}/,11200,48000,1.2,6900
quillmere fasting,${W}/,9800,22000,1.1,8100
health education videos,${W}/,40,5400,8.6,44
healthy living channel,${W}/,31,3900,9.1,28
magnesium types,${W}/magnesium-types,5287,165472,5.8,5731
magnesium types,${W}/which-magnesium-is-best,2427,131311,8.4,2785
magnesium types,${W}/magnesium-guide,953,83346,10.6,1032
best form of magnesium,${W}/magnesium-types,3312,109045,6.4,3433
best form of magnesium,${W}/which-magnesium-is-best,3124,118614,6.1,3203
magnesium dosage chart,${W}/magnesium-guide,1839,57959,6.9,1919
what breaks a fast,${W}/fasting-guide,11620,244424,3.4,17230
fasting for beginners,${W}/fasting-guide,12642,296989,3.1,19665
16 8 fasting schedule,${W}/fasting-guide,6807,154341,4.2,9102
does coffee break a fast,${W}/fasting-guide,8995,208815,2.8,14456
vitamin d3 and k2 dosage,${W}/vitamin-d3-k2,4508,165603,6.6,4830
why take k2 with d3,${W}/vitamin-d3-k2,3346,111563,5.9,3253
vitamin d3 k2 ratio,${W}/vitamin-d3-k2,1405,70291,8.1,1496
low carb pancake recipe,${W}/recipes/low-carb-pancakes,1257,123673,9.8,10543
sugar free granola,${W}/recipes/sugar-free-granola,753,71293,10.9,6733
egg wrap recipe,${W}/recipes/egg-wraps,485,56526,11.2,4643
electrolyte powder,${S}/products/electrolyte-powder,1360,79217,8.8,3921
electrolyte powder no sugar,${S}/products/electrolyte-powder,1050,37979,7.1,2465
electrolytes for fasting,${S}/products/electrolyte-powder,713,24168,6.2,1704
berberine supplement,${S}/products/berberine,836,95486,8.6,875
berberine capsules,${S}/products/berberine,751,69133,7.9,790
berberine with ceylon cinnamon,${S}/products/berberine,383,25007,6.8,363
berberine for diabetes,${S}/products/berberine,561,84086,9.4,601
magnesium glycinate powder,${S}/collections/magnesium,1110,62641,7.4,1070
magnesium glycinate supplement,${S}/collections/magnesium,753,56275,8.2,793
vitamin d3 k2 drops,${S}/collections/vitamin-d,474,26858,5.2,513
omega 3 capsules,${S}/collections/omega-3,277,23388,6.1,297
probiotic powder,${S}/collections/probiotics,220,17231,5.6,240
`;

export const SAMPLE_FEATURES = `query,ai_overview,cited
magnesium types,yes,yes
best form of magnesium,yes,no
magnesium dosage chart,yes,no
what breaks a fast,yes,no
fasting for beginners,yes,no
16 8 fasting schedule,no,no
does coffee break a fast,yes,no
vitamin d3 and k2 dosage,yes,no
why take k2 with d3,yes,yes
vitamin d3 k2 ratio,yes,no
berberine for diabetes,yes,no
fatty liver symptoms checklist,yes,no
`;

export const SAMPLE_REQUESTS = `title,from,kind,pages,wording,sells,dev,content,seo,terms
Point the old recipe addresses at the new pages,SEO,restore,${W}/recipes/low-carb-pancakes ${W}/recipes/sugar-free-granola ${W}/recipes/egg-wraps,,no,1.5,0,0.5,
Fix the canonical on electrolyte powder variants,SEO,restore,${S}/products/electrolyte-powder,,no,3,0,0.5,
Merge the three magnesium articles into one,SEO,merge,${W}/magnesium-types ${W}/which-magnesium-is-best ${W}/magnesium-guide,Magnesium types compared: which form does what,no,0.5,4,1,
Rewrite the berberine product page,Shop team,refresh,${S}/products/berberine,Berberine that reverses insulin resistance,yes,0,2.5,0.5,
Medical review box and short answers on the fasting guide,SEO,citation,${W}/fasting-guide,"What breaks a fast, reviewed by a physician",no,1.5,3,0.5,
Sugar-free electrolytes collection page,Shop team,new,${S}/collections/sugar-free-electrolytes,Electrolyte powders with no sugar,yes,1,2,0.5,sugar free electrolytes: 40500 | electrolytes without sugar: 18100 | keto electrolytes: 49500
New article: what breaks a fast,Content team,new,${W}/what-breaks-a-fast,What breaks a fast,no,0,3,0.5,what breaks a fast: 246000
Fatty liver symptom self-check,Content team,new,${W}/fatty-liver-self-check,Signs of fatty liver: a two minute self-check,no,3,4,0.5,fatty liver symptoms checklist: 40500 | fatty liver self assessment: 18100
Refresh the magnesium collection text,Shop team,refresh,${S}/collections/magnesium,Magnesium glycinate powders and capsules,yes,0,1.5,0.5,
Update the vitamin D3 and K2 dosage article,Content team,refresh,${W}/vitamin-d3-k2,Vitamin D3 and K2: how much of each,no,0,2.5,0.5,
New title for the vitamin D collection,Shop team,title,${S}/collections/vitamin-d,Vitamin D3 and K2 drops,yes,0,0,1,
New title for the omega-3 collection,Shop team,title,${S}/collections/omega-3,Omega-3 capsules,yes,0,0,1,
New title for the probiotics collection,Shop team,title,${S}/collections/probiotics,Probiotic powder,yes,0,0,1,
Make shop product pages load faster,Development,speed,${S}/products/electrolyte-powder ${S}/products/berberine,,no,5,0,0,
`;

export const LOUD_REQUEST = `title,from,kind,pages,wording,sells,dev,content,seo
Put the new video series in the home page title,Video team,title,${W}/,Watch the new series on healthy living,no,2,1,1
`;

const series = (change: string, kind: string, forecast: number, before: number[][], after: number[][]) =>
  [...before.map((w) => ["before", w]), ...after.map((w) => ["after", w])]
    .map(([phase, w], i) => [change, kind, forecast, i + 1, phase, ...(w as number[])].join(",")).join("\n");

export const SAMPLE_RESULTS = `change,kind,forecast,week,phase,branded,changed,comparison
${series("New titles on the sleep articles", "title", 1500,
  [[610, 2010, 5020], [640, 2075, 5110], [600, 1985, 5060], [655, 2090, 5150], [630, 2040, 5090], [620, 2015, 5075]],
  [[1480, 2190, 5360], [1890, 2230, 5420], [1710, 2205, 5450], [1560, 2240, 5480]])}
${series("Refresh of the hydration articles", "refresh", 900,
  [[210, 1820, 5030], [220, 1845, 5080], [205, 1800, 5010], [215, 1830, 5060], [212, 1815, 5045], [218, 1850, 5095]],
  [[190, 1690, 4180], [185, 1655, 4090], [195, 1670, 4120], [188, 1660, 4070]])}
${series("Merge of the potassium articles", "merge", 700,
  [[90, 940, 5030], [85, 965, 5080], [95, 920, 5010], [88, 955, 5060], [92, 930, 5045], [90, 960, 5095]],
  [[96, 1140, 5080], [90, 1165, 5120], [99, 1150, 5060], [94, 1175, 5110]])}
`;
