# Sourced by scripts/ci/run-project.sh. The .NET SDK runs in a container, so the runner needs none.
ci_service postgres
cd web
ci_node
cd ..
docker run --rm --label "$label" --network host -e DATABASE_URL -v "$PWD":/in:ro mcr.microsoft.com/dotnet/sdk:8.0 sh -ec '
  cp -r /in/src /in/tests /tmp/
  dotnet build /tmp/src/Planner.Api -c Release -warnaserror --nologo
  dotnet test /tmp/tests/Planner.Tests --nologo'
