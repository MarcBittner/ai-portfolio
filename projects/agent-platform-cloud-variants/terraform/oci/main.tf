terraform {
  required_version = ">= 1.6"
  required_providers {
    oci = {
      source  = "oracle/oci"
      version = "~> 6.0"
    }
  }
}

provider "oci" {
  region = var.region
}

variable "compartment_id" {
  type = string
}

variable "availability_domain" {
  type = string
}

variable "node_image_id" {
  type = string
}

data "oci_core_services" "all" {}

resource "oci_core_vcn" "this" {
  compartment_id = var.compartment_id
  cidr_blocks    = [var.network_cidr]
  display_name   = "${var.name}-vcn"
}

resource "oci_core_nat_gateway" "egress" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.this.id
}

resource "oci_core_service_gateway" "oracle_services" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.this.id
  services {
    service_id = data.oci_core_services.all.services[0].id
  }
}

resource "oci_core_route_table" "private" {
  compartment_id = var.compartment_id
  vcn_id         = oci_core_vcn.this.id
  route_rules {
    destination       = "0.0.0.0/0"
    network_entity_id = oci_core_nat_gateway.egress.id
  }
}

resource "oci_core_subnet" "api" {
  compartment_id             = var.compartment_id
  vcn_id                     = oci_core_vcn.this.id
  cidr_block                 = cidrsubnet(var.network_cidr, 12, 0)
  prohibit_public_ip_on_vnic = true
  route_table_id             = oci_core_route_table.private.id
}

resource "oci_core_subnet" "nodes" {
  compartment_id             = var.compartment_id
  vcn_id                     = oci_core_vcn.this.id
  cidr_block                 = cidrsubnet(var.network_cidr, 4, 1)
  prohibit_public_ip_on_vnic = true
  route_table_id             = oci_core_route_table.private.id
}

resource "oci_containerengine_cluster" "this" {
  compartment_id     = var.compartment_id
  name               = var.name
  vcn_id             = oci_core_vcn.this.id
  kubernetes_version = var.kubernetes_version
  # Workload identity exists only on enhanced clusters.
  type = "ENHANCED_CLUSTER"

  endpoint_config {
    is_public_ip_enabled = false
    subnet_id            = oci_core_subnet.api.id
  }

  cluster_pod_network_options {
    cni_type = "FLANNEL_OVERLAY"
  }
}

resource "oci_containerengine_node_pool" "agents" {
  compartment_id     = var.compartment_id
  cluster_id         = oci_containerengine_cluster.this.id
  name               = "${var.name}-agents"
  kubernetes_version = var.kubernetes_version
  node_shape         = "VM.Standard.E5.Flex"

  node_shape_config {
    ocpus         = 2
    memory_in_gbs = 16
  }

  node_source_details {
    source_type = "IMAGE"
    image_id    = var.node_image_id
  }

  node_config_details {
    size = var.node_min
    placement_configs {
      availability_domain = var.availability_domain
      subnet_id           = oci_core_subnet.nodes.id
    }
  }
}

resource "oci_containerengine_addon" "autoscaler" {
  cluster_id                       = oci_containerengine_cluster.this.id
  addon_name                       = "ClusterAutoscaler"
  remove_addon_resources_on_delete = true
  configurations {
    key   = "nodes"
    value = "${var.node_min}:${var.node_max}:${oci_containerengine_node_pool.agents.id}"
  }
}

resource "oci_kms_vault" "agents" {
  compartment_id = var.compartment_id
  display_name   = "${var.name}-vault"
  vault_type     = "DEFAULT"
}

resource "oci_kms_key" "agents" {
  compartment_id      = var.compartment_id
  display_name        = "${var.name}-secrets"
  management_endpoint = oci_kms_vault.agents.management_endpoint
  key_shape {
    algorithm = "AES"
    length    = 32
  }
}

resource "oci_identity_policy" "agent_workload" {
  compartment_id = var.compartment_id
  name           = "${var.name}-agent-workload"
  description    = "Agent pods read secret bundles with workload identity, no API keys"
  statements = [
    "Allow any-user to read secret-bundles in compartment id ${var.compartment_id} where all {request.principal.type='workload', request.principal.namespace='${var.agent_namespace}', request.principal.service_account='${var.agent_service_account}', request.principal.cluster_id='${oci_containerengine_cluster.this.id}'}",
  ]
}

resource "oci_logging_log_group" "this" {
  compartment_id = var.compartment_id
  display_name   = "${var.name}-logs"
}

resource "oci_logging_log" "control_plane" {
  display_name = "${var.name}-control-plane"
  log_group_id = oci_logging_log_group.this.id
  log_type     = "SERVICE"
  configuration {
    source {
      category    = "all-service"
      resource    = oci_containerengine_cluster.this.id
      service     = "oke-k8s-cp-prod"
      source_type = "OCISERVICE"
    }
  }
}
