# The app targets .NET 10; the shared runners install the 8.0 SDK, so the steps run in the SDK image.
docker run --rm --label "$label" --network host -v "$PWD:/app:ro" "mcr.microsoft.com/dotnet/sdk:10.0" sh -ec '
  cp -r /app /work && cd /work
  dotnet build src/MovePlanner -c Release -warnaserror
  dotnet test tests/MovePlanner.Tests'
