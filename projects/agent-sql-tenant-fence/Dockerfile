FROM node:22-trixie-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev

FROM postgres:17-trixie
COPY --from=build /usr/local/bin/node /usr/local/bin/node
RUN ln -s /usr/lib/postgresql/17/bin /opt/pgbin && install -d -o postgres -g postgres /opt/pg
USER postgres
RUN /opt/pgbin/initdb -D /opt/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/src ./src
COPY --from=build /app/web/dist ./web/dist
COPY start.sh ./
ENV PORT=8080 NODE_ENV=production
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "start.sh"]
