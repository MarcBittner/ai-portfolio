# product-master-crossref-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://product-master-crossref-desk-demo.tanglement.dev

![product master screen with a cross-reference lookup](docs/screenshot.png)

A plumbing and waterworks distributor gets the same valve from a manufacturer, its own product system, an acquired company and a branch, under four different numbers. This desk turns those rows into one trusted item, keeps every old number pointing at it, and asks a person before doing anything doubtful. The products, companies and numbers are invented.

## Try it

1. Press **Find golden item** with `AQ-7781`, an acquired company's number. You see item **GI-10001**, which feed supplied each field, and every other number for the same valve.
2. Under **Match review**, press **Same item: merge** on the first card (score 0.78, a branch row). **Golden items** drops from 18 to 17.
3. Under **Classify and enrich**, press **Suggest with AI** on the first card, `PRV 3/4 BRS FIP 25-75 ADJ`. The suggestion says which model answered and lists anything the checks dropped.
4. Check the category in the list next to it, then press **Accept category**. **No category** drops from 4 to 3.
5. In **Golden catalog**, press **GI-10025**, type `Mechanical joint` in **Missing connection** and press **Save connection**. **Required fields filled** rises to 100%.

**Run model evaluation** scores the model on six cryptic descriptions with known answers. **Reset sample data** starts over.

## Why it is built this way

- Only a shared valid UPC or a shared maker and part number merges on its own. Look-alikes wait for a person, because a wrong merge is harder to undo than a late one. A size or material clash blocks a merge even when the UPC matches.
- Survivorship is one SQL query with a feed priority per field, so anyone can read why a value won.
- The model only suggests. Code checks that the category exists and that each attribute is quoted from the source and allowed. A person approves.
- Matching and the model are both scored on screen against known answers, including what they miss.

## Technical details

- Python 3.11, FastAPI (`/docs`), DuckDB for the survivorship query, plain HTML and JavaScript.
- `core.py` does matching and clustering, `rules.py` holds the taxonomy and attribute parsing, `ai.py` holds the model call and its checks.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint, a small model that is often wrong on hard lines. Without it a keyword guess is used and labelled.
- The evaluation lines were written by hand so that the keyword rules cannot place them. Six cases show the method, not an accuracy figure.
- Tests (pytest, run in CI): UPC check digit, parsing, merge and reject, survivorship, the model checks, the API flow.
- Not included: Databricks or a commercial MDM platform, sign-in, saved data. Changes live in memory, visitors share them, and a restart resets.

```sh
docker build -t product-master-desk . && docker run -p 8080:8080 product-master-desk
```
