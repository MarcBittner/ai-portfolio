FROM oven/bun:1-alpine AS bun

FROM node:22-alpine AS build
COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun
WORKDIR /app
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN bun run build

FROM node:22-alpine
# The start script names PostgreSQL 15's Debian path; Alpine has 17 at another one.
RUN apk add --no-cache bash postgresql17
RUN mkdir -p /usr/lib/postgresql/15 && ln -s /usr/libexec/postgresql17 /usr/lib/postgresql/15/bin
RUN adduser -D -u 1001 app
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
