# -*- coding: utf-8 -*-
"""Regras de disponibilidade e sugestão inteligente de escala.

Módulo sem dependências de Streamlit ou do banco de dados: recebe os dicionários
de coroinhas (mesmo formato de ``database.listar_coroinhas``) e a data da missa,
e responde:

- se o coroinha está disponível naquela data (viagem/indisponibilidade e
  restrição de dia da semana);
- quais são os motivos de indisponibilidade (para exibir nos alertas);
- uma sugestão automática de escala justa e sem repetir coroinhas na mesma
  missa, reservando as funções complexas para coroinhas Intermediário ou
  Experiente e priorizando coroinhas Iniciantes nos Ceruferários e no Ofertório.
"""

from __future__ import annotations

import unicodedata
from datetime import date, datetime
from typing import Any, Iterable, Mapping

OPCOES_DISPONIBILIDADE = ("Todos os dias", "Apenas Domingos", "Apenas Sábados")
DISPONIBILIDADE_PADRAO = OPCOES_DISPONIBILIDADE[0]

NIVEL_INICIANTE = "Iniciante"
NIVEL_INTERMEDIARIO = "Intermediário"
NIVEL_EXPERIENTE = "Experiente"

# Funções que exigem experiência (não podem ser sugeridas para Iniciantes e
# geram alerta quando um Iniciante fica sozinho nelas).
FUNCOES_COMPLEXAS = ("Librífero", "Turiferário", "Cerimoniário")

# Nomes antigos das funções (chaves normalizadas) que continuam aceitos e são
# tratados como o nome atual.
_ALIASES_FUNCOES: dict[str, str] = {
    "velas": "ceruferarios (entrada/evangelho)",
    "velas (entrada/evangelho)": "ceruferarios (entrada/evangelho)",
    "cruz": "cruciferario",
    "turibulo": "turiferario",
    "naveta": "naveteiro",
    "missal": "librifero",
    "2o missal": "2o librifero",
    "2º missal": "2o librifero",
}

# Quantidade de coroinhas prevista nas escalas automáticas por função.
# As demais funções continuam com 1 coroinha.
VAGAS_POR_FUNCAO: dict[str, int] = {
    "ceruferarios (entrada/evangelho)": 4,
    "ofertorio": 3,
}

# Funções que recebem os coroinhas Iniciantes com prioridade nas escalas
# automáticas (chaves já normalizadas por ``_chave_funcao``).
FUNCOES_INICIANTES: tuple[str, ...] = (
    "ceruferarios (entrada/evangelho)",
    "ofertorio",
)

# Funções de liderança e responsabilidade: quem tem o cargo Cerimoniário(a)
# tem prioridade máxima para assumi-las no sorteio automático. "Missal" é o
# nome antigo de Librífero e "Turíbulo" o nome antigo de Turiferário.
FUNCOES_LIDERANCA: tuple[str, ...] = (
    "Cerimoniário",
    "Missal",
    "Turíbulo",
    "Portador da comunhão",
)

# Funções extras liberadas na Missa Solene / Festa do Padroeiro. Nelas o(a)
# Cerimoniário(a) também atua como mentor(a) da celebração.
FUNCOES_SOLENE: tuple[str, ...] = (
    "Turiferário",
    "Naveteiro",
    "2º Librífero",
    "Báculo",
    "Mitra",
    "Cerimoniário",
)


def _sem_acento(texto: Any) -> str:
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).casefold().strip()


def _chave_funcao(funcao: Any) -> str:
    chave = " ".join(_sem_acento(funcao).split())
    chave = chave.replace(" /", "/").replace("/ ", "/")
    chave = chave.replace("( ", "(").replace(" )", ")")
    return _ALIASES_FUNCOES.get(chave, chave)


def vagas_para_funcao(funcao: Any) -> int:
    """Quantidade de coroinhas que uma função recebe na escala automática.

    ``Ceruferários (Entrada / Evangelho)`` recebe 4 coroinhas e ``Ofertório``
    recebe 3; as demais funções recebem 1.
    """
    return VAGAS_POR_FUNCAO.get(_chave_funcao(funcao), 1)


def eh_funcao_para_iniciante(funcao: Any) -> bool:
    """``True`` para Ceruferários e Ofertório, funções prioritárias de Iniciantes."""
    return _chave_funcao(funcao) in FUNCOES_INICIANTES


def eh_funcao_complexa(funcao: Any) -> bool:
    """``True`` para Librífero, Turiferário e Cerimoniário."""
    return _chave_funcao(funcao) in {
        _chave_funcao(funcao_complexa) for funcao_complexa in FUNCOES_COMPLEXAS
    }


