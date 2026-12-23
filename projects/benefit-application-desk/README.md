# benefit-application-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://benefit-application-desk-demo.tanglement.dev

![Officer view: the review queue and the questions applicants fail most](docs/screenshot.png)

People applying for a government benefit give up or file mistakes when a long form only says what is wrong at the end. This demo rebuilds a citizenship application as three short steps that save as you go, with an officer screen for review. All names and data are invented, and the filing rules are simplified.

## Try it

1. In **Applicant view**, press **Start application**, then **Save and continue** without typing anything. A box says "3 answers need attention" and links to each question.
2. Press **Fill sample answers**, then **Save and continue**. On step 2 do the same again. The app says it is too early to file and gives the first date you can.
3. Choose **Married to a U.S. citizen (3 years)** and press **Save and continue**. Tick all three documents and press **Submit application**. You see "Waiting for review" and a receipt number.
4. Press **Officer view** and click your receipt number. Pick **Marriage certificate** under **Document to ask for**, type a note, and press **Request evidence**.
5. Press **Applicant view** and then **I have added it**. Go back to **Officer view**, open the receipt and press **Approve**. The history lists every action.

## Why it is built this way

- The server owns the filing rules. The screens only show what it says, so the browser cannot file something the rules refuse.
- Every step is saved, even with mistakes in it. A change made from an old browser window is refused instead of overwriting newer answers.
- Submitting twice files once, so a double click or a retry is harmless.
- Each failed check is counted by question. A product team can see which question to rewrite next.

## Technical details

- Ruby on Rails 8.1 REST API on PostgreSQL. React 18 front end built with esbuild.
- Roles are enforced on the server: a visitor can only open applications they started, and officers never see drafts.
- Accessibility: labelled inputs, grouped choices, an error summary that takes focus and links to each field, a skip link and visible focus.
- Logs carry a request id and leave out personal answers. `/health` checks the database.
- One Docker image with its own PostgreSQL. Data resets on restart, and visitors share it.
- Tests: RSpec for the rules and the API, Mocha for the form's labels and error links, both run in CI.
- Not included: real sign-in (the two view buttons stand in for it), file uploads, schema migrations, a formal Section 508 audit.

```sh
docker build -t benefit-application-desk . && docker run -p 8080:8080 benefit-application-desk
```
