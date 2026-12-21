# ci-tools: go node
(cd code/git-encrypt && ci_go)
cd demo-site
npm install --no-audit --no-fund --no-package-lock
npx prisma generate
npx tsc --noEmit
