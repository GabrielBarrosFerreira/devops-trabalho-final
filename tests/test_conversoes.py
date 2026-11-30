"""Testes da regra de negócio, sem HTTP."""

import pytest

from app.conversoes import ConversaoInvalida, converter


@pytest.mark.parametrize(
    ("valor", "de", "para", "esperado"),
    [
        (100, "c", "f", 212.0),
        (32, "f", "c", 0.0),
        (0, "c", "k", 273.15),
        (1, "km", "m", 1000.0),
        (1, "mi", "km", 1.609344),
        (10, "C", "F", 50.0),  # aceita maiúsculas
    ],
)
def test_conversoes_validas(valor, de, para, esperado):
    assert converter(valor, de, para) == pytest.approx(esperado)


def test_categorias_diferentes_falham():
    with pytest.raises(ConversaoInvalida):
        converter(1, "c", "km")


def test_unidade_desconhecida_falha():
    with pytest.raises(ConversaoInvalida):
        converter(1, "xyz", "m")
