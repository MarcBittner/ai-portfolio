# The checks and changes are PowerShell, so the tests need pwsh.
if ! command -v pwsh >/dev/null; then
  dir="$HOME/.cache/pwsh-7.4.6"
  if [ ! -x "$dir/pwsh" ]; then
    tmp=$(mktemp -d)
    curl -fsSL https://github.com/PowerShell/PowerShell/releases/download/v7.4.6/powershell-7.4.6-linux-x64.tar.gz | tar xz -C "$tmp"
    chmod +x "$tmp/pwsh"
    mkdir -p "$HOME/.cache"
    mv -T "$tmp" "$dir" 2>/dev/null || rm -rf "$tmp"
  fi
  export PWSH="$dir/pwsh"
fi
ci_default
