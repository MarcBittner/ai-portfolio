FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libyaml-0-2 libpq5 postgresql && rm -rf /var/lib/apt/lists/*
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libpq-dev libyaml-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV RAILS_ENV=production BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1 DISABLE_DATABASE_ENVIRONMENT_CHECK=1 PORT=8080 LANG=C.UTF-8
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache
COPY . .
COPY --from=web /web/dist ./public
RUN mkdir -p tmp log && useradd --create-home --uid 1001 app && chown app tmp log
USER app
RUN $(ls -d /usr/lib/postgresql/*/bin)/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
