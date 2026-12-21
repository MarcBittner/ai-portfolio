FROM node:20-slim AS web
WORKDIR /build
RUN npm install --no-audit --no-fund react@18.3.1 react-dom@18.3.1 esbuild@0.24.2
COPY web ./web
RUN npx esbuild web/app.jsx --bundle --minify --define:process.env.NODE_ENV='"production"' --outfile=app.js

FROM node:20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
RUN useradd --create-home --uid 1001 app
COPY src ./src
COPY package.json ./
COPY public ./public
COPY --from=web /build/app.js ./public/app.js
USER app
EXPOSE 8080
CMD ["node", "src/server.js"]
