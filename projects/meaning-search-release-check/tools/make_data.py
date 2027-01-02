"""Writes the made-up shop: products, past searches, test searches and the needs behind them.

Everything is invented. Run from the project folder: python tools/make_data.py
"""

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "meaningcheck" / "data"
TRUTH = ROOT / "tests" / "truth"

# family: kind, name, sizes, description, words shoppers use, variants (name pattern, properties, extra text)
F = []


def fam(kind, name, sizes, desc, uses, variants):
    F.append((kind, name, sizes.split("|"), desc, uses.split("|"), variants))


def v(pattern="{}", props="", extra=""):
    return (pattern, props.split(), extra)


fam("coffee", "ground coffee medium roast", "227 g|454 g", "Ground coffee for filter and cafetiere.",
    "coffee|ground coffee|coffee for the morning|filter coffee",
    [v("{}", "caffeine", "Full strength."), v("decaf {}", "decaf", "Caffeine taken out.")])
fam("coffee", "coffee beans dark roast", "500 g|1 kg", "Whole coffee beans for grinding at home.",
    "coffee|coffee beans|strong coffee|beans for espresso",
    [v("{}", "caffeine", "Rich and strong."), v("decaf {}", "decaf", "Rich taste without the caffeine.")])
fam("coffee", "instant coffee granules", "100 g|200 g", "Soluble coffee, just add hot water.",
    "coffee|instant coffee|quick coffee",
    [v("{}", "caffeine"), v("decaf {}", "decaf")])
fam("coffee", "coffee pods", "10 pack|40 pack", "Capsules for pod coffee machines.",
    "coffee|coffee pods|capsules|coffee for the machine",
    [v("{} espresso", "caffeine"), v("{} lungo", "caffeine"), v("decaf {}", "decaf")])
fam("tea", "black tea bags", "40 bags|80 bags", "Blended black tea for a proper cup.",
    "tea|tea bags|breakfast tea|cup of tea",
    [v("{}", "caffeine"), v("decaf {}", "decaf")])
fam("tea", "green tea bags", "20 bags|50 bags", "Light green tea.", "green tea|tea",
    [v("{}", "caffeine"), v("decaf {}", "decaf"), v("{} with lemon", "caffeine")])
fam("infusion", "camomile infusion", "20 bags|40 bags", "Naturally caffeine free flowers for a calm evening drink.",
    "camomile|bedtime drink|cannot sleep|calming tea", [v("{}", "decaf calming")])
fam("infusion", "peppermint infusion", "20 bags|40 bags", "Naturally caffeine free mint leaves, gentle after a meal.",
    "peppermint tea|mint tea|after dinner drink|settle my stomach", [v("{}", "decaf stomach")])
fam("infusion", "honey and lemon infusion", "20 bags|40 bags", "Warming caffeine free drink with honey and lemon.",
    "sore throat|something for a cold|honey and lemon drink|feeling poorly", [v("{}", "decaf throat")])
fam("infusion", "ginger and lemon infusion", "20 bags|40 bags", "Warming caffeine free ginger drink.",
    "ginger tea|feeling sick|something for a cold", [v("{}", "decaf stomach")])
fam("throat", "honey and lemon throat lozenges", "24 pack|36 pack", "Soothing sweets to suck.",
    "sore throat|cough sweets|lozenges|tickly cough", [v("{}", "throat")])
fam("honey", "clear honey", "340 g|720 g", "Runny honey in a jar.", "honey|runny honey|honey for tea", [v("{}")])
fam("honey", "set honey", "340 g", "Thick spreadable honey.", "honey|honey on toast", [v("{}")])
fam("cola", "cola", "330 ml can|1.5 litre bottle|6 cans", "Fizzy cola soft drink.", "cola|fizzy drink|pop",
    [v("{}", "sugar caffeine"), v("diet {}", "sugarfree caffeine", "No sugar."),
     v("zero sugar caffeine free {}", "sugarfree decaf")])
fam("lemonade", "lemonade", "1 litre bottle|2 litre bottle", "Sparkling lemon soft drink.", "lemonade|fizzy drink",
    [v("cloudy {}", "sugar"), v("sugar free {}", "sugarfree")])
