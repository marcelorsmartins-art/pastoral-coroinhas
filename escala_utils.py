# -*- coding: utf-8 -*-
"""Funções puras da aba Escala & WhatsApp.

Reúne utilitários sem dependência de Streamlit ou do banco:

- normalização de horário e cabeçalho da celebração;
- exceções do mês (missa solene, sem missa, celebração extra e horário
  diferente) usadas pelo gerador mensal;
- resumo do histórico recente (últimos 30/60 dias) por coroinha e por função,
  para um rodízio mais justo;
- agrupamento das escalas do mês por coroinha (aviso consolidado aos pais);
- geração de arquivos ``.ics`` (calendário/lembrete) para uma missa ou para o
  mês inteiro.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Iterable, Mapping

import escala_inteligente as ei

FUSO_ICS = "America/Sao_Paulo"

TIPO_EXCECAO_COMUM = "comum"
TIPO_EXCECAO_SOLENE = "solene"
TIPO_EXCECAO_SEM_MISSA = "sem_missa"
TIPO_EXCECAO_EXTRA = "extra"

ROTULOS_EXCECAO: dict[str, str] = {
    TIPO_EXCECAO_COMUM: "Missa Comum",
    TIPO_EXCECAO_SOLENE: "Missa Solene (15 funções)",
    TIPO_EXCECAO_SEM_MISSA: "Sem missa (cancelada)",
    TIPO_EXCECAO_EXTRA: "Celebração extra",
}

TIPOS_CELEBRACAO_LINHA: dict[str, str] = {
    TIPO_EXCECAO_COMUM: "Missa Comum",
    TIPO_EXCECAO_SOLENE: "Missa Solene",
    TIPO_EXCECAO_EXTRA: "Celebração extra",
}

_FUNCOES_EXTRAS_SOLENE = {
    "turiferario",
    "naveteiro",
    "2 librifero",
    "2o librifero",
    "baculo",
    "mitra",
    "cerimoniario",
}


def _sem_acento(texto: Any) -> str:
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).casefold().strip()


def _chave_funcao(funcao: Any) -> str:
    return " ".join(_sem_acento(funcao).split())


def _valor_vazio(valor: Any) -> bool:
    if valor is None:
        return True
    if isinstance(valor, (date, datetime)):
        return False
    if isinstance(valor, Mapping):
        return not bool(valor)
    texto = str(valor).strip().casefold()
    return not texto or texto in ("nan", "none", "nat", "<na>")


def _texto_limpo(valor: Any) -> str:
    if _valor_vazio(valor):
        return ""
    return " ".join(str(valor).split())


def normalizar_horario(valor: Any, *, estrito: bool = True) -> str:
    """Normaliza um horário para ``HH:MM``.

    Aceita ``time``/``datetime`` e textos como ``"10:00"``, ``"10h"``,
    ``"10h30"``, ``"9:5"`` ou ``"10"``. Texto vazio devolve ``""``.
    Quando ``estrito`` é verdadeiro, horário inválido levanta ``ValueError``;
    caso contrário devolve ``""`` (nunca propaga um horário inválido para o
    card, o PDF, o calendário ``.ics`` ou as mensagens).
    """
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.strftime("%H:%M")
    if isinstance(valor, time):
        return valor.strftime("%H:%M")
    texto = _texto_limpo(valor).lower().replace(" ", "")
    if not texto:
        return ""
    texto = texto.replace("horas", "h").replace("hora", "h")
    match = re.fullmatch(r"(\d{1,2})(?:[:h.](\d{1,2}))?h?", texto)
    if not match:
        if estrito:
            raise ValueError(
                f"Horário inválido: {valor!r}. Informe no formato HH:MM (ex.: 19:30)."
            )
        return ""
    hora = int(match.group(1))
    minuto_txt = match.group(2)
    minuto = int(minuto_txt) if minuto_txt is not None else 0
    if not (0 <= hora <= 23 and 0 <= minuto <= 59):
        if estrito:
            raise ValueError(
                f"Horário inválido: {valor!r}. Use horas entre 0 e 23 e minutos entre 0 e 59."
            )
        return ""
    return f"{hora:02d}:{minuto:02d}"


def horario_para_minutos(valor: Any) -> int | None:
    """Converte um horário normalizável em minutos desde a meia-noite."""
    try:
        normalizado = normalizar_horario(valor, estrito=True)
    except ValueError:
        return None
    if not normalizado:
        return None
    hora, minuto = normalizado.split(":")
    return int(hora) * 60 + int(minuto)


def texto_horario(valor: Any) -> str:
    """Devolve ``" às HH:MM"`` ou texto vazio quando não há horário válido."""
    normalizado = normalizar_horario(valor, estrito=False)
    return f" às {normalizado}" if normalizado else ""


def eh_escala_solene(escala: Mapping[str, Any] | None) -> bool:
    """``True`` quando a escala é de Missa Solene (por tipo ou funções extras)."""
    if not isinstance(escala, Mapping):
        return False
    if bool(escala.get("missa_solene")):
        return True
    tipo = _sem_acento(escala.get("tipo_celebracao"))
    if "solene" in tipo:
        return True
    funcoes = escala.get("funcoes")
    if funcoes is None:
        funcoes = escala.get("funcoes_json")
    if isinstance(funcoes, str):
        import json

        try:
            funcoes = json.loads(funcoes) if funcoes.strip() else {}
        except json.JSONDecodeError:
            funcoes = {}
    if isinstance(funcoes, Mapping):
        for chave in funcoes:
            # Usa a mesma normalização/aliases do rodízio (ex.: "Turíbulo" ->
            # "turiferario", "Naveta" -> "naveteiro", "2º Missal" ->
            # "2o librifero") para reconhecer também escalas antigas.
            chave_norm = ei._chave_funcao(chave)
            if chave_norm in _FUNCOES_EXTRAS_SOLENE or "librifero" in chave_norm and "2" in chave_norm:
                return True
    return False


# ---------------------------------------------------------------------------
# Exceções do mês (datas especiais, sem missa, horários e celebrações extras)
# ---------------------------------------------------------------------------

def normalizar_tipo_excecao(valor: Any) -> str:
    """Converte o texto da situação da exceção no tipo canônico."""
    chave = _sem_acento(valor)
    if not chave:
        return TIPO_EXCECAO_COMUM
    if "sem" in chave and ("missa" in chave or "culto" in chave or "cancel" in chave):
        return TIPO_EXCECAO_SEM_MISSA
    if "sem_missa" in chave or "sem missa" in chave:
        return TIPO_EXCECAO_SEM_MISSA
    if "solene" in chave:
        return TIPO_EXCECAO_SOLENE
    if "extra" in chave or "outra" in chave or "especial" in chave:
        return TIPO_EXCECAO_EXTRA
    if "comum" in chave or "normal" in chave or "padrao" in chave:
        return TIPO_EXCECAO_COMUM
    raise ValueError(
        f"Situação de exceção inválida: {valor!r}. Use Missa Comum, "
        "Missa Solene, Sem missa ou Celebração extra."
    )


def _parse_data_mes(valor: Any, ano: int, mes: int) -> date:
    if isinstance(valor, datetime):
        data = valor.date()
    elif isinstance(valor, date):
        data = valor
    else:
        texto = _texto_limpo(valor)
        if not texto:
            raise ValueError("Informe a data da exceção (DD/MM).")
        data = None
        if re.fullmatch(r"\d{1,2}[/-]\d{1,2}", texto):
            dia_txt, mes_txt = re.split(r"[/-]", texto)
            try:
                data = date(int(ano), int(mes_txt), int(dia_txt))
            except ValueError:
                data = None
        else:
            for formato, recorte in (
                ("%Y-%m-%d", 10),
                ("%d/%m/%Y", 10),
                ("%d-%m-%Y", 10),
                ("%d/%m/%y", 8),
            ):
                try:
                    data = datetime.strptime(
                        texto[:recorte], formato
                    ).date()
                except ValueError:
                    continue
                break
        if data is None:
            raise ValueError(
                f"Data de exceção inválida: {valor!r}. Use DD/MM (ex.: 12/10)."
            )
    if data.year != int(ano) or data.month != int(mes):
        raise ValueError(
            f"A data {data:%d/%m/%Y} não pertence a {mes:02d}/{ano}."
        )
    return data


def normalizar_excecoes_mes(
    excecoes: Iterable[Mapping[str, Any]] | Mapping[Any, Any] | None,
    ano: Any,
    mes: Any,
) -> dict[date, dict[str, str]]:
    """Valida e normaliza as exceções de um mês.

    Aceita uma lista de dicionários com ``data``, ``tipo``/``situacao``,
    ``horario`` e ``observacoes``, ou um dicionário já indexado por data.
    Devolve ``{date: {"tipo": ..., "horario": "HH:MM", "observacoes": ...}}``
    em ordem de data. Linhas sem data são ignoradas (úteis para a tabela
    editável vazia do Streamlit).
    """
    ano_int = int(ano)
    mes_int = int(mes)
    if not (1 <= mes_int <= 12):
        raise ValueError(f"Mês inválido: {mes!r}.")
    if isinstance(excecoes, Mapping):
        itens: list[Mapping[str, Any]] = []
        for chave, valor in excecoes.items():
            if isinstance(valor, Mapping):
                item = dict(valor)
                item.setdefault("data", chave)
                itens.append(item)
    elif excecoes:
        itens = list(excecoes)  # type: ignore[arg-type]
    else:
        itens = []

    resultado: dict[date, dict[str, str]] = {}
    for item in itens:
        if not isinstance(item, Mapping):
            continue
        data_bruta = item.get("data")
        if _valor_vazio(data_bruta):
            data_bruta = item.get("data_missa")
        if _valor_vazio(data_bruta):
            # Também aceita cabeçalhos humanizados da tabela editável.
            data_bruta = item.get("Data")
        if _valor_vazio(data_bruta):
            continue
        data = _parse_data_mes(data_bruta, ano_int, mes_int)
        rotulo_tipo = item.get("tipo")
        if _valor_vazio(rotulo_tipo):
            rotulo_tipo = item.get("situacao")
        if _valor_vazio(rotulo_tipo):
            rotulo_tipo = item.get("Situação")
        tipo = normalizar_tipo_excecao(rotulo_tipo)
        horario_bruto = item.get("horario")
        if _valor_vazio(horario_bruto):
            horario_bruto = item.get("Horário")
        try:
            horario = normalizar_horario(horario_bruto, estrito=True)
        except ValueError as exc:
            raise ValueError(
                f"Horário inválido na exceção de {data:%d/%m}: {horario_bruto!r}."
            ) from exc
        observacoes = _texto_limpo(item.get("observacoes") or item.get("Observações"))
        if data in resultado:
            raise ValueError(
                f"Data repetida nas exceções do mês: {data:%d/%m/%Y}. "
                "Deixe apenas uma linha para cada data."
            )
        resultado[data] = {
            "tipo": tipo,
            "horario": horario,
            "observacoes": observacoes,
        }
    return dict(sorted(resultado.items()))


# ---------------------------------------------------------------------------
# Histórico recente / rodízio por função e por período
# ---------------------------------------------------------------------------

def _parse_data_historico(valor: Any) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = _texto_limpo(valor)
    if not texto:
        return None
    for formato, recorte in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(texto[:recorte], formato).date()
        except ValueError:
            continue
    return None


def resumir_historico_recente(
    participacoes: Iterable[Mapping[str, Any]],
    referencia: Any = None,
    dias: int = 60,
) -> dict[int, dict[str, Any]]:
    """Conta missas recentes e funções exercidas por coroinha.

    Considera as participações (de ``database.listar_participacoes``) cuja
    data esteja entre ``referencia - dias`` e ``referencia``, ignorando faltas.
    Devolve ``{coroinha_id: {"recentes": missas_distintas,
    "por_funcao": {chave_funcao: quantidade}}}``.
    """
    ref = _parse_data_historico(referencia) or date.today()
    try:
        janela = max(1, int(dias))
    except (TypeError, ValueError):
        janela = 60
    inicio = ref - timedelta(days=janela)
    resultado: dict[int, dict[str, Any]] = {}
    missoes_vistas: dict[int, set[Any]] = {}
    for item in participacoes:
        data = _parse_data_historico(item.get("data_missa") or item.get("data"))
        if data is None or data < inicio or data > ref:
            continue
        if str(item.get("status") or "").strip().casefold() == "faltou":
            continue
        try:
            cid = int(item.get("coroinha_id"))
        except (TypeError, ValueError):
            continue
        registro = resultado.setdefault(cid, {"recentes": 0, "por_funcao": {}})
        chave_missa = item.get("escala_id")
        if chave_missa is None:
            chave_missa = (data.isoformat(), str(item.get("capela") or ""))
        vistas = missoes_vistas.setdefault(cid, set())
        if chave_missa not in vistas:
            vistas.add(chave_missa)
            registro["recentes"] += 1
        chave_funcao = _chave_funcao(item.get("funcao"))
        if chave_funcao:
            registro["por_funcao"][chave_funcao] = (
                registro["por_funcao"].get(chave_funcao, 0) + 1
            )
    return resultado


# ---------------------------------------------------------------------------
# Agrupamento das escalas do mês por coroinha
# ---------------------------------------------------------------------------

def _dividir_nomes(valor: Any) -> list[str]:
    if valor is None:
        return []
    if isinstance(valor, (list, tuple, set)):
        itens: Iterable[Any] = valor
    else:
        itens = [valor]
    nomes: list[str] = []
    for item in itens:
        if item is None:
            continue
        for parte in str(item).split("/"):
            nome = _texto_limpo(parte)
            if nome and nome not in {"—", "-", "–"}:
                nomes.append(nome)
    return nomes


def _semana_domingo(data: date) -> date:
    return data + timedelta(days=(6 - data.weekday()) % 7)


def alertas_conflito_agenda(
    funcoes: Mapping[Any, Any] | None,
    data_missa: Any,
    escalas_existentes: Iterable[Mapping[str, Any]],
    *,
    ignorar_escala_id: Any = None,
) -> list[str]:
    """Alertas para duas missas no mesmo dia ou fins de semana consecutivos.

    ``funcoes`` pode ser ``{funcao: nome(s)}`` (string, lista ou id) e
    ``escalas_existentes`` a lista de ``database.listar_escalas()``.
    """
    data = _parse_data_historico(data_missa)
    if data is None or not isinstance(funcoes, Mapping):
        return []
    nomes_selecionados: dict[str, str] = {}
    for valor in funcoes.values():
        for nome in _dividir_nomes(valor):
            nomes_selecionados.setdefault(nome.casefold(), nome)
    if not nomes_selecionados:
        return []
    semana_ref = _semana_domingo(data)
    ignorar = None
    try:
        ignorar = int(ignorar_escala_id) if ignorar_escala_id is not None else None
    except (TypeError, ValueError):
        ignorar = None
    avisos: list[str] = []
    for escala in escalas_existentes:
        if not isinstance(escala, Mapping):
            continue
        try:
            eid = int(escala.get("id")) if escala.get("id") is not None else None
        except (TypeError, ValueError):
            eid = None
        if ignorar is not None and eid == ignorar:
            continue
        outra_data = _parse_data_historico(escala.get("data_missa"))
        if outra_data is None:
            continue
        mapa_funcoes = escala.get("funcoes")
        if mapa_funcoes is None:
            mapa_funcoes = escala.get("funcoes_json")
        if isinstance(mapa_funcoes, str):
            import json

            try:
                mapa_funcoes = json.loads(mapa_funcoes) if mapa_funcoes.strip() else {}
            except json.JSONDecodeError:
                mapa_funcoes = {}
        if not isinstance(mapa_funcoes, Mapping):
            continue
        nomes_escala: set[str] = set()
        for valor in mapa_funcoes.values():
            for nome in _dividir_nomes(valor):
                nomes_escala.add(nome.casefold())
        repetidos = [
            original
            for chave, original in nomes_selecionados.items()
            if chave in nomes_escala
        ]
        if not repetidos:
            continue
        capela_outra = _texto_limpo(escala.get("capela"))
        detalhe = f" ({capela_outra})" if capela_outra else ""
        if outra_data == data:
            for nome in repetidos:
                avisos.append(
                    f"{nome} já está escalado(a) em outra missa no mesmo dia "
                    f"({outra_data:%d/%m}){detalhe}."
                )
        elif abs((_semana_domingo(outra_data) - semana_ref).days) == 7:
            for nome in repetidos:
                avisos.append(
                    f"{nome} também está escalado(a) no fim de semana "
                    f"consecutivo ({outra_data:%d/%m}){detalhe}."
                )
    return list(dict.fromkeys(avisos))


def agrupar_ocorrencias_por_coroinha(
    registros: Iterable[Mapping[str, Any]],
    coroinhas: Iterable[Mapping[str, Any]],
    capela: str = "",
) -> list[dict[str, Any]]:
    """Junta, por coroinha, todas as datas/funções de uma escala mensal.

    Cada item retornado tem ``{"coroinha": dict, "ocorrencias": [...]}``, com
    as ocorrências ordenadas por data. Se a pessoa estiver em mais de uma
    função na mesma celebração, as funções ficam em uma única ocorrência.
    """
    cadastro: dict[str, Mapping[str, Any]] = {}
    for pessoa in coroinhas:
        nome = _texto_limpo(pessoa.get("nome"))
        if nome:
            cadastro[_sem_acento(nome)] = pessoa

    agrupado: dict[str, dict[str, Any]] = {}
    for registro in registros:
        data = _parse_data_historico(registro.get("data") or registro.get("data_missa"))
        if data is None:
            continue
        dia = _texto_limpo(registro.get("dia_semana"))
        horario = normalizar_horario(registro.get("horario"), estrito=False)
        observacoes = _texto_limpo(registro.get("observacoes"))
        funcoes = registro.get("funcoes") or {}
        if not isinstance(funcoes, Mapping):
            continue
        for funcao, valor in funcoes.items():
            for nome in _dividir_nomes(valor):
                chave = _sem_acento(nome)
                pessoa = cadastro.get(chave)
                if pessoa is None:
                    continue
                bucket = agrupado.setdefault(
                    chave,
                    {"coroinha": dict(pessoa), "ocorrencias": []},
                )
                # Duas celebrações no mesmo dia em horários diferentes ficam
                # em ocorrências separadas (o aviso mostra as duas).
                ocorrencia = next(
                    (
                        o
                        for o in bucket["ocorrencias"]
                        if o["data"] == data and o["horario"] == horario
                    ),
                    None,
                )
                if ocorrencia is None:
                    ocorrencia = {
                        "data": data,
                        "dia_semana": dia,
                        "funcoes": [],
                        "horario": horario,
                        "observacoes": observacoes,
                        "capela": _texto_limpo(capela) or _texto_limpo(registro.get("capela")),
                    }
                    bucket["ocorrencias"].append(ocorrencia)
                else:
                    if not ocorrencia["observacoes"] and observacoes:
                        ocorrencia["observacoes"] = observacoes
                if funcao not in ocorrencia["funcoes"]:
                    ocorrencia["funcoes"].append(str(funcao))
    resultado = list(agrupado.values())
    for item in resultado:
        item["ocorrencias"].sort(
            key=lambda o: (o["data"], o.get("horario") or "")
        )
    resultado.sort(key=lambda item: str(item["coroinha"].get("nome") or "").casefold())
    return resultado


# ---------------------------------------------------------------------------
# Calendário .ics (lembretes para Google Agenda / Apple Calendário)
# ---------------------------------------------------------------------------

def _escapar_ics(texto: Any) -> str:
    bruto = str(texto or "").replace("\r\n", "\n").replace("\r", "\n")
    return (
        bruto.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _dobrar_ics(linha: str, limite: int = 75) -> list[str]:
    """Dobra uma linha do ICS em até 75 octetos UTF-8, sem quebrar caracteres."""
    partes: list[str] = []
    atual = ""
    tamanho = 0
    for caractere in linha:
        custo = len(caractere.encode("utf-8"))
        if atual and tamanho + custo > limite:
            partes.append(atual)
            atual = " " + caractere
            tamanho = 1 + custo
        else:
            atual += caractere
            tamanho += custo
    partes.append(atual)
    return partes


def _carregar_identificacao_evento(escala: Mapping[str, Any], data: date, horario: str) -> str:
    # Escalas salvas usam o ID como UID estável: editar horário/capela não
    # duplica o evento ao reimportar o calendário.
    eid = escala.get("id")
    if eid is not None and str(eid).strip():
        return f"escala-{str(eid).strip()}@pastoral-coroinhas"
    base = "|".join(
        [
            data.isoformat(),
            horario,
            _texto_limpo(escala.get("capela")),
            _texto_limpo(escala.get("dia_semana")),
        ]
    )
    assinatura = hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]
    return f"escala-{data:%Y%m%d}-{assinatura}@pastoral-coroinhas"


def _descricao_evento_ics(escala: Mapping[str, Any]) -> str:
    linhas: list[str] = []
    data_fmt, dia_sug = _interpretar_data_ics(
        escala.get("data_missa") or escala.get("data")
    )
    dia = _texto_limpo(escala.get("dia_semana")) or (dia_sug or "")
    horario = normalizar_horario(escala.get("horario"), estrito=False)
    data_txt = " ".join(p for p in (data_fmt, f"- {dia}" if dia else "", f"• {horario}" if horario else "") if p)
    if data_txt:
        linhas.append(f"Data: {data_txt}")
    responsaveis = escala.get("responsaveis")
    if isinstance(responsaveis, (list, tuple, set)):
        responsaveis = " / ".join(str(r).strip() for r in responsaveis if str(r).strip())
    responsaveis_txt = _texto_limpo(responsaveis)
    if responsaveis_txt:
        linhas.append(f"Responsáveis: {responsaveis_txt}")
    funcoes = escala.get("funcoes")
    if funcoes is None:
        funcoes = escala.get("funcoes_json")
    if isinstance(funcoes, str):
        import json

        try:
            funcoes = json.loads(funcoes) if funcoes.strip() else {}
        except json.JSONDecodeError:
            funcoes = {}
    if isinstance(funcoes, Mapping):
        for funcao, valor in funcoes.items():
            nomes = _dividir_nomes(valor)
            if nomes:
                linhas.append(f"{funcao}: {' / '.join(nomes)}")
    observacoes = _texto_limpo(escala.get("observacoes"))
    if observacoes:
        linhas.append(f"Observações: {observacoes}")
    return "\n".join(linhas)


def _interpretar_data_ics(valor: Any) -> tuple[str, str | None]:
    if isinstance(valor, datetime):
        data = valor.date()
    elif isinstance(valor, date):
        data = valor
    else:
        texto = _texto_limpo(valor)
        data = None
        for formato, recorte in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
            try:
                data = datetime.strptime(texto[:recorte], formato).date()
                break
            except ValueError:
                continue
        if data is None:
            return texto, None
    dias = (
        "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
        "Sexta-feira", "Sábado", "Domingo",
    )
    return data.strftime("%d/%m"), dias[data.weekday()]


def gerar_ics_escalas(
    escalas: Iterable[Mapping[str, Any]],
    *,
    nome_calendario: str = "Escala dos Coroinhas",
    agora: datetime | None = None,
) -> bytes:
    """Gera um arquivo ``.ics`` com lembretes para uma ou várias escalas.

    Escalas com horário viram eventos de 1h30 com alarme 1 hora antes; escalas
    sem horário viram eventos de dia inteiro com alarme na véspera às 09:00
    (no fuso de Brasília). As linhas são dobradas em 75 octetos e os textos
    são escapados conforme a RFC 5545.
    """
    lista = [dict(item) for item in escalas if isinstance(item, Mapping)]
    eventos: list[list[str]] = []
    for escala in lista:
        data = _parse_data_historico(escala.get("data_missa") or escala.get("data"))
        if data is None:
            continue
        horario = normalizar_horario(escala.get("horario"), estrito=False)
        if not re.fullmatch(r"\d{2}:\d{2}", horario):
            horario = ""
        capela = _texto_limpo(escala.get("capela"))
        resumo = "Escala dos Coroinhas"
        if capela:
            resumo += f" - {capela}"
        if eh_escala_solene(escala):
            resumo += " (Missa Solene)"
        descricao = _descricao_evento_ics(escala)
        evento: list[str] = [
            "BEGIN:VEVENT",
            f"UID:{_carregar_identificacao_evento(escala, data, horario)}",
        ]
        if horario:
            hora_int = int(horario[:2])
            minuto_int = int(horario[3:])
            inicio_dt = datetime(
                data.year, data.month, data.day, hora_int, minuto_int
            )
            fim_dt = inicio_dt + timedelta(hours=1, minutes=30)
            evento.append(
                f"DTSTART;TZID={FUSO_ICS}:{inicio_dt:%Y%m%dT%H%M%S}"
            )
            evento.append(f"DTEND;TZID={FUSO_ICS}:{fim_dt:%Y%m%dT%H%M%S}")
            gatilho = "-PT1H"
        else:
            proximo = data + timedelta(days=1)
            evento.append(f"DTSTART;VALUE=DATE:{data:%Y%m%d}")
            evento.append(f"DTEND;VALUE=DATE:{proximo:%Y%m%d}")
            gatilho = "-PT15H"
        evento.extend(
            [
                f"SUMMARY:{_escapar_ics(resumo)}",
            ]
        )
        if capela:
            evento.append(f"LOCATION:{_escapar_ics(capela)}")
        if descricao:
            evento.append(f"DESCRIPTION:{_escapar_ics(descricao)}")
        evento.extend(
            [
                "CATEGORIES:Pastoral dos Coroinhas",
                "STATUS:CONFIRMED",
                "TRANSP:OPAQUE",
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_escapar_ics('Lembrete: ' + resumo)}",
                f"TRIGGER:{gatilho}",
                "END:VALARM",
                "END:VEVENT",
            ]
        )
        eventos.append(evento)

    if not eventos:
        raise ValueError("Nenhuma escala válida para gerar o calendário (.ics).")
    instante = agora or datetime.now(timezone.utc)
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    timestamp = instante.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    linhas: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Pastoral dos Coroinhas//Escala//PT-BR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escapar_ics(nome_calendario)}",
        "BEGIN:VTIMEZONE",
        f"TZID:{FUSO_ICS}",
        "BEGIN:STANDARD",
        "DTSTART:19700101T000000",
        "TZOFFSETFROM:-0300",
        "TZOFFSETTO:-0300",
        "TZNAME:BRT",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]
    for evento in eventos:
        linhas.extend(evento)
    linhas.append("END:VCALENDAR")
    dobradas: list[str] = []
    for linha in linhas:
        dobradas.extend(_dobrar_ics(linha))
    return ("\r\n".join(dobradas) + "\r\n").encode("utf-8")


def gerar_ics_escala(escala: Mapping[str, Any], **kwargs: Any) -> bytes:
    """Gera o ``.ics`` de uma única escala."""
    return gerar_ics_escalas([escala], **kwargs)


def gerar_ics_mensal(escalas: Iterable[Mapping[str, Any]], **kwargs: Any) -> bytes:
    """Gera o ``.ics`` consolidado das escalas do mês."""
    return gerar_ics_escalas(escalas, **kwargs)


def nome_arquivo_ics_escala(data_missa: Any, capela: Any = "") -> str:
    """Nome de arquivo seguro para o lembrete de uma missa."""
    data = _parse_data_historico(data_missa)
    prefixo = data.strftime("%Y-%m-%d") if data else "escala"
    base = re.sub(r"[^a-z0-9]+", "_", _sem_acento(capela or "missa")).strip("_")
    return f"lembrete_{prefixo}_{base[:32] or 'missa'}.ics"


def nome_arquivo_ics_mensal(ano: Any, mes: Any, capela: Any = "") -> str:
    """Nome de arquivo seguro para o calendário mensal."""
    try:
        ano_int, mes_int = int(ano), int(mes)
    except (TypeError, ValueError):
        hoje = date.today()
        ano_int, mes_int = hoje.year, hoje.month
    base = re.sub(r"[^a-z0-9]+", "_", _sem_acento(capela or "pastoral")).strip("_")
    return f"escala_mensal_{ano_int}_{mes_int:02d}_{base[:36] or 'pastoral'}.ics"
