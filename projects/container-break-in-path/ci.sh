# Fetches a real Kubernetes API server and etcd, so the permission tests are compared with it.
version=1.36.2
case "$(uname -m)" in
  x86_64) arch=amd64 sum=ea743186c8a799f5cf8faf16969f86189d003cb7d130e0ac4b58789f1e5748dcf30ebe91c837a10d5ac415383da3e10b9e64d65785c938c23e739781cfb76f08 ;;
  aarch64 | arm64) arch=arm64 sum=2d72ee985a8e262a3c57dc9f7f0fd891f6a8c7bf7ebaa2db6dc6d8eac8ae28181afe51c1f368b67756cdb40b10de9b205609e1726e5f27f7c6d824dd9c6649ac ;;
esac
k8s="${RUNNER_TEMP:-$(mktemp -d)}/envtest"
mkdir -p "$k8s"
curl -fsSL -o "$k8s/envtest.tgz" \
  "https://github.com/kubernetes-sigs/controller-tools/releases/download/envtest-v$version/envtest-v$version-linux-$arch.tar.gz"
echo "$sum  $k8s/envtest.tgz" | sha512sum -c - >/dev/null
tar -xzf "$k8s/envtest.tgz" -C "$k8s"
export KUBEBUILDER_ASSETS="$k8s/controller-tools/envtest"
ci_default
