FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY src ./src
COPY tests ./tests
COPY public ./public
RUN npm test

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production PORT=8080
# No runtime dependencies, so the package managers in the base image are dead weight with their own CVEs.
RUN apk upgrade --no-cache && adduser -D -u 1001 app && rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx /opt/yarn*
COPY --from=build /app/dist/src ./dist/src
COPY public ./public
USER app
EXPOSE 8080
CMD ["node", "dist/src/server.js"]
