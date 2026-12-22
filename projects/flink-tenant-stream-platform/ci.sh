# Java tests run inside the image build; the Terraform is validated with no cloud account.
docker run --rm --label "$label" -v "$PWD/terraform:/tf:ro" --entrypoint sh hashicorp/terraform:1.9 -ec \
  'cp -r /tf /w && cd /w && terraform fmt -check -recursive && terraform init -backend=false -input=false >/dev/null && terraform validate'
ci_image
