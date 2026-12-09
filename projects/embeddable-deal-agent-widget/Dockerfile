FROM oven/bun:1-slim
WORKDIR /app
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile --production
COPY src src
COPY widget widget
COPY public public
RUN bun run build && bun src/snapshot.ts
ENV NODE_ENV=production PORT=8080
USER bun
EXPOSE 8080
CMD ["bun", "src/server.ts"]
