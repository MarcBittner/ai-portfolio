FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY tsconfig.json ./
COPY src src
COPY test test
RUN npx tsc

FROM node:20-alpine
WORKDIR /app
RUN adduser -D -u 1001 app
COPY --from=build /app/dist/src dist/src
COPY public public
ENV PORT=8080 NODE_ENV=production
USER app
EXPOSE 8080
CMD ["node","dist/src/server.js"]
