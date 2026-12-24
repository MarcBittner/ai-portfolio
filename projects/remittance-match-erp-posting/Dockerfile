FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends postgresql-17 redis-server libyaml-0-2 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY Gemfile Gemfile.lock ./
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends gcc make libc6-dev libyaml-dev \
 && BUNDLE_WITHOUT=test bundle install --jobs 4 && rm -rf /usr/local/bundle/cache \
 && apt-get purge -y -qq --auto-remove gcc make libc6-dev libyaml-dev && rm -rf /var/lib/apt/lists/*
COPY . .
RUN useradd --create-home --uid 1001 app && mkdir -p tmp log && chown -R app tmp log
ENV PORT=8080 PG_BIN=/usr/lib/postgresql/17/bin RAILS_ENV=production BUNDLE_WITHOUT=test LANG=C.UTF-8 MALLOC_ARENA_MAX=2
USER app
EXPOSE 8080
CMD ["./start.sh"]
