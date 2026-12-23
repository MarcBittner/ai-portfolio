# ci-tools: dotnet node java
out=$(mktemp -d)
javac -d "$out" legacy/src/legacy/*.java legacy/test/legacy/*.java
java -cp "$out" legacy.RulesCheck

legacy_port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
java -Xmx64m -cp "$out" legacy.LegacyServer "$legacy_port" &
legacy_pid=$!
trap 'kill "$legacy_pid"' EXIT
export LEGACY_URL="http://127.0.0.1:$legacy_port"

password='Ci-Only-Passw0rd!'
# 2022-latest does not start on the PARADOX WSL kernel; CU16 does.
ci_container 1433 "/opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P '$password' -Q 'SELECT 1' -b -l 3" \
  -e ACCEPT_EULA=Y -e "MSSQL_SA_PASSWORD=$password" \
  mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export MIGRATION_SQL="Server=localhost,$CI_PORT;Database=master;User Id=sa;Password=$password;TrustServerCertificate=True;Encrypt=False"
ci_default
