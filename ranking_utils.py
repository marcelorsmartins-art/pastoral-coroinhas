# -*- coding: utf-8 -*-
"""Funções puras (sem Streamlit/banco) da aba Ranking & Performance.

Concentra filtros de período, busca/ordenação, lideranças por categoria,
progresso de medalhas ("Quase lá"), evolução mensal e estatísticas do gráfico.
Tudo opera sobre as listas de dicionários devolvidas por
``database.obter_ranking_performance`` e ``database.listar_participacoes``.
"""

from __future__ import annotations

import unicodedata
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Mapping, Sequence

PERIODOS: tuple[str, ...] = (
    "Todo o período",
    "Este mês",
    "Este ano",
    "Personalizado",
)
PERIODO_PADRAO = PERIODOS[0]

FILTROS_CARGO: tuple[str, ...] = ("Todos", "Coroinhas", "Cerimoniários")

CATEGORIAS_LIDER: tuple[dict[str, str], ...] = (
    {"chave": "serviu", "icone": "⛪", "titulo": "Mais missas servidas"},
    {"chave": "substituicoes", "icone": "🤝", "titulo": "Mais substituições"},
    {
        "chave": "reunioes_presentes",
        "icone": "📚",
        "titulo": "Mais presenças em reuniões/ensaios",
    },
    {"chave": "pontos_quiz", "icone": "🎯", "titulo": "Mais pontos no Quiz"},
    {"chave": "taxa_presenca", "icone": "⭐", "titulo": "Melhor assiduidade"},
)


