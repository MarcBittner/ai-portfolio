# ci-tools: node dotnet
# Every API test runs twice: in memory and against a throwaway SQL Server.
password="Ci1-$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n')"
ci_container 1433 '/opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -b -Q "SELECT 1"' \
  -e ACCEPT_EULA=Y -e MSSQL_PID=Developer -e MSSQL_MEMORY_LIMIT_MB=1500 -e "MSSQL_SA_PASSWORD=$password" \
  mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export SQLSERVER_CONNECTION="Server=127.0.0.1,$CI_PORT;Database=upfit;User Id=sa;Password=$password;TrustServerCertificate=true"
ci_default
