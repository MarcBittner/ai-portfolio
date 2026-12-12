FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
      build-essential libyaml-dev libpq-dev postgresql-17 redis-server \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV BOOTSNAP_CACHE_DIR=/tmp/bootsnap TMPDIR=/tmp RAILS_ENV=production BUNDLE_WITHOUT=test PORT=8080 LANG=C.UTF-8 \
    PGDATA_DIR=/data/pg REDIS_URL=redis://127.0.0.1:6379/0
COPY Gemfile ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache
COPY . .
RUN SECRET_KEY_BASE_DUMMY=1 BOOTSNAP_CACHE_DIR=/tmp/bootsnap bin/rails assets:precompile \
 && rm -rf /tmp/bootsnap \
 && useradd --create-home --uid 1001 app && mkdir -p /data tmp log && chown -R app /data tmp log
USER app
EXPOSE 8080
HEALTHCHECK --start-period=60s CMD ruby -rnet/http -e 'exit Net::HTTP.get_response(URI("http://127.0.0.1:#{ENV["PORT"]}/health")).code == "200" ? 0 : 1'
CMD ["bin/start"]
