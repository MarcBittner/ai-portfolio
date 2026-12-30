# Branch sync desk

Plans backports and forward-ports across release branches before a bot opens them: which picks merge,
which merge but would not build, which earlier change is missing, and which need a person.

The repository, its changes and its branches are invented. Nothing is pushed anywhere.

**Live demo: [branch-sync-desk-demo.tanglement.dev](https://branch-sync-desk-demo.tanglement.dev)**

## Try it

1. The page opens with two changes planned into two release branches: two ports stop.
2. Press **Add #49 and plan again**, then **Add #44 and plan again**.
3. Tick `#50` and the branch `main`: edit the conflicted file and press **Settle this file**.
4. Tick `#55` and read why a workflow change is held.

## How it works

- `src/merge.ts` is a line-based three-way merge; `src/plan.ts` applies the picks in order and writes the script.
- A missing earlier change is found by trying one or two of them until the pick merges and builds.
- Limits: "builds" means only that relative TypeScript imports resolve, the merge is not git's (no renames),
  and the planner reads a built-in repository, not yours.

## Run

```
npm install
npm test
npm start
```
