FROM ruby:3.3-slim AS gems
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libyaml-dev
WORKDIR /app
ENV BUNDLE_DEPLOYMENT=1
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache vendor/bundle/ruby/*/cache

FROM ruby:3.3-slim
WORKDIR /app
ENV TMPDIR=/tmp RAILS_ENV=production BUNDLE_DEPLOYMENT=1 PORT=8080
COPY --from=gems /usr/local/bundle /usr/local/bundle
COPY --from=gems /app/vendor ./vendor
COPY . .
RUN mkdir -p tmp log && useradd --create-home --uid 1001 app && chown app tmp log
USER app
EXPOSE 8080
CMD ["sh", "-c", "export SECRET_KEY_BASE=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \\n') && exec bundle exec puma -C config/puma.rb"]
