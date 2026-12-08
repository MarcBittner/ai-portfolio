# Contract clause negotiator

Paste a contract. It finds the risky clauses, says why in plain words, drafts counter-wording, answers questions
with the clause number, and sends nothing until a person approves it.

Live: https://contract-clause-negotiator.demo.tanglement.ai

## Try it (about three minutes)

1. The one-sided subscription draft is already loaded. Click **Review contract**.
2. Read the findings. "show clause" jumps to the wording each one came from.
3. On **Termination For Convenience**, click **Draft counter-wording**. The label says which model answered.
4. Click **Send to counterparty**: it is blocked. Approve the draft and send again.
5. Click **Ask** to use the prepared question. The answer cites a clause.
6. Load **Draft with a trap for AI reviewers** and review it. The planted instruction is flagged and changes nothing.
7. Load **Balanced services agreement** and ask its prepared question. It says the contract does not cover it.
8. Scroll to the score table.

## How good it is

Scored on 51 real contracts the classifier never saw, from the public CUAD set. Recall is the share of
lawyer-labelled clauses found, averaged over 12 clause types.

| Method | Recall | Precision |
|---|---|---|
| Keyword patterns | 38% | 45% |
| BM25 search | 68% | 21% |
| Trained classifier | 80% | 34% |

Precision is low. The classifier is tuned to miss less, and a playbook rule must also match the wording before the
app raises a finding. Two clause types have only six test examples, so their numbers are noisy. The table scores
clause finding only, not the playbook rules or the model's drafting.

## Why it is built this way

- **A trained classifier finds clauses.** It is fast, costs nothing per contract and can be measured.
- **Code decides the risk.** Severity and the negotiating position come from rules a lawyer can read.
- **The model only writes.** Its draft is rejected if it changes a number, drops the position or is cut off; its
  answer is rejected if it cites a clause it was not given. The playbook wording or the clause itself is shown instead.
- **A person sends.** Every draft needs an approve or reject, and each step is written to an audit trail.

Not legal advice. The sample contracts are fictional. Do not paste confidential text into the public demo.

## Technical details

**Stack:** TypeScript, Express, GraphQL (`/graphql`), React, optional MongoDB, Docker on Node 22.

```
docker build -t negotiator . && docker run -p 8080:8080 negotiator
# or
npm ci && npm run build && npm run train && npm start
npm test                                                    # includes the recall gate
MONGODB_TEST_URI=mongodb://localhost:27017 npm test         # API flow on a real MongoDB
```

| Variable | Effect |
|---|---|
| `LLM_GATEWAY_URL` | OpenAI-compatible endpoint. Unset: playbook wording and quoted clauses only. |
| `MONGODB_URI` | Keep review sessions in MongoDB (expire after a day). Unset: in memory, as in the live demo. |

**Classifier:** one logistic regression per clause type over word and word-pair TF-IDF, written in
`src/ml.ts` with no ML library. Training takes seconds and runs at image build. Decision thresholds are chosen for
F2 on training contracts held back for that purpose; the test contracts are not used for any choice. In the app, a
clause whose wording also matches the type's keyword pattern passes at a third of the threshold; the table above is
the classifier alone. The test gate fails below 75% average recall or 60% for any type.

**Retrieval:** drafting retrieves wording of the same clause type from the training contracts (BM25). Questions
retrieve clauses of the current contract and abstain, with no model call, when too little of the question matches.

**Data:** [CUAD v1](https://www.atticusprojectai.org/cuad) by The Atticus Project, CC BY 4.0. Changes made: split
into clauses, 12 of 41 label types kept, party names, emails and phone numbers masked, unlabelled training clauses
sampled, every second test contract used. Rebuild with `scripts/prepare-data.ts`.

**Limits:** English only; plain text only; a 60,000 character cap; the playbook is a sample, not a firm's real one.
