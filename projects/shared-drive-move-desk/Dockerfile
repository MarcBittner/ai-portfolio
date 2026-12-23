FROM node:20-alpine
WORKDIR /app
COPY package.json ./
COPY apps-script apps-script
COPY server server
COPY web web
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "server/index.js"]
