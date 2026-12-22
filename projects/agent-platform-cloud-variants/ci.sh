# The Python tests, then every cloud variant through terraform and every overlay through kustomize.
ci_default
for c in oci azure aws gcp; do
  docker run --rm --label "$label" -v "$PWD/terraform/$c:/src:ro" --entrypoint sh hashicorp/terraform:1.9 -ec \
    'cp -r /src /tmp/tf && cd /tmp/tf && terraform fmt -check -diff && terraform init -backend=false -input=false >/dev/null && terraform validate'
  docker run --rm --label "$label" -v "$PWD/k8s:/k8s:ro" registry.k8s.io/kustomize/kustomize:v5.4.3 build "/k8s/overlays/$c" >/dev/null
done
ci_image
