FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ .
RUN OUT=/public npm run build

FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libyaml-0-2 libpq5 postgresql && rm -rf /var/lib/apt/lists/*
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libyaml-dev libpq-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV RAILS_ENV=production BUNDLE_WITHOUT=test PORT=8080 LANG=C.UTF-8 MALLOC_ARENA_MAX=2
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache
COPY app ./app
COPY bin ./bin
COPY config ./config
COPY db ./db
COPY config.ru Rakefile ./
COPY --from=web /public ./public
RUN useradd --create-home --uid 1001 app && mkdir -p tmp log && chown -R app tmp log db
USER app
EXPOSE 8080
CMD ["bin/start"]
