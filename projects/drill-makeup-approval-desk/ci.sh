# ci-tools: dotnet
# SQL Server has no ARM image, so an ARM runner tests the SQLite store only.
if [ "$(uname -m)" = x86_64 ]; then
  password='Ci-Only-Passw0rd!'
  ci_container 1433 "/opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P '$password' -Q 'SELECT 1' -b -l 3" \
    -e ACCEPT_EULA=Y -e "MSSQL_SA_PASSWORD=$password" mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
  export MAKEUP_TEST_SQL="Server=localhost,$CI_PORT;Database=master;User Id=sa;Password=$password;TrustServerCertificate=True;Encrypt=False"
fi
ci_default
