terraform {
  required_version = ">= 1.6"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

variable "port" {
  type    = number
  default = 8080
}

resource "docker_image" "app" {
  name = "automation-block-library"
  build {
    context = abspath("${path.module}/..")
  }
}

resource "docker_container" "app" {
  name    = "automation-block-library"
  image   = docker_image.app.image_id
  restart = "unless-stopped"
  memory  = 256

  ports {
    internal = 8080
    external = var.port
  }

  healthcheck {
    test     = ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"]
    interval = "30s"
    retries  = 3
  }
}

output "url" {
  value = "http://localhost:${var.port}"
}