def _normalizar_texto(texto: Any) -> str:
    """Minúsculas, sem acentos e com espaços simples (para busca/ordenação)."""
    base = unicodedata.normalize("NFKD", str(texto or ""))
    sem_acento = "".join(c for c in base if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


def _interpretar_data(valor: Any) -> date | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(texto[:10], formato).date()
        except ValueError:
            continue
    raise ValueError(f"Data inválida: {valor!r}. Use AAAA-MM-DD ou DD/MM/AAAA.")


def _formatar_data_br(valor: date) -> str:
    return valor.strftime("%d/%m/%Y")


def resolver_periodo(
    periodo: Any,
    data_inicio: Any = None,
    data_fim: Any = None,
    hoje: date | None = None,
) -> dict[str, Any]:
    """Resolve o filtro de período do ranking em datas ISO inclusivas.

    Devolve ``{"rotulo", "periodo", "data_inicio", "data_fim"}``; ``None``
    significa sem limite naquela ponta. Para ``Personalizado`` aceita ``date``,
    ``datetime`` ou texto ``AAAA-MM-DD``/``DD/MM/AAAA`` e levanta ``ValueError``
    se o intervalo for inválido ou não informado.
    """
    opcao = str(periodo or PERIODO_PADRAO).strip()
    if opcao not in PERIODOS:
        raise ValueError(
            f"Período inválido: {periodo!r}. Use: {', '.join(PERIODOS)}."
        )
    referencia = hoje or date.today()
    if opcao == "Todo o período":
        return {
            "periodo": opcao,
            "rotulo": opcao,
            "data_inicio": None,
            "data_fim": None,
        }
    if opcao == "Este mês":
        inicio = referencia.replace(day=1)
        proximo = (inicio + timedelta(days=32)).replace(day=1)
        fim = proximo - timedelta(days=1)
        return {
            "periodo": opcao,
            "rotulo": inicio.strftime("%m/%Y"),
            "data_inicio": inicio.isoformat(),
            "data_fim": fim.isoformat(),
        }
    if opcao == "Este ano":
        inicio = date(referencia.year, 1, 1)
        fim = date(referencia.year, 12, 31)
        return {
            "periodo": opcao,
            "rotulo": str(referencia.year),
            "data_inicio": inicio.isoformat(),
            "data_fim": fim.isoformat(),
        }

    inicio = _interpretar_data(data_inicio)
    fim = _interpretar_data(data_fim)
    if inicio is None and fim is None:
        raise ValueError("Informe a data inicial e/ou a data final do período personalizado.")
    if inicio is not None and fim is not None and inicio > fim:
        raise ValueError("A data inicial não pode ser posterior à data final.")
    if inicio is not None and fim is not None:
        rotulo = f"{_formatar_data_br(inicio)} a {_formatar_data_br(fim)}"
    elif inicio is not None:
        rotulo = f"Desde {_formatar_data_br(inicio)}"
    else:
        rotulo = f"Até {_formatar_data_br(fim)}"  # type: ignore[arg-type]
    return {
        "periodo": opcao,
        "rotulo": rotulo,
        "data_inicio": inicio.isoformat() if inicio else None,
        "data_fim": fim.isoformat() if fim else None,
    }


def _eh_cerimoniario(item: Mapping[str, Any], mapa_cargos: Mapping[int, str] | None) -> bool:
    cargo = None
    if mapa_cargos:
        try:
            cargo = mapa_cargos.get(int(item.get("coroinha_id") or 0))
        except (TypeError, ValueError):
            cargo = None
    if not cargo:
        cargo = item.get("cargo")
    return "cerimoni" in _normalizar_texto(cargo)


def filtrar_ranking(
    ranking: Sequence[Mapping[str, Any]],
    busca: str = "",
    cargo: str = "Todos",
    mapa_cargos: Mapping[int, str] | None = None,
) -> list[dict[str, Any]]:
    """Filtra por nome (busca sem acento) e por cargo (Todos/Coroinhas/Cerimoniários)."""
    filtro_cargo = str(cargo or "Todos").strip()
    if filtro_cargo not in FILTROS_CARGO:
        raise ValueError(
            f"Filtro de cargo inválido: {cargo!r}. Use: {', '.join(FILTROS_CARGO)}."
        )
    termos = [t for t in _normalizar_texto(busca).split(" ") if t]
    resultado: list[dict[str, Any]] = []
    for item in ranking:
        if termos:
            nome = _normalizar_texto(item.get("nome"))
            if not all(termo in nome for termo in termos):
                continue
        if filtro_cargo == "Cerimoniários" and not _eh_cerimoniario(item, mapa_cargos):
            continue
        if filtro_cargo == "Coroinhas" and _eh_cerimoniario(item, mapa_cargos):
            continue
        resultado.append(dict(item))
    return resultado


_COLUNAS_NUMERICAS = {
    "serviu": "serviu",
    "substituicoes": "substituicoes",
    "faltas": "faltas",
    "taxa_presenca": "taxa_presenca",
    "taxa": "taxa_presenca",
    "pontos_quiz": "pontos_quiz",
    "quiz": "pontos_quiz",
    "reunioes_presentes": "reunioes_presentes",
    "reunioes": "reunioes_presentes",
}


def ordenar_ranking(
    ranking: Sequence[Mapping[str, Any]],
    coluna: str = "serviu",
    descendente: bool = True,
) -> list[dict[str, Any]]:
    """Ordena o ranking por qualquer coluna da tabela (estável)."""
    chave = str(coluna or "serviu").strip()
    if chave in ("nome", "Nome"):
        return sorted(
            (dict(item) for item in ranking),
            key=lambda item: (
                _normalizar_texto(item.get("nome")),
                int(item.get("coroinha_id") or 0),
            ),
            reverse=bool(descendente),
        )
    campo = _COLUNAS_NUMERICAS.get(chave)
    if campo is None:
        raise ValueError(
            f"Coluna de ordenação inválida: {coluna!r}. Use nome, serviu, "
            "substituicoes, faltas, taxa_presenca, pontos_quiz ou reunioes_presentes."
        )
    return sorted(
        (dict(item) for item in ranking),
        key=lambda item: float(item.get(campo) or 0),
        reverse=bool(descendente),
    )


def _plural(valor: int, singular: str, plural: str) -> str:
    return f"{valor} {singular if valor == 1 else plural}"


def _texto_lider(chave: str, item: Mapping[str, Any], valor: Any) -> str:
    if chave == "serviu":
        return _plural(int(valor), "missa servida", "missas servidas")
    if chave == "substituicoes":
        return _plural(int(valor), "substituição", "substituições")
    if chave == "reunioes_presentes":
        return _plural(int(valor), "presença", "presenças")
    if chave == "pontos_quiz":
        return f"{int(valor)} pts"
    taxa = float(valor or 0)
    return f"{taxa:.1f}%".replace(".", ",")


def _detalhe_lider(item: Mapping[str, Any]) -> str:
    serviu = int(item.get("serviu") or 0)
    taxa = float(item.get("taxa_presenca") or 0)
    return (
        f"{_plural(serviu, 'missa servida', 'missas servidas')} • "
        f"{taxa:.1f}% de assiduidade".replace(".", ",")
    )


def lideres_por_categoria(
    ranking: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Destaca o líder de cada categoria (somente quem tem valor maior que zero)."""
    resultado: list[dict[str, Any]] = []
    for categoria in CATEGORIAS_LIDER:
        chave = categoria["chave"]
        candidatos: list[dict[str, Any]] = []
        for item in ranking:
            valor = float(item.get(chave) or 0)
            if chave == "taxa_presenca":
                if int(item.get("total_registros") or 0) <= 0:
                    continue
            elif valor <= 0:
                continue
            candidatos.append(dict(item))
        if not candidatos:
            continue
        if chave == "taxa_presenca":
            candidatos.sort(
                key=lambda r: (
                    -float(r.get("taxa_presenca") or 0),
                    -int(r.get("serviu") or 0),
                    int(r.get("faltas") or 0),
                    _normalizar_texto(r.get("nome")),
                    int(r.get("coroinha_id") or 0),
                )
            )
        elif chave == "serviu":
            candidatos.sort(
                key=lambda r: (
                    -int(r.get("serviu") or 0),
                    int(r.get("faltas") or 0),
                    _normalizar_texto(r.get("nome")),
                    int(r.get("coroinha_id") or 0),
                )
            )
        else:
            candidatos.sort(
                key=lambda r: (
                    -float(r.get(chave) or 0),
                    -int(r.get("serviu") or 0),
                    int(r.get("faltas") or 0),
                    _normalizar_texto(r.get("nome")),
                    int(r.get("coroinha_id") or 0),
                )
            )
        vencedor = candidatos[0]
        valor = vencedor.get(chave) or 0
        resultado.append(
            {
                **categoria,
                "item": vencedor,
                "valor": valor,
                "texto": _texto_lider(chave, vencedor, valor),
                "detalhe": _detalhe_lider(vencedor),
            }
        )
    return resultado


def quase_la(
    ranking: Sequence[Mapping[str, Any]], limite: int = 5
) -> list[dict[str, Any]]:
    """Lista quem está mais perto de conquistar a próxima medalha."""
    itens: list[dict[str, Any]] = []
    for item in ranking:
        progresso = item.get("proxima_medalha")
        if not isinstance(progresso, Mapping):
            continue
        if int(progresso.get("alvo") or 0) <= 0:
            continue
        itens.append({"item": dict(item), "progresso": dict(progresso)})
    itens.sort(
        key=lambda par: (
            -int(par["progresso"].get("percentual") or 0),
            int(par["progresso"].get("restante") or 0),
            _normalizar_texto(par["item"].get("nome")),
            int(par["item"].get("coroinha_id") or 0),
        )
    )
    return itens[: max(1, int(limite))]


def _meses_janela(hoje: date, meses: int) -> list[tuple[int, int, str]]:
    total = max(1, min(36, int(meses)))
    ano, mes = hoje.year, hoje.month
    lista: list[tuple[int, int, str]] = []
    for _ in range(total):
        lista.append((ano, mes, f"{ano:04d}-{mes:02d}"))
        mes -= 1
        if mes == 0:
            mes = 12
            ano -= 1
    lista.reverse()
    return lista


def evolucao_mensal(
    participacoes: Iterable[Mapping[str, Any]],
    coroinha_id: int | None = None,
    meses: int = 6,
    hoje: date | None = None,
) -> list[dict[str, Any]]:
    """Série mensal de missas servidas (e faltas) dos últimos meses.

    Deduplica várias funções na mesma missa e aplica a prioridade
    Presente > Substituído > Faltou, igual ao ranking. Com ``coroinha_id=None``
    soma todos os coroinhas/cerimoniários.
    """
    referencia = hoje or date.today()
    janela = _meses_janela(referencia, meses)
    por_mes = {chave: indice for indice, (_, _, chave) in enumerate(janela)}
    status_por_missa: dict[Any, set[str]] = {}
    mes_por_missa: dict[Any, str] = {}
    for indice, p in enumerate(participacoes):
        try:
            cid = int(p.get("coroinha_id"))
        except (TypeError, ValueError):
            continue
        if coroinha_id is not None and cid != int(coroinha_id):
            continue
        data_missa = str(p.get("data_missa") or "").strip()
        if len(data_missa) < 7:
            continue
        chave_mes = data_missa[:7]
        if chave_mes not in por_mes:
            continue
        status = str(p.get("status") or "")
        if status not in ("Presente", "Substituido", "Faltou"):
            continue
        escala_id = p.get("escala_id")
        chave_missa: Any = (
            (cid, escala_id) if escala_id is not None else (cid, f"linha:{indice}")
        )
        status_por_missa.setdefault(chave_missa, set()).add(status)
        mes_por_missa[chave_missa] = chave_mes

    contagem = {
        chave: {"presentes": 0, "substituicoes": 0, "serviu": 0, "faltas": 0}
        for chave in por_mes
    }
    for chave_missa, status in status_por_missa.items():
        chave_mes = mes_por_missa[chave_missa]
        registro = contagem[chave_mes]
        if "Presente" in status:
            registro["presentes"] += 1
            registro["serviu"] += 1
        elif "Substituido" in status:
            registro["substituicoes"] += 1
            registro["serviu"] += 1
        elif "Faltou" in status:
            registro["faltas"] += 1

    meses_abrev = (
        "jan", "fev", "mar", "abr", "mai", "jun",
        "jul", "ago", "set", "out", "nov", "dez",
    )
    serie: list[dict[str, Any]] = []
    for ano, mes, chave in janela:
        registro = contagem[chave]
        serie.append(
            {
                "mes": chave,
                "ano": ano,
                "mes_num": mes,
                "rotulo": f"{meses_abrev[mes - 1]}/{str(ano)[2:]}",
                **registro,
                "total": registro["serviu"] + registro["faltas"],
            }
        )
    return serie


def resumo_evolucao(evolucao: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Sequência de meses seguidos servindo e comparação com o mês anterior."""
    lista = list(evolucao)
    vazio = {"presentes": 0, "substituicoes": 0, "serviu": 0, "faltas": 0, "total": 0}
    if not lista:
        return {
            "sequencia_meses": 0,
            "mes_atual": dict(vazio),
            "mes_anterior": dict(vazio),
            "variacao_absoluta": 0,
            "variacao_percentual": None,
            "tendencia": "igual",
        }
    # Sequência: ignora meses futuros/sem missas no final e conta os meses
    # consecutivos com pelo menos uma missa servida até o último mês com dados.
    ultimo_com_servico = -1
    for indice, mes in enumerate(lista):
        if int(mes.get("serviu") or 0) > 0:
            ultimo_com_servico = indice
    sequencia = 0
    if ultimo_com_servico >= 0:
        for indice in range(ultimo_com_servico, -1, -1):
            if int(lista[indice].get("serviu") or 0) > 0:
                sequencia += 1
            else:
                break
    atual = dict(lista[-1])
    anterior = dict(lista[-2]) if len(lista) >= 2 else dict(vazio)
    serviu_atual = int(atual.get("serviu") or 0)
    serviu_anterior = int(anterior.get("serviu") or 0)
    variacao = serviu_atual - serviu_anterior
    percentual = (
        round(variacao / serviu_anterior * 100, 1) if serviu_anterior > 0 else None
    )
    if variacao > 0:
        tendencia = "subiu"
    elif variacao < 0:
        tendencia = "caiu"
    else:
        tendencia = "igual"
    return {
        "sequencia_meses": sequencia,
        "mes_atual": atual,
        "mes_anterior": anterior,
        "variacao_absoluta": variacao,
        "variacao_percentual": percentual,
        "tendencia": tendencia,
    }


def estatisticas_ranking(
    ranking: Sequence[Mapping[str, Any]], mostrar_todos: bool = False
) -> dict[str, Any]:
    """Itens exibidos no gráfico (Top 10 ou todos) e média de missas do ranking."""
    lista = list(ranking)
    total = len(lista)
    media = (
        round(sum(int(r.get("serviu") or 0) for r in lista) / total, 1)
        if total
        else 0.0
    )
    itens = lista if mostrar_todos else lista[:10]
    return {"itens": itens, "media": media, "total": total}


def cor_barra_ranking(posicao: int) -> str:
    """Cor da barra: ouro, prata e bronze para o pódio; dourado padrão depois."""
    if posicao == 0:
        return "#e3b23c"
    if posicao == 1:
        return "#9aa4b2"
    if posicao == 2:
        return "#c98a4b"
    return "#c9a227"
