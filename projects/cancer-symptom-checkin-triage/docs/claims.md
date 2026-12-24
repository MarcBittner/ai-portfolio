# Claims

- "All people, clinics and readings are invented." | src/server/seed.ts:9 | read the seed data; no file or network input
- "All visitors share one database, so another visitor's changes can show up." | src/server/index.ts:7 | one store per process, no visitor id in any query
