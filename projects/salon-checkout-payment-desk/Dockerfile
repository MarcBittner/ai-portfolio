FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json tsconfig.json ./
RUN npm ci
COPY src/ src/
COPY test/ test/
RUN npm run build

FROM node:20-alpine
WORKDIR /app
COPY --from=build /app/dist/src/ /app/
RUN echo '{"type":"module"}' > /app/package.json
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "server.js"]
