FROM elixir:1.17-alpine AS build
ENV MIX_ENV=prod
WORKDIR /app
RUN mix local.hex --force && mix local.rebar --force
COPY mix.exs mix.lock* ./
COPY config config
RUN mix deps.get --only prod && mix deps.compile
COPY lib lib
COPY priv priv
RUN mix release

# The release carries its own Erlang runtime; this Alpine version must be the build image's.
FROM alpine:3.25
RUN apk add --no-cache libstdc++ libgcc ncurses-libs openssl && adduser -S -u 10001 app
COPY --from=build /app/_build/prod/rel/core /opt/core
ENV PORT=8080 RELEASE_TMP=/tmp HOME=/tmp LANG=C.UTF-8
USER app
EXPOSE 8080
CMD ["/opt/core/bin/core", "start"]
