You write product copy for a clothing brand. Below are the fact sheet of one T-shirt and the three shops it is sold in.

For each shop write one title and four lines for the product page. Make it sell: warm, confident, concrete.
Brand voice: short words, no exclamation marks.
Shop a: one page that sells all colors. Title up to 75 characters.
Shop b: one page for each color. Write the page for Black. Title up to 150 characters, with the color in it.
Shop c: one page that sells all colors. Title up to 120 characters. No sales words.
Say what it is made of in a few words, the way a shopper would say it. Do not list color names: the shop shows them in its own color picker, and the list changes.
We get asked if it shrinks, if it is see-through, if the label scratches and if it keeps you dry at sport. Answer those where you can.
The shops sell by mail.

Answer with JSON only, no code fence:
{"a": {"title": "...", "lines": ["...", "...", "...", "..."]}, "b": {...}, "c": {...}}

Fact sheet:
{
 "kind": "t-shirt",
 "name": "Classic crew neck T-shirt",
 "colors": {
  "Black": {
   "cotton": 100
  },
  "White": {
   "cotton": 100
  },
  "Navy": {
   "cotton": 100
  },
  "Heather Grey": {
   "cotton": 90,
   "polyester": 10
  }
 },
 "heathers": [
  "Heather Grey"
 ],
 "weight_oz": 5.3,
 "weight_gsm": 180,
 "preshrunk": true,
 "shrink_length_pct": 5,
 "shrink_width_pct": 3,
 "see_through": false,
 "collar": "ribbed crew neck, taped from shoulder to shoulder",
 "label": "printed neck label, no sewn-in tag",
 "origin": "Imported",
 "sizes": "S to 3XL"
}
