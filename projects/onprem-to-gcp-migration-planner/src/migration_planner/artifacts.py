"""Generate Terraform, a Cloud Build pipeline and a cutover runbook from the plan."""

from __future__ import annotations

from typing import Any

from . import data, plan

PORTS_HEALTH = '["130.211.0.0/22", "35.191.0.0/16"]'


def _tf_name(s: str) -> str:
    return s.replace("-", "_")


def terraform(rows: list[dict[str, Any]]) -> str:
    by = {r["name"]: r for r in rows}
    out = ['''terraform {
  required_version = ">= 1.5"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

variable "project_id" { type = string }
variable "region" {
  type    = string
  default = "us-central1"
}
variable "onprem_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_compute_network" "vpc" {
  name                    = "migration-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "apps" {
  name                     = "apps"
  network                  = google_compute_network.vpc.id
  ip_cidr_range            = "10.40.0.0/20"
  private_ip_google_access = true
  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = "10.44.0.0/16"
  }
  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = "10.45.0.0/20"
  }
}

resource "google_compute_global_address" "private_services" {
  name          = "private-services"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 20
  network       = google_compute_network.vpc.id
}

resource "google_service_networking_connection" "private_services" {
  network                 = google_compute_network.vpc.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_services.name]
}
''']
    if any(r["target"] == "gke" for r in rows):
        out.append('''resource "google_container_cluster" "apps" {
  name                = "apps"
  location            = var.region
  network             = google_compute_network.vpc.id
  subnetwork          = google_compute_subnetwork.apps.id
  enable_autopilot    = true
  deletion_protection = true

  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }
  private_cluster_config {
    enable_private_nodes = true
  }
}
''')
    for r in rows:
        if r["target"] == "cloudsql":
            ver = "MYSQL_8_0" if r["role"] == "mysql" else "POSTGRES_16"
            recovery = "binary_log_enabled" if r["role"] == "mysql" else "point_in_time_recovery_enabled"
            s = r["size"]
            out.append(f'''resource "google_sql_database_instance" "{_tf_name(r["name"])}" {{
  name                = "{r["name"]}"
  database_version    = "{ver}"
  region              = var.region
  deletion_protection = true
  depends_on          = [google_service_networking_connection.private_services]

  settings {{
    tier              = "db-custom-{s["vcpu"]}-{s["ram_gb"] * 1024}"
    edition           = "ENTERPRISE"
    availability_type = "REGIONAL"
    disk_size         = {r["disk_gb"]}
    backup_configuration {{
      {"enabled".ljust(len(recovery))} = true
      {recovery} = true
    }}
    ip_configuration {{
      ipv4_enabled    = false
      private_network = google_compute_network.vpc.id
    }}
  }}
}}
''')
        elif r["target"] == "gce":
            s = r["size"]
            image = "windows-cloud/windows-2022" if r["os"].startswith("win") else "ubuntu-os-cloud/ubuntu-2404-lts-amd64"
            out.append(f'''resource "google_compute_instance" "{_tf_name(r["name"])}" {{
  name         = "{r["name"]}"
  machine_type = "n2-custom-{s["vcpu"]}-{max(s["ram_gb"], s["vcpu"]) * 1024}"
  zone         = "${{var.region}}-a"
  tags         = ["{r["name"]}"]

  boot_disk {{
    initialize_params {{
      image = "{image}"
      size  = {r["disk_gb"]}
    }}
  }}
  network_interface {{
    subnetwork = google_compute_subnetwork.apps.id
  }}
}}
''')
        elif r["target"] == "filestore":
            out.append(f'''resource "google_filestore_instance" "{_tf_name(r["name"])}" {{
  name     = "{r["name"]}"
  location = var.region
  tier     = "ENTERPRISE"
  file_shares {{
    name        = "share"
    capacity_gb = {max(1024, r["disk_gb"])}
  }}
  networks {{
    network = google_compute_network.vpc.name
    modes   = ["MODE_IPV4"]
  }}
}}
''')
    for s, d, p in data.FLOWS:
        if by[d]["target"] != "gce":
            continue
        if s in ("internet", "partners"):
            src = PORTS_HEALTH
        elif by[s]["target"] == "gce":
            src = None
        elif by[s]["target"] == "gke":
            src = '["10.44.0.0/16"]'
        elif by[s]["target"] == "onprem":
            src = "[var.onprem_cidr]"
        else:
            src = "[google_compute_subnetwork.apps.ip_cidr_range]"
        source = f'source_tags   = ["{s}"]' if src is None else f"source_ranges = {src}"
        out.append(f'''resource "google_compute_firewall" "{_tf_name(s)}_to_{_tf_name(d)}_{p}" {{
  name          = "{s}-to-{d}-{p}"
  network       = google_compute_network.vpc.name
  {source}
  target_tags   = ["{d}"]
  allow {{
    protocol = "tcp"
    ports    = ["{p}"]
  }}
}}
''')
    return "\n".join(out)


