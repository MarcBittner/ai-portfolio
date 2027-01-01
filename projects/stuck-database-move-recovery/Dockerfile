# PostgreSQL comes from its official image: the programs, and the system libraries the Ruby image lacks.
FROM postgres:15-bookworm AS postgres
RUN set -e; mkdir -p /out/syslib /out/15/bin; cd /usr/lib/postgresql/15; \
    for p in postgres initdb pg_ctl pg_basebackup pg_controldata psql; do cp -L bin/$p /out/15/bin/; done; \
    cp -r lib /out/15/lib; rm -rf /out/15/lib/bitcode /out/15/lib/llvmjit*; \
    ldd /out/15/bin/* /out/15/lib/libpqwalreceiver.so /out/15/lib/dict_snowball.so /out/15/lib/plpgsql.so \
      | awk '$3 ~ /^\// {print $3}' | sort -u | grep -vE '/(libc|libm|libresolv)\.so' | xargs -I{} cp -L {} /out/syslib/

FROM ruby:3.3-bookworm AS gems
WORKDIR /app
COPY Gemfile Gemfile.lock ./
RUN bundle config set --global frozen true && bundle install -j4 --quiet

FROM ruby:3.3-slim-bookworm AS base
COPY --from=postgres /out/15 /usr/lib/postgresql/15
COPY --from=postgres /out/syslib /usr/lib/postgresql/syslib
COPY --from=postgres /usr/share/postgresql /usr/share/postgresql
COPY --from=gems /usr/local/bundle /usr/local/bundle
RUN echo /usr/lib/postgresql/syslib >/etc/ld.so.conf.d/zz-postgresql.conf && ldconfig \
 && useradd --create-home --uid 1001 app && mkdir /app && chown app /app
USER app
WORKDIR /app
ENV PORT=8080 PGUSER=app PG_TEMPLATE=/app/template RUBYLIB=/app/lib MALLOC_ARENA_MAX=2
COPY bin/make-template /app/bin/make-template
RUN bin/make-template /app/template
COPY Gemfile Gemfile.lock ./

FROM base AS test
COPY . .
CMD ["bundle", "exec", "rake", "test"]

FROM base
COPY config.ru puma.rb ./
COPY lib ./lib
COPY public ./public
COPY data ./data
EXPOSE 8080
CMD ["bundle", "exec", "puma", "-C", "puma.rb"]