fam("squash", "orange squash", "750 ml|1.5 litre", "Fruit cordial to dilute.", "squash|orange squash|cordial",
    [v("{}", "sugar"), v("no added sugar {}", "sugarfree")])
fam("energy", "energy drink", "250 ml can|4 cans", "Fizzy drink with caffeine and taurine.",
    "energy drink|stay awake", [v("{}", "sugar caffeine"), v("sugar free {}", "sugarfree caffeine")])
fam("water", "spring water", "500 ml|2 litre|6 x 2 litre", "Bottled water from a spring.",
    "water|bottled water|drinking water",
    [v("still {}", "still"), v("sparkling {}", "sparkling", "With bubbles.")])
fam("juice", "orange juice", "1 litre|6 x 200 ml", "Pure pressed oranges, not from concentrate.",
    "orange juice|juice|vitamin c drink|breakfast juice",
    [v("smooth {}", "smooth"), v("{} with bits", "bits")])
fam("juice", "apple juice", "1 litre|6 x 200 ml", "Pure pressed apples.", "apple juice|juice", [v("{}")])
fam("juice", "cranberry juice drink", "1 litre", "Sharp red berry drink.", "cranberry juice|juice",
    [v("{}", "sugar"), v("no added sugar {}", "sugarfree")])
fam("beer", "lager", "4 cans|12 bottles", "Crisp golden beer.", "beer|lager|drinks for a party",
    [v("{}", "alcohol"), v("alcohol free {}", "alcoholfree", "Brewed then the alcohol removed.")])
fam("cider", "apple cider", "500 ml bottle|4 cans", "Fermented apple drink.", "cider",
    [v("{}", "alcohol"), v("alcohol free {}", "alcoholfree")])
fam("wine", "red wine", "75 cl bottle", "Fruity red wine.", "wine|red wine",
    [v("{}", "alcohol"), v("alcohol free {}", "alcoholfree")])
fam("milk", "milk", "1 pint|2 pint|4 pint", "Fresh cows milk.", "milk|fresh milk|milk for tea",
    [v("whole {}", "dairy wholefat"), v("semi skimmed {}", "dairy semi"), v("skimmed {}", "dairy skimmed"),
     v("lactose free semi skimmed {}", "lactosefree semi", "For people who avoid lactose.")])
fam("plantmilk", "drink", "1 litre|4 x 1 litre", "Plant based alternative to milk, long life.",
    "dairy free milk|vegan milk|plant milk|milk alternative",
    [v("oat {}", "dairyfree nutfree oat"), v("soya {}", "dairyfree nutfree soya"),
     v("almond {}", "dairyfree nuts almond")])
fam("yogurt", "natural yogurt", "150 g|500 g", "Plain yogurt.", "yogurt|natural yogurt|yoghurt",
    [v("{}", "dairy wholefat"), v("fat free {}", "dairy fatfree"), v("lactose free {}", "lactosefree"),
     v("dairy free soya alternative to {}", "dairyfree")])
fam("butter", "butter", "250 g|500 g", "Churned butter block.", "butter|butter for baking|butter for toast",
    [v("salted {}", "salted dairy"), v("unsalted {}", "unsalted dairy", "No salt added."),
     v("lightly salted spreadable {}", "salted dairy")])
fam("spread", "dairy free spread", "500 g", "Vegetable oil spread for bread.", "margarine|dairy free butter|vegan butter",
    [v("{}", "dairyfree"), v("olive {}", "dairyfree")])
fam("cheese", "cheddar", "220 g|400 g", "Hard cheese from cows milk.", "cheddar|cheese|cheese for sandwiches",
    [v("mild {}", "mild dairy"), v("mature {}", "mature dairy"), v("extra mature {}", "mature dairy"),
     v("lactose free {}", "lactosefree")])
fam("cheese", "mozzarella", "125 g|250 g grated", "Soft stretchy cheese for pizza.", "mozzarella|pizza cheese|cheese",
    [v("{}", "dairy"), v("dairy free alternative to {}", "dairyfree")])
fam("eggs", "eggs", "6 pack|12 pack", "Large eggs.", "eggs|eggs for breakfast|baking",
    [v("free range {}", "freerange"), v("barn {}", "barn")])
