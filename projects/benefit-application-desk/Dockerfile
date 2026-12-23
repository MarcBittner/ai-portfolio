FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build -- --outdir=/out

FROM ruby:3.3-slim AS gems
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libyaml-dev libpq-dev
WORKDIR /app
ENV BUNDLE_WITHOUT=test
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache

FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libyaml-0-2 libpq5 postgresql && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV RAILS_ENV=production BUNDLE_WITHOUT=test PORT=8080 LANG=C.UTF-8
COPY --from=gems /usr/local/bundle /usr/local/bundle
COPY . .
COPY --from=web /out ./public/assets
RUN useradd --create-home --uid 1001 app && mkdir -p tmp log && chown -R app tmp log
USER app
EXPOSE 8080
HEALTHCHECK --start-period=60s CMD ruby -rnet/http -e 'exit Net::HTTP.get_response(URI("http://127.0.0.1:#{ENV["PORT"]}/health")).code == "200" ? 0 : 1'
CMD ["bin/start"]
