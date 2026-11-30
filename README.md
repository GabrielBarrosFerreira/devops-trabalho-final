# Conversor de Unidades

[![CI/CD](https://github.com/GabrielBarrosFerreira/devops-trabalho-final/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/GabrielBarrosFerreira/devops-trabalho-final/actions/workflows/ci-cd.yml)

Microsserviço em Python (FastAPI) que converte temperatura e comprimento, com uma página inicial simples. Trabalho final da disciplina **DevOps na Prática** (UFLA, 2026/2): a cada push na `main`, o GitHub Actions testa, constrói e publica a imagem, e faz o deploy dela num Kubernetes (kind) e num Nomad criados na hora.

## O serviço

Converte temperatura (°C, °F, K) e comprimento (metro, quilômetro, milha, pé). É **sem estado**: não guarda nada entre uma requisição e outra, então qualquer réplica responde igual. Por isso ele roda com 2 réplicas no Kubernetes e 2 no Nomad.

| Rota | Para que serve |
|---|---|
| `GET /` | Página inicial: converte pelo navegador e mostra qual réplica respondeu |
| `GET /health` | Liveness: o processo está de pé |
| `GET /ready` | Readiness: pronto para receber tráfego |
| `GET /info` | Versão (o commit), ambiente e host (a réplica) que respondeu |
| `GET /api/unidades` | Unidades aceitas, por categoria |
| `GET /api/converter?valor=100&de=c&para=f` | Converte; unidades de categorias diferentes devolvem 400 |
| `GET /docs` | Documentação interativa gerada pelo FastAPI |

Unidades: `c`, `f`, `k` (temperatura) e `m`, `km`, `mi`, `ft` (comprimento).

```console
$ curl "http://localhost:8000/api/converter?valor=100&de=c&para=f"
{"valor":100.0,"de":"c","para":"f","resultado":212.0}
```

O `/info` é a prova do deploy: `versao` mostra o commit da imagem, `ambiente` mostra onde ela roda (`kubernetes`, `nomad`, `docker`...) e `host` muda de uma réplica para outra.

## Pipeline de CI/CD

```mermaid
flowchart LR
  E["push na main / PR"] --> T["1 · Teste<br/>ruff + pytest + cobertura"]
  T --> B["2 · Build<br/>imagem + verificação<br/>push GHCR :sha-commit"]
  B --> K["3a · Deploy Kubernetes<br/>kind descartável + kubectl apply -k<br/>rollout + smoke test"]
  B --> N["3b · Deploy Nomad<br/>agente dev descartável + nomad job run<br/>deployment + smoke test"]
```

| Job | O que faz | Quando roda |
|---|---|---|
| `1 · Teste` | Lint (ruff), testes com cobertura (pytest, relatório no artefato `cobertura`) e validação dos manifestos (render do Kustomize) | Push na `main`, Pull Request e disparo manual |
| `2 · Build` | Constrói a imagem, confere que ela não roda como root, sobe um container e roda o smoke test; só então publica no GHCR como `:sha-<commit>` | Se o Teste passar. Em PR constrói e verifica, mas não publica |
| `3a · Deploy Kubernetes (kind)` | Cria um cluster kind, carrega a imagem publicada, fixa a tag com Kustomize, aplica com `kubectl apply -k`, espera o rollout e roda o smoke test pelo Service | Depois do Build, nunca em PR |
| `3b · Deploy Nomad (agente dev)` | Sobe um agente Nomad em modo dev, roda `nomad job run`, acha uma réplica pelo catálogo do Nomad e roda o smoke test | Depois do Build, em paralelo com o 3a, nunca em PR |

Detalhes em [Como o pipeline funciona](#como-o-pipeline-funciona).

## Pré-requisitos

| Ferramenta | Testado com | Para quê |
|---|---|---|
| Python | 3.13 (CI e imagem) e 3.14; precisa de 3.12 ou mais novo | Testes e servidor local |
| Docker | 28.0 (CI) e 29.6 | Imagem e container; também é a base do kind e do Nomad |
| kind | 0.31 (CI) e 0.34 | Kubernetes local |
| kubectl | 1.37 (já traz o Kustomize) | Aplicar os manifestos |
| Nomad | 2.1.1 (qualquer 2.x) | Deploy no Nomad |
| curl e jq | jq 1.8 | Smoke test |

Versões iguais ou mais novas que as testadas devem funcionar.

## Como executar localmente

```bash
git clone https://github.com/GabrielBarrosFerreira/devops-trabalho-final.git
cd devops-trabalho-final
```

### Testes e servidor de desenvolvimento

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check .
pytest --cov=app --cov-report=term-missing   # 16 testes
uvicorn app.main:app --reload                # http://127.0.0.1:8000/ (Ctrl+C para parar)
```

### Docker

```bash
docker build --build-arg APP_VERSION=local -t conversor:local .
docker run -d --name conversor -e AMBIENTE=docker -p 8000:8000 conversor:local
./scripts/smoke-test.sh http://127.0.0.1:8000
docker inspect --format '{{.State.Health.Status}}' conversor   # "healthy" depois de uns 10 s
```

Abra <http://localhost:8000/> (página inicial) e <http://localhost:8000/docs> (API). Para parar: `docker rm -f conversor`.

## Deploy no Kubernetes (kind)

A imagem vem do GHCR (o pacote é público). A tag fica fixada em `k8s/kustomization.yaml` (`newTag`) e aponta para um build já publicado pelo pipeline; no pipeline, essa tag é trocada pela do commit.

```bash
kind create cluster --name trabalho
kubectl apply -k k8s/
kubectl -n conversor rollout status deploy/conversor --timeout=180s
kubectl -n conversor get pods -o wide
```

Para acessar, deixe um port-forward rodando num terminal e abra <http://localhost:8080/>. O quadro "Quem respondeu" mostra `ambiente: kubernetes`.

```bash
kubectl -n conversor port-forward svc/conversor 8080:80
```

Em outro terminal:

```bash
./scripts/smoke-test.sh http://127.0.0.1:8080

# Balanceamento: 6 chamadas ao Service de dentro do cluster; o "host" alterna entre as réplicas
kubectl -n conversor run teste-lb --rm -i --restart=Never --image=busybox:1.36 -- \
  sh -c 'sleep 2; for i in 1 2 3 4 5 6; do wget -qO- http://conversor/info; echo; done'

# Reconciliação: apague os pods e veja o Deployment criar outros (Ctrl+C para sair do -w)
kubectl -n conversor delete pod -l app=conversor --wait=false && kubectl -n conversor get pods -w
```

O port-forward fala sempre com o mesmo pod: o balanceamento aparece no teste de dentro do cluster, não no navegador. Depois de apagar os pods, rode o port-forward de novo.

Para remover o cluster: `kind delete cluster --name trabalho`.

## Deploy no Nomad (modo dev)

Num terminal, deixe o agente rodando. Em modo dev, servidor e cliente rodam num processo só; o `sudo` é porque o cliente do Nomad deve rodar como root para gerenciar os containers.

```bash
sudo nomad agent -dev -bind 0.0.0.0
```

Se o Nomad foi instalado pelo apt e o agente não subir por porta em uso, o serviço do sistema (`nomad.service`) já está ocupando as portas: veja [Solução de problemas](#solução-de-problemas).

O painel fica em <http://127.0.0.1:4646/ui>. Em outro terminal, na pasta do repositório (a imagem é a mesma do Kubernetes, com a tag lida do `kustomization.yaml`):

```bash
export IMAGE=ghcr.io/gabrielbarrosferreira/devops-trabalho-final:$(awk '/newTag:/ {print $2}' k8s/kustomization.yaml)
nomad job validate -var "image=$IMAGE" nomad/conversor.nomad.hcl
nomad job plan     -var "image=$IMAGE" nomad/conversor.nomad.hcl   # código de saída 1 = "vai criar alocações", não é erro
nomad job run      -var "image=$IMAGE" nomad/conversor.nomad.hcl   # acompanha o deployment até ficar saudável
nomad job status conversor
nomad service info conversor                                        # endereço:porta de cada réplica
```

Smoke test numa réplica e uma chamada a cada uma (o `ambiente` é `nomad` e o `host` muda):

```bash
ADDR=$(nomad service info -t '{{ range . }}{{ .Address }}:{{ .Port }}{{ "\n" }}{{ end }}' conversor | head -n1)
./scripts/smoke-test.sh "http://$ADDR"
for a in $(nomad service info -t '{{ range . }}{{ .Address }}:{{ .Port }} {{ end }}' conversor); do
  curl -s "http://$a/info"; echo
done
```

Para remover: `nomad job stop -purge conversor` e Ctrl+C no terminal do agente.

## Como o pipeline funciona

O pipeline está em [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml).

- **Gatilhos:** push na `main`, Pull Request e o botão **Run workflow** na aba Actions (`workflow_dispatch`).
- **Pull Request testa e constrói, mas não publica nem implanta:** o login e o push no GHCR e os dois jobs de deploy têm `if: github.event_name != 'pull_request'`.
- **A tag da imagem é o commit, nunca `latest`:** `ghcr.io/gabrielbarrosferreira/devops-trabalho-final:sha-<commit>`. O build passa o commit em `APP_VERSION`, e o `/info` o mostra em `versao`.
- **Construa uma vez, implante muitas:** a mesma imagem vai para o Kubernetes e para o Nomad; só a configuração muda (`AMBIENTE` vem do ConfigMap num e do bloco `env` no outro).
- **Sem senha guardada:** o login no GHCR usa o `GITHUB_TOKEN`, que nasce e morre com o job. A permissão padrão é só ler o código; o Build pede `packages: write`, e os deploys, `packages: read`.
- **A imagem é testada antes de ser publicada:** o Build confere que o usuário não é root, sobe um container e roda o smoke test; só então faz o push.
- **Ambientes descartáveis:** o 3a cria um cluster kind dentro do runner e o 3b sobe um agente Nomad em modo dev; os dois somem no fim do job, e o pipeline não guarda credencial de cluster nenhum. No 3b, o agente sobe com a detecção de nuvem desligada (`fingerprint.denylist`), porque ela derrubava o agente no runner (ver [problemas encontrados](docs/decisoes.md#problemas-encontrados-e-como-resolvi)).
- **O Kustomize troca a tag:** `kustomize edit set image` muda a tag no `kustomization.yaml` do runner para a do commit, sem `sed`.
- **Smoke tests:** `scripts/smoke-test.sh` chama `/health`, `/ready`, a página, uma conversão (100 °C = 212 °F) e o `/info`, repetindo as tentativas enquanto o serviço sobe. Roda três vezes por pipeline: no container do Build, pelo Service no kind e numa réplica achada no catálogo do Nomad.
- **Resumo e diagnóstico:** os deploys escrevem o estado final (pods no Kubernetes, status do job no Nomad) na página **Summary** do run. Se algo falhar, um passo extra imprime o diagnóstico (`get`, `describe`, `logs` e eventos; ou `job status`, `alloc status`, `alloc logs` e o log do agente).
- **Concorrência:** num PR, um push novo cancela o run anterior; na `main`, um deploy nunca é cancelado no meio.

## Decisões e limitações

O detalhe de cada decisão, a comparação Kubernetes × Nomad e os problemas encontrados estão em [docs/decisoes.md](docs/decisoes.md). Em resumo:

- Serviço sem estado, com réplicas intercambiáveis.
- Liveness só no `/health` e readiness no `/ready`: a liveness nunca depende de nada externo.
- Configuração fora da imagem: a mesma imagem roda em todo lugar.
- **Limitações:** os ambientes de deploy são descartáveis (somem no fim do job; em produção, o pipeline apontaria para um cluster de verdade ou usaria GitOps com ArgoCD), e o serviço não tem banco de dados.

## Solução de problemas

Kubernetes, na ordem get → describe → logs:

```bash
kubectl -n conversor get pods                  # STATUS e READY de cada pod
kubectl -n conversor describe pod <pod>        # os eventos no fim mostram o motivo
kubectl -n conversor logs <pod> --previous     # log do container que caiu
kubectl -n conversor get endpoints conversor   # vazio = o label do pod e o seletor do Service não casam
```

Nomad, na ordem job status → alloc status → alloc logs:

```bash
nomad job status conversor            # alocações e deployment
nomad alloc status <alloc-id>         # eventos da alocação e estado dos checks
nomad alloc logs -stderr <alloc-id>   # log de erro do container
```

| Sintoma | Causa e correção |
|---|---|
| `ImagePullBackOff` | Tag inexistente no GHCR: confira o `newTag` em `k8s/kustomization.yaml` |
| Pod `Running`, mas `0/1` | A readiness está falhando: `describe pod` e `curl` no `/ready` |
| `kubectl apply -f k8s/` reclama do `kustomization.yaml` | Use `kubectl apply -k k8s/` |
| `nomad agent -dev` não sobe: portas 4646–4648 em uso | O pacote do apt também instala o Nomad como serviço do sistema: `sudo systemctl disable --now nomad` |
| O apt só oferece um Nomad antigo | A HashiCorp trocou a chave do repositório apt em setembro de 2026: `wget -O - https://apt.releases.hashicorp.com/gpg \| sudo gpg --dearmor --yes -o /usr/share/keyrings/hashicorp-archive-keyring.gpg` e `sudo apt update` |
| `nomad job plan` sai com código 1 | É o normal: "vai criar ou alterar alocações" (erro é 255) |
| Alocação `pending` ou `failed` | `nomad alloc status <id>` mostra o motivo; depois, `nomad alloc logs -stderr <id>` |
| Linhas `curl: (7)` no smoke test, mas ele passa | São as tentativas enquanto o serviço sobe; o que vale é o código de saída |
| `StarletteDeprecationWarning` nos testes | É só um aviso; os testes passam (ver [problemas encontrados](docs/decisoes.md#problemas-encontrados-e-como-resolvi)) |
| Página em branco ou listas vazias | A página depende de `/api/unidades` e `/info` no mesmo endereço: veja o console do navegador (F12) |

## Estrutura do repositório

```text
.
├── app/
│   ├── conversoes.py              # regra de negócio: as contas de conversão (sem HTTP)
│   ├── main.py                    # camada HTTP (FastAPI): rotas, /health, /ready, /info
│   └── static/index.html          # página inicial (HTML, CSS e JavaScript puros)
├── tests/
│   ├── test_conversoes.py         # 8 testes da regra
│   └── test_api.py                # 8 testes das rotas e da página
├── scripts/smoke-test.sh          # "está vivo e respondendo certo?" (pipeline e uso local)
├── k8s/                           # Namespace, ConfigMap, Deployment, Service e Kustomization
├── nomad/conversor.nomad.hcl      # job do Nomad: 2 réplicas, checks e update com auto_revert
├── .github/workflows/ci-cd.yml    # pipeline: Teste → Build → Deploy kind + Deploy Nomad
├── docs/decisoes.md               # decisões, Kubernetes × Nomad, limitações e problemas
├── Dockerfile                     # 2 estágios, usuário sem privilégios (UID 10001), healthcheck
├── .dockerignore / .gitignore     # o que fica fora da imagem / do Git
├── requirements.txt               # dependências de execução (versões fixadas)
└── requirements-dev.txt           # + ferramentas de teste e lint
```
