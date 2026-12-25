FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM ruby:3.4 AS gems
WORKDIR /app
ENV BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1
COPY Gemfile Gemfile.lock ./
RUN bundle install --jobs 4 && rm -rf vendor/bundle/ruby/*/cache

FROM ruby:3.4-slim
WORKDIR /app
ENV RAILS_ENV=production BUNDLE_WITHOUT=test BUNDLE_DEPLOYMENT=1 PORT=8080 LANG=C.UTF-8 MALLOC_ARENA_MAX=2
COPY --from=gems /app/vendor ./vendor
COPY . .
COPY --from=web /web/dist ./public
# The sample log is built into the image and opened read-only, so a start has nothing to load.
RUN BUILD_SAMPLE=1 SECRET_KEY_BASE=build DISABLE_DATABASE_ENVIRONMENT_CHECK=1 bin/rails db:schema:load db:seed \
 && rm -f db/*-wal db/*-shm && mkdir -p tmp log && useradd --create-home --uid 1001 app && chown -R app tmp log
USER app
EXPOSE 8080
CMD ["sh", "start.sh"]
