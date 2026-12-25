# Claims

- "**The model reads and the code does the money math.**" | convex/lib/reconcile.ts:79 | /api/extract locally: CONC-60 10 x 6.5 printed 85 gave mathOk false, computed 65
- "**A line that matches no purchase order line is not green.**" | convex/lib/reconcile.ts:151 | /api/extract locally: PIPE-2 (catalog only) came back yellow
- "**Prices above the lower rate are flagged.**" | convex/lib/reconcile.ts:163 | /api/extract locally: BRK-200 at 4.30 against 4.20 came back green with recoverableUsd 10
- "**It runs without a model.**" | convex/lib/llm.ts:1 | /api/extract locally with no keys: provider mock; prose text gave zero lines; parse.ts takes six or more cells
- "More than 3% over is yellow and more than 10% over is red." | convex/lib/reconcile.ts:38 | demo page: 3.6% yellow, 10.8% red
- "The demo route reads the first 4,000 characters" | app/api/extract/route.ts:12 | read the code

- "The two sample lines come back red, with $180.00 and $1,040.00 recoverable." | app/demo/LiveExtract.tsx:24 | pressed the button on the live demo: $180.00 and $1,040.00, both red
- "In the text box, change 6240.00 to 5900.00 and press **Extract and reconcile** again." | app/demo/LiveExtract.tsx:28 | on the live demo, then read the reason shown

## Not run

The signed-in workspace (no accounts here or on the live address).

## Pictures

Pending.
