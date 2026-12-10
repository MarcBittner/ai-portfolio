# One disposable range per workspace: the app and its attack suite in a container with no route out.
terraform {
  required_version = ">= 1.5"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

provider "docker" {}

variable "range" {
  description = "Range file in src/attackrange/ranges, without .json"
  type        = string
  default     = "hardened"
  validation {
    condition     = fileexists("${path.module}/../src/attackrange/ranges/${var.range}.json")
    error_message = "No range file with that name."
  }
}

resource "docker_image" "range" {
  name = "attack-range:${var.range}"
  build {
    context = abspath("${path.module}/..")
  }
  triggers = {
    source = sha1(join("", [for f in sort(fileset("${path.module}/../src", "**/*.{py,json}")) : filesha1("${path.module}/../src/${f}")]))
  }
}

# internal = true: attack payloads cannot reach the internet or the cloud metadata address.
resource "docker_network" "isolated" {
  name     = "attack-range-${var.range}"
  internal = true
}

resource "docker_container" "suite" {
  name     = "attack-range-${var.range}"
  image    = docker_image.range.image_id
  command  = ["python", "-m", "attackrange.evaluate", "--range", var.range]
  attach   = true
  logs     = true
  must_run = false

  read_only = true
  memory    = 192

  capabilities {
    drop = ["ALL"]
  }
  security_opts = ["no-new-privileges"]

  networks_advanced {
    name = docker_network.isolated.name
  }
}

output "scorecard" {
  value = docker_container.suite.container_logs
}

output "gate_passed" {
  value = docker_container.suite.exit_code == 0
}
