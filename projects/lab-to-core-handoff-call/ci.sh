# ci-tools: node
# The app targets .NET 10, which the shared runners do not install, so its steps run in the SDK image.
docker run --rm --label "$label" --network host -v "$PWD:/app:ro" "mcr.microsoft.com/dotnet/sdk:10.0" sh -ec '
  mkdir /work && cp -r /app/src /app/tests /work && cd /work
  find . -name bin -prune -exec rm -rf {} + -o -name obj -prune -exec rm -rf {} +
  dotnet build src/HandoffCall -c Release -warnaserror
  dotnet test tests/HandoffCall.Tests'
cd web
ci_node
cd ..
