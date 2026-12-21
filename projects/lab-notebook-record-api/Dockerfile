FROM node:20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
RUN useradd --create-home --uid 1001 app
COPY package.json ./
COPY src ./src
COPY tests ./tests
COPY public ./public
USER app
EXPOSE 8080
CMD ["node", "src/server.js"]
