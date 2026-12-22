resource "aws_eks_cluster" "feed" {
  vpc_config {
    subnet_ids              = ["subnet-0aaa", "subnet-0bbb"]
    endpoint_private_access = true
    endpoint_public_access  = true
    public_access_cidrs     = ["0.0.0.0/0"]
  }
  enabled_cluster_log_types = ["api"]
}
