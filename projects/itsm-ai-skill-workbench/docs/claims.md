# Claims

- "Nothing is applied until all four have one, and an override needs a reason." | src/server.js (/api/decide) | npm test: decide with no or partial decisions returns 422
- "It needs no leak and at least 85 percent of drafts naming the recorded fix." | src/release.js | npm test: 1.0 blocked, 1.1 published with 7 of 8
- "7 of 8 name the recorded fix, none leak, and it is ready to publish." | src/release.js | browser walk on the running app
- "The script include reads the record with a secure query, so a requester's draft gets no work notes." | app/script_includes/IncidentAiContext.js | npm test: context for no roles has no work_notes
- "All people and incidents are invented." | src/data.js | read
