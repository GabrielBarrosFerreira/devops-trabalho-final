# Job do Nomad para o microsserviço conversor.
# Uso: nomad job run -var "image=ghcr.io/<usuario>/<repo>:sha-<commit>" nomad/conversor.nomad.hcl

variable "image" {
  type        = string
  description = "Imagem com tag imutável publicada pelo pipeline (nunca latest)."
}

job "conversor" {
  datacenters = ["*"]
  type        = "service"

  group "api" {
    count = 2 # ~ spec.replicas do Deployment

    network {
      port "http" {
        to = 8000 # porta do container; a do host é dinâmica (2 réplicas no mesmo nó)
      }
    }

    update {
      max_parallel      = 1 # troca uma alocação por vez (rolling)
      health_check      = "checks"
      min_healthy_time  = "10s"
      healthy_deadline  = "2m"
      progress_deadline = "5m"
      auto_revert       = true # deploy falhou -> volta para a última versão estável
    }

    task "api" {
      driver = "docker"

      config {
        image = var.image
        ports = ["http"]
      }

      env {
        AMBIENTE = "nomad" # mesmo papel do ConfigMap no Kubernetes; aparece no /info
      }

      service {
        name     = "conversor"
        port     = "http"
        provider = "nomad" # catálogo nativo do Nomad, sem Consul

        check { # ~ readinessProbe: fora do catálogo e deploy segurado enquanto falhar
          name     = "ready"
          type     = "http"
          path     = "/ready"
          interval = "10s"
          timeout  = "2s"
        }

        check { # ~ livenessProbe: 3 falhas seguidas -> reinicia a task
          name     = "alive"
          type     = "http"
          path     = "/health"
          interval = "10s"
          timeout  = "2s"

          check_restart {
            limit = 3
            grace = "30s" # ~ startupProbe: tempo para subir antes de contar falhas
          }
        }
      }

      shutdown_delay = "5s" # sai do catálogo antes de ser parada (drena requisições)

      resources {
        cpu    = 200 # MHz (~ requests.cpu)
        memory = 256 # MB  (~ limits.memory)
      }
    }
  }
}
