bun install --frozen-lockfile
bun run typecheck
bun run build
for f in tests/*.test.ts; do bun test "$f"; done
