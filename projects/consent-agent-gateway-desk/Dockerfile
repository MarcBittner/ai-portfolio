FROM ruby:3.3-slim AS gems
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libyaml-dev libsqlite3-dev
WORKDIR /app
ENV BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache vendor/bundle/ruby/*/cache

FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libyaml-0-2 libsqlite3-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV BOOTSNAP_CACHE_DIR=/tmp/bootsnap TMPDIR=/tmp RAILS_ENV=production BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1 RAILS_LOG_TO_STDOUT=1 PORT=8080
COPY --from=gems /usr/local/bundle /usr/local/bundle
COPY --from=gems /app/vendor ./vendor
COPY . .
RUN SECRET_KEY_BASE=precompile bin/rails assets:precompile \
 && mkdir -p tmp log && useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "export SECRET_KEY_BASE=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \\n') && bin/rails db:prepare && exec bundle exec puma -C config/puma.rb"]