fam("bread", "sliced bread", "400 g|800 g", "Sliced loaf for sandwiches and toast.", "bread|loaf|bread for toast",
    [v("white {}", "white gluten"), v("wholemeal {}", "wholemeal gluten"),
     v("gluten free white {}", "glutenfree white", "Made without wheat."), v("seeded {}", "seeded gluten")])
fam("rolls", "bread rolls", "4 pack|6 pack", "Soft rolls.", "rolls|baps|bread rolls",
    [v("white {}", "white gluten"), v("gluten free {}", "glutenfree")])
fam("pasta", "spaghetti", "500 g|1 kg", "Dried long pasta.", "spaghetti|pasta|quick dinner",
    [v("{}", "gluten"), v("wholewheat {}", "gluten wholemeal"), v("gluten free {}", "glutenfree", "Made from maize and rice.")])
fam("pasta", "penne", "500 g|1 kg", "Dried pasta tubes.", "penne|pasta|quick dinner",
    [v("{}", "gluten"), v("gluten free {}", "glutenfree")])
fam("sauce", "tomato pasta sauce", "350 g|500 g", "Ready made sauce to stir through pasta.",
    "pasta sauce|tomato sauce|quick dinner|dinner for tonight",
    [v("{} with basil", "tomato"), v("{} with no added salt", "tomato lowsalt"),
     v("{} with no added sugar", "tomato sugarfree")])
fam("sauce", "pesto", "190 g", "Green basil sauce for pasta.", "pesto|pasta sauce",
    [v("green {}", "nuts"), v("nut free green {}", "nutfree", "Made with no nuts.")])
fam("readymeal", "ready meal", "400 g", "Chilled meal, ready in minutes.",
    "ready meal|quick dinner|dinner for tonight|microwave meal",
    [v("lasagne {}", "gluten dairy"), v("chicken curry {}", ""), v("vegetable curry {}", "vegan"),
     v("cottage pie {}", "")])
fam("rice", "rice", "500 g|1 kg|2 kg", "Dried rice grains.", "rice|rice for curry",
    [v("basmati {}", "white"), v("brown basmati {}", "wholemeal"), v("long grain {}", "white"), v("risotto {}", "")])
fam("cereal", "porridge oats", "500 g|1 kg", "Rolled oats for a warm breakfast.",
    "porridge|oats|quick breakfast|healthy breakfast",
    [v("{}", ""), v("gluten free {}", "glutenfree"), v("golden syrup {} sachets", "sugar")])
fam("cereal", "corn flakes", "500 g|750 g", "Crunchy breakfast cereal.", "cereal|corn flakes|quick breakfast",
    [v("{}", ""), v("frosted {}", "sugar")])
fam("granola", "granola", "450 g|1 kg", "Oven baked oat clusters.", "granola|cereal|breakfast|muesli",
    [v("honey and nut {}", "nuts"), v("nut free berry {}", "nutfree", "Made in a nut free kitchen."),
     v("chocolate {}", "sugar nutfree")])
fam("muesli", "muesli", "750 g|1 kg", "Oats with fruit.", "muesli|breakfast",
    [v("fruit and nut {}", "nuts"), v("no added sugar {}", "sugarfree nuts")])
fam("cerealbar", "cereal bars", "5 pack|12 pack", "Chewy bars for a bag or lunchbox.",
    "cereal bars|lunchbox snack|snack for school|snack on the go",
    [v("peanut {}", "nuts"), v("apple {} with no nuts", "nutfree"), v("chocolate chip {}", "sugar")])
fam("nutbutter", "peanut butter", "340 g|1 kg", "Roasted peanuts ground to a spread.",
    "peanut butter|spread for toast|protein spread",
    [v("smooth {}", "nuts smooth"), v("crunchy {}", "nuts crunchy"),
     v("smooth {} with no added salt or sugar", "nuts smooth unsalted sugarfree")])
fam("seedbutter", "sunflower seed spread", "340 g", "Nut free spread from sunflower seeds.",
    "nut free spread|alternative to peanut butter|spread for toast", [v("{}", "nutfree")])
fam("chocspread", "chocolate spread", "400 g|750 g", "Sweet cocoa spread.", "chocolate spread|spread for toast",
    [v("hazelnut {}", "nuts sugar"), v("nut free {}", "nutfree sugar")])
