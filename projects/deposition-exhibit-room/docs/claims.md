# Claims checked

- "Speed is measured, not claimed. The search page asks PostgreSQL to time the same count with the text index and without it, on each visit." | app/models/production_page.rb:search | browser walk of the three example searches showed both timings
- "Text search over 20,000 invented pages, timed with and without the index" | app/models/production_page.rb:PAGES | walk: front page and search page show 20,000
