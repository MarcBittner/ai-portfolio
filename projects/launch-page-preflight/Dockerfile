FROM node:22-slim
WORKDIR /app
COPY package.json server.js ./
COPY lib ./lib
COPY public ./public
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "server.js"]
