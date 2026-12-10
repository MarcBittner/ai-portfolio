FROM oven/bun:1.1-alpine AS build
WORKDIR /app
COPY package.json bun.lockb ./
RUN bun install --frozen-lockfile
COPY . .
RUN bun run typecheck && bun test && bun run build

FROM oven/bun:1.1-alpine
WORKDIR /app
COPY package.json bun.lockb ./
RUN bun install --frozen-lockfile --production
COPY src/ src/
COPY web/index.html web/styles.css web/
COPY --from=build /app/dist/ dist/
ENV PORT=8080
USER bun
EXPOSE 8080
CMD ["bun", "run", "src/server.ts"]
