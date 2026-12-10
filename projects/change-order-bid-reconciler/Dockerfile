FROM node:22-bookworm-slim AS build
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openssl && rm -rf /var/lib/apt/lists/*
COPY package.json package-lock.json ./
COPY prisma ./prisma
RUN npm ci
COPY . .
RUN npm run typecheck && npm test && npm run build

FROM node:22-bookworm-slim AS runtime
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openssl postgresql && rm -rf /var/lib/apt/lists/*
ENV NODE_ENV=production PORT=8080 NEXT_TELEMETRY_DISABLED=1 \
    DATABASE_URL="postgresql://app@localhost:5432/app?host=/tmp"
RUN useradd --create-home --uid 1001 app && mkdir /data && chown app /data
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/node_modules/.prisma ./node_modules/.prisma
COPY prisma ./prisma
COPY start.sh ./
USER app
EXPOSE 8080
CMD ["sh", "start.sh"]
