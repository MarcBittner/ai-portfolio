FROM node:22-alpine AS web
WORKDIR /web
COPY package.json tsconfig.json build.mjs ./
RUN npm install --no-audit --no-fund
COPY engine/ engine/
COPY web/ web/
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY server.py ./
COPY --from=web /web/dist ./dist
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["python3", "-m", "server"]
