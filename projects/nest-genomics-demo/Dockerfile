FROM node:20-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY web/package.json web/package-lock.json web/
RUN npm --prefix web ci
COPY . .
RUN npm run build && npm prune --omit=dev

FROM node:20-bookworm-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends postgresql \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1001 app && mkdir -p /data && chown app /data
WORKDIR /app
ENV NODE_ENV=production PORT=8080 PGHOST=/tmp PGUSER=app PGDATABASE=nestgen PGDATA_DIR=/data/pg DEMO_RESET_DB=1
COPY --from=build --chown=app /app/node_modules node_modules
COPY --from=build --chown=app /app/dist dist
COPY --from=build --chown=app /app/web/dist web/dist
COPY --chown=app bin bin
USER app
EXPOSE 8080
HEALTHCHECK --start-period=60s CMD node -e "fetch('http://127.0.0.1:'+process.env.PORT+'/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["bin/start.sh"]
