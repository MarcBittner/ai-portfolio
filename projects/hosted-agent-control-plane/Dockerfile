FROM node:24-slim
WORKDIR /app
COPY package.json ./
COPY src ./src
COPY public ./public
USER node
ENV PORT=8080
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "src/server.ts"]
