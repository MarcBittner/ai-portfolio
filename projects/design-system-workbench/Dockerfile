FROM node:20-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
USER root
RUN printf 'server {\n  listen 8080;\n  root /usr/share/nginx/html;\n  location /health { default_type text/plain; return 200 "ok"; }\n  location / { try_files $uri /index.html; }\n}\n' > /etc/nginx/conf.d/default.conf
USER 101
EXPOSE 8080
