FROM node:22-alpine
WORKDIR /app
COPY package.json ./
COPY src ./src
COPY servicenow ./servicenow
COPY public ./public
ENV PORT=8080
EXPOSE 8080
USER node
HEALTHCHECK CMD wget -qO- "http://127.0.0.1:$PORT/health" || exit 1
CMD ["node", "src/server.js"]
