FROM node:22-slim
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* && rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /opt/yarn*
WORKDIR /app
COPY package.json ./
COPY src ./src
COPY static ./static
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "src/server.ts"]
