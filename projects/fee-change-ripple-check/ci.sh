# The app targets .NET 10; the shared runners install the 8.0 SDK, so the steps run in the SDK image.
ci_service postgres
docker run --rm --label "$label" --network host -e DATABASE_URL -v "$PWD:/app:ro" "mcr.microsoft.com/dotnet/sdk:10.0" sh -ec '
  mkdir /work && cd /app && cp -r Directory.Build.props src tests /work && cd /work
  find . -name bin -prune -exec rm -rf {} + -o -name obj -prune -exec rm -rf {} +
  dotnet build src/Desk -c Release -warnaserror
  dotnet test tests/FeeChange.Tests'