def eh_funcao_lideranca(funcao: Any) -> bool:
    """``True`` para Cerimoniário, Missal/Librífero, Turíbulo/Turiferário
    e Portador da comunhão (funções com prioridade para Cerimoniário(a))."""
    return _chave_funcao(funcao) in {
        _chave_funcao(funcao_lideranca) for funcao_lideranca in FUNCOES_LIDERANCA
    }


def eh_funcao_solene(funcao: Any) -> bool:
    """``True`` para as funções extras da Missa Solene."""
    return _chave_funcao(funcao) in {
        _chave_funcao(funcao_solene) for funcao_solene in FUNCOES_SOLENE
    }


def eh_cargo_cerimoniario(coroinha: Any) -> bool:
    """``True`` se o cadastro (dict ou cargo) for de Cerimoniário(a)."""
    cargo = coroinha.get("cargo") if isinstance(coroinha, Mapping) else coroinha
    chave = _sem_acento(cargo)
    return "cerimoniario" in chave or "cerimoniaria" in chave


def normalizar_nivel(valor: Any) -> str:
    """Devolve o nível canônico; valor vazio/desconhecido assume Intermediário."""
    chave = _sem_acento(valor)
    if chave == _sem_acento(NIVEL_INICIANTE):
        return NIVEL_INICIANTE
    if chave == _sem_acento(NIVEL_EXPERIENTE):
        return NIVEL_EXPERIENTE
    return NIVEL_INTERMEDIARIO


def classificar_disponibilidade(valor: Any) -> str:
    """Converte o texto salvo em uma das opções de ``OPCOES_DISPONIBILIDADE``.

    Aceita também textos antigos parecidos (sem acento/caixa diferente). Texto
    vazio ou ``'Todos os dias'`` significa disponível em qualquer dia.
    """
    chave = _sem_acento(valor)
    if not chave or "todos" in chave:
        return DISPONIBILIDADE_PADRAO
    domingo = "domingo" in chave
    sabado = "sabado" in chave
    if domingo and not sabado:
        return "Apenas Domingos"
    if sabado and not domingo:
        return "Apenas Sábados"
    if domingo and sabado:
        # Textos antigos do tipo "Sábados e Domingos": mantém os dois dias
        # permitidos na verificação, mas para o seletor usa "Todos os dias"
        # apenas se não houver opção específica.
        return DISPONIBILIDADE_PADRAO
    return DISPONIBILIDADE_PADRAO


def _para_data(valor: Any) -> date | None:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    for formato, recorte in (
        ("%Y-%m-%d", 10),
        ("%d/%m/%Y", 10),
        ("%Y-%m-%d %H:%M:%S", 19),
    ):
        try:
            return datetime.strptime(texto[:recorte], formato).date()
        except ValueError:
            continue
    return None


def restricao_permite_dia(restricao: Any, data_missa: Any) -> bool:
    """Verifica se a restrição de dias é compatível com o dia da semana da missa."""
    data = _para_data(data_missa)
    if data is None:
        return True
    chave = _sem_acento(restricao)
    if not chave or "todos" in chave:
        return True
    permite_domingo = "domingo" in chave
    permite_sabado = "sabado" in chave
    if permite_domingo and permite_sabado:
        return data.weekday() in (5, 6)
    if permite_domingo:
        return data.weekday() == 6
    if permite_sabado:
        return data.weekday() == 5
    return True


def motivos_indisponibilidade(coroinha: Mapping[str, Any], data_missa: Any) -> list[str]:
    """Lista os motivos que impedem o coroinha de servir na data da missa.

    Considera ``indisponivel_ate >= data_missa`` (indisponível até essa data,
    inclusive) e restrições de dia da semana incompatíveis.
    """
    data = _para_data(data_missa)
    if data is None:
        return []
    motivos: list[str] = []

    indisponivel_ate = _para_data(coroinha.get("indisponivel_ate"))
    if indisponivel_ate is not None and indisponivel_ate >= data:
        motivos.append(f"✈️ Indisponível até {indisponivel_ate:%d/%m}")

    restricao = coroinha.get("restricoes_dias")
    if not restricao_permite_dia(restricao, data):
        opcao = classificar_disponibilidade(restricao)
        motivos.append(f"📆 {opcao}")
    return motivos


def coroinha_disponivel(coroinha: Mapping[str, Any], data_missa: Any) -> bool:
    """``True`` se o coroinha pode servir na data da missa."""
    return not motivos_indisponibilidade(coroinha, data_missa)


