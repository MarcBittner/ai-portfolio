FROM node:22-slim
WORKDIR /app
COPY package.json server.mjs ./
COPY web/ ./web/
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "server.mjs"]
