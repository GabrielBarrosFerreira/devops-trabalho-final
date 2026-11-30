"""Regra de negócio pura: converter unidades. Não sabe nada de HTTP, por isso é fácil de testar."""

# Comprimento: fator de cada unidade em relação ao metro (a unidade-base)
_COMPRIMENTO = {"m": 1.0, "km": 1000.0, "mi": 1609.344, "ft": 0.3048}

# Temperatura não é proporcional (tem deslocamento), então passa sempre por Celsius
_TEMPERATURA = ("c", "f", "k")

UNIDADES = {
    "temperatura": list(_TEMPERATURA),
    "comprimento": list(_COMPRIMENTO),
}


class ConversaoInvalida(ValueError):
    """Unidade desconhecida, ou unidades de categorias diferentes (ex.: Celsius para km)."""


def _para_celsius(valor: float, unidade: str) -> float:
    if unidade == "f":
        return (valor - 32) * 5 / 9
    if unidade == "k":
        return valor - 273.15
    return valor


def _de_celsius(valor: float, unidade: str) -> float:
    if unidade == "f":
        return valor * 9 / 5 + 32
    if unidade == "k":
        return valor + 273.15
    return valor


def converter(valor: float, de: str, para: str) -> float:
    """Converte `valor` da unidade `de` para a unidade `para`."""
    de, para = de.lower(), para.lower()
    if de in _TEMPERATURA and para in _TEMPERATURA:
        resultado = _de_celsius(_para_celsius(valor, de), para)
    elif de in _COMPRIMENTO and para in _COMPRIMENTO:
        resultado = valor * _COMPRIMENTO[de] / _COMPRIMENTO[para]
    else:
        raise ConversaoInvalida(f"não é possível converter '{de}' para '{para}'")
    return round(resultado, 6)
