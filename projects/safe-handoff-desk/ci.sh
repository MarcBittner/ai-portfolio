# ci-tools: node
# The app targets .NET 10; the shared runners install the 8.0 SDK, so those steps run in the SDK image.
(cd web && ci_node)
docker run --rm --label "$label" --network host -v "$PWD:/app:ro" "mcr.microsoft.com/dotnet/sdk:10.0" sh -ec '
  mkdir /work && cd /app && cp -r src tests /work && cd /work && find . -name bin -o -name obj | xargs rm -rf
  dotnet build src/SafeHandoff -c Release -warnaserror
  dotnet test tests/SafeHandoff.Tests'
