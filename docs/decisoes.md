# Decisões técnicas

As escolhas deste projeto, o porquê de cada uma e onde ela aparece no repositório.

## Decisões

1. **Serviço sem estado.** O serviço não guarda nada entre uma requisição e outra, então as réplicas são idênticas e intercambiáveis (Aula 9). Se guardasse dados na memória, cada réplica teria os seus. *Onde:* `app/`.
2. **GitHub Actions + GHCR, sem senha guardada.** O pipeline usa o `GITHUB_TOKEN`, que nasce e morre com cada job, e cada job pede só a permissão de que precisa (Aulas 7 e 8). *Onde:* blocos `permissions` do `.github/workflows/ci-cd.yml`.
3. **A tag da imagem é o commit (`sha-<commit>`), nunca `latest`.** A mesma imagem vai para os dois orquestradores: "construa uma vez, implante muitas" (Aula 7). *Onde:* passo "Definir o nome imutável da imagem".
4. **Pull Request testa e constrói, mas não publica nem implanta.** Só a `main` (ou um disparo manual) publica e implanta (Aula 6). *Onde:* `if: github.event_name != 'pull_request'`.
5. **A imagem é testada antes de ser publicada:** sobe um container, confere que não roda como root e roda o smoke test. *Onde:* passo "Verificar a imagem".
6. **Deploy em ambientes descartáveis criados pelo próprio pipeline.** Sem nuvem paga, cada commit prova que os manifestos realmente sobem, e o pipeline não guarda credencial de nenhum cluster (Aula 11, push × pull). *Onde:* jobs `3a` e `3b`.
7. **O Kustomize troca a tag da imagem** por edição de estrutura, não por `sed` (Aula 11). *Onde:* `k8s/kustomization.yaml` e passo "Fixar a tag desta execução".
8. **Liveness só no `/health`, readiness no `/ready`.** A liveness nunca depende de nada externo, senão uma lentidão vira queda em cascata (Aula 10). *Onde:* probes em `k8s/deployment.yaml` e checks em `nomad/conversor.nomad.hcl`.
9. **Configuração fora da imagem.** `AMBIENTE` vem do ConfigMap no Kubernetes e do bloco `env` no Nomad (Aula 10). *Onde:* `k8s/configmap.yaml` e bloco `env` do job.

## Kubernetes × Nomad

A mesma ideia (Aula 9: você declara o estado desejado e o orquestrador reconcilia sem parar), com nomes diferentes:

| Conceito | Kubernetes | Nomad |
|---|---|---|
| O que se declara | `Deployment` | `job` do tipo `service` |
| Quantidade de réplicas | `spec.replicas` | `count` do `group` |
| Unidade agendada | Pod | Alocação (uma instância do `group`) |
| O container | `containers[]` | `task` com `driver = "docker"` |
| Porta | `containerPort` + `Service` | `network.port` (dinâmica no host) |
| Descoberta de serviço | `Service` + DNS interno | `service` com `provider = "nomad"` (catálogo do próprio Nomad) |
| Pode receber tráfego? | `readinessProbe` | `check` (sai do catálogo enquanto falha e segura o deploy) |
| Travou? | `livenessProbe` | `check` + `check_restart` |
| Demora para subir | `startupProbe` | `check_restart.grace` |
| Troca de versão | `strategy: RollingUpdate` | bloco `update` |
| Voltar atrás | `kubectl rollout undo` | `auto_revert` / `nomad job revert` |
| Configuração | `ConfigMap` | bloco `env` (ou `template`, Nomad Variables) |
| Recursos | `requests` / `limits` | `resources { cpu, memory }` |
| Aplicar | `kubectl apply -k` | `nomad job run` |
| Ver o estado | `get` / `describe` / `logs` | `job status` / `alloc status` / `alloc logs` |
| Linguagem | YAML | HCL, a mesma do Terraform (Aula 13) |

O Nomad não aparece nas aulas. É outro orquestrador, da HashiCorp, a mesma empresa e a mesma linguagem (HCL) do Terraform da Aula 13. É mais simples que o Kubernetes: um binário só, que pode rodar tudo num processo em modo de desenvolvimento.

## Limitações

- **Ambiente descartável:** o kind e o Nomad do pipeline somem no fim do job, então nada fica no ar depois do run. Em produção, o mesmo pipeline apontaria para um cluster de verdade ou usaria GitOps com ArgoCD.
- **Sem banco de dados:** o serviço é sem estado de propósito; não há dados para persistir nem migrar.
- **Nomad em modo dev:** servidor e cliente num processo só, sem alta disponibilidade e sem controle de acesso. Serve para provar o job, não para produção.

Próximos passos: GitOps com ArgoCD, varredura de vulnerabilidades da imagem com Trivy no job de Build e um cluster de verdade como destino do deploy.

## Problemas encontrados e como resolvi

1. **O serviço `nomad` do sistema ocupando as portas 4646–4648.** O pacote do Nomad no apt também instala o Nomad como serviço do sistema (`nomad.service`), e esse serviço estava rodando. Com as portas 4646 a 4648 (HTTP, RPC e Serf) ocupadas, o `sudo nomad agent -dev -bind 0.0.0.0` não conseguia subir. Resolvi desativando o serviço com `sudo systemctl disable --now nomad`: neste trabalho, o agente é sempre o de desenvolvimento, iniciado na mão.

2. **A detecção de nuvem derrubando o agente Nomad no runner.** O job `3b` falhou porque o agente não respondia (`connection refused` na porta 4646). O log do agente, que o passo de diagnóstico imprime, mostrou a causa: `client setup failed: fingerprinting failed: operation error ec2imds: GetMetadata ... context deadline exceeded`. Ao subir, o cliente Nomad roda detectores de ambiente (*fingerprints*); um deles, o `env_aws`, consulta o serviço de metadados da AWS para saber se está numa VM da AWS. No runner essa consulta estourou o tempo, e no Nomad 2.x essa falha derruba o agente. Na minha máquina isso não acontece, porque lá não existe serviço de metadados. Resolvi desligando os detectores de nuvem no agente do CI com a opção `fingerprint.denylist = "env_aws,env_gce,env_azure,env_digitalocean"`, que não fazem falta num agente descartável. Antes de mudar o pipeline, testei a configuração num agente local, e o log confirmou `fingerprint modules skipped due to allow/denylist`. *Onde:* passo "Subir agente Nomad em modo dev" do `.github/workflows/ci-cd.yml`.

3. **Aviso de deprecação do `httpx` nos testes.** O pytest mostra um `StarletteDeprecationWarning`: o cliente de teste do Starlette (a base do FastAPI) avisa que usar o pacote `httpx` está obsoleto e recomenda o `httpx2`. É só um aviso: os 16 testes passam, e o `httpx` nem entra na imagem, só no `requirements-dev.txt`. Decidi não trocar de pacote às vésperas da entrega e também não esconder o aviso, que continua visível no log. A migração para o `httpx2` fica como próximo passo.
