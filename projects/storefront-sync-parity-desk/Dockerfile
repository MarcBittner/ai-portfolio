FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential curl \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV BUNDLE_WITHOUT=test PORT=8080 TMPDIR=/tmp
COPY Gemfile ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache
COPY config.ru ./
COPY lib ./lib
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec bundle exec puma -b tcp://0.0.0.0:${PORT} -w 0 -t 1:4 config.ru"]
