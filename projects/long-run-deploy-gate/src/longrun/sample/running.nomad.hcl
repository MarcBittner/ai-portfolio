# Live since Tuesday. Each worker holds one mold simulation at a time.
job "fill-sim" {
  datacenters = ["shop"]
  type        = "service"
  priority    = 70

  update {
    max_parallel     = 1
    min_healthy_time = "10s"
  }

  group "solver" {
    count = 5

    task "solve" {
      driver       = "docker"
      kill_timeout = "30s"

      config {
        image = "registry.internal/fill-sim:7.2.4"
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
