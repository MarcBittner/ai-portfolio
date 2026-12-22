# ai-workshop-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-workshop-planner-demo.tanglement.dev

![tasks ranked for a sample client](docs/screenshot.png)

A company has bought AI tools and its staff do not yet know what to use them for, or what must never be typed into them. This demo helps the person training them: it ranks everyday tasks, builds a session for each audience, checks practice prompts for confidential data and suggests follow-up coaching. The client company and all figures are invented.

## Try it

1. Read the table under **1. Discovery**. The task that touches personal data is last and marked **Hold for review**.
2. On the first row press **Plan session**. Section 2 shows a 90-minute team session with agenda, practice prompt, job aid and responsible-use rules.
3. Change **Audience** to **Executive briefing** and press **Build session**. The session becomes 45 minutes and ends on a pilot decision. **Download handout** saves it as a file.
4. Under **3. Practice** press **Check prompt** on the sample text. It says **Stop**, names the card number, email and amount, and shows a safer version.
5. Under **4. Follow-up** change **Active users, week 4** for Sales to 2 and press Tab. Sales changes from **On track** to **Dropping off** with a refresher recommended.

## Why it is built this way

- Ranking, agendas and prompt checks are fixed rules, not a model call. A trainer gets the same answer in front of a room, and each answer can be explained.
- Data sensitivity overrides value. A task with personal data never ranks first, however many hours it would save.
- The handout is built from the same object as the screen, so the printed job aid cannot differ from what was taught.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with a plain HTML and JavaScript page. No database: the sample data is in the code, and tasks you add last until you reload.
- Hours saved is an estimate: people x times per week x minutes x 0.4, the assumed share of time a draft saves.
- The prompt checker matches patterns for card numbers, Social Security numbers, email addresses, phone numbers, money amounts and pay or health words. It will miss names and anything it has no pattern for.
- Tests (pytest) cover ranking, agenda lengths, the checker, the follow-up rules and the API, and run in CI.
- Not included: sign-in, saved workshops, live connection to Copilot, ChatGPT or Claude.

```sh
docker build -t ai-workshop-planner . && docker run -p 8080:8080 ai-workshop-planner
```