fam("jam", "jam", "340 g|454 g", "Fruit preserve.", "jam|spread for toast",
    [v("strawberry {}", "sugar seeds"), v("seedless raspberry {}", "sugar seedless"),
     v("reduced sugar strawberry {}", "lesssugar"), v("apricot {}", "sugar")])
fam("yeast", "yeast extract", "225 g|400 g", "Savoury dark spread.", "yeast extract|spread for toast", [v("{}", "salted")])
fam("nuts", "peanuts", "200 g|400 g", "Roasted peanuts.", "peanuts|nuts|party snacks|beer snacks",
    [v("salted {}", "nuts salted"), v("unsalted {}", "nuts unsalted"), v("dry roasted {}", "nuts salted")])
fam("nuts", "cashew nuts", "200 g|500 g", "Roasted cashews.", "cashews|nuts|snack",
    [v("salted {}", "nuts salted"), v("unsalted {}", "nuts unsalted")])
fam("nuts", "mixed nuts", "200 g|500 g", "Almonds, hazelnuts and walnuts.", "mixed nuts|nuts|snack",
    [v("{}", "nuts unsalted"), v("salted {}", "nuts salted")])
fam("seeds", "mixed seeds", "150 g|300 g", "Pumpkin and sunflower seeds.", "seeds|snack|salad topping", [v("{}", "nutfree")])
fam("crisps", "crisps", "150 g|6 x 25 g", "Thin fried potato slices.", "crisps|party snacks|lunchbox snack",
    [v("ready salted {}", "salted"), v("lightly salted {}", "lesssalt"), v("unsalted {}", "unsalted"),
     v("salt and vinegar {}", "salted"), v("cheese and onion {}", "salted dairy")])
fam("popcorn", "popcorn", "100 g|6 pack", "Popped corn snack.", "popcorn|film night snack|party snacks",
    [v("sweet {}", "sugar"), v("salted {}", "salted")])
fam("crackers", "crackers", "200 g|300 g", "Crisp crackers for cheese.", "crackers|crackers for cheese",
    [v("cream {}", "gluten"), v("gluten free {}", "glutenfree"), v("unsalted top {}", "unsalted gluten")])
fam("biscuits", "biscuits", "300 g|400 g", "Sweet biscuits to have with tea.", "biscuits|something sweet with tea|treat",
    [v("digestive {}", "gluten"), v("chocolate digestive {}", "gluten sugar"), v("gluten free oat {}", "glutenfree"),
     v("shortbread {}", "gluten dairy")])
fam("chocolate", "chocolate bar", "100 g|200 g", "Moulded chocolate.", "chocolate|something sweet|treat",
    [v("milk {}", "dairy"), v("dark {}", "dairyfree"), v("hazelnut milk {}", "nuts dairy"),
     v("vegan smooth {}", "dairyfree")])
fam("cocoa", "hot chocolate powder", "250 g|400 g", "Stir into hot milk for a cosy drink.",
    "hot chocolate|cocoa|bedtime drink", [v("{}", "sugar"), v("reduced sugar {}", "lesssugar")])
fam("sweets", "fruit gums", "150 g|300 g", "Chewy fruit sweets.", "sweets|candy|treat",
    [v("{}", "sugar"), v("sugar free {}", "sugarfree"), v("vegan {}", "sugar vegan")])
fam("mints", "mints", "45 g|200 g", "Hard peppermint sweets.", "mints|fresh breath",
    [v("{}", "sugar"), v("sugar free {}", "sugarfree")])
fam("gum", "chewing gum", "3 pack|60 pellets", "Mint chewing gum.", "chewing gum|gum", [v("sugar free {}", "sugarfree")])
fam("flour", "flour", "500 g|1.5 kg", "Milled flour for baking.", "flour|baking",
    [v("plain {}", "gluten"), v("self raising {}", "gluten"), v("strong white bread {}", "gluten"),
     v("gluten free plain {}", "glutenfree")])
fam("sugar", "sugar", "500 g|1 kg", "Sugar for baking and drinks.", "sugar|baking|sweeten my tea",
    [v("granulated {}", "sugar"), v("caster {}", "sugar"), v("light brown {}", "sugar")])
