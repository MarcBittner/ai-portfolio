# insomnia-therapy-program

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://insomnia-therapy-program-demo.tanglement.dev

![patient session: tonight's sleep window, this week's lesson, sleep diary and check-in](docs/screenshot.png)

People with long-term insomnia can get cognitive behavioural therapy as a digital program instead of a sleeping pill. This demo runs a six-week version: the patient keeps a sleep diary, does a lesson and answers a check-in; the care team sees who needs help; a health plan paying for the program sees whether it works. All patients and partners are invented, and nothing here is medical advice.

## Try it

1. Press **Reset sample data**. In **Patient session**, Maya is on week 3 and **Tonight** says when to go to bed and why.
2. In **Sleep diary**, set **Hours in bed last night** to 5 and **Hours asleep** to 9, then press **Save night**. It is refused. Set them to 6.5 and 5, tick **Simulate a flaky connection (send twice)** and press **Save night**: it is sent twice and saved once.
3. Press **Mark lesson done**, then **Fill example answers** and **Submit check-in**. The program moves to week 4 and the sleep window changes.
4. Open **Outcomes**. The smallest partner's results are withheld, and Maya now shows **Mood follow-up** in the care team list.
5. Open **Access health**. It lists the requests you just made, with your refused entry counted as rejected and not as a failure.

## Why it is built this way

- The sleep window and every score come from short rules in one file, not from a model, so a clinician can read and correct them.
- Each patient entry carries a request key. A phone that loses signal and retries does not record a second night or a second check-in.
- Partner reports are totals only, and a group with fewer than five measured patients is withheld so nobody can be picked out.
- A mistyped entry and a broken service are counted separately, because only the second one stops patients getting therapy.

## Technical details

- Python 3.11 and Django 5, GraphQL with Strawberry (`/graphql`), PostgreSQL 15 through the Django ORM. Database constraints back the rules for one diary entry per night and one check-in per week.
- Next.js 14, React 18 and TypeScript, exported as static files and served by Django.
- Scoring: Insomnia Severity Index (response is a drop of 8 or more, remission is under 8) and a two-question mood screen (3 or more asks for follow-up).
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL and Vitest for the formatting helpers, both run in CI.
- Not included: sign-in and roles, consent, audit trail, a mobile app, links to clinical record systems. It is not HIPAA ready and is not a medical device.

```sh
docker build -t insomnia-therapy-program . && docker run -p 8080:8080 insomnia-therapy-program
```
