output "cluster_name" {
  value = module.cluster.cluster_name
}

output "load_balancer_dns" {
  value = module.delivery.dns_name
}

output "blue_weight" {
  value = module.delivery.blue_weight
}
