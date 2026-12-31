FROM node:22-alpine
WORKDIR /app
COPY package.json ./
COPY src src
COPY public public
USER node
ENV PORT=8080
EXPOSE 8080
CMD ["node", "--max-old-space-size=64", "src/server.js"]
