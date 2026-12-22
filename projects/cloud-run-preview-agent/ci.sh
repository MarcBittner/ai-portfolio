# Tests, then real Terraform: format, validate, and the committed plans still match the configuration.
ci_default
v=1.9.8
dir=$(mktemp -d)
curl -sSfo "$dir/tf.zip" "https://releases.hashicorp.com/terraform/$v/terraform_${v}_linux_amd64.zip"
echo "186e0145f5e5f2eb97cbd785bc78f21bae4ef15119349f6ad4fa535b83b10df8  $dir/tf.zip" | sha256sum -c
python3 -c "import sys,zipfile;zipfile.ZipFile(sys.argv[1]+'/tf.zip').extract('terraform',sys.argv[1])" "$dir"
chmod +x "$dir/terraform"
PATH="$dir:$PATH"
terraform -chdir=terraform fmt -check
terraform -chdir=terraform init -input=false -lockfile=readonly -no-color
terraform -chdir=terraform validate -no-color
python3 scripts/make_plans.py --check
rm -rf "$dir" terraform/.terraform
