# The tests drive a real Terraform, so fetch the version the image ships.
tf_version=1.17.3
case "$(uname -m)" in
  x86_64) tf_arch=amd64 tf_sum=c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510 ;;
  aarch64 | arm64) tf_arch=arm64 tf_sum=f776c79bfd8ab9c2ddef36a2a2c27b8b44f9cd0ab56f7e6ce1e39e5884a985db ;;
  *) echo "::error::no Terraform for $(uname -m)"; return 1 ;;
esac
tf_dir=$(mktemp -d)
curl -fsSL -o "$tf_dir/tf.zip" "https://releases.hashicorp.com/terraform/$tf_version/terraform_${tf_version}_linux_$tf_arch.zip"
echo "$tf_sum  $tf_dir/tf.zip" | sha256sum -c -
python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extract("terraform", sys.argv[2])' "$tf_dir/tf.zip" "$tf_dir"
chmod +x "$tf_dir/terraform"
export TF_ACC=1 TF_ACC_TERRAFORM_PATH="$tf_dir/terraform" CHECKPOINT_DISABLE=1
ci_default
rm -rf "$tf_dir"
