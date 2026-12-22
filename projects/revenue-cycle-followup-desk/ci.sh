ci_service postgres postgres:16-alpine
npm ci --no-audit --no-fund
npx prisma db execute --file prisma/migrations/0001_init/migration.sql --schema prisma/schema.prisma
ci_node
