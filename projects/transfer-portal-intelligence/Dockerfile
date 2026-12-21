FROM --platform=$BUILDPLATFORM node:22-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json ./
RUN npm install --no-audit --no-fund
COPY . .
RUN [ -f commit.txt ] || echo dev > commit.txt
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080 HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1 NODE_OPTIONS=--max-old-space-size=300
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/commit.txt ./commit.txt
COPY --from=build /app/node_modules/@electric-sql/pglite ./node_modules/@electric-sql/pglite
USER node
EXPOSE 8080
CMD ["node", "server.js"]
