# ci-tools: node
# The procedures are run on a real SQL Server 2022; 2022-latest does not start on the PARADOX WSL kernel.
password="Ci1-$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')"
ci_container 1433 '/opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -b -Q "SELECT 1"' \
  -e ACCEPT_EULA=Y -e MSSQL_PID=Developer -e MSSQL_MEMORY_LIMIT_MB=1500 -e "MSSQL_SA_PASSWORD=$password" \
  mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export MSSQL_PORT="$CI_PORT" MSSQL_PASSWORD="$password"
ci_default
