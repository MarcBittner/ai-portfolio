```
Security Q&A (retrieval over the facts table; the model only phrases the answer)
  dev       answerable 12/12 correct fact   out of scope 4/4 declined
  held-out  answerable 9/9 correct fact   out of scope 2/3 declined
  misses: Can you promise delivery in two weeks?

Data-quality checks vs issues injected by the generator (8 seeds x 2 datasets)
  messy    injected  908  reported  908  precision 1.000  recall 1.000
  unknown  injected   97  reported   97  precision 1.000  recall 1.000
  dup      injected  133  reported  133  precision 1.000  recall 1.000
  no_time  injected  186  reported  186  precision 1.000  recall 1.000
  drift    injected  299  reported  282  precision 1.000  recall 0.943

Work-order delivery safety: 64/64 checks (unapproved never sent, retry after 503, second send is a duplicate, tampered body rejected)

Pilot validation at the chosen threshold (target precision 0.80), mean of 8 samples
  transmission  threshold 0.39  precision 0.894  recall 0.794
  distribution  threshold 0.40  precision 0.874  recall 0.746

Gates
  PASS  answer_hit       1.000 (min 0.85)
  PASS  abstain_correct  0.857 (min 0.85)
  PASS  quality_exact    1.000 (min 1.0)
  PASS  drift_recall     0.943 (min 0.9)
  PASS  delivery_checks  1.000 (min 1.0)
  PASS  pilot_precision  1.000 (min 0.85)
```
