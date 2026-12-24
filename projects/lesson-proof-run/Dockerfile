FROM oven/bun:1-slim AS bun

FROM node:22-bookworm-slim AS build
COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun
WORKDIR /app
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN bun run build

FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun
WORKDIR /app
COPY --from=build /app/.next/standalone ./.next/standalone
COPY --from=build /app/dist ./dist
COPY supabase ./supabase
COPY data ./data
COPY lessons ./lessons
COPY reserve ./reserve
COPY eval ./eval
COPY start.sh ./start.sh
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
