FROM ruby:3.3-slim AS gems
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libpq-dev libyaml-dev
WORKDIR /app
ENV BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache vendor/bundle/ruby/*/cache

FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libpq5 libyaml-0-2 postgresql redis-server && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV TMPDIR=/tmp RAILS_ENV=production BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1 DISABLE_DATABASE_ENVIRONMENT_CHECK=1 PORT=8080
COPY --from=gems /usr/local/bundle /usr/local/bundle
COPY --from=gems /app/vendor ./vendor
COPY . .
RUN mkdir -p tmp log && useradd --create-home --uid 1001 app && chown -R app tmp log
USER app
EXPOSE 8080
CMD ["bin/start"]
