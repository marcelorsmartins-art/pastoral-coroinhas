# -*- coding: utf-8 -*-
"""Cálculo do Tempo Litúrgico e das cores litúrgicas (sem dependências externas).

A partir da data da missa, identifica o Tempo Litúrgico e a cor correspondente:

- **Quaresma** (Quarta-feira de Cinzas até Sábado Santo) e **Advento**
  (4 domingos antes do Natal) → **Roxo**.
- **Tempo Pascal** (Domingo de Páscoa até Pentecostes) e **Tempo do Natal**
  (25 de dezembro até o Batismo do Senhor) → **Branco/Dourado**.
- **Domingo de Ramos**, **Sexta-feira Santa**, **Pentecostes** e
  **Festa de São Sebastião (20/01)** → **Vermelho**.
- Restante do ano → **Verde** (Tempo Comum).

As datas móveis são calculadas pelo algoritmo de Meeus/Jones/Butcher
(Páscoa gregoriana). O Batismo do Senhor é o primeiro domingo após 06/01 e o
Advento começa no 4º domingo antes do Natal (o domingo anterior a 25/12, menos
21 dias).

Uso típico::

    import liturgia
    tempo = liturgia.tempo_liturgico(date(2026, 4, 5))
    tempo.nome          # "Tempo Pascal"
    tempo.cor           # "Branco/Dourado"
    tempo.fundo_arquivo # "branco_festivo.png"
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

# Cores litúrgicas oficiais usadas no app e seus fundos padrão em fundos/.
COR_VERDE = "Verde"
COR_ROXO = "Roxo"
COR_BRANCO_DOURADO = "Branco/Dourado"
COR_VERMELHO = "Vermelho"

FUNDO_POR_COR: dict[str, str] = {
    COR_VERDE: "verde_tempo_comum.png",
    COR_ROXO: "roxo_quaresma_advento.png",
    COR_BRANCO_DOURADO: "branco_festivo.png",
    COR_VERMELHO: "vermelho_festa_martir.png",
}

CLASSE_CSS_POR_COR: dict[str, str] = {
    COR_VERDE: "verde",
    COR_ROXO: "roxo",
    COR_BRANCO_DOURADO: "branco",
    COR_VERMELHO: "vermelho",
}

EMOJI_POR_COR: dict[str, str] = {
    COR_VERDE: "🟢",
    COR_ROXO: "🟣",
    COR_BRANCO_DOURADO: "⚪",
    COR_VERMELHO: "🔴",
}

CORES_LITURGICAS: tuple[str, ...] = (
    COR_VERDE,
    COR_ROXO,
    COR_BRANCO_DOURADO,
    COR_VERMELHO,
)


@dataclass(frozen=True)
class TempoLiturgico:
    """Resultado do cálculo litúrgico para uma data."""

    data: date
    nome: str
    cor: str
    tempo_base: str
    fundo_arquivo: str

    @property
    def classe_css(self) -> str:
        return CLASSE_CSS_POR_COR.get(self.cor, "verde")

    @property
    def emoji(self) -> str:
        return EMOJI_POR_COR.get(self.cor, "🟢")

    @property
    def rotulo(self) -> str:
        return f"{self.nome} — {self.cor}"


def _para_data(valor: Any) -> date:
    """Converte date/datetime/string em date (levanta ValueError se inválido)."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        for formato in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(texto[:10], formato).date()
            except ValueError:
                continue
    raise ValueError(f"Data inválida para o cálculo litúrgico: {valor!r}.")


def calcular_pascoa(ano: int) -> date:
    """Calcula o Domingo de Páscoa do ano (algoritmo de Meeus/Jones/Butcher)."""
    try:
        ano_int = int(ano)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Ano inválido: {ano!r}.") from exc
    if not 1583 <= ano_int <= 4099:
        raise ValueError("Ano fora do intervalo suportado (1583 a 4099).")

    a = ano_int % 19
    b = ano_int // 100
    c = ano_int % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(ano_int, mes, dia)


def domingo_ramos(ano: int) -> date:
    return calcular_pascoa(ano) - timedelta(days=7)


def quinta_feira_santa(ano: int) -> date:
    return calcular_pascoa(ano) - timedelta(days=3)


