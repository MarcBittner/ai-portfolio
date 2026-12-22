FROM ruby:3.3-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential libyaml-dev libsqlite3-dev \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV BOOTSNAP_CACHE_DIR=/tmp/bootsnap TMPDIR=/tmp RAILS_ENV=production BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1 DISABLE_DATABASE_ENVIRONMENT_CHECK=1 PORT=8080
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf /usr/local/bundle/cache
COPY . .
RUN SECRET_KEY_BASE_DUMMY=1 bin/rails assets:precompile \
 && mkdir -p tmp log && useradd --create-home --uid 1001 app && chown -R app tmp log
USER app
EXPOSE 8080
HEALTHCHECK CMD ruby -rnet/http -e 'exit Net::HTTP.get_response(URI("http://127.0.0.1:#{ENV["PORT"]}/health")).code == "200" ? 0 : 1'
CMD ["sh", "-c", "export SECRET_KEY_BASE=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \\n') && bin/rails db:schema:load && exec bundle exec puma -C config/puma.rb"]
