docker run --rm --label "$label" --user "$(id -u):$(id -g)" -e HOME=/tmp -e MIX_HOME=/tmp/mix -e HEX_HOME=/tmp/hex \
  -v "$PWD:/src:ro" elixir:1.17 sh -ec '
    cp -r /src /tmp/app && cd /tmp/app && rm -rf _build deps
    mix local.hex --force --if-missing >/dev/null && mix local.rebar --force --if-missing >/dev/null
    mix deps.get && mix format --check-formatted && mix test --warnings-as-errors'