fam("sweetener", "sweetener tablets", "100 pack|300 pack", "Low calorie sweetener.", "sweetener|sugar substitute",
    [v("{}", "sugarfree")])
fam("salt", "salt", "750 g", "Seasoning salt.", "salt|table salt|sea salt",
    [v("table {}", "salted"), v("sea {} flakes", "salted"), v("reduced sodium {}", "lesssalt")])
fam("stock", "stock cubes", "8 pack|24 pack", "Crumble into water for soups and stews.", "stock|gravy|cooking soup",
    [v("chicken {}", "salted"), v("vegetable {}", "salted vegan"), v("low salt chicken {}", "lowsalt"),
     v("low salt vegetable {}", "lowsalt vegan")])
fam("soup", "soup", "400 g can|600 g pot", "Soup to warm through.", "soup|quick lunch|something warm|feeling poorly",
    [v("tomato {}", "salted vegan"), v("chicken {}", "salted"), v("reduced salt tomato {}", "lowsalt"),
     v("lentil {}", "vegan")])
fam("beans", "baked beans", "415 g|4 x 415 g", "Haricot beans in tomato sauce.", "baked beans|beans on toast|quick lunch",
    [v("{}", "sugar salted"), v("reduced sugar and salt {}", "lesssugar lowsalt")])
fam("tomatoes", "chopped tomatoes", "400 g|4 x 400 g", "Tinned tomatoes.", "tinned tomatoes|chopped tomatoes|cooking",
    [v("{}", ""), v("{} with garlic", "")])
fam("fish", "tuna", "145 g|4 x 145 g", "Tinned tuna chunks.", "tuna|tinned fish|sandwich filling",
    [v("{} in brine", "brine"), v("{} in spring water", "springwater"), v("{} in sunflower oil", "oil")])
fam("fruit", "bananas", "5 pack|loose", "Ripe yellow fruit.", "bananas|fruit|healthy snack",
    [v("{}", "fresh"), v("fairly traded {}", "fresh")])
fam("fruit", "grapes", "500 g", "Sweet juicy grapes.", "grapes|fruit|healthy snack",
    [v("red seedless {}", "fresh seedless"), v("green seedless {}", "fresh seedless"), v("black seeded {}", "fresh seeds")])
fam("fruit", "apples", "6 pack|1 kg", "Crisp apples.", "apples|fruit|lunchbox snack",
    [v("gala {}", "fresh"), v("cooking {}", "fresh")])
fam("fruit", "lemons", "4 pack", "Fresh lemons.", "lemons|lemon for a hot drink", [v("unwaxed {}", "fresh"), v("{}", "fresh")])
fam("dried", "dried fruit", "200 g|500 g", "Dried fruit for snacking and baking.", "raisins|dried fruit|snack",
    [v("raisins {}", ""), v("apricots {}", "")])
fam("veg", "potatoes", "1 kg|2.5 kg", "Fresh potatoes.", "potatoes|veg|roast dinner",
    [v("baking {}", "fresh"), v("new {}", "fresh"), v("sweet {}", "fresh")])
fam("veg", "onions", "3 pack|1 kg", "Fresh onions.", "onions|veg", [v("brown {}", "fresh"), v("red {}", "fresh")])
fam("meat", "sausages", "6 pack|8 pack", "Chilled sausages.", "sausages|barbecue|breakfast",
    [v("pork {}", "meat gluten"), v("gluten free pork {}", "meat glutenfree"), v("vegan {}", "vegan")])
fam("meat", "burgers", "4 pack", "Burgers for the grill.", "burgers|barbecue",
    [v("beef {}", "meat"), v("plant based {}", "vegan")])
fam("mayo", "mayonnaise", "400 ml", "Creamy sandwich sauce.", "mayonnaise|sandwich sauce",
    [v("{}", "egg"), v("light {}", "egg"), v("vegan {}", "vegan")])
fam("ketchup", "tomato ketchup", "460 g|700 g", "Tomato table sauce.", "ketchup|tomato sauce|barbecue",
    [v("{}", "sugar salted"), v("reduced sugar and salt {}", "lesssugar lowsalt")])
