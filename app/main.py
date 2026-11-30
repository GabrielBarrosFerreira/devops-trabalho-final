"""Camada HTTP do microsserviço: recebe a requisição, chama a regra de negócio, devolve JSON."""

import os
import socket
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from app.conversoes import UNIDADES, ConversaoInvalida, converter

PAGINA_INICIAL = Path(__file__).parent / "static" / "index.html"

app = FastAPI(
    title="Conversor de Unidades",
    description="Microsserviço do trabalho final de DevOps na Prática (UFLA).",
    version=os.getenv("APP_VERSION", "dev"),
)


@app.get("/", include_in_schema=False)
def pagina_inicial() -> FileResponse:
    """Frontend básico: uma página HTML que usa a própria API."""
    return FileResponse(PAGINA_INICIAL)


@app.get("/health")
def health() -> dict:
    """Liveness: o processo está de pé. Não depende de nada externo."""
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict:
    """Readiness: pronto para receber tráfego (a tabela de unidades foi carregada)."""
    if not UNIDADES:
        raise HTTPException(status_code=503, detail="tabela de unidades vazia")
    return {"status": "pronto"}


@app.get("/info")
def info() -> dict:
    """Qual versão está no ar, em qual ambiente, e qual réplica respondeu."""
    return {
        "servico": "conversor",
        "versao": os.getenv("APP_VERSION", "dev"),
        "ambiente": os.getenv("AMBIENTE", "local"),
        "host": socket.gethostname(),
    }


@app.get("/api/unidades")
def unidades() -> dict:
    """Lista as unidades aceitas, por categoria."""
    return UNIDADES


@app.get("/api/converter")
def converter_unidade(
    valor: float,
    de: str = Query(description="unidade de origem, ex.: c"),
    para: str = Query(description="unidade de destino, ex.: f"),
) -> dict:
    """Converte um valor entre duas unidades da mesma categoria."""
    try:
        resultado = converter(valor, de, para)
    except ConversaoInvalida as erro:
        raise HTTPException(status_code=400, detail=str(erro)) from erro
    return {"valor": valor, "de": de, "para": para, "resultado": resultado}
