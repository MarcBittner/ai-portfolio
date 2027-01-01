FROM node:22-slim AS web
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json vite.config.ts index.html ./
COPY src/ src/
COPY public/ public/
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY server.py ./
COPY --from=web /web/dist ./dist
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "server"]
