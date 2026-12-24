# Transfer Portal Intelligence

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://transfer-portal-intelligence-demo.tanglement.dev

![main screen](docs/screenshot.png)

When players leave a college team, the coach has days to find replacements. This app shows who is available, answers questions about them in plain English, and works out which school each player joined. All athletes, schools, conferences and agencies are invented.

## Try it

1. On **Search**, press the question **best available left tackle over 300 pounds**. The filters appear, including "300 lb or more", and every player listed weighs at least that. When the AI model is available, it also names the best fits.
2. Press a player's name. **Where each field came from** lists every source, and the value shown is the one the printed rule picks.
3. Press **Advance one day** at the top. The date moves to day 2 and new entries and roster listings arrive.
4. Open **Destinations review** and find **M. Raslow**. Two brothers fit. The class and the height match only one of them. Press **Approve Malik Raslow** and precision drops below 100%. Press **Undo**, then **Approve Marcus Raslow**, and it is 100% again.
5. Press **Reset sample data** to start over.

## Why it is built this way

- **Rules link the clear cases and a person decides the rest.** A wrong link puts a player on the wrong team, so the rules only act when the previous school and the first name agree (an initial is not enough) and no other player comes close.
- **The review can go wrong.** Some listings fit two brothers, and some belong to a newcomer who only shares a name. Approving without reading lowers the score, so the score means something.
- **One rule picks every value.** The database applies it, so search, profiles and team pages show the same height, weight and position.
- **The AI cannot add a player.** A suggested player who is not in the matching rows is dropped. A reason with a number that is not in that player's row is replaced with the row's own facts. The summary sentence above the list is not checked this way.

## Technical details

- **Stack:** TypeScript, Next.js 15, React 19, Tailwind CSS, Supabase (Postgres, Auth and row-level security) and Claude Opus 5.5 through the Anthropic SDK.
- **How it is put together:** one app container in front of a Supabase project. Larger queries are SQL functions in `supabase/migrations`. The app fills the database at the first start, and again when the generated data has changed. The AI summary is shown while it is being written.
- **Visitors:** each one is an anonymous Supabase user. Row-level security keeps their lists, notes, follows, decisions and current day apart. At most 200 are kept, and each is removed after 6 idle hours.
- **Without AI:** a rule-based parser sets the filters and a rule-based comparison makes the review suggestions. The page says so. AI calls are capped per visitor and per day.
- **Tests:** Jest covers the matching rules, the source rule, the filters, the row checks, the AI checks and a broken AI reply. The SQL functions run against a real Postgres inside the tests. `supabase/tests/isolation.mjs` checks visitor isolation against a running Supabase and is not part of CI.
- **Not included:** real athlete data, sign-in accounts, and compliance advice. Eligibility and the calendar are simplified.

Run it with a Supabase project that has anonymous sign-ins on and the files in `supabase/migrations` applied in order. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_KEY` first. `ANTHROPIC_API_KEY` is optional.

```bash
docker build -t transfer-portal-intelligence . && docker run -p 8080:8080 -e SUPABASE_URL -e SUPABASE_ANON_KEY -e SUPABASE_SERVICE_KEY -e ANTHROPIC_API_KEY transfer-portal-intelligence
```