def sexta_feira_santa(ano: int) -> date:
    return calcular_pascoa(ano) - timedelta(days=2)


def sabado_santo(ano: int) -> date:
    return calcular_pascoa(ano) - timedelta(days=1)


def pentecostes(ano: int) -> date:
    return calcular_pascoa(ano) + timedelta(days=49)


def quarta_feira_cinzas(ano: int) -> date:
    return calcular_pascoa(ano) - timedelta(days=46)


def batismo_do_senhor(ano: int) -> date:
    """Primeiro domingo estritamente após 06/01 (fim do Tempo do Natal)."""
    epifania = date(int(ano), 1, 6)
    dias = (6 - epifania.weekday()) % 7 or 7
    return epifania + timedelta(days=dias)


def inicio_advento(ano: int) -> date:
    """1º domingo do Advento: 4 domingos antes do Natal (25/12)."""
    natal = date(int(ano), 12, 25)
    dias_desde_domingo = (natal.weekday() - 6) % 7 or 7
    quarto_domingo = natal - timedelta(days=dias_desde_domingo)
    return quarto_domingo - timedelta(days=21)


def festa_sao_sebastiao(ano: int) -> date:
    return date(int(ano), 1, 20)


def _tempo(data: date, nome: str, cor: str, tempo_base: str) -> TempoLiturgico:
    return TempoLiturgico(
        data=data,
        nome=nome,
        cor=cor,
        tempo_base=tempo_base,
        fundo_arquivo=FUNDO_POR_COR[cor],
    )


def tempo_liturgico(data_missa: Any) -> TempoLiturgico:
    """Identifica o Tempo Litúrgico e a cor da data informada.

    Aceita ``date``, ``datetime`` ou strings como ``"2026-04-05"`` e
    ``"05/04/2026"``. Levanta ``ValueError`` se a data for inválida.
    """
    d = _para_data(data_missa)
    ano = d.year
    pascoa = calcular_pascoa(ano)

    # Celebrações especiais (Vermelho) têm prioridade sobre o tempo comum do dia.
    if d == domingo_ramos(ano):
        return _tempo(d, "Domingo de Ramos", COR_VERMELHO, "Quaresma")
    if d == sexta_feira_santa(ano):
        return _tempo(d, "Sexta-feira Santa", COR_VERMELHO, "Quaresma")
    if d == pentecostes(ano):
        return _tempo(d, "Pentecostes", COR_VERMELHO, "Tempo Pascal")
    if d == festa_sao_sebastiao(ano):
        return _tempo(d, "Festa de São Sebastião", COR_VERMELHO, "Tempo Comum")

    # Quaresma: Quarta-feira de Cinzas até Sábado Santo (Roxo).
    if quarta_feira_cinzas(ano) <= d < pascoa:
        return _tempo(d, "Quaresma", COR_ROXO, "Quaresma")

    # Tempo Pascal: Domingo de Páscoa até Pentecostes (Branco/Dourado).
    if pascoa <= d <= pentecostes(ano):
        return _tempo(d, "Tempo Pascal", COR_BRANCO_DOURADO, "Tempo Pascal")

    # Advento: 4 domingos antes do Natal até 24/12 (Roxo).
    if inicio_advento(ano) <= d <= date(ano, 12, 24):
        return _tempo(d, "Advento", COR_ROXO, "Advento")

    # Tempo do Natal: 25/12 até o Batismo do Senhor (Branco/Dourado).
    if (d.month == 12 and d.day >= 25) or (
        d.month == 1 and d <= batismo_do_senhor(ano)
    ):
        return _tempo(d, "Tempo do Natal", COR_BRANCO_DOURADO, "Tempo do Natal")

    # Restante do ano: Tempo Comum (Verde).
    return _tempo(d, "Tempo Comum", COR_VERDE, "Tempo Comum")


def cor_liturgica(data_missa: Any) -> str:
    """Atalho que devolve apenas a cor litúrgica da data (Verde/Roxo/Branco/Dourado/Vermelho)."""
    return tempo_liturgico(data_missa).cor


def fundo_liturgico(data_missa: Any) -> str:
    """Atalho que devolve o nome do arquivo de fundo sugerido para a data."""
    return tempo_liturgico(data_missa).fundo_arquivo
