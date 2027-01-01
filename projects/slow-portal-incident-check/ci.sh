# The alert rule file is tested with promtool, fetched here at a fixed version and checksum.
case "$(uname -m)" in
  x86_64) arch=amd64 sum=e811827af26d822afb09a4f28314f61b618b12cff5369835a67f674d8b46f39a ;;
  *) arch=arm64 sum=173389cc42bf09c4e6e54cb53fa07a5a835d7c261e14775d2183181d6e385d1c ;;
esac
if ! command -v promtool >/dev/null; then
  name="prometheus-3.5.0.linux-$arch"
  curl -sSfL -o "$scratch/prom.tgz" "https://github.com/prometheus/prometheus/releases/download/v3.5.0/$name.tar.gz"
  echo "$sum  $scratch/prom.tgz" | sha256sum -c -
  tar -xzf "$scratch/prom.tgz" -C "$scratch" "$name/promtool"
  export PROMTOOL="$scratch/$name/promtool"
fi
ci_default
