FROM node:22-slim
WORKDIR /app
COPY package.json ./
COPY app/ app/
COPY src/ src/
COPY public/ public/
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "src/server.js"]
