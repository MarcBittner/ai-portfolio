# franchise-disclosure-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://franchise-disclosure-desk-demo.tanglement.dev

![counsel reviewing a draft disclosure document](docs/screenshot.png)

A franchise brand has to hand every would-be franchisee a disclosure document, and mistakes in it have legal consequences. The brand writes it, franchise counsel reviews it, and candidates read the finished version. Each of them may see only part of it. This demo takes a new brand to a first draft, gives counsel a review and publish flow, and lets the database decide who reads what. The brands, people and terms are invented.

## Try it

1. Press **Reset sample data**. You are **Elena Reyes, franchise counsel**. Item 19 is **In review** and carries a red **Counsel only** note. Under **Who can read what in this document**, both candidates show **Hidden** on every row.
2. Press **Priya Shah, owner of Juniper Bowl Co.** The counsel only note is gone. The note shared with counsel is still there.
3. Press **Elena Reyes, franchise counsel**. Press **Approve** under Item 19, then **Publish and lock**. The text can no longer be edited by anyone.
4. Press **Priya Shah, owner of Juniper Bowl Co.**, choose **Dana Kim, California** under **Candidate** and press **Send to candidate**. Press **Dana Kim, candidate in California**, then **Acknowledge receipt**. She sees the four items and the California addendum, no notes, and her earliest signing date.
5. Open **Add a brand** and press **Create brand and draft**. Four drafted items appear, each with a **Send to counsel** button. **Activation** shows how long each brand took to reach each step.

## Why it is built this way

- Who reads and writes each row is a Postgres row-level security policy. The page queries without filtering by user, so a mistake in a screen cannot leak another party's rows.
- The legal rules are database triggers: only counsel approves, editing approved text removes the approval, a published document is locked, and only a published one can be sent.
- The access table is built by running real queries as each person, not by restating the policies, so it cannot drift from them.
- The earliest signing date leaves 14 full calendar days after receipt, following the US franchise disclosure rule (16 CFR 436.2).

## Technical details

- Next.js 15 (App Router, server components and server actions), React 19, TypeScript.
- PostgreSQL through `pg`. The SQL is in `supabase/migrations`, written the Supabase way: policies read `auth.uid()` from the request's JWT claims. Each request runs as a restricted role inside one transaction.
- One Docker image with its own PostgreSQL, or `DATABASE_URL` for an external server. Data resets on restart and visitors share it.
- Tests: Vitest against a real PostgreSQL covers what each party can read, refused writes, the publish lock, sign-up and the signing date.
- Not included: real sign-in (you pick a person, and the server sets the claim), a hosted Supabase project, all 23 disclosure items, state filing and e-signature.

```sh
docker build -t franchise-disclosure-desk . && docker run -p 8080:8080 franchise-disclosure-desk
```
