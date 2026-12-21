FROM elixir:1.17 AS build
ENV MIX_ENV=prod
WORKDIR /app
RUN mix local.hex --force && mix local.rebar --force
COPY mix.exs mix.lock* ./
COPY config config
RUN mix deps.get --only prod && mix deps.compile
COPY lib lib
COPY priv priv
RUN mix release

FROM elixir:1.17-slim
RUN useradd --system --uid 10001 app
COPY --from=build /app/_build/prod/rel/core /opt/core
ENV PORT=8080 RELEASE_TMP=/tmp HOME=/tmp
USER app
EXPOSE 8080
CMD ["/opt/core/bin/core", "start"]
