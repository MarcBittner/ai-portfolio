# table-grounded-document-qa

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://table-grounded-document-qa-demo.tanglement.dev

![a question answered three ways, with the cited cell marked on page 2](docs/screenshot.png)

A software agent that reads a business report as plain text loses the column headings, the page break and the line that says "amounts in thousands". It then quotes a wrong number with full confidence. This demo reads the tables from their layout, answers the question, and marks the cell the answer came from, or says it cannot answer. All documents and figures are invented.

## Try it

1. Open the page. **Row on a later page** is already pressed: *Plain text* says 908 (wrong), the other two readings say 908,000, and the cell is boxed on page 2, under a table that started on page 1.
2. Press **Two-cell calculation**. Two cells are boxed and the steps under *Layout + PyTorch* show the subtraction and the units.
3. In **Document**, choose **A style the model never trained on**, then press **Totals row**. The hand-written rules do not recognise the totals label and decline. The small PyTorch model reads it.
4. Press **Reworded row name**. The question uses different words from the table, and both table readings say *Not answered*. This is a known miss.
5. Choose the first document again, press **Download this PDF**, pick that file in **Upload PDF**, type `What was Q2 revenue at Foxglove Park?` and press **Ask**. Expect 693,000.

## Why it is built this way

- Every answer carries the page and box of the cells it used, so a person can check it in seconds. With no matching row and column, it declines.
- A small PyTorch model decides what each line is (heading, header, data, total, note). Hand-written rules do the same job beside it, so you can see what the model adds.
- The server runs the two trained layers in NumPy. PyTorch is used only to train at build time, which keeps the running service near 120 MB.
- The benchmark has a second set in a restyled layout that training never saw, and question types the system is known to fail.

## Results

Correct answers out of questions asked, 40 generated reports per set. The full table is on the page.

| Question type, restyled set | Plain text | Layout + rules | Layout + PyTorch |
| --- | --- | --- | --- |
| Table lookup | 0 / 120 | 105 / 120 | 120 / 120 |
| Row on a later page | 0 / 34 | 34 / 34 | 34 / 34 |
| Totals row | 0 / 40 | 0 / 40 | 25 / 40 |
| Reworded row name | 0 / 40 | 0 / 40 | 0 / 40 |

The documents come from one generator, including the restyled ones. These numbers show how the three readings differ on these cases, not how they would do on real filings.

## Technical details

- Python, FastAPI, pdfplumber for words and positions, pypdfium2 for page images, PyTorch for training, one HTML page.
- Pipeline: words to lines and cells, a role for each line, tables with stacked headers, continuation pages, units and footnotes, then row and column matching.
- "Plain text" is a deliberately simple baseline: it picks the best matching line of extracted text and reads a number from it.
- Question matching is by words, with no embeddings, language model or vision model.
- Uploads: text PDFs up to 2 MB and 8 pages. The last five are kept in memory. Scanned pages are refused.
- Tests (pytest) cover continued tables, units, footnotes, refusals, uploads and bad files.

```sh
docker build -t table-grounded-document-qa . && docker run -p 8080:8080 table-grounded-document-qa
```