fam("icecream", "ice cream", "500 ml|900 ml", "Frozen dessert.", "ice cream|dessert|sore throat treat",
    [v("vanilla {}", "dairy"), v("dairy free vanilla {}", "dairyfree"), v("pistachio {}", "nuts dairy")])
fam("lollies", "ice lollies", "4 pack|8 pack", "Frozen fruit ice.", "ice lollies|cold treat for a sore throat",
    [v("orange {}", "sugar"), v("sugar free fruit {}", "sugarfree")])
fam("pizza", "pizza", "350 g", "Frozen stone baked pizza.", "pizza|quick dinner|friday night",
    [v("margherita {}", "gluten dairy"), v("gluten free margherita {}", "glutenfree dairy"),
     v("pepperoni {}", "meat gluten"), v("vegan vegetable {}", "vegan gluten")])
fam("washingup", "washing up liquid", "500 ml|900 ml", "Cuts through grease on dishes.",
    "washing up liquid|dish soap|clean the dishes", [v("lemon {}", ""), v("fragrance free {}", "unscented")])
fam("laundry", "laundry liquid", "1 litre|2 litre", "Washes clothes.", "washing powder|laundry detergent|wash clothes",
    [v("biological {}", "bio"), v("non biological {}", "nonbio", "Kinder to sensitive skin.")])
fam("cleaner", "cleaner spray", "500 ml|750 ml", "Household cleaning spray.", "cleaning spray|clean the kitchen",
    [v("kitchen {}", "kitchen"), v("bathroom {}", "bathroom"), v("oven {}", "oven"), v("glass {}", "glass")])
fam("cloths", "cleaning cloths", "3 pack|10 pack", "Reusable cloths.", "cloths|cleaning", [v("{}", "")])
fam("sponges", "sponge scourers", "4 pack", "For scrubbing pans.", "sponges|scrub pans|clean the oven", [v("{}", "")])
fam("toothpaste", "toothpaste", "75 ml|2 x 75 ml", "Fluoride toothpaste.", "toothpaste|brush teeth",
    [v("whitening {}", ""), v("{} for sensitive teeth", "sensitive"), v("children {}", "children")])
fam("shampoo", "shampoo", "250 ml|500 ml", "Washes hair.", "shampoo|hair wash",
    [v("{}", ""), v("anti dandruff {}", "dandruff"), v("fragrance free {}", "unscented")])
fam("nappies", "nappies", "24 pack|48 pack", "Disposable nappies.", "nappies|diapers|baby",
    [v("size 3 {}", "size3"), v("size 4 {}", "size4")])
fam("catfood", "cat food", "12 pouches|1 kg dry", "Complete food for cats.", "cat food|kitten|pet food",
    [v("{} with chicken", "chicken"), v("{} with fish", "fishfood")])
fam("dogfood", "dog food", "6 cans|2 kg dry", "Complete food for dogs.", "dog food|puppy|pet food",
    [v("{} with chicken", "chicken"), v("grain free {}", "grainfree")])


def products():
    out, truth = [], {}
    for kind, name, sizes, desc, uses, variants in F:
        for pattern, props, extra in variants:
            for size in sizes:
                pid = f"p{len(out) + 1:03d}"
                full = f"{pattern.format(name)}, {size}"
                out.append({"id": pid, "name": full[0].upper() + full[1:],
                            "text": f"{desc} {extra}".strip()})
                truth[pid] = {"kind": kind, "props": props, "uses": uses, "variant": pattern.format(name)}
    return out, truth


def plain(text):
    return " ".join(text.lower().split())


def past_searches(truth):
    """What earlier shoppers typed before buying each product."""
    rng = random.Random(11)
    log = {}
    for pid, t in truth.items():
        lines = []
        for _ in range(rng.randint(6, 12)):
            roll = rng.random()
            if roll < 0.70:
                lines.append(rng.choice(t["uses"]))
            elif roll < 0.85:
                lines.append(t["variant"])
            else:
                lines.append(f"{rng.choice(['cheap', 'best', 'big', 'buy', 'organic'])} {rng.choice(t['uses'])}")
        tested = {plain(line.split("|")[0]) for line in SEARCHES}
        log[pid] = [line for line in lines if plain(line) not in tested]
    return log


