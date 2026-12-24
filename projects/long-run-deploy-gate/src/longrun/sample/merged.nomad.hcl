# Merge 412: new solver, more time to save on shutdown, cloud nodes for the overflow.
job "fill-sim" {
  datacenters = ["shop", "cloud"]
  type        = "service"
  priority    = 70

  update {
    max_parallel      = 1
    min_healthy_time  = "10s"
    healthy_deadline  = "10m"
    progress_deadline = "30m"
  }

  group "solver" {
    count = 5

    task "solve" {
      driver       = "docker"
      kill_timeout = "10m"

      config {
        image = "registry.internal/fill-sim:7.3.0"
        args  = ["--queue", "molds", "--checkpoint-dir", "/shared/ckpt"]
      }

      env {
        OMP_NUM_THREADS = "16"
      }

      resources {
        cpu    = 24000
        memory = 96000
        device "nvidia/gpu" {
          count = 2
        }
      }
    }
  }
}