def sugerir_escala(
    coroinhas: Iterable[Mapping[str, Any]],
    ranking_serviu: Mapping[Any, Any],
    funcoes: Iterable[str],
    data_missa: Any,
    *,
    servidas_recentes: Mapping[Any, Any] | None = None,
    funcoes_servidas: Mapping[Any, Mapping[str, Any]] | None = None,
) -> dict[str, list[int]]:
    """Sugere coroinhas para cada função da escala.

    Regras:
    - usa apenas coroinhas ativos e disponíveis na data da missa;
    - prioriza quem serviu menos vezes no total (``ranking_serviu``);
    - não repete a mesma pessoa em duas funções na mesma missa;
    - funções complexas (``Librífero``, ``Turiferário``, ``Cerimoniário``) recebem
      somente coroinhas Intermediário ou Experiente (nunca Iniciante);
    - quem tem o cargo ``Cerimoniário(a)`` participa normalmente e tem
      **prioridade máxima** nas funções de liderança (``Cerimoniário``,
      ``Missal``/``Librífero``, ``Turíbulo``/``Turiferário`` e ``Portador da
      comunhão``); na Missa Solene também atua como mentor(a), com prioridade
      nas funções extras da celebração;
    - ``Ceruferários (Entrada / Evangelho)`` recebe até 4 coroinhas e
      ``Ofertório`` até 3; as demais funções recebem até 1;
    - coroinhas Iniciantes são colocados primeiro em ``Ceruferários (Entrada /
      Evangelho)`` e ``Ofertório``; se sobrarem Iniciantes além das vagas
      dessas duas funções, eles completam as demais funções simples (nunca as
      complexas).

    ``servidas_recentes`` (opcional) e ``funcoes_servidas`` (opcional) vêm de
    ``escala_utils.resumir_historico_recente`` e tornam o rodízio mais justo:
    evita repetir quem serviu muito nos últimos 30/60 dias e prioriza quem
    exerceu menos a função específica que está sendo preenchida.

    Retorna ``{funcao: [coroinha_id, ...]}``; uma lista vazia indica que não
    havia coroinha disponível/qualificado suficiente para aquela função.
    """
    lista_funcoes = list(funcoes)
    resultado: dict[str, list[int]] = {funcao: [] for funcao in lista_funcoes}
    contagem: dict[int, int] = {}
    for chave, valor in ranking_serviu.items():
        try:
            contagem[int(chave)] = int(valor or 0)
        except (TypeError, ValueError):
            continue
    recentes: dict[int, int] = {}
    for chave, valor in (servidas_recentes or {}).items():
        try:
            recentes[int(chave)] = int(valor or 0)
        except (TypeError, ValueError):
            continue
    funcoes_hist: dict[int, dict[str, int]] = {}
    for chave, mapa in (funcoes_servidas or {}).items():
        try:
            cid_hist = int(chave)
        except (TypeError, ValueError):
            continue
        if not isinstance(mapa, Mapping):
            continue
        contagens: dict[str, int] = {}
        for funcao_hist, qtd in mapa.items():
            try:
                contagens[_chave_funcao(funcao_hist)] = int(qtd or 0)
            except (TypeError, ValueError):
                continue
        funcoes_hist[cid_hist] = contagens

    disponiveis = [
        coroinha
        for coroinha in coroinhas
        if bool(coroinha.get("ativo", 1)) and coroinha_disponivel(coroinha, data_missa)
    ]

    def chave_ordenacao(
        coroinha: Mapping[str, Any], funcao: str | None = None
    ) -> tuple[int, int, int, str, int]:
        cid = int(coroinha["id"])
        total_funcao = 0
        if funcao is not None:
            total_funcao = funcoes_hist.get(cid, {}).get(
                _chave_funcao(funcao), 0
            )
        return (
            recentes.get(cid, 0),
            total_funcao,
            contagem.get(cid, 0),
            str(coroinha.get("nome") or "").casefold(),
            cid,
        )

    ordenados = sorted(disponiveis, key=chave_ordenacao)
    usados: set[int] = set()
    missa_solene = any(eh_funcao_solene(funcao) for funcao in lista_funcoes)
    tem_cerimoniario = any(eh_cargo_cerimoniario(c) for c in ordenados)

    def prioridade_cerimoniario(funcao: str) -> bool:
        return eh_funcao_lideranca(funcao) or (
            missa_solene and eh_funcao_solene(funcao)
        )

    prioritarias = {
        funcao for funcao in lista_funcoes if prioridade_cerimoniario(funcao)
    }
    prioritarias_restantes = set(prioritarias)

    def escolher(
        apenas_qualificados: bool,
        apenas_iniciantes: bool = False,
        priorizar_cerimoniario: bool = False,
        funcao: str | None = None,
    ) -> int | None:
        # Reserva os Cerimoniários para as funções prioritárias enquanto ainda
        # houver alguma delas para preencher.
        reservar_cerimoniarios = bool(
            prioritarias_restantes
            and funcao is not None
            and funcao not in prioritarias_restantes
        )
        if priorizar_cerimoniario:
            elegiveis = [
                coroinha
                for coroinha in ordenados
                if int(coroinha["id"]) not in usados
                and eh_cargo_cerimoniario(coroinha)
            ]
            if elegiveis:
                escolhido = min(
                    elegiveis, key=lambda c: chave_ordenacao(c, funcao)
                )
                usados.add(int(escolhido["id"]))
                return int(escolhido["id"])
        elegiveis = []
        for coroinha in ordenados:
            cid = int(coroinha["id"])
            if cid in usados:
                continue
            if reservar_cerimoniarios and eh_cargo_cerimoniario(coroinha):
                continue
            nivel = normalizar_nivel(coroinha.get("nivel_experiencia"))
            if apenas_qualificados and nivel == NIVEL_INICIANTE:
                continue
            if apenas_iniciantes and nivel != NIVEL_INICIANTE:
                continue
            elegiveis.append(coroinha)
        if not elegiveis:
            return None
        escolhido = min(elegiveis, key=lambda c: chave_ordenacao(c, funcao))
        cid = int(escolhido["id"])
        usados.add(cid)
        return cid

    def escolher_vagas(
        apenas_qualificados: bool,
        quantidade: int,
        preferir_iniciantes: bool = False,
        priorizar_cerimoniario: bool = False,
        funcao: str | None = None,
    ) -> list[int]:
        escolhidos: list[int] = []
        for _ in range(max(1, quantidade)):
            cid = None
            if preferir_iniciantes:
                cid = escolher(
                    False,
                    apenas_iniciantes=True,
                    funcao=funcao,
                )
            if cid is None:
                cid = escolher(
                    apenas_qualificados,
                    priorizar_cerimoniario=priorizar_cerimoniario,
                    funcao=funcao,
                )
            if cid is None:
                break
            escolhidos.append(cid)
        if funcao is not None:
            prioritarias_restantes.discard(funcao)
        return escolhidos

    complexas = [funcao for funcao in lista_funcoes if eh_funcao_complexa(funcao)]
    if tem_cerimoniario:
        # Em Missa Solene, quem tem cargo Cerimoniário(a) assume primeiro a
        # função "Cerimoniário" e atua como mentor(a) da celebração.
        complexas.sort(
            key=lambda funcao: 0 if _chave_funcao(funcao) == "cerimoniario" else 1
        )
    funcoes_iniciantes = [
        funcao
        for funcao in lista_funcoes
        if not eh_funcao_complexa(funcao) and eh_funcao_para_iniciante(funcao)
    ]
    # Funções de liderança (ex.: Portador da comunhão) e extras da Missa
    # Solene são preenchidas antes das demais simples.
    ordem_original = {funcao: indice for indice, funcao in enumerate(lista_funcoes)}
    outras_simples = sorted(
        (
            funcao
            for funcao in lista_funcoes
            if not eh_funcao_complexa(funcao)
            and not eh_funcao_para_iniciante(funcao)
        ),
        key=lambda funcao: (
            0 if prioridade_cerimoniario(funcao) else 1,
            ordem_original[funcao],
        ),
    )

    # Reserva primeiro os coroinhas qualificados para as funções complexas,
    # evitando que sejam gastos nas funções simples e faltem depois.
    for funcao in complexas:
        resultado[funcao] = escolher_vagas(
            True,
            vagas_para_funcao(funcao),
            priorizar_cerimoniario=prioridade_cerimoniario(funcao),
            funcao=funcao,
        )
    # Ceruferários e Ofertório são preenchidas antes das demais simples e com
    # prioridade para coroinhas Iniciantes.
    for funcao in funcoes_iniciantes:
        resultado[funcao] = escolher_vagas(
            False,
            vagas_para_funcao(funcao),
            preferir_iniciantes=True,
            funcao=funcao,
        )
    for funcao in outras_simples:
        resultado[funcao] = escolher_vagas(
            False,
            vagas_para_funcao(funcao),
            priorizar_cerimoniario=prioridade_cerimoniario(funcao),
            funcao=funcao,
        )

    return resultado
