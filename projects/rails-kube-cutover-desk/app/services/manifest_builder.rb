require "yaml"

# Code, not the model, writes the YAML that would reach the cluster.
module ManifestBuilder
  def self.kind_for(source, shape = nil)
    return "CronJob" if shape == :batch || source.match?(/^\s*every\s+.+\bdo\b|crontab/)

    "Deployment"
  end

  def self.build(name, source, shape, hazards)
    kind = kind_for(source, shape)
    codes = hazards.map(&:code)
    pod = { "containers" => [container(shape)], "terminationGracePeriodSeconds" => shape == :web ? 30 : 600 }
    doc = kind == "CronJob" ? cron_job(name, pod, codes) : deployment(name, pod, shape, codes)
    doc.to_yaml.delete_prefix("---\n")
  end

  def self.container(shape)
    c = { "name" => "app", "image" => "registry.example/monolith:GIT_SHA",
          "resources" => { "requests" => { "cpu" => "500m", "memory" => "1Gi" }, "limits" => { "memory" => "1Gi" } } }
    c["readinessProbe"] = { "httpGet" => { "path" => "/up", "port" => 3000 } } if shape == :web
    c["command"] = %w[bundle exec sidekiq] if shape == :worker
    c
  end

  def self.cron_job(name, pod, codes)
    job = { "backoffLimit" => codes.include?("unkeyed_money_move") ? 0 : 3,
            "template" => { "spec" => pod.merge("restartPolicy" => "Never") } }
    { "apiVersion" => "batch/v1", "kind" => "CronJob", "metadata" => { "name" => name.tr("_", "-") },
      "spec" => { "schedule" => "30 15 * * 1-5", "timeZone" => "America/New_York", "concurrencyPolicy" => "Forbid",
                  "startingDeadlineSeconds" => 600, "jobTemplate" => { "spec" => job } } }
  end

  def self.deployment(name, pod, shape, codes)
    single = shape == :daemon && codes.include?("process_memory")
    strategy = single ? { "type" => "Recreate" } : { "type" => "RollingUpdate", "rollingUpdate" => { "maxSurge" => "25%", "maxUnavailable" => 0 } }
    label = { "app" => name.tr("_", "-") }
    { "apiVersion" => "apps/v1", "kind" => "Deployment", "metadata" => { "name" => label["app"] },
      "spec" => { "replicas" => single ? 1 : 3, "strategy" => strategy, "selector" => { "matchLabels" => label },
                  "template" => { "metadata" => { "labels" => label }, "spec" => pod } } }
  end
end
