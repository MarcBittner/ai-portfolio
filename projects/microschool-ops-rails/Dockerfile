FROM ruby:3.3-slim AS gems
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libyaml-dev libpq-dev
ENV BUNDLE_WITHOUT=test
WORKDIR /app
COPY Gemfile ./
# The gem versions of the live demo. Under this name CI, which resolves its own, does not read them.
COPY Gemfile.image.lock Gemfile.lock
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache

FROM ruby:3.3-slim
# The LLVM libraries serve only PostgreSQL's JIT, which it skips when they are absent.
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libpq5 libyaml-0-2 postgresql-17 redis-server \
 && rm -rf /var/lib/apt/lists/* /usr/lib/*-linux-gnu/libLLVM* /usr/lib/llvm-*/lib /usr/lib/*-linux-gnu/libz3* /usr/lib/postgresql/17/lib/llvmjit* /usr/lib/postgresql/17/lib/bitcode
WORKDIR /app
ENV BOOTSNAP_CACHE_DIR=/tmp/bootsnap TMPDIR=/tmp RAILS_ENV=production BUNDLE_WITHOUT=test PORT=8080 LANG=C.UTF-8 \
    PGDATA_DIR=/data/pg REDIS_URL=redis://127.0.0.1:6379/0
COPY --from=gems /usr/local/bundle /usr/local/bundle
COPY . .
COPY --from=gems /app/Gemfile.lock ./
RUN SECRET_KEY_BASE_DUMMY=1 BOOTSNAP_CACHE_DIR=/tmp/bootsnap bin/rails assets:precompile \
 && rm -rf /tmp/bootsnap \
 && useradd --create-home --uid 1001 app && mkdir -p /data tmp log && chown -R app /data tmp log
USER app
EXPOSE 8080
HEALTHCHECK --start-period=60s CMD ruby -rnet/http -e 'exit Net::HTTP.get_response(URI("http://127.0.0.1:#{ENV["PORT"]}/health")).code == "200" ? 0 : 1'
CMD ["bin/start"]
