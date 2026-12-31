FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV NODE_ENV=production PORT=8080 PGDATA=/home/node/pg
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY src ./src
COPY start.sh ./
USER node
RUN /usr/lib/postgresql/*/bin/initdb -D "$PGDATA" --auth=trust -E UTF8 >/dev/null
EXPOSE 8080
CMD ["sh", "start.sh"]