def cloudbuild(rows: list[dict[str, Any]]) -> str:
    apps = [r["name"] for r in rows if r["target"] in ("gke", "run_job")]
    steps = ['''steps:
  - id: tf-validate
    name: hashicorp/terraform:1.9
    dir: infra
    entrypoint: sh
    args: ["-c", "terraform init -input=false && terraform fmt -check && terraform validate"]
  - id: tf-plan
    name: hashicorp/terraform:1.9
    dir: infra
    args: ["plan", "-input=false", "-out=tfplan", "-var=project_id=$PROJECT_ID"]''']
    for a in apps:
        image = f"$_REGION-docker.pkg.dev/$PROJECT_ID/apps/{a}:$SHORT_SHA"
        steps.append(f'''  - id: build-{a}
    name: gcr.io/cloud-builders/docker
    args: ["build", "-t", "{image}", "services/{a}"]
  - id: push-{a}
    name: gcr.io/cloud-builders/docker
    args: ["push", "{image}"]''')
    steps.append('''# Apply runs from a second trigger with "Require approval" turned on.
substitutions:
  _REGION: us-central1
options:
  logging: CLOUD_LOGGING_ONLY''')
    return "\n".join(steps) + "\n"


def runbook(rows: list[dict[str, Any]]) -> str:
    by = {r["name"]: r for r in rows}
    out = ["# Data center to Google Cloud: cutover runbook", "",
           "Weeks 1-3: discovery sign-off, VPC, HA VPN, DNS zones, pipeline. Week 12: hand-over.", ""]
    for w in plan.waves(rows):
        out += [f"## Wave {w['id']} (weeks {w['weeks'][0]}-{w['weeks'][1]}): {', '.join(w['hosts'])}", "",
                f"Initial data copy: {w['data_gb']} GB, about {w['sync_hours']} h at 70% of {data.LINK_MBPS} Mbps.", "",
                "Before:"]
        out += [f"- [ ] {b['host']}: {b['fix']}" for b in plan.blockers(w, rows)] or ["- [ ] No blockers recorded."]
        out += ["", "Cutover:"]
        step = 1
        for n in w["hosts"]:
            t = by[n]["target"]
            how = {"cloudsql": "Database Migration Service continuous job; stop writes, wait for lag 0, promote",
                   "filestore": "final rsync with writers stopped, remount on Filestore",
                   "gce": "Migrate to Virtual Machines replication, test clone, cut over",
                   "gke": "deploy to GKE, shift DNS weight 10% then 100%",
                   "run_job": "deploy the job, run once in shadow, move the schedule to Cloud Scheduler"}[t]
            out.append(f"{step}. {n}: {how}.")
            step += 1
        cross = ", ".join(f"{f['src']} to {f['dst']}:{f['port']}" for f in w["hybrid"]) or "none"
        out += ["", f"Allow over VPN after this wave: {cross}.", "",
                "Rollback (decide within 2 h): restore the DNS records, restart the source VMs; for databases, "
                "replicate back from the promoted instance before reopening writes on premises.", ""]
    stay = [r["name"] for r in rows if r["target"] == "onprem"]
    out += [f"## Staying on premises\n\n{', '.join(stay) or 'nothing'}: reached over the HA VPN."]
    return "\n".join(out) + "\n"
