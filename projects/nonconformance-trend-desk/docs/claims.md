# Claims for review

## Bold claims

- "The control limit is based on the first 16 weeks." | src/ncrdesk/analysis.py:71 | read the baseline; live chart showed weeks above the line in the rising group
- "Records are checked before analysis." | src/ncrdesk/analysis.py:18 | live demo listed 4 held back records with the four reasons; tests pass
- "Earlier fixes come from closed records." | src/ncrdesk/analysis.py:107 | local call: "Harness connector housing cracked" returned a crimp height record at 0.27
- "The draft report is assembled from records." | src/ncrdesk/analysis.py:135 | drafted the report on the live address; read the function
- "Groups are a starting point." | src/ncrdesk/analysis.py:50 | live demo: 5 groups, silhouette 0.45

## Numbers

- "Under **Data and model checks**, read which four records were held back and why, then press **Export clean records (CSV for Power BI)**." | src/ncrdesk/data.py:93 | ran the step on the live address: four rows, then nonconformances.csv downloaded
- "One is quoted per distinct corrective action, up to three, above a similarity floor." | src/ncrdesk/analysis.py:107 | read the limit of 3 and the floor of 0.12
- "The app tries three to eight groups and keeps the number with the best silhouette score." | src/ncrdesk/analysis.py:53 | read the loop
- "a group is marked Rising when at least two of its last 12 weeks are above its limit and the last 12 weeks hold more findings than the 12 before." | src/ncrdesk/analysis.py:100 | read the condition; live demo marked one group Rising

## Not run

- Nothing. Try it steps 1 to 5 were run on the live address; install and tests in a copy of the folder.

## Pictures

- pending

## Unsure

- None.