# search text | kinds that can meet the need | properties a product must have | kinds that go with it
SEARCHES = """
decaf coffee|coffee|decaf|milk plantmilk biscuits
regular ground coffee|coffee|caffeine|milk sweetener
decaf coffee beans|coffee|decaf|milk
coffee pods without caffeine|coffee|decaf|milk
instant coffee|coffee||milk sugar
decaffeinated tea bags|tea|decaf|milk sugar
green tea|tea infusion||honey
something to help me sleep|infusion cocoa|calming|biscuits
something for a sore throat|throat infusion|throat|honey
settle an upset stomach|infusion|stomach|honey
caffeine free drink for the evening|infusion tea coffee cola|decaf|biscuits
runny honey|honey||bread
diet cola|cola|sugarfree|crisps
sugar free fizzy drink|cola lemonade energy|sugarfree|crisps
full sugar cola|cola|sugar|crisps
still water|water|still|
sparkling water|water|sparkling|lemonade
smooth orange juice|juice|smooth|cereal
alcohol free beer|beer cider|alcoholfree|nuts crisps
lager|beer|alcohol|crisps nuts
semi skimmed milk|milk|semi|coffee tea cereal
whole milk|milk|wholefat|cereal
lactose free milk|milk plantmilk|lactosefree|cereal
milk without dairy|plantmilk|dairyfree|cereal
nut free milk alternative|plantmilk|nutfree|cereal
salted butter|butter|salted|bread
unsalted butter|butter|unsalted|flour sugar
dairy free spread|spread|dairyfree|bread
mature cheddar|cheese|mature|crackers
lactose free cheese|cheese|lactosefree|crackers
free range eggs|eggs|freerange|bread
gluten free bread|bread rolls|glutenfree|spread butter
gluten free pasta|pasta|glutenfree|sauce
wholemeal loaf|bread|wholemeal|butter
spaghetti|pasta||sauce tomatoes
pesto without nuts|sauce|nutfree|pasta
quick dinner for tonight|readymeal pizza pasta sauce||
nut free granola|granola muesli|nutfree|milk yogurt
quick breakfast|cereal granola muesli bread||milk
snack for a lunchbox without nuts|cerealbar fruit crisps seeds|nutfree|
smooth peanut butter|nutbutter|smooth|bread jam
crunchy peanut butter|nutbutter|crunchy|bread
nut free spread for toast|seedbutter chocspread jam yeast|nutfree|bread
seedless jam|jam|seedless|bread
unsalted peanuts|nuts|unsalted|beer
salted cashews|nuts|salted|beer
unsalted crisps|crisps|unsalted|
sugar free sweets|sweets mints gum|sugarfree|
vegan chocolate|chocolate|dairyfree|
low salt stock cubes|stock|lowsalt|veg rice
reduced salt soup|soup|lowsalt|bread rolls
tuna in spring water|fish|springwater|mayo bread
seedless grapes|fruit|seedless|cheese
vegan sausages|meat|vegan|rolls ketchup
dairy free ice cream|icecream|dairyfree|
something to clean the oven|cleaner|oven|sponges cloths
dish soap|washingup||sponges cloths
non bio washing liquid|laundry|nonbio|
toothpaste for sensitive teeth|toothpaste|sensitive|
bananas|fruit||yogurt
""".strip().splitlines()


def needs(truth):
    out = []
    for i, line in enumerate(SEARCHES):
        query, kinds, prop, goes = line.split("|")
        out.append({"id": f"q{i + 1:02d}", "query": query, "kinds": kinds.split(),
                    "props": prop.split(), "goes_with": goes.split()})
    return out


def write(path, obj):
    path.write_text(json.dumps(obj, indent=0, separators=(",", ":")) + "\n")


def main():
    items, truth = products()
    rows = needs(truth)
    write(DATA / "catalog.json", items)
    write(DATA / "searches.json", [{"id": r["id"], "query": r["query"]} for r in rows])
    write(ROOT / "tools" / "past_searches.json", past_searches(truth))
    write(TRUTH / "needs.json", rows)
    write(TRUTH / "products.json", {k: {"kind": t["kind"], "props": t["props"]} for k, t in truth.items()})
    print(len(items), "products", len(rows), "searches")


if __name__ == "__main__":
    main()
