# shellcheck shell=bash
# ci-tools: node go
# Sourced by scripts/ci/run-project.sh. The shared workflow installs an older .NET and no oasdiff,
# so both are fetched here; the database tests then run twice, on SQLite and on SQL Server.

if ! dotnet --list-sdks 2>/dev/null | grep -q '^10\.'; then
  curl -fsSL https://dot.net/v1/dotnet-install.sh -o "$scratch/dotnet-install.sh"
  bash "$scratch/dotnet-install.sh" --channel 10.0 --install-dir "$scratch/dotnet" >/dev/null
  export DOTNET_ROOT="$scratch/dotnet" PATH="$scratch/dotnet:$PATH"
fi
GOBIN="$scratch/bin" go install github.com/oasdiff/oasdiff@v1.47.0
export OASDIFF="$scratch/bin/oasdiff" PATH="$scratch/bin:$PATH"

ci_default

# The same check the page runs, as a command: the rename must be stopped, its fix must pass.
dotnet publish src/Platform.Api -c Release -o "$scratch/app" >/dev/null
code=0
dotnet "$scratch/app/Platform.Api.dll" check rename-field || code=$?
[ "$code" = 1 ] || { echo "::error::rename-field should exit 1, got $code"; return 1; }
dotnet "$scratch/app/Platform.Api.dll" check rename-keep-old

# The database tests again, on a real SQL Server thrown away afterwards.
password="Ci-$(head -c 18 /dev/urandom | base64 | tr -dc 'a-zA-Z0-9')-7x"
ci_container 1433 "/opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P $password -Q 'select 1'" \
  -e ACCEPT_EULA=Y -e "MSSQL_SA_PASSWORD=$password" mcr.microsoft.com/mssql/server:2022-latest
TEST_SQLSERVER="Server=127.0.0.1,$CI_PORT;User Id=sa;Password=$password;TrustServerCertificate=true" \
  dotnet test tests/Platform.Tests
