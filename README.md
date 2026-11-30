# Conversor de Unidades — trabalho final de DevOps na Prática (UFLA)

Microsserviço em Python (FastAPI) que converte temperatura (°C, °F, K) e comprimento (m, km, milha, pé), com uma página inicial simples (HTML, CSS e JavaScript puros) que usa a própria API. O serviço é **sem estado**: não guarda nada entre requisições, então qualquer réplica responde igual.

> README mínimo. A versão completa (pipeline de CI/CD, Kubernetes e Nomad) vem nas próximas etapas.

## Rotas

| Rota | Para que serve |
|---|---|
| `GET /` | Página inicial: converte pelo navegador e mostra qual réplica respondeu |
| `GET /health` | Liveness: o processo está de pé |
| `GET /ready` | Readiness: pronto para receber tráfego |
| `GET /info` | Versão (o commit), ambiente e host (a réplica) que respondeu |
| `GET /api/unidades` | Unidades aceitas, por categoria |
| `GET /api/converter?valor=100&de=c&para=f` | Converte (100 °C = 212 °F) |
| `GET /docs` | Documentação interativa gerada pelo FastAPI |

## Como executar

```bash
git clone https://github.com/GabrielBarrosFerreira/devops-trabalho-final.git
cd devops-trabalho-final
```

### Testes (Python 3.12 ou mais novo)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check .
pytest --cov=app --cov-report=term-missing
```

### Docker

```bash
docker build --build-arg APP_VERSION=local -t conversor:local .
docker run -d --name conversor -e AMBIENTE=docker -p 8000:8000 conversor:local
./scripts/smoke-test.sh http://127.0.0.1:8000   # precisa de curl e jq
```

Abra <http://localhost:8000/> (página inicial) e <http://localhost:8000/docs> (API). Para parar: `docker rm -f conversor`.
