FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends postgresql-17 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY Gemfile ./
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends gcc make libc6-dev \
 && bundle install --jobs 4 && rm -rf /usr/local/bundle/cache \
 && apt-get purge -y -qq --auto-remove gcc make libc6-dev && rm -rf /var/lib/apt/lists/*
COPY . .
RUN useradd --create-home --uid 1001 app && mkdir /data && chown app /data
ENV PORT=8080 PGDATA_DIR=/data/pg PG_BIN=/usr/lib/postgresql/17/bin LANG=C.UTF-8
USER app
EXPOSE 8080
CMD ["ruby", "server.rb"]
