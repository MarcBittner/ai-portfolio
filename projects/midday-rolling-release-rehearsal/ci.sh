# The tests run a real Prometheus, so fetch the release the container image uses and check it.
version=3.5.0
case "$(uname -m)" in
  x86_64) arch=amd64 sum=e811827af26d822afb09a4f28314f61b618b12cff5369835a67f674d8b46f39a ;;
  aarch64 | arm64) arch=arm64 sum=173389cc42bf09c4e6e54cb53fa07a5a835d7c261e14775d2183181d6e385d1c ;;
  *) echo "::error::no Prometheus build for $(uname -m)"; exit 1 ;;
esac
name="prometheus-$version.linux-$arch"
curl -fsSL --retry 3 -o "$scratch/$name.tar.gz" \
  "https://github.com/prometheus/prometheus/releases/download/v$version/$name.tar.gz"
echo "$sum  $scratch/$name.tar.gz" | sha256sum -c -
tar -xzf "$scratch/$name.tar.gz" -C "$scratch" "$name/prometheus"
export PROMETHEUS_BIN="$scratch/$name/prometheus"

ci_default
