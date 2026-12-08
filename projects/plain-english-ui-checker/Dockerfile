FROM node:20-bookworm-slim
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-pw NODE_ENV=production PORT=8080 DATA_DIR=/tmp
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --include=dev && npx playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*
COPY tsconfig.json ./
COPY src ./src
COPY tests ./tests
COPY public ./public
RUN npx tsc && npm prune --omit=dev && rm -rf tests
RUN useradd --create-home --uid 1001 app && chown -R app /app
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD node -e "fetch('http://127.0.0.1:'+process.env.PORT+'/health').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"
CMD ["node", "dist/src/server.js"]
