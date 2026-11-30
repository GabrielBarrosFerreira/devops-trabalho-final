"""Testes das rotas HTTP, com o cliente de teste do FastAPI (não precisa subir servidor)."""

from fastapi.testclient import TestClient

from app.main import app

cliente = TestClient(app)


def test_pagina_inicial():
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    assert "text/html" in resposta.headers["content-type"]
    assert "Conversor de Unidades" in resposta.text


def test_health():
    resposta = cliente.get("/health")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_ready():
    assert cliente.get("/ready").status_code == 200


def test_info_mostra_versao_ambiente_e_host(monkeypatch):
    monkeypatch.setenv("AMBIENTE", "teste")
    dados = cliente.get("/info").json()
    assert dados["servico"] == "conversor"
    assert dados["ambiente"] == "teste"
    assert {"versao", "host"} <= dados.keys()


def test_unidades():
    dados = cliente.get("/api/unidades").json()
    assert "c" in dados["temperatura"]
    assert "km" in dados["comprimento"]


def test_converter():
    resposta = cliente.get("/api/converter", params={"valor": 100, "de": "c", "para": "f"})
    assert resposta.status_code == 200
    assert resposta.json()["resultado"] == 212.0


def test_converter_categorias_diferentes_devolve_400():
    resposta = cliente.get("/api/converter", params={"valor": 1, "de": "c", "para": "km"})
    assert resposta.status_code == 400


def test_converter_sem_valor_devolve_422():
    resposta = cliente.get("/api/converter", params={"de": "c", "para": "f"})
    assert resposta.status_code == 422
