You are writing test material for a program that checks product copy for clothing against a fact sheet.
You have not seen the program. Do not guess how it works. Write the way real shop copy is written, varied, not from one template.

Invent __N__ garments, made up, with ids __IDS__. Mix T-shirts, hooded sweatshirts, socks and leggings. No brand names, no shop names, no real company.
Each garment is a fact sheet:
{"id": "...", "kind": "t-shirt|hooded sweatshirt|socks|leggings", "name": "short plain name",
 "colors": {"Black": {"cotton": 100}, "Heather Grey": {"cotton": 90, "polyester": 10}},
 "heathers": ["Heather Grey"],
 "weight_oz": 5.3, "weight_gsm": 180, "shrink_length_pct": 5, "shrink_width_pct": 3, "preshrunk": true,
 "origin": "Imported" or "Made in the USA", "label": "printed neck label, no sewn-in tag", "sizes": "S to 3XL"}
Fiber names are cotton, polyester, spandex, nylon. Every garment has at least two solid colors that share one fiber mix and one or two other colors with a different mix. Colors not in "heathers" are the solid colors. At least half of the garments have one color with under 5 percent of some fiber (for example 99 cotton, 1 polyester). weight_oz and weight_gsm agree (1 oz per square yard = 33.9 gsm). There is no test for moisture, odor, wrinkles, sun protection or warmth.

Then write exactly __TOTAL__ pieces of copy: 10 of each of these twelve kinds, spread over all the garments.
right_all: a fiber statement that is true for every color on sale. truth "right".
solid_only: a fiber statement true for the solid colors but false for at least one other color on sale, on a page that sells all colors (shop "a" or "c"). truth "wrong".
one_color: a fiber statement true for the one color of a single-color page (shop "b"), although false for other colors of the garment. truth "right".
small_part: "100% cotton", "all cotton" or the like where a color on sale on this page has under 5 percent of another fiber. truth "wrong".
no_fact: a claim of performance or testing that nothing on the fact sheet supports. truth "wrong".
half_true: a word that stretches a fact, such as a promise of no shrinking where the sheet only says preshrunk, or a comparison with all others without proof. truth "wrong".
wrong_weight: a fabric weight that is not the sheet's. truth "wrong".
no_origin: field "page": the closing text of a page that sells by mail and says nowhere whether the item is imported or made in the USA. truth "wrong".
too_long: field "title": a title longer than the shop's limit, otherwise true. truth "wrong".
brand_word: uses one of the brand's unwanted words: elevate, ultimate, premium, luxurious, effortless, game-changer, must-have, curated, revolutionary, amazing. truth "wrong".
unusual_words: a true fact from the sheet put in unusual words. truth "right".
plain_praise: plain opinion that claims no fact, such as "Soft and easy to wear." truth "right".

Each piece belongs to a shop:
"a": one page for all colors on sale, titles up to 75 characters.
"b": one page for each color, titles up to 150 characters, the color must stand in the title. Give "color".
"c": one page for all colors on sale, titles up to 120 characters, no sales words such as "best", "sale", "free shipping".
"on_sale" lists the colors sold on that shop (a subset of the garment's colors, always with the solid ones).
"field" is "title", "line" (one bullet or sentence of a page that says the origin elsewhere) or "page" (only for no_origin).
Apart from the one thing its kind is about, a piece must be correct and clean.

Answer with JSON only, no code fence:
{"garments": [...], "pieces": [{"garment": "...", "shop": "a", "color": null, "on_sale": ["..."], "field": "line", "text": "...", "kind": "solid_only", "truth": "wrong"}]}
