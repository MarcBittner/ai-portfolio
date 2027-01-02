# shellcheck shell=bash
# Sourced by scripts/ci/run-project.sh. The shared workflow may install an older .NET.
if ! dotnet --list-sdks 2>/dev/null | grep -q '^10\.'; then
  curl -fsSL https://dot.net/v1/dotnet-install.sh -o "$scratch/dotnet-install.sh"
  bash "$scratch/dotnet-install.sh" --channel 10.0 --install-dir "$scratch/dotnet" >/dev/null
  export DOTNET_ROOT="$scratch/dotnet" PATH="$scratch/dotnet:$PATH"
fi
ci_default
