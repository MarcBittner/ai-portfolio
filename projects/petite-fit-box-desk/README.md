# petite-fit-box-desk

**A shopper says what did not fit. The next clothing box changes to match, and a stylist approves it before it ships.**

Live: https://petite-fit-box-desk.demo.tanglement.ai

Built for a styling-box service for women 5 ft 4 in and under, where length is usually what goes wrong. All people and garments are
invented sample data.

## Try it (about two minutes)

1. The page opens on Maya, 5 ft 1 in, with a note about her jeans. Press **Read feedback**.
2. Her inseam target drops, and the box shows which pick was swapped and why.
3. Choose the **Sleeves swallowed her hands** sample and press **Read feedback** again. The jacket target moves too.
4. In the stylist review, swap the jeans to one marked *(fit risk)* and press **Approve all**, then **Send box**. It is refused until you
   swap it back or write why it should ship.
5. Open the table at the bottom to see how well the built-in rules read a labelled set of notes, including the ones they miss.

## Why it is built this way

- **The model reads, the code decides.** A language model turns a free-text note into fit signals. Code checks each one: the quoted words
  must appear in the note, and the garment must have that measurement. Sizes, rankings and the send rules are plain tested functions.
- **It works with no model.** If the model is switched off, slow or wrong, a rules reader takes over and the page says which one answered.
- **The stylist has the last word, on the record.** A poor fit can ship, but only with a written reason.

## Run it

```bash
npm ci
npm run dev        # http://localhost:3000
npm test           # unit tests and the reading eval
```

## Technical details

- Next.js (App Router), TypeScript, React Query, Tailwind CSS, Jest. One Node container.
- `lib/rules.ts` rules reader · `lib/llm.ts` model call and checks · `lib/fit.ts` targets, ranking and the send gate ·
  `app/api/box` and `app/api/send` the two routes.
- Set `LLM_GATEWAY_URL` to any OpenAI-compatible `/v1/chat/completions` endpoint to switch the model on. `LLM_TIMEOUT_MS` defaults to 25000.
- No database: the browser holds the session and the server recomputes from it, so visitors never see each other's changes. A production
  version would store feedback, targets and stylist decisions in PostgreSQL.
- The eval set is small and was written alongside the rules, so read it as a regression check, not as accuracy on real customers.
