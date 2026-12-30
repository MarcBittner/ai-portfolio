FROM node:22-alpine AS build
WORKDIR /app
COPY package.json tsconfig.json ./
RUN npm install --no-audit --no-fund
COPY src/ src/
COPY test/ test/
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV PORT=8080
COPY package.json ./
COPY --from=build /app/dist/src/ dist/src/
COPY public/ public/
USER node
EXPOSE 8080
CMD ["node", "dist/src/server.js"]
