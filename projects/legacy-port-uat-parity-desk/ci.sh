# ci-tools: dotnet
# 2022-latest does not start on the PARADOX WSL kernel; CU16 does.
password='Ci-Only-Passw0rd!'
ci_container 1433 "/opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P '$password' -Q 'SELECT 1' -b -l 3" \
  -e ACCEPT_EULA=Y -e "MSSQL_SA_PASSWORD=$password" -e MSSQL_AGENT_ENABLED=true \
  mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export PARITY_SQL="Server=localhost,$CI_PORT;Database=master;User Id=sa;Password=$password;TrustServerCertificate=True;Encrypt=False"
ci_default
