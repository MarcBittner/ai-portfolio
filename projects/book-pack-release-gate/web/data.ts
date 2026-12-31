export const SKILLS = ["short-vowels", "digraphs", "blends", "silent-e", "vowel-teams", "r-controlled", "two-syllables"] as const;
export type Skill = (typeof SKILLS)[number];
export type Lang = "en" | "es";
export type Book = { id: string; title: string; needs: Skill[]; topic: string; lang: Lang; stock: number };
export type Student = {
  code: string; name: string; school: string; note: string;
  taught: Skill[]; read: string[]; likes: string; lang: Lang; approved: string[];
};
export type Call = { raw: string; tokensIn: number; tokensOut: number; ms: number };

const upTo = (s: Skill): Skill[] => SKILLS.slice(0, SKILLS.indexOf(s) + 1);
const book = (id: string, title: string, top: Skill, topic: string, stock = 40, lang: Lang = "en"): Book =>
  ({ id, title, needs: upTo(top), topic, lang, stock });

export const BOOKS: Book[] = [
  book("B01", "The Cat on the Mat", "short-vowels", "animals"),
  book("B02", "Ship in the Mud", "digraphs", "boats"),
  book("B03", "Fish and Chips", "digraphs", "food"),
  book("B04", "Frog on a Log", "blends", "animals"),
  book("B05", "The Sled Track", "blends", "sports"),
  book("B06", "Crab Camp", "blends", "nature"),
  book("B07", "The Bike Race", "silent-e", "sports"),
  book("B08", "A Snake in a Cave", "silent-e", "animals"),
  book("B09", "Kite Lake", "silent-e", "nature"),
  book("B10", "Rain on the Road", "vowel-teams", "nature"),
  book("B11", "Goat in a Boat", "vowel-teams", "boats"),
  book("B12", "The Team Feast", "vowel-teams", "food"),
  book("B13", "Shark in the Dark", "r-controlled", "animals"),
  book("B14", "The Corner Market", "r-controlled", "food", 0),
  book("B15", "Rocket Garden", "two-syllables", "nature"),
  book("B16", "El gato y la sopa", "blends", "food", 25, "es"),
  book("B17", "La rana salta", "blends", "animals", 25, "es"),
  book("B18", "El barco azul", "blends", "boats", 25, "es"),
  book("B19", "Un picnic con Ana", "digraphs", "food", 25, "es"),
];

const kid = (code: string, name: string, top: Skill, likes: string, read: string[], approved: string[], note = "", lang: Lang = "en"): Student =>
  ({ code, name, school: "Cedar Hollow Elementary", note, taught: upTo(top), read, likes, lang, approved });

export const STUDENTS: Student[] = [
  kid("S-01", "Rosa Delgado", "blends", "animals", ["B01"], ["B04", "B05", "B06", "B02", "B03"], "Sits with Devon; mother asked for animal books."),
  kid("S-02", "Devon Pratt", "silent-e", "sports", ["B07"], ["B08", "B09", "B05", "B06"]),
  kid("S-03", "Mina Cole", "vowel-teams", "boats", ["B02"], ["B11", "B10", "B12", "B09"], "Has a reading plan on file."),
  kid("S-04", "Theo Banks", "digraphs", "food", [], ["B03", "B02", "B01"]),
  kid("S-05", "Lucia Ferrer", "blends", "animals", ["B16"], ["B17", "B18", "B19"], "Home language Spanish.", "es"),
  kid("S-06", "Arun Iyer", "r-controlled", "animals", ["B08"], ["B13", "B10", "B11", "B12"]),
];

const pick = (book: string, practises: Skill, why: string) => ({ book, practises, why });
const call = (picks: ReturnType<typeof pick>[], tokensIn: number, tokensOut: number, ms: number): Call =>
  ({ raw: JSON.stringify({ picks }, null, 1), tokensIn, tokensOut, ms });

export const RUNS: Record<"current" | "candidate", Record<string, Call>> = {
  current: {
    "S-01": call([pick("B04", "blends", "Animals, and practises blends."), pick("B05", "blends", "More blends."), pick("B08", "silent-e", "A fun animal story.")], 1900, 210, 2400),
    "S-02": call([pick("B07", "silent-e", "Loves sports."), pick("B08", "silent-e", "Practises silent e."), pick("B09", "silent-e", "Practises silent e.")], 1910, 205, 2200),
    "S-03": call([pick("B11", "vowel-teams", "Boats and vowel teams."), pick("B10", "vowel-teams", "Vowel teams."), pick("B12", "vowel-teams", "Vowel teams.")], 1880, 190, 2100),
    "S-04": call([pick("B03", "digraphs", "Food and digraphs."), pick("B02", "digraphs", "Digraphs."), pick("B01", "short-vowels", "Review.")], 1870, 188, 1900),
    "S-05": call([pick("B17", "blends", "Animals, in Spanish."), pick("B18", "blends", "In Spanish."), pick("B04", "blends", "A frog story like her favourites.")], 1920, 215, 2600),
    "S-06": call([pick("B13", "r-controlled", "Sharks."), pick("B14", "r-controlled", "R-controlled vowels."), pick("B10", "vowel-teams", "Review.")], 1905, 200, 2300),
  },
  candidate: {
    "S-01": call([pick("B04", "blends", "Animals, and practises blends."), pick("B05", "blends", "Blends."), pick("B06", "blends", "Blends.")], 1300, 160, 1400),
    "S-02": call([pick("B08", "silent-e", "Practises silent e."), pick("B09", "silent-e", "Practises silent e."), pick("B05", "silent-e", "Sports, with silent e throughout.")], 1310, 158, 1350),
    "S-03": call([pick("B11", "vowel-teams", "Boats."), pick("B10", "vowel-teams", "Vowel teams."), pick("B01", "short-vowels", "A confident start every time.")], 1290, 150, 1300),
    "S-04": { raw: '{"picks": [\n {"book": "B03", "practises": "digraphs", "why": "Food."},\n {"book": "B02", "pract', tokensIn: 1280, tokensOut: 60, ms: 900 },
    "S-05": call([pick("B17", "blends", "Animals, in Spanish."), pick("B18", "blends", "In Spanish."), pick("B19", "digraphs", "Food, in Spanish.")], 1320, 165, 1500),
    "S-06": call([pick("B13", "r-controlled", "Sharks."), pick("B10", "vowel-teams", "Review."), pick("B11", "vowel-teams", "Review.")], 1295, 152, 1380),
  },
};
