# -*- coding: utf-8 -*-
"""Backend Supabase (PostgREST) para a Pastoral dos Coroinhas.

Usado automaticamente por ``database.py`` quando ``SUPABASE_URL`` e
``SUPABASE_KEY`` estão configurados em ``st.secrets`` ou no ambiente.
Usa apenas a biblioteca padrão (``urllib``) — nenhuma dependência extra.
"""

from __future__ import annotations

import hashlib
import json
import numbers
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib import error as urlerror
from urllib import parse as urlparse
from urllib import request as urlrequest

import conquistas
import database as db
import escala_utils as eu
import formacao_utils as fu

TIMEOUT_PADRAO = 20.0
_PREF_REPRESENTATION = "return=representation"
_PREF_MINIMAL = "return=minimal"
BUCKET_FOTOS = "fotos"


# ---------------------------------------------------------------------------
# Infraestrutura HTTP (PostgREST)
# ---------------------------------------------------------------------------

def _config() -> tuple[str, str]:
    cfg = db._config_supabase()
    if cfg is None:
        raise db.ErroBanco(
            "Supabase não configurado: defina SUPABASE_URL e SUPABASE_KEY em st.secrets."
        )
    return cfg


def _mensagem_erro(status: int | None, detalhe: str) -> str:
    detalhe = (detalhe or "").strip()
    detalhe_min = detalhe.lower()
    if status in (401, 403):
        base = (
            "O Supabase recusou a chave (SUPABASE_KEY inválida ou sem permissão "
            "para as tabelas)."
        )
    elif status == 404 or "PGRST205" in detalhe:
        base = (
            "Tabela não encontrada no Supabase. Execute o script "
            "supabase_schema.sql (ou, se o projeto já existia, rode também "
            "supabase_migration_v4.sql, supabase_migration_v5.sql e "
            "supabase_migration_v9.sql para criar as tabelas caixa_pastoral, "
            "reunioes, presencas_reunioes, quiz_tentativas, guia_progresso e "
            "portal_links) no SQL Editor do seu projeto Supabase."
        )
    elif (
        "PGRST204" in detalhe
        or "42703" in detalhe
        or ("column" in detalhe_min and "does not exist" in detalhe_min)
    ):
        base = (
            "Coluna não encontrada no Supabase. Execute os scripts "
            "supabase_migration_v2.sql, supabase_migration_v3.sql, "
            "supabase_migration_v4.sql, supabase_migration_v6.sql, "
            "supabase_migration_v7.sql, supabase_migration_v8.sql, "
            "supabase_migration_v9.sql, supabase_migration_v10.sql e "
            "supabase_migration_v11.sql (ou o supabase_schema.sql atualizado) "
            "no SQL Editor do seu "
            "projeto Supabase."
        )
    elif status:
        base = f"Erro ao acessar o Supabase (HTTP {status})."
    else:
        base = "Erro ao acessar o Supabase."
    if detalhe:
        base += f" Detalhes: {detalhe[:240]}"
    return base


def _requisitar(
    metodo: str,
    tabela: str,
    *,
    params: dict[str, str] | None = None,
    corpo: Any = None,
    prefer: str | None = None,
    timeout: float = TIMEOUT_PADRAO,
) -> Any:
    """Executa uma chamada ao PostgREST do Supabase e devolve o JSON (ou None)."""
    url_base, chave = _config()
    url = f"{url_base}/rest/v1/{tabela}"
    if params:
        url += "?" + urlparse.urlencode(params)
    headers = {
        "apikey": chave,
        "Authorization": f"Bearer {chave}",
        "Accept": "application/json",
    }
    dados = None
    if corpo is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
        dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
    if prefer:
        headers["Prefer"] = prefer
    requisicao = urlrequest.Request(url, data=dados, headers=headers, method=metodo)
    try:
        with urlrequest.urlopen(requisicao, timeout=timeout) as resposta:
            texto = resposta.read().decode("utf-8")
    except urlerror.HTTPError as exc:
        try:
            detalhe = exc.read().decode("utf-8", "replace")
        except Exception:
            detalhe = ""
        raise db.ErroBanco(_mensagem_erro(exc.code, detalhe)) from exc
    except (urlerror.URLError, TimeoutError, OSError) as exc:
        motivo = getattr(exc, "reason", exc)
        raise db.ErroBanco(f"Não foi possível conectar ao Supabase: {motivo}") from exc
    if not texto.strip():
        return None
    try:
        return json.loads(texto)
    except json.JSONDecodeError as exc:
        raise db.ErroBanco("Resposta inesperada do Supabase (o conteúdo não era JSON).") from exc


def _erro_coluna_ausente(exc: Exception) -> bool:
    """``True`` quando o erro do PostgREST indica coluna inexistente."""
    texto = str(exc)
    return (
        "Coluna não encontrada" in texto
        or "PGRST204" in texto
        or "42703" in texto
        or ("column" in texto.lower() and "does not exist" in texto.lower())
    )


def _campo_coluna_ausente(exc: Exception, campos: Any) -> str | None:
    """Extrai da mensagem de erro qual coluna (entre ``campos``) não existe."""
    candidatos = {str(campo).strip().lower() for campo in campos}
    if not candidatos:
        return None
    texto = str(exc)
    padroes = (
        r"Could not find the ['\"`]?([a-zA-Z_][a-zA-Z0-9_]*)['\"`]? column",
        r"column ['\"`]?([a-zA-Z_][a-zA-Z0-9_]*)['\"`]?",
        r"coluna ['\"`]?([a-zA-Z_][a-zA-Z0-9_]*)['\"`]?",
        r"['\"`]?([a-zA-Z_][a-zA-Z0-9_]*)['\"`]?\s+(?:column|coluna)\b",
    )
    for padrao in padroes:
        for achado in re.finditer(padrao, texto, re.IGNORECASE):
            nome = achado.group(1).lower()
            if nome in candidatos:
                return nome
    return None


def _patch_escala_com_fallback(
    escala_id: int,
    corpo: dict[str, Any],
    removiveis: tuple[str, ...] = (),
) -> None:
    """Aplica ``PATCH`` em ``escalas`` removendo só a coluna ausente do schema."""
    campos_permitidos = set(removiveis)
    enviado = dict(corpo)
    while True:
        try:
            _requisitar(
                "PATCH",
                "escalas",
                params={"id": f"eq.{escala_id}"},
                corpo=enviado,
                prefer=_PREF_MINIMAL,
            )
            return
        except db.ErroBanco as exc:
            if not _erro_coluna_ausente(exc) or not enviado:
                raise
            campo = _campo_coluna_ausente(exc, tuple(enviado))
            if campo is None or campo not in campos_permitidos:
                raise
            enviado.pop(campo, None)


def _erro_tabela_ausente(exc: Exception) -> bool:
    """``True`` quando o erro do PostgREST indica tabela inexistente."""
    texto = str(exc).lower()
    return (
        "tabela não encontrada" in texto
        or "pgrst205" in texto
        or "could not find the table" in texto
        or ("does not exist" in texto and "relation" in texto)
    )


def _atualizar_chamada_realizada(
    escala_id: int, realizada: bool = True, ignorar_coluna_ausente: bool = True
) -> bool:
    """Grava o carimbo ``chamada_realizada`` da escala no Supabase.

    Por padrão ignora o erro de coluna ausente (projeto ainda sem a migração
    v8), para que a chamada de presença continue funcionando. A ação explícita
    ``definir_chamada_realizada`` usa ``ignorar_coluna_ausente=False`` e
    propaga a orientação de migração.
    """
    flag = 1 if realizada else 0
    try:
        _requisitar(
            "PATCH",
            "escalas",
            params={"id": f"eq.{int(escala_id)}"},
            corpo={"chamada_realizada": flag},
            prefer=_PREF_MINIMAL,
        )
    except db.ErroBanco as exc:
        if ignorar_coluna_ausente and _erro_coluna_ausente(exc):
            return False
        raise
    return True


# ---------------------------------------------------------------------------
# Inicialização
# ---------------------------------------------------------------------------

def verificar_conexao() -> None:
    """Valida credenciais e existência das tabelas (chamado por ``init_db``)."""
    for tabela in (
        "coroinhas",
        "escalas",
        "participacoes",
        "caixa_pastoral",
        "reunioes",
        "presencas_reunioes",
    ):
        _requisitar("GET", tabela, params={"select": "id", "limit": "1"})
    # Tabelas da migração v9: se o projeto ainda não rodou o script, o app
    # continua abrindo normalmente e as funções novas orientam a migração.
    for tabela in (
        "quiz_tentativas",
        "guia_progresso",
        "portal_links",
        "caixa_historico",
        "campanhas",
        "estoque_vestes",
        "movimentacoes_vestes",
    ):
        try:
            _requisitar("GET", tabela, params={"select": "id", "limit": "1"})
        except db.ErroBanco as exc:
            if not _erro_tabela_ausente(exc):
                raise


# ---------------------------------------------------------------------------
# Coroinhas
# ---------------------------------------------------------------------------

def _normalizar_coroinha(linha: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(linha["id"]),
        "nome": linha.get("nome"),
        "data_nascimento": linha.get("data_nascimento"),
        "data_ingresso": db._data_ingresso_segura(linha.get("data_ingresso")),
        "nome_pai": linha.get("nome_pai"),
        "nome_mae": linha.get("nome_mae"),
        "telefone_pais": linha.get("telefone_pais"),
        "foto_path": linha.get("foto_path"),
        "ativo": int(linha.get("ativo") or 0),
        "nivel_experiencia": db._nivel_experiencia_seguro(
            linha.get("nivel_experiencia")
        ),
        "restricoes_dias": linha.get("restricoes_dias"),
        "indisponivel_ate": linha.get("indisponivel_ate"),
        "pontos_quiz": int(linha.get("pontos_quiz") or 0),
        "tamanho_tunica": db._tamanho_tunica_seguro(linha.get("tamanho_tunica")),
        "tamanho_sobrepeliz": db._tamanho_sobrepeliz_seguro(
            linha.get("tamanho_sobrepeliz")
        ),
        "cargo": db._cargo_seguro(linha.get("cargo")),
    }


def adicionar_coroinha(
    nome: str,
    data_nascimento: Any = None,
    nome_pai: str | None = None,
    nome_mae: str | None = None,
    telefone_pais: str | None = None,
    foto_path: str | None = None,
    ativo: int | bool = 1,
    nivel_experiencia: str | None = db.NIVEL_EXPERIENCIA_PADRAO,
    restricoes_dias: str | None = None,
    indisponivel_ate: Any = None,
    tamanho_tunica: str | None = db.TAMANHO_TUNICA_PADRAO,
    data_ingresso: Any = None,
    cargo: str | None = db.CARGO_PADRAO,
    tamanho_sobrepeliz: str | None = db.TAMANHO_TUNICA_PADRAO,
) -> int:
    nome_limpo = db._limpar_texto(nome)
    if not nome_limpo:
        raise ValueError("O nome do coroinha é obrigatório.")
    chave_nome = db._chave_nome_coroinha(nome_limpo)
    existentes = _requisitar(
        "GET", "coroinhas", params={"select": "id,nome"}
    ) or []
    for coroinha in existentes:
        if db._chave_nome_coroinha(coroinha.get("nome")) == chave_nome:
            raise db._erro_nome_coroinha_duplicado(coroinha.get("nome"))
    registro = {
        "nome": nome_limpo,
        "data_nascimento": db._normalizar_data(data_nascimento),
        "data_ingresso": db._normalizar_data_ingresso(data_ingresso),
        "nome_pai": db._limpar_texto(nome_pai),
        "nome_mae": db._limpar_texto(nome_mae),
        "telefone_pais": db._normalizar_telefone(telefone_pais),
        "foto_path": db._limpar_texto(foto_path),
        "ativo": 1 if ativo else 0,
        "nivel_experiencia": db._normalizar_nivel_experiencia(nivel_experiencia),
        "restricoes_dias": db._limpar_texto(restricoes_dias),
        "indisponivel_ate": db._normalizar_data(indisponivel_ate),
        "pontos_quiz": 0,
        "tamanho_tunica": db._normalizar_tamanho_tunica(tamanho_tunica),
        "tamanho_sobrepeliz": db._normalizar_tamanho_sobrepeliz(tamanho_sobrepeliz),
        "cargo": db._normalizar_cargo(cargo),
    }
    criado = _requisitar("POST", "coroinhas", corpo=registro, prefer=_PREF_REPRESENTATION)
    if not criado:
        raise db.ErroBanco("O Supabase não retornou o coroinha cadastrado.")
    return int(criado[0]["id"])


def listar_coroinhas(somente_ativos: bool = False) -> list[dict[str, Any]]:
    params = {
        "select": (
            "id,nome,data_nascimento,data_ingresso,nome_pai,nome_mae,"
            "telefone_pais,foto_path,ativo,nivel_experiencia,restricoes_dias,"
            "indisponivel_ate,pontos_quiz,tamanho_tunica,tamanho_sobrepeliz,cargo"
        )
    }
    if somente_ativos:
        params["ativo"] = "eq.1"
    linhas = _requisitar("GET", "coroinhas", params=params) or []
    itens = [_normalizar_coroinha(linha) for linha in linhas]
    itens.sort(key=lambda c: (str(c["nome"] or "").casefold(), c["id"]))
    return itens


def atualizar_status_coroinha(coroinha_id: int, ativo: int | bool) -> bool:
    cid = db._para_int(coroinha_id, "coroinha_id")
    resposta = _requisitar(
        "PATCH",
        "coroinhas",
        params={"id": f"eq.{cid}", "select": "id"},
        corpo={"ativo": 1 if ativo else 0},
        prefer=_PREF_REPRESENTATION,
    )
    return bool(resposta)


def atualizar_coroinha(
    coroinha_id: int,
    nome: Any = db._NAO_INFORMADO,
    data_nascimento: Any = db._NAO_INFORMADO,
    nome_pai: Any = db._NAO_INFORMADO,
    nome_mae: Any = db._NAO_INFORMADO,
    telefone_pais: Any = db._NAO_INFORMADO,
    foto_path: Any = db._NAO_INFORMADO,
    nivel_experiencia: Any = db._NAO_INFORMADO,
    restricoes_dias: Any = db._NAO_INFORMADO,
    indisponivel_ate: Any = db._NAO_INFORMADO,
    tamanho_tunica: Any = db._NAO_INFORMADO,
    data_ingresso: Any = db._NAO_INFORMADO,
    cargo: Any = db._NAO_INFORMADO,
    tamanho_sobrepeliz: Any = db._NAO_INFORMADO,
) -> bool:
    cid = db._para_int(coroinha_id, "coroinha_id")
    alteracoes: dict[str, Any] = {}
    atual: dict[str, Any] | None = None

    def _registro_atual() -> dict[str, Any] | None:
        linhas = _requisitar(
            "GET",
            "coroinhas",
            params={"id": f"eq.{cid}", "select": "id,nome,telefone_pais"},
        ) or []
        return linhas[0] if linhas else None

    if nome is not db._NAO_INFORMADO:
        nome_limpo = db._limpar_texto(nome)
        if not nome_limpo:
            raise ValueError("O nome do coroinha é obrigatório.")
        alteracoes["nome"] = nome_limpo
    if data_nascimento is not db._NAO_INFORMADO:
        alteracoes["data_nascimento"] = db._normalizar_data(data_nascimento)
    if nome_pai is not db._NAO_INFORMADO:
        alteracoes["nome_pai"] = db._limpar_texto(nome_pai)
    if nome_mae is not db._NAO_INFORMADO:
        alteracoes["nome_mae"] = db._limpar_texto(nome_mae)
    if telefone_pais is not db._NAO_INFORMADO:
        try:
            alteracoes["telefone_pais"] = db._normalizar_telefone(telefone_pais)
        except ValueError:
            atual = _registro_atual()
            if atual is not None and str(telefone_pais or "").strip() == str(
                atual.get("telefone_pais") or ""
            ).strip():
                # Dados legados: mantém o telefone antigo sem alteração.
                pass
            else:
                raise
    if foto_path is not db._NAO_INFORMADO:
        alteracoes["foto_path"] = db._limpar_texto(foto_path)
    if nivel_experiencia is not db._NAO_INFORMADO:
        alteracoes["nivel_experiencia"] = db._normalizar_nivel_experiencia(
            nivel_experiencia
        )
    if restricoes_dias is not db._NAO_INFORMADO:
        alteracoes["restricoes_dias"] = db._limpar_texto(restricoes_dias)
    if indisponivel_ate is not db._NAO_INFORMADO:
        alteracoes["indisponivel_ate"] = db._normalizar_data(indisponivel_ate)
    if tamanho_tunica is not db._NAO_INFORMADO:
        alteracoes["tamanho_tunica"] = db._normalizar_tamanho_tunica(tamanho_tunica)
    if data_ingresso is not db._NAO_INFORMADO:
        alteracoes["data_ingresso"] = db._normalizar_data_ingresso(data_ingresso)
    if cargo is not db._NAO_INFORMADO:
        alteracoes["cargo"] = db._normalizar_cargo(cargo)
    if tamanho_sobrepeliz is not db._NAO_INFORMADO:
        alteracoes["tamanho_sobrepeliz"] = db._normalizar_tamanho_sobrepeliz(
            tamanho_sobrepeliz
        )
    if not alteracoes:
        return False
    if "nome" in alteracoes:
        if atual is None:
            atual = _registro_atual()
        mudou_nome = atual is None or (
            db._chave_nome_coroinha(alteracoes["nome"])
            != db._chave_nome_coroinha(atual.get("nome"))
        )
        if mudou_nome:
            chave = db._chave_nome_coroinha(alteracoes["nome"])
            existentes = _requisitar(
                "GET", "coroinhas", params={"select": "id,nome"}
            ) or []
            for coroinha in existentes:
                if int(coroinha.get("id") or 0) == cid:
                    continue
                if db._chave_nome_coroinha(coroinha.get("nome")) == chave:
                    raise db._erro_nome_coroinha_duplicado(coroinha.get("nome"))
    resposta = _requisitar(
        "PATCH",
        "coroinhas",
        params={"id": f"eq.{cid}", "select": "id"},
        corpo=alteracoes,
        prefer=_PREF_REPRESENTATION,
    )
    return bool(resposta)


def excluir_coroinha(coroinha_id: int) -> bool:
    """Remove um coroinha sem histórico no Supabase. ``True`` se existia.

    Bloqueia com ``ValueError`` quando há participações em escalas/chamadas
    (como escalado ou como substituto) ou presenças em reuniões.
    """
    cid = db._para_int(coroinha_id, "coroinha_id")
    existentes = _requisitar(
        "GET", "coroinhas", params={"id": f"eq.{cid}", "select": "id"}
    ) or []
    if not existentes:
        return False
    tem_escala = _requisitar(
        "GET",
        "participacoes",
        params={"coroinha_id": f"eq.{cid}", "select": "id", "limit": "1"},
    ) or []
    if not tem_escala:
        try:
            tem_escala = _requisitar(
                "GET",
                "participacoes",
                params={
                    "substituto_de_id": f"eq.{cid}",
                    "select": "id",
                    "limit": "1",
                },
            ) or []
        except db.ErroBanco as exc:
            if not _erro_coluna_ausente(exc):
                raise
            tem_escala = []
    tem_reuniao = _requisitar(
        "GET",
        "presencas_reunioes",
        params={"coroinha_id": f"eq.{cid}", "select": "id", "limit": "1"},
    ) or []
    if tem_escala or tem_reuniao:
        raise ValueError(db._MSG_EXCLUSAO_COM_HISTORICO)
    for tabela in ("quiz_tentativas", "guia_progresso", "portal_links"):
        try:
            _requisitar(
                "DELETE",
                tabela,
                params={"coroinha_id": f"eq.{cid}"},
                prefer=_PREF_MINIMAL,
            )
        except db.ErroBanco as exc:
            if not _erro_tabela_ausente(exc):
                raise
    _requisitar(
        "DELETE",
        "coroinhas",
        params={"id": f"eq.{cid}"},
        prefer=_PREF_MINIMAL,
    )
    return True


def adicionar_pontos_quiz(coroinha_id: int, pontos: int) -> int:
    """Soma ``pontos`` ao placar do quiz no Supabase e devolve o total novo."""
    cid = db._para_int(coroinha_id, "coroinha_id")
    if isinstance(pontos, bool):
        raise ValueError(f"Pontuação do quiz inválida: {pontos!r}.")
    try:
        pontos_int = int(pontos)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Pontuação do quiz inválida: {pontos!r}.") from exc
    if pontos_int < 0:
        raise ValueError("A pontuação do quiz não pode ser negativa.")
    linhas = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"eq.{cid}", "select": "id,pontos_quiz"},
    ) or []
    if not linhas:
        raise ValueError(f"Coroinha com id {cid} não encontrado.")
    novo_total = int(linhas[0].get("pontos_quiz") or 0) + pontos_int
    _requisitar(
        "PATCH",
        "coroinhas",
        params={"id": f"eq.{cid}", "select": "id"},
        corpo={"pontos_quiz": novo_total},
        prefer=_PREF_REPRESENTATION,
    )
    return novo_total


# ---------------------------------------------------------------------------
# Quiz: histórico de tentativas, limite diário e estatísticas
# ---------------------------------------------------------------------------

def registrar_tentativa_quiz(
    coroinha_id: int,
    nivel: str,
    acertos: int,
    total: int,
    *,
    vale_pontos: bool = True,
    erros: list[int] | None = None,
    data_hora_iso: str,
    data_iso: str,
) -> dict[str, Any]:
    """Registra a tentativa, aplica o limite diário e soma pontos no Supabase.

    O PATCH do placar usa comparação-e-troca (``pontos_quiz=eq.<atual>``) e
    repete a leitura se outra sessão alterou o saldo no meio do caminho. Se a
    gravação da tentativa falhar depois do PATCH, o placar é revertido em
    melhor esforço para não deixar pontos órfãos.
    """
    cid = db._para_int(coroinha_id, "coroinha_id")
    acertos_int, total_int = db._validar_tentativa_quiz(acertos, total)
    erros_lista = db._normalizar_erros_quiz(erros)
    vale_bool = db._para_bool_banco(vale_pontos)
    if not str(data_iso or "").strip() or not str(data_hora_iso or "").strip():
        raise ValueError("Data/hora da tentativa do quiz é obrigatória.")

    for _tentativa_cas in range(5):
        linhas = _requisitar(
            "GET",
            "coroinhas",
            params={"id": f"eq.{cid}", "select": "id,pontos_quiz"},
        ) or []
        if not linhas:
            raise ValueError(f"Coroinha com id {cid} não encontrado.")
        pontos_atuais = int(linhas[0].get("pontos_quiz") or 0)
        tentativas_hoje = _requisitar(
            "GET",
            "quiz_tentativas",
            params={
                "coroinha_id": f"eq.{cid}",
                "data_iso": f"eq.{data_iso}",
                "select": "pontos_creditados",
            },
        ) or []
        pontos_ja_hoje = sum(
            int(t.get("pontos_creditados") or 0) for t in tentativas_hoje
        )
        pontos_creditados = fu.calcular_pontos_rodada(
            acertos_int,
            pontos_ja_hoje,
            vale_pontos=vale_bool,
            limite=fu.LIMITE_PONTOS_DIA,
        )
        total_pontos = pontos_atuais + pontos_creditados
        placar_atualizado = False
        if pontos_creditados:
            atualizadas = _requisitar(
                "PATCH",
                "coroinhas",
                params={
                    "id": f"eq.{cid}",
                    "pontos_quiz": f"eq.{pontos_atuais}",
                    "select": "id",
                },
                corpo={"pontos_quiz": total_pontos},
                prefer=_PREF_REPRESENTATION,
            ) or []
            if not atualizadas:
                continue  # outra sessão alterou o placar: relê e recalcula
            placar_atualizado = True
        registro = {
            "coroinha_id": cid,
            "data_hora": data_hora_iso,
            "data_iso": data_iso,
            "nivel": nivel,
            "acertos": acertos_int,
            "total": total_int,
            "vale_pontos": 1 if vale_bool else 0,
            "pontos_creditados": pontos_creditados,
            "erros_json": json.dumps(erros_lista),
        }
        try:
            criado = _requisitar(
                "POST",
                "quiz_tentativas",
                corpo=registro,
                prefer=_PREF_REPRESENTATION,
            )
            if not criado:
                raise db.ErroBanco("O Supabase não retornou a tentativa do quiz.")
        except Exception:
            if placar_atualizado:
                try:
                    _requisitar(
                        "PATCH",
                        "coroinhas",
                        params={
                            "id": f"eq.{cid}",
                            "pontos_quiz": f"eq.{total_pontos}",
                            "select": "id",
                        },
                        corpo={"pontos_quiz": pontos_atuais},
                        prefer=_PREF_MINIMAL,
                    )
                except Exception:
                    pass
            raise
        tentativa_id = int(criado[0].get("id") or 0)
        return {
            "id": tentativa_id,
            "coroinha_id": cid,
            "data_hora": data_hora_iso,
            "data_iso": data_iso,
            "nivel": nivel,
            "acertos": acertos_int,
            "total": total_int,
            "vale_pontos": vale_bool,
            "pontos_creditados": pontos_creditados,
            "total_pontos": total_pontos,
            "limite_diario": fu.LIMITE_PONTOS_DIA,
            "erros": erros_lista,
        }
    raise db.ErroBanco(
        "Não foi possível atualizar o placar do Quiz no Supabase: o cadastro "
        "foi alterado por outra sessão. Tente novamente."
    )


def listar_tentativas_quiz(
    coroinha_id: int | None = None,
) -> list[dict[str, Any]]:
    """Lista as tentativas do Quiz no Supabase em ordem cronológica."""
    params = {
        "select": (
            "id,coroinha_id,data_hora,data_iso,nivel,acertos,total,"
            "vale_pontos,pontos_creditados,erros_json"
        ),
        "order": "id.asc",
    }
    if coroinha_id is not None:
        params["coroinha_id"] = f"eq.{int(coroinha_id)}"
    linhas = _requisitar("GET", "quiz_tentativas", params=params) or []
    return [db._normalizar_tentativa_quiz(linha) for linha in linhas]


def pontos_quiz_hoje(coroinha_id: int, data_iso: str) -> int:
    """Total de pontos creditados no dia para o coroinha no Supabase."""
    cid = db._para_int(coroinha_id, "coroinha_id")
    linhas = _requisitar(
        "GET",
        "quiz_tentativas",
        params={
            "coroinha_id": f"eq.{cid}",
            "data_iso": f"eq.{data_iso}",
            "select": "pontos_creditados",
        },
    ) or []
    return sum(int(linha.get("pontos_creditados") or 0) for linha in linhas)


# ---------------------------------------------------------------------------
# Progresso de estudo do Guia de Formação
# ---------------------------------------------------------------------------

def obter_progresso_guia(coroinha_id: int = 0) -> dict[str, str]:
    cid = 0 if coroinha_id is None else int(coroinha_id)
    linhas = _requisitar(
        "GET",
        "guia_progresso",
        params={"coroinha_id": f"eq.{cid}", "select": "item_id,status"},
    ) or []
    return {
        str(linha.get("item_id")): str(linha.get("status"))
        for linha in linhas
        if str(linha.get("status")) in fu.STATUS_GUIA_VALIDOS
    }


def definir_progresso_guia(
    coroinha_id: int, item_id: str, status: str | None
) -> bool:
    cid = 0 if coroinha_id is None else int(coroinha_id)
    if cid > 0 and status is not None:
        linhas = _requisitar(
            "GET",
            "coroinhas",
            params={"id": f"eq.{cid}", "select": "id"},
        ) or []
        if not linhas:
            raise ValueError(f"Coroinha com id {cid} não encontrado.")
    existentes = _requisitar(
        "GET",
        "guia_progresso",
        params={
            "coroinha_id": f"eq.{cid}",
            "item_id": f"eq.{item_id}",
            "select": "id",
        },
    ) or []
    if status is None:
        if existentes:
            _requisitar(
                "DELETE",
                "guia_progresso",
                params={"id": f"eq.{int(existentes[0]['id'])}"},
                prefer=_PREF_MINIMAL,
            )
        return False
    agora = db._agora_pastoral().strftime("%Y-%m-%d %H:%M:%S")
    if existentes:
        _requisitar(
            "PATCH",
            "guia_progresso",
            params={"id": f"eq.{int(existentes[0]['id'])}"},
            corpo={"status": status, "atualizado_em": agora},
            prefer=_PREF_MINIMAL,
        )
    else:
        _requisitar(
            "POST",
            "guia_progresso",
            corpo={
                "coroinha_id": cid,
                "item_id": item_id,
                "status": status,
                "atualizado_em": agora,
            },
            prefer=_PREF_REPRESENTATION,
        )
    return True


# ---------------------------------------------------------------------------
# Portal Público do Coroinha: links com token aleatório/opaco
# ---------------------------------------------------------------------------

def obter_token_portal(coroinha_id: int) -> str | None:
    cid = db._para_int(coroinha_id, "coroinha_id")
    linhas = _requisitar(
        "GET",
        "portal_links",
        params={"coroinha_id": f"eq.{cid}", "select": "token"},
    ) or []
    if not linhas:
        return None
    token = db._token_portal_seguro(linhas[0].get("token"))
    return token or None


def _salvar_novo_token_portal(coroinha_id: int) -> str:
    token = ""
    for _ in range(10):
        candidato = db._novo_token_portal()
        colisao = _requisitar(
            "GET",
            "portal_links",
            params={"token": f"eq.{candidato}", "select": "id", "limit": "1"},
        ) or []
        if not colisao:
            token = candidato
            break
    if not token:
        raise db.ErroBanco("Não foi possível gerar um token único para o portal.")
    agora = db._agora_pastoral().strftime("%Y-%m-%d %H:%M:%S")
    existentes = _requisitar(
        "GET",
        "portal_links",
        params={"coroinha_id": f"eq.{coroinha_id}", "select": "id"},
    ) or []
    if existentes:
        _requisitar(
            "PATCH",
            "portal_links",
            params={"id": f"eq.{int(existentes[0]['id'])}"},
            corpo={"token": token, "criado_em": agora},
            prefer=_PREF_MINIMAL,
        )
    else:
        _requisitar(
            "POST",
            "portal_links",
            corpo={
                "coroinha_id": coroinha_id,
                "token": token,
                "criado_em": agora,
            },
            prefer=_PREF_REPRESENTATION,
        )
    return token


def garantir_token_portal(coroinha_id: int) -> str:
    cid = db._para_int(coroinha_id, "coroinha_id")
    linhas = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"eq.{cid}", "select": "id"},
    ) or []
    if not linhas:
        raise ValueError(f"Coroinha com id {cid} não encontrado.")
    token = obter_token_portal(cid)
    if token:
        return token
    return _salvar_novo_token_portal(cid)


def gerar_novo_token_portal(coroinha_id: int) -> str:
    cid = db._para_int(coroinha_id, "coroinha_id")
    linhas = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"eq.{cid}", "select": "id"},
    ) or []
    if not linhas:
        raise ValueError(f"Coroinha com id {cid} não encontrado.")
    return _salvar_novo_token_portal(cid)


def coroinha_por_token_portal(token: str) -> dict[str, Any] | None:
    token_limpo = db._token_portal_seguro(token)
    if not token_limpo:
        return None
    linhas = _requisitar(
        "GET",
        "portal_links",
        params={"token": f"eq.{token_limpo}", "select": "coroinha_id"},
    ) or []
    if not linhas:
        return None
    try:
        cid = int(linhas[0].get("coroinha_id") or 0)
    except (TypeError, ValueError):
        return None
    coroinhas = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"eq.{cid}"},
    ) or []
    if not coroinhas:
        return None
    return _normalizar_coroinha(coroinhas[0])


# ---------------------------------------------------------------------------
# Caixa pastoral (livro-caixa interno)
# ---------------------------------------------------------------------------

def _agora_iso_supabase() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _normalizar_movimento_supabase(linha: dict[str, Any]) -> dict[str, Any]:
    campanha = linha.get("campanha_id")
    if campanha in (None, ""):
        campanha_id = None
    else:
        try:
            campanha_id = int(campanha)
        except (TypeError, ValueError):
            campanha_id = None
    return {
        "id": int(linha["id"]),
        "data_movimento": linha.get("data_movimento"),
        "tipo": linha.get("tipo"),
        "descricao": linha.get("descricao"),
        "valor": float(linha.get("valor") or 0),
        "responsavel": linha.get("responsavel"),
        "categoria": str(linha.get("categoria") or "Geral"),
        "forma_pagamento": str(linha.get("forma_pagamento") or ""),
        "comprovante": str(linha.get("comprovante") or ""),
        "campanha_id": campanha_id,
        "criado_em": linha.get("criado_em"),
        "atualizado_em": linha.get("atualizado_em"),
    }


def _exigir_campanha_supabase(campanha_id: int | None) -> None:
    if campanha_id is None:
        return
    existentes = _requisitar(
        "GET",
        "campanhas",
        params={"id": f"eq.{int(campanha_id)}", "select": "id"},
    ) or []
    if not existentes:
        raise ValueError(f"Campanha não encontrada: id {campanha_id}.")


def _registrar_historico_caixa_supabase(
    movimento_id: int,
    acao: str,
    anteriores: dict[str, Any] | None,
    novos: dict[str, Any] | None,
) -> int | None:
    registro = {
        "movimento_id": int(movimento_id),
        "acao": acao,
        "data_hora": _agora_iso_supabase(),
        "dados_anteriores": (
            db._dados_caixa_para_historico(anteriores) if anteriores else None
        ),
        "dados_novos": db._dados_caixa_para_historico(novos) if novos else None,
    }
    criado = _requisitar(
        "POST", "caixa_historico", corpo=registro, prefer=_PREF_REPRESENTATION
    )
    if criado:
        try:
            return int(criado[0]["id"])
        except (KeyError, IndexError, TypeError, ValueError):
            return None
    return None


def adicionar_movimento_caixa(
    data_movimento: Any,
    tipo: str,
    descricao: str,
    valor: Any,
    responsavel: str | None = None,
    categoria: str | None = "Geral",
    forma_pagamento: str | None = "",
    comprovante: str | None = "",
    campanha_id: int | None = None,
) -> int:
    """Lança uma movimentação no caixa do Supabase e devolve o id gerado."""
    dados = db._validar_campos_caixa(
        data_movimento,
        tipo,
        descricao,
        valor,
        responsavel,
        categoria,
        forma_pagamento,
        comprovante,
        campanha_id,
    )
    _exigir_campanha_supabase(dados["campanha_id"])
    agora = _agora_iso_supabase()
    registro = {**dados, "criado_em": agora, "atualizado_em": agora}
    criado = _requisitar(
        "POST", "caixa_pastoral", corpo=registro, prefer=_PREF_REPRESENTATION
    )
    if not criado:
        raise db.ErroBanco("O Supabase não retornou o movimento do caixa.")
    novo_id = int(criado[0]["id"])
    try:
        _registrar_historico_caixa_supabase(
            novo_id, "criado", None, {**dados, "id": novo_id}
        )
    except Exception:
        # Desfaz o lançamento se não for possível gravar o histórico.
        _requisitar(
            "DELETE",
            "caixa_pastoral",
            params={"id": f"eq.{novo_id}"},
            prefer=_PREF_MINIMAL,
        )
        raise
    return novo_id


def listar_movimentos_caixa() -> list[dict[str, Any]]:
    """Lista as movimentações do caixa no Supabase (mais recentes primeiro)."""
    linhas = _requisitar(
        "GET",
        "caixa_pastoral",
        params={
            "select": (
                "id,data_movimento,tipo,descricao,valor,responsavel,categoria,"
                "forma_pagamento,comprovante,campanha_id,criado_em,atualizado_em"
            ),
            "order": "data_movimento.desc,id.desc",
        },
    ) or []
    itens = [_normalizar_movimento_supabase(linha) for linha in linhas]
    itens.sort(
        key=lambda m: (str(m.get("data_movimento") or ""), int(m["id"])),
        reverse=True,
    )
    return itens


def obter_movimento_caixa(movimento_id: int) -> dict[str, Any] | None:
    mid = db._para_int(movimento_id, "movimento_id")
    linhas = _requisitar(
        "GET",
        "caixa_pastoral",
        params={
            "id": f"eq.{mid}",
            "select": (
                "id,data_movimento,tipo,descricao,valor,responsavel,categoria,"
                "forma_pagamento,comprovante,campanha_id,criado_em,atualizado_em"
            ),
        },
    ) or []
    if not linhas:
        return None
    return _normalizar_movimento_supabase(linhas[0])


def atualizar_movimento_caixa(
    movimento_id: int,
    data_movimento: Any,
    tipo: Any,
    descricao: Any,
    valor: Any,
    responsavel: Any = db._NAO_INFORMADO,
    categoria: Any = db._NAO_INFORMADO,
    forma_pagamento: Any = db._NAO_INFORMADO,
    comprovante: Any = db._NAO_INFORMADO,
    campanha_id: Any = db._NAO_INFORMADO,
) -> bool:
    mid = db._para_int(movimento_id, "movimento_id")
    anterior = obter_movimento_caixa(mid)
    if anterior is None:
        return False
    responsavel, categoria, forma_pagamento, comprovante, campanha_id = (
        db._mesclar_campos_caixa_atuais(
            anterior,
            responsavel,
            categoria,
            forma_pagamento,
            comprovante,
            campanha_id,
        )
    )
    dados = db._validar_campos_caixa(
        data_movimento,
        tipo,
        descricao,
        valor,
        responsavel,
        categoria,
        forma_pagamento,
        comprovante,
        campanha_id,
    )
    _exigir_campanha_supabase(dados["campanha_id"])
    resposta = _requisitar(
        "PATCH",
        "caixa_pastoral",
        params={"id": f"eq.{mid}", "select": "id"},
        corpo={**dados, "atualizado_em": _agora_iso_supabase()},
        prefer=_PREF_REPRESENTATION,
    )
    if not resposta:
        return False
    try:
        _registrar_historico_caixa_supabase(
            mid, "editado", anterior, {**dados, "id": mid}
        )
    except Exception:
        # Desfaz a edição se não for possível gravar o histórico.
        restauracao = {
            campo: anterior.get(campo)
            for campo in (
                "data_movimento",
                "tipo",
                "descricao",
                "valor",
                "responsavel",
                "categoria",
                "forma_pagamento",
                "comprovante",
                "campanha_id",
                "atualizado_em",
            )
        }
        try:
            _requisitar(
                "PATCH",
                "caixa_pastoral",
                params={"id": f"eq.{mid}"},
                corpo=restauracao,
                prefer=_PREF_MINIMAL,
            )
        except Exception:
            pass
        raise
    return True


def excluir_movimento_caixa(movimento_id: int) -> bool:
    """Remove um lançamento do caixa no Supabase. ``True`` se ele existia."""
    mid = db._para_int(movimento_id, "movimento_id")
    anterior = obter_movimento_caixa(mid)
    if anterior is None:
        return False
    historico_id = _registrar_historico_caixa_supabase(
        mid, "excluido", anterior, None
    )
    try:
        _requisitar(
            "DELETE",
            "caixa_pastoral",
            params={"id": f"eq.{mid}"},
            prefer=_PREF_MINIMAL,
        )
    except Exception:
        # Remove o histórico se a exclusão do lançamento falhar.
        if historico_id is not None:
            try:
                _requisitar(
                    "DELETE",
                    "caixa_historico",
                    params={"id": f"eq.{historico_id}"},
                    prefer=_PREF_MINIMAL,
                )
            except Exception:
                pass
        raise
    return True


def listar_historico_caixa(
    movimento_id: int | None = None,
) -> list[dict[str, Any]]:
    params: dict[str, str] = {
        "select": (
            "id,movimento_id,acao,data_hora,dados_anteriores,dados_novos"
        ),
        "order": "id.desc",
    }
    filtro = None
    if movimento_id not in (None, ""):
        filtro = db._para_int(movimento_id, "movimento_id")
        params["movimento_id"] = f"eq.{filtro}"
    linhas = _requisitar("GET", "caixa_historico", params=params) or []
    itens: list[dict[str, Any]] = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        if item.get("movimento_id") is not None:
            item["movimento_id"] = int(item["movimento_id"])
        for campo in ("dados_anteriores", "dados_novos"):
            bruto = item.get(campo)
            if isinstance(bruto, str) and bruto.strip():
                try:
                    item[campo] = json.loads(bruto)
                except json.JSONDecodeError:
                    item[campo] = None
            elif bruto is None:
                item[campo] = None
        itens.append(item)
    return itens


# ---------------------------------------------------------------------------
# Campanhas / metas do caixa
# ---------------------------------------------------------------------------

def _normalizar_campanha_supabase(linha: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(linha["id"]),
        "nome": linha.get("nome"),
        "descricao": linha.get("descricao"),
        "meta": float(linha.get("meta") or 0),
        "data_inicio": linha.get("data_inicio"),
        "data_fim": linha.get("data_fim"),
        "ativo": int(linha.get("ativo") or 0),
        "criado_em": linha.get("criado_em"),
    }


def adicionar_campanha(
    nome: str,
    meta: Any,
    descricao: str | None = None,
    data_inicio: Any = None,
    data_fim: Any = None,
) -> int:
    dados = db._validar_campanha(nome, descricao, meta, data_inicio, data_fim)
    registro = {**dados, "ativo": 1, "criado_em": _agora_iso_supabase()}
    criado = _requisitar(
        "POST", "campanhas", corpo=registro, prefer=_PREF_REPRESENTATION
    )
    if not criado:
        raise db.ErroBanco("O Supabase não retornou a campanha cadastrada.")
    return int(criado[0]["id"])


def listar_campanhas(somente_ativas: bool = False) -> list[dict[str, Any]]:
    params = {
        "select": "id,nome,descricao,meta,data_inicio,data_fim,ativo,criado_em"
    }
    if somente_ativas:
        params["ativo"] = "eq.1"
    linhas = _requisitar("GET", "campanhas", params=params) or []
    itens = [_normalizar_campanha_supabase(linha) for linha in linhas]
    itens.sort(
        key=lambda c: (
            int(c.get("ativo") or 0),
            str(c.get("data_inicio") or ""),
            int(c["id"]),
        ),
        reverse=True,
    )
    return itens


def atualizar_campanha(
    campanha_id: int,
    nome: Any = db._NAO_INFORMADO,
    descricao: Any = db._NAO_INFORMADO,
    meta: Any = db._NAO_INFORMADO,
    data_inicio: Any = db._NAO_INFORMADO,
    data_fim: Any = db._NAO_INFORMADO,
    ativo: Any = db._NAO_INFORMADO,
) -> bool:
    cid = db._para_int(campanha_id, "campanha_id")
    existentes = _requisitar(
        "GET",
        "campanhas",
        params={
            "id": f"eq.{cid}",
            "select": "id,data_inicio,data_fim",
        },
    ) or []
    if not existentes:
        return False
    atual = existentes[0]
    alteracoes: dict[str, Any] = {}
    if nome is not db._NAO_INFORMADO:
        nome_limpo = db._limpar_texto(nome)
        if not nome_limpo:
            raise ValueError("O nome da campanha é obrigatório.")
        alteracoes["nome"] = nome_limpo
    if descricao is not db._NAO_INFORMADO:
        alteracoes["descricao"] = db._limpar_texto(descricao)
    if meta is not db._NAO_INFORMADO:
        alteracoes["meta"] = db._normalizar_meta_campanha(meta)
    if data_inicio is not db._NAO_INFORMADO:
        alteracoes["data_inicio"] = db._normalizar_data_campanha(data_inicio)
    if data_fim is not db._NAO_INFORMADO:
        alteracoes["data_fim"] = db._normalizar_data_campanha(data_fim)
    if ativo is not db._NAO_INFORMADO:
        alteracoes["ativo"] = 1 if ativo else 0
    if not alteracoes:
        return False
    inicio = alteracoes.get("data_inicio", atual.get("data_inicio"))
    fim = alteracoes.get("data_fim", atual.get("data_fim"))
    if inicio and fim and str(fim) < str(inicio):
        raise ValueError("A data final da campanha não pode ser anterior à inicial.")
    resposta = _requisitar(
        "PATCH",
        "campanhas",
        params={"id": f"eq.{cid}", "select": "id"},
        corpo=alteracoes,
        prefer=_PREF_REPRESENTATION,
    )
    return bool(resposta)


def excluir_campanha(campanha_id: int) -> bool:
    cid = db._para_int(campanha_id, "campanha_id")
    existentes = _requisitar(
        "GET", "campanhas", params={"id": f"eq.{cid}", "select": "id"}
    ) or []
    if not existentes:
        return False
    _requisitar(
        "PATCH",
        "caixa_pastoral",
        params={"campanha_id": f"eq.{cid}"},
        corpo={"campanha_id": None},
        prefer=_PREF_MINIMAL,
    )
    _requisitar(
        "DELETE",
        "campanhas",
        params={"id": f"eq.{cid}"},
        prefer=_PREF_MINIMAL,
    )
    return True


# ---------------------------------------------------------------------------
# Estoque de vestes e histórico de retirada/devolução
# ---------------------------------------------------------------------------

def listar_estoque_vestes() -> list[dict[str, Any]]:
    linhas = _requisitar(
        "GET",
        "estoque_vestes",
        params={"select": "id,tipo_veste,tamanho,quantidade,em_lavagem"},
    ) or []
    itens = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        item["quantidade"] = int(item.get("quantidade") or 0)
        item["em_lavagem"] = int(item.get("em_lavagem") or 0)
        itens.append(item)
    ordem_tipo = {tipo: i for i, tipo in enumerate(db.TIPOS_VESTE)}
    ordem_tam = {tam: i for i, tam in enumerate(db.TAMANHOS_ESTOQUE)}
    itens.sort(
        key=lambda i: (
            ordem_tipo.get(i.get("tipo_veste"), 99),
            ordem_tam.get(i.get("tamanho"), 99),
        )
    )
    return itens


def definir_estoque_veste(
    tipo_veste: str,
    tamanho: str,
    quantidade: Any,
    em_lavagem: Any = 0,
) -> int:
    tipo_norm = db._normalizar_tipo_veste(tipo_veste)
    tamanho_norm = db._normalizar_tamanho_estoque(tamanho)
    def _inteiro_nao_negativo(valor: Any, mensagem: str) -> int:
        if isinstance(valor, bool) or valor is None:
            raise ValueError(mensagem)
        try:
            numero = int(valor)
            if float(valor) != numero:
                raise ValueError(mensagem)
        except (TypeError, ValueError) as exc:
            raise ValueError(mensagem) from exc
        if numero < 0:
            raise ValueError("As quantidades de estoque não podem ser negativas.")
        return numero

    qtd = _inteiro_nao_negativo(quantidade, "Quantidade de estoque inválida.")
    lav = _inteiro_nao_negativo(em_lavagem, "Quantidade em lavagem inválida.")
    existentes = _requisitar(
        "GET",
        "estoque_vestes",
        params={
            "tipo_veste": f"eq.{tipo_norm}",
            "tamanho": f"eq.{tamanho_norm}",
            "select": "id",
        },
    ) or []
    if existentes:
        eid = int(existentes[0]["id"])
        _requisitar(
            "PATCH",
            "estoque_vestes",
            params={"id": f"eq.{eid}"},
            corpo={"quantidade": qtd, "em_lavagem": lav},
            prefer=_PREF_MINIMAL,
        )
        return eid
    criado = _requisitar(
        "POST",
        "estoque_vestes",
        corpo={
            "tipo_veste": tipo_norm,
            "tamanho": tamanho_norm,
            "quantidade": qtd,
            "em_lavagem": lav,
        },
        prefer=_PREF_REPRESENTATION,
    )
    if not criado:
        raise db.ErroBanco("O Supabase não retornou o estoque cadastrado.")
    return int(criado[0]["id"])


def registrar_movimentacao_veste(
    coroinha_id: int,
    tipo_veste: str,
    tamanho: str,
    acao: str,
    data_movimento: Any = None,
    estado_conservacao: str | None = "",
    observacoes: str | None = None,
) -> int:
    cid = db._para_int(coroinha_id, "coroinha_id")
    tipo_norm = db._normalizar_tipo_veste(tipo_veste)
    tamanho_norm = db._normalizar_tamanho_tunica(tamanho)
    acao_norm = db._normalizar_acao_veste(acao)
    estado_norm = db._normalizar_estado_conservacao(estado_conservacao)
    data_iso = db._normalizar_data_movimento(
        data_movimento if data_movimento not in (None, "") else date.today()
    )
    obs_limpa = db._limpar_texto(observacoes)
    coroinhas = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"eq.{cid}", "select": "id,nome"},
    ) or []
    if not coroinhas:
        raise ValueError(f"Coroinha com id {cid} não encontrado.")
    registro = {
        "coroinha_id": cid,
        "coroinha_nome": str(coroinhas[0].get("nome") or ""),
        "tipo_veste": tipo_norm,
        "tamanho": tamanho_norm,
        "acao": acao_norm,
        "data_movimento": data_iso,
        "estado_conservacao": estado_norm or None,
        "observacoes": obs_limpa,
        "criado_em": _agora_iso_supabase(),
    }
    criado = _requisitar(
        "POST",
        "movimentacoes_vestes",
        corpo=registro,
        prefer=_PREF_REPRESENTATION,
    )
    if not criado:
        raise db.ErroBanco("O Supabase não retornou a movimentação de veste.")
    return int(criado[0]["id"])


def listar_movimentacoes_vestes(
    coroinha_id: int | None = None,
) -> list[dict[str, Any]]:
    params = {
        "select": (
            "id,coroinha_id,coroinha_nome,tipo_veste,tamanho,acao,"
            "data_movimento,estado_conservacao,observacoes,criado_em"
        )
    }
    if coroinha_id not in (None, ""):
        cid = db._para_int(coroinha_id, "coroinha_id")
        params["coroinha_id"] = f"eq.{cid}"
    linhas = _requisitar("GET", "movimentacoes_vestes", params=params) or []
    nomes_resolvidos: dict[int, str] = {}
    itens: list[dict[str, Any]] = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        cid = item.get("coroinha_id")
        if cid is not None:
            item["coroinha_id"] = int(cid)
            if item["coroinha_id"] not in nomes_resolvidos:
                try:
                    nomes = _requisitar(
                        "GET",
                        "coroinhas",
                        params={
                            "id": f"eq.{item['coroinha_id']}",
                            "select": "nome",
                        },
                    ) or []
                except db.ErroBanco:
                    nomes = []
                nomes_resolvidos[item["coroinha_id"]] = (
                    str(nomes[0].get("nome") or "") if nomes else ""
                )
            item["nome"] = (
                nomes_resolvidos.get(item["coroinha_id"])
                or item.get("coroinha_nome")
                or "—"
            )
        else:
            item["nome"] = item.get("coroinha_nome") or "—"
        itens.append(item)
    itens.sort(
        key=lambda m: (str(m.get("data_movimento") or ""), int(m["id"])),
        reverse=True,
    )
    return itens


# ---------------------------------------------------------------------------
# Reuniões de formação e ensaios
# ---------------------------------------------------------------------------

def salvar_reuniao(
    data_reuniao: Any,
    tema: str,
    observacoes: str | None = None,
    presentes: list[int] | None = None,
) -> int:
    """Registra uma reunião/ensaio e as presenças no Supabase."""
    data_iso = db._normalizar_data_reuniao(data_reuniao)
    tema_limpo = db._limpar_texto(tema)
    if not tema_limpo:
        raise ValueError("O tema da reunião é obrigatório.")
    observacoes_limpa = db._limpar_texto(observacoes)
    ids_presentes: list[int] = []
    vistos: set[int] = set()
    for referencia in presentes or []:
        if isinstance(referencia, bool):
            raise ValueError(f"Referência de coroinha inválida: {referencia!r}")
        cid = db._para_int(referencia, "coroinha_id")
        if cid not in vistos:
            vistos.add(cid)
            ids_presentes.append(cid)

    if ids_presentes:
        filtro_ids = ",".join(str(i) for i in ids_presentes)
        pessoas = _requisitar(
            "GET",
            "coroinhas",
            params={"id": f"in.({filtro_ids})", "select": "id"},
        ) or []
        existentes = {int(p["id"]) for p in pessoas}
        for cid in ids_presentes:
            if cid not in existentes:
                raise ValueError(f"Coroinha com id {cid} não encontrado.")

    criada = _requisitar(
        "POST",
        "reunioes",
        corpo={
            "data_reuniao": data_iso,
            "tema": tema_limpo,
            "observacoes": observacoes_limpa,
        },
        prefer=_PREF_REPRESENTATION,
    )
    if not criada:
        raise db.ErroBanco("O Supabase não retornou a reunião salva.")
    reuniao_id = int(criada[0]["id"])

    if ids_presentes:
        registros = [
            {"reuniao_id": reuniao_id, "coroinha_id": cid, "presente": 1}
            for cid in ids_presentes
        ]
        try:
            _requisitar(
                "POST", "presencas_reunioes", corpo=registros,
                prefer=_PREF_MINIMAL,
            )
        except db.ErroBanco:
            try:
                _requisitar(
                    "DELETE", "reunioes", params={"id": f"eq.{reuniao_id}"},
                    prefer=_PREF_MINIMAL,
                )
            except db.ErroBanco:
                pass
            raise
    return reuniao_id


def atualizar_reuniao(
    reuniao_id: int,
    data_reuniao: Any,
    tema: str,
    observacoes: str | None = None,
    presentes: list[int] | None = None,
) -> bool:
    """Atualiza uma reunião/ensaio e substitui a lista de presentes."""
    rid = db._para_int(reuniao_id, "reuniao_id")
    data_iso = db._normalizar_data_reuniao(data_reuniao)
    tema_limpo = db._limpar_texto(tema)
    if not tema_limpo:
        raise ValueError("O tema da reunião é obrigatório.")
    observacoes_limpa = db._limpar_texto(observacoes)
    ids_presentes = db._normalizar_ids_presentes(presentes)

    existentes = _requisitar(
        "GET", "reunioes", params={"id": f"eq.{rid}", "select": "id"}
    ) or []
    if not existentes:
        return False

    if ids_presentes:
        filtro_ids = ",".join(str(i) for i in ids_presentes)
        pessoas = _requisitar(
            "GET",
            "coroinhas",
            params={"id": f"in.({filtro_ids})", "select": "id"},
        ) or []
        encontrados = {int(p["id"]) for p in pessoas}
        for cid in ids_presentes:
            if cid not in encontrados:
                raise ValueError(f"Coroinha com id {cid} não encontrado.")

    # Atualiza as presenças por diferença: primeiro acrescenta quem faltava,
    # depois remove quem saiu. Assim uma falha ao gravar não apaga as
    # presenças antigas (diferente de DELETE geral + POST).
    presencas_atuais = _requisitar(
        "GET",
        "presencas_reunioes",
        params={"reuniao_id": f"eq.{rid}", "select": "id,coroinha_id"},
    ) or []
    mapa_atuais = {
        int(p["coroinha_id"]): int(p["id"])
        for p in presencas_atuais
        if p.get("coroinha_id") is not None and p.get("id") is not None
    }
    desejados = set(ids_presentes)
    novas = [cid for cid in ids_presentes if cid not in mapa_atuais]
    if novas:
        registros = [
            {"reuniao_id": rid, "coroinha_id": cid, "presente": 1}
            for cid in novas
        ]
        _requisitar(
            "POST", "presencas_reunioes", corpo=registros, prefer=_PREF_MINIMAL
        )
    remover = [
        pid for cid, pid in mapa_atuais.items() if cid not in desejados
    ]
    if remover:
        filtro_remover = ",".join(str(pid) for pid in remover)
        _requisitar(
            "DELETE",
            "presencas_reunioes",
            params={"id": f"in.({filtro_remover})"},
            prefer=_PREF_MINIMAL,
        )
    _requisitar(
        "PATCH",
        "reunioes",
        params={"id": f"eq.{rid}"},
        corpo={
            "data_reuniao": data_iso,
            "tema": tema_limpo,
            "observacoes": observacoes_limpa,
        },
        prefer=_PREF_MINIMAL,
    )
    return True


def listar_reunioes() -> list[dict[str, Any]]:
    """Lista as reuniões/ensaios no Supabase (mais recentes primeiro)."""
    reunioes = _requisitar("GET", "reunioes", params={"select": "*"}) or []
    presencas = _requisitar(
        "GET", "presencas_reunioes", params={"select": "reuniao_id,presente"}
    ) or []
    contagem: dict[int, int] = {}
    for presenca in presencas:
        if int(presenca.get("presente") or 0) != 1:
            continue
        rid = int(presenca["reuniao_id"])
        contagem[rid] = contagem.get(rid, 0) + 1
    itens: list[dict[str, Any]] = []
    for linha in reunioes:
        rid = int(linha["id"])
        itens.append(
            {
                "id": rid,
                "data_reuniao": linha.get("data_reuniao"),
                "tema": linha.get("tema"),
                "observacoes": linha.get("observacoes"),
                "total_presentes": contagem.get(rid, 0),
            }
        )
    itens.sort(
        key=lambda r: (str(r.get("data_reuniao") or ""), int(r["id"])),
        reverse=True,
    )
    return itens


def listar_presencas_reunioes() -> list[dict[str, Any]]:
    """Lista as presenças de reuniões no Supabase, com o nome do coroinha."""
    presencas = _requisitar(
        "GET",
        "presencas_reunioes",
        params={"select": "id,reuniao_id,coroinha_id,presente"},
    ) or []
    pessoas = _requisitar("GET", "coroinhas", params={"select": "id,nome"}) or []
    mapa_pessoas = {int(c["id"]): c.get("nome") for c in pessoas}
    itens: list[dict[str, Any]] = []
    for p in presencas:
        cid = int(p["coroinha_id"])
        itens.append(
            {
                "id": int(p["id"]),
                "reuniao_id": int(p["reuniao_id"]),
                "coroinha_id": cid,
                "presente": int(p.get("presente") or 0),
                "nome": mapa_pessoas.get(cid),
            }
        )
    itens.sort(
        key=lambda item: (
            item["reuniao_id"],
            str(item.get("nome") or "").casefold(),
            item["id"],
        )
    )
    return itens


def excluir_reuniao(reuniao_id: int) -> bool:
    """Remove uma reunião/ensaio no Supabase. ``True`` se ela existia."""
    rid = db._para_int(reuniao_id, "reuniao_id")
    existentes = _requisitar(
        "GET", "reunioes", params={"id": f"eq.{rid}", "select": "id"}
    ) or []
    if not existentes:
        return False
    _requisitar(
        "DELETE", "reunioes", params={"id": f"eq.{rid}"},
        prefer=_PREF_MINIMAL,
    )
    return True


# ---------------------------------------------------------------------------
# Escalas e participações
# ---------------------------------------------------------------------------

def _resolvedor_coroinhas(cadastro: list[dict[str, Any]]):
    """Cria a função que resolve id/nome de coroinha a partir do cadastro."""
    por_id = {int(c["id"]): str(c["nome"]) for c in cadastro}
    por_nome: dict[str, tuple[int, str]] = {}
    for c in cadastro:
        por_nome.setdefault(str(c["nome"]).casefold(), (int(c["id"]), str(c["nome"])))

    def resolver(referencia: Any) -> tuple[int, str]:
        if isinstance(referencia, bool):
            raise ValueError(f"Referência de coroinha inválida: {referencia!r}")
        if isinstance(referencia, numbers.Integral):
            cid = int(referencia)
            if cid not in por_id:
                raise ValueError(f"Coroinha com id {cid} não encontrado.")
            return cid, por_id[cid]
        texto = str(referencia).strip()
        if not texto:
            raise ValueError("Referência de coroinha vazia.")
        if isinstance(referencia, float) and referencia.is_integer():
            texto = str(int(referencia))
        achado = por_nome.get(texto.casefold())
        if achado is None and texto.lstrip("-").isdigit():
            cid = int(texto)
            if cid in por_id:
                achado = (cid, por_id[cid])
        if achado is None:
            raise ValueError(f"Coroinha não encontrado: {referencia!r}")
        return achado

    return resolver


def salvar_escala(
    data_missa: Any,
    dia_semana: str | None = None,
    capela: str | None = None,
    responsaveis: Any = None,
    funcoes: dict[str, Any] | str | None = None,
    funcoes_json: dict[str, Any] | str | None = None,
    *,
    horario: Any = None,
    observacoes: str | None = None,
    tipo_celebracao: str | None = None,
) -> int:
    data_iso = db._normalizar_data(data_missa)
    if not data_iso:
        raise ValueError("A data da missa é obrigatória.")
    dia = db._limpar_texto(dia_semana) or db._dia_semana_por_data(data_iso)
    horario_txt = eu.normalizar_horario(horario, estrito=True) or None
    observacoes_txt = db._limpar_texto(observacoes)
    if isinstance(responsaveis, (list, tuple, set)):
        nomes_responsaveis = [str(r).strip() for r in responsaveis if str(r).strip()]
        responsaveis_txt = ", ".join(nomes_responsaveis) or None
    else:
        responsaveis_txt = db._limpar_texto(responsaveis)
    if funcoes is None:
        funcoes = funcoes_json
    funcoes_dict = db._normalizar_funcoes(funcoes)

    resolver = _resolvedor_coroinhas(listar_coroinhas())
    funcoes_para_json: dict[str, Any] = {}
    participacoes: list[tuple[int, str]] = []

    for chave, valor in funcoes_dict.items():
        nome_funcao = db._limpar_texto(chave)
        if not nome_funcao:
            continue
        if valor is None or (isinstance(valor, str) and not valor.strip()):
            continue
        if isinstance(valor, (list, tuple, set)):
            resolvidos: list[tuple[int, str]] = []
            ids_vistos: set[int] = set()
            for referencia in valor:
                if referencia is None or (
                    isinstance(referencia, str) and not referencia.strip()
                ):
                    continue
                cid, nome = resolver(referencia)
                if cid not in ids_vistos:
                    ids_vistos.add(cid)
                    resolvidos.append((cid, nome))
            if not resolvidos:
                continue
            nomes = [nome for _, nome in resolvidos]
            funcoes_para_json[nome_funcao] = nomes if len(nomes) > 1 else nomes[0]
            for cid, _ in resolvidos:
                participacoes.append((cid, nome_funcao))
        else:
            cid, nome = resolver(valor)
            funcoes_para_json[nome_funcao] = nome
            participacoes.append((cid, nome_funcao))

    tipo_txt = db._limpar_texto(tipo_celebracao)
    if not tipo_txt and eu.eh_escala_solene({"funcoes": funcoes_dict}):
        tipo_txt = "Missa Solene"
    escala = {
        "data_missa": data_iso,
        "dia_semana": dia,
        "capela": db._limpar_texto(capela),
        "responsaveis": responsaveis_txt,
        "funcoes_json": json.dumps(funcoes_para_json, ensure_ascii=False),
        "horario": horario_txt,
        "observacoes": observacoes_txt,
        "tipo_celebracao": tipo_txt,
    }
    campos_v10 = ("horario", "observacoes", "tipo_celebracao")
    while True:
        try:
            criada = _requisitar(
                "POST", "escalas", corpo=escala, prefer=_PREF_REPRESENTATION
            )
            break
        except db.ErroBanco as exc:
            if not _erro_coluna_ausente(exc):
                raise
            # Projeto ainda sem alguma coluna da migração v10: remove somente
            # a coluna citada no erro e preserva as demais já existentes.
            campo = _campo_coluna_ausente(exc, campos_v10)
            if campo is None or campo not in escala:
                raise
            escala.pop(campo, None)
    if not criada:
        raise db.ErroBanco("O Supabase não retornou a escala salva.")
    escala_id = int(criada[0]["id"])

    if participacoes:
        registros = [
            {
                "escala_id": escala_id,
                "coroinha_id": cid,
                "funcao": funcao,
                "status": "Presente",
            }
            for cid, funcao in participacoes
        ]
        try:
            _requisitar("POST", "participacoes", corpo=registros, prefer=_PREF_MINIMAL)
        except db.ErroBanco:
            # Evita deixar a escala salva pela metade se as participações falharem.
            try:
                _requisitar("DELETE", "escalas", params={"id": f"eq.{escala_id}"})
            except db.ErroBanco:
                pass
            raise
    return escala_id


def _obter_linha_escala_bruta(eid: int) -> dict[str, Any] | None:
    linhas = _requisitar(
        "GET",
        "escalas",
        params={"id": f"eq.{eid}", "select": "*", "limit": "1"},
    ) or []
    if not linhas:
        return None
    return dict(linhas[0])


def obter_escala(escala_id: int) -> dict[str, Any] | None:
    """Busca uma escala no Supabase pelo id, com ``funcoes`` decodificado."""
    eid = db._para_int(escala_id, "escala_id")
    item = _obter_linha_escala_bruta(eid)
    if item is None:
        return None
    item["id"] = int(item["id"])
    item["funcoes"] = db._parse_funcoes_json(item.get("funcoes_json"))
    item.setdefault("horario", None)
    item.setdefault("observacoes", None)
    item.setdefault("tipo_celebracao", None)
    item["chamada_realizada"] = int(item.get("chamada_realizada") or 0)
    return item


def atualizar_escala(
    escala_id: int,
    data_missa: Any = None,
    dia_semana: str | None = None,
    capela: str | None = None,
    responsaveis: Any = None,
    funcoes: dict[str, Any] | str | None = None,
    funcoes_json: dict[str, Any] | str | None = None,
    *,
    horario: Any = None,
    observacoes: str | None = None,
    tipo_celebracao: str | None = None,
) -> bool:
    """Atualiza uma escala existente no Supabase (e refaz as participações)."""
    eid = db._para_int(escala_id, "escala_id")
    atual = _obter_linha_escala_bruta(eid)
    if atual is None:
        return False
    data_iso = (
        db._normalizar_data(data_missa) if data_missa is not None else None
    )
    if data_missa is not None and not data_iso:
        raise ValueError("A data da missa é inválida.")
    data_final = data_iso or str(atual.get("data_missa") or "")
    dia = (
        db._limpar_texto(dia_semana)
        or (data_iso and db._dia_semana_por_data(data_iso))
        or atual.get("dia_semana")
    )
    horario_txt = eu.normalizar_horario(horario, estrito=True) or None
    atualizar_funcoes = funcoes is not None or funcoes_json is not None
    funcoes_dict = (
        db._normalizar_funcoes(
            funcoes if funcoes is not None else funcoes_json
        )
        if atualizar_funcoes
        else {}
    )
    tipo_txt = db._limpar_texto(tipo_celebracao)
    if not tipo_txt and atualizar_funcoes and tipo_celebracao is None:
        # Sem tipo informado, acompanha as novas funções (Solene x Comum).
        tipo_txt = (
            "Missa Solene"
            if eu.eh_escala_solene({"funcoes": funcoes_dict})
            else "Missa Comum"
        )

    corpo: dict[str, Any] = {
        "data_missa": data_final,
        "dia_semana": dia,
    }
    if capela is not None:
        corpo["capela"] = db._limpar_texto(capela)
    if responsaveis is not None:
        if isinstance(responsaveis, (list, tuple, set)):
            corpo["responsaveis"] = ", ".join(
                str(r).strip() for r in responsaveis if str(r).strip()
            ) or None
        else:
            corpo["responsaveis"] = db._limpar_texto(responsaveis)
    if horario is not None:
        corpo["horario"] = horario_txt
    if observacoes is not None:
        corpo["observacoes"] = db._limpar_texto(observacoes)
    if tipo_celebracao is not None or atualizar_funcoes:
        corpo["tipo_celebracao"] = tipo_txt

    participacoes: list[tuple[int, str]] = []
    if atualizar_funcoes:
        resolver = _resolvedor_coroinhas(listar_coroinhas())
        resolvidas: dict[str, Any] = {}
        for chave, valor in funcoes_dict.items():
            nome_funcao = db._limpar_texto(chave)
            if not nome_funcao:
                continue
            if valor is None or (
                isinstance(valor, str) and not valor.strip()
            ):
                continue
            if isinstance(valor, (list, tuple, set)):
                itens: list[tuple[int, str]] = []
                ids_vistos: set[int] = set()
                for referencia in valor:
                    if referencia is None or (
                        isinstance(referencia, str) and not referencia.strip()
                    ):
                        continue
                    cid, nome = resolver(referencia)
                    if cid not in ids_vistos:
                        ids_vistos.add(cid)
                        itens.append((cid, nome))
                if not itens:
                    continue
                nomes = [nome for _, nome in itens]
                resolvidas[nome_funcao] = (
                    nomes if len(nomes) > 1 else nomes[0]
                )
                for cid, _ in itens:
                    participacoes.append((cid, nome_funcao))
            else:
                cid, nome = resolver(valor)
                resolvidas[nome_funcao] = nome
                participacoes.append((cid, nome_funcao))
        corpo["funcoes_json"] = json.dumps(resolvidas, ensure_ascii=False)
        corpo["chamada_realizada"] = 0

    linhas_antigas: list[dict[str, Any]] = []
    if atualizar_funcoes:
        linhas_antigas = _obter_participacoes_brutas_escala(eid)

    # Guarda os valores originais das colunas que serão alteradas para
    # compensar em caso de falha nas participações (PostgREST sem transação).
    corpo_original = {
        campo: atual.get(campo) for campo in corpo if campo in atual
    }

    # Se o schema ainda não tiver alguma coluna nova, remove só a coluna que
    # causou o erro (e tenta de novo), sem descartar as demais.
    campos_removiveis = (
        "horario",
        "observacoes",
        "tipo_celebracao",
        "chamada_realizada",
    )
    _patch_escala_com_fallback(eid, corpo, campos_removiveis)

    if atualizar_funcoes:
        # Reconcilia as participações reaproveitando as linhas existentes via
        # PATCH (sem apagar/recriar tudo). Só há DELETE quando sobram linhas
        # antigas e só há POST quando faltam linhas — nunca os dois juntos.
        # Assim, se o DELETE ou o POST falhar, as linhas já alteradas voltam
        # ao estado original e a linha da escala é restaurada, sem duplicar
        # participações. (PostgREST não oferece transação entre requisições.)
        total_reutilizar = min(len(linhas_antigas), len(participacoes))
        antigas_reutilizadas = linhas_antigas[:total_reutilizar]
        antigas_sobrando = linhas_antigas[total_reutilizar:]

        def _corpo_participacao_original(antiga: dict[str, Any]) -> dict[str, Any]:
            campos = ["coroinha_id", "funcao", "status"]
            if "substituto_de_id" in antiga:
                campos.append("substituto_de_id")
            if "substituto_de_nome" in antiga:
                campos.append("substituto_de_nome")
            return {campo: antiga.get(campo) for campo in campos}

        def _corpo_participacao_nova(
            antiga: dict[str, Any], cid: int, funcao: str
        ) -> dict[str, Any]:
            corpo_p: dict[str, Any] = {
                "coroinha_id": cid,
                "funcao": funcao,
                "status": "Presente",
            }
            # Limpa eventuais substituições, como o DELETE+POST antigo fazia.
            if "substituto_de_id" in antiga:
                corpo_p["substituto_de_id"] = None
            if "substituto_de_nome" in antiga:
                corpo_p["substituto_de_nome"] = None
            return corpo_p

        alteradas: list[dict[str, Any]] = []

        def _restaurar_escala_original() -> None:
            if not corpo_original:
                return
            try:
                _requisitar(
                    "PATCH",
                    "escalas",
                    params={"id": f"eq.{eid}"},
                    corpo=corpo_original,
                    prefer=_PREF_MINIMAL,
                )
            except Exception:
                pass

        def _restaurar_participacoes_originais() -> None:
            for antiga in reversed(alteradas):
                try:
                    _requisitar(
                        "PATCH",
                        "participacoes",
                        params={"id": f"eq.{int(antiga['id'])}"},
                        corpo=_corpo_participacao_original(antiga),
                        prefer=_PREF_MINIMAL,
                    )
                except Exception:
                    pass

        try:
            for indice in range(total_reutilizar):
                antiga = antigas_reutilizadas[indice]
                cid, funcao = participacoes[indice]
                _requisitar(
                    "PATCH",
                    "participacoes",
                    params={"id": f"eq.{int(antiga['id'])}"},
                    corpo=_corpo_participacao_nova(antiga, cid, funcao),
                    prefer=_PREF_MINIMAL,
                )
                alteradas.append(antiga)

            if antigas_sobrando:
                ids_sobrando = [int(p["id"]) for p in antigas_sobrando]
                _requisitar(
                    "DELETE",
                    "participacoes",
                    params={
                        "id": "in.("
                        + ",".join(str(i) for i in ids_sobrando)
                        + ")"
                    },
                    prefer=_PREF_MINIMAL,
                )

            if len(participacoes) > total_reutilizar:
                registros = [
                    {
                        "escala_id": eid,
                        "coroinha_id": cid,
                        "funcao": funcao,
                        "status": "Presente",
                    }
                    for cid, funcao in participacoes[total_reutilizar:]
                ]
                _requisitar(
                    "POST",
                    "participacoes",
                    corpo=registros,
                    prefer=_PREF_MINIMAL,
                )
        except Exception:
            _restaurar_participacoes_originais()
            _restaurar_escala_original()
            raise
    return True


def listar_escalas(
    capela: str | None = None,
    data_inicio: Any = None,
    data_fim: Any = None,
) -> list[dict[str, Any]]:
    escalas_brutas = _requisitar("GET", "escalas", params={"select": "*"}) or []
    participacoes = _requisitar(
        "GET", "participacoes", params={"select": "escala_id,status"}
    ) or []
    contagem: dict[int, int] = {}
    contagem_presentes: dict[int, int] = {}
    contagem_faltas: dict[int, int] = {}
    contagem_substituicoes: dict[int, int] = {}
    for p in participacoes:
        eid = int(p["escala_id"])
        contagem[eid] = contagem.get(eid, 0) + 1
        status_p = str(p.get("status") or "Presente")
        if status_p == "Faltou":
            contagem_faltas[eid] = contagem_faltas.get(eid, 0) + 1
        elif status_p == "Substituido":
            contagem_substituicoes[eid] = contagem_substituicoes.get(eid, 0) + 1
        else:
            contagem_presentes[eid] = contagem_presentes.get(eid, 0) + 1

    capela_filtro = db._limpar_texto(capela)
    inicio = db._normalizar_data(data_inicio)
    fim = db._normalizar_data(data_fim)
    itens: list[dict[str, Any]] = []
    for linha in escalas_brutas:
        item = dict(linha)
        item["id"] = int(item["id"])
        if (
            capela_filtro
            and str(item.get("capela") or "").strip().casefold() != capela_filtro.casefold()
        ):
            continue
        data_valor = str(item.get("data_missa") or "")
        if inicio and data_valor < inicio:
            continue
        if fim and data_valor > fim:
            continue
        item["funcoes"] = db._parse_funcoes_json(item.get("funcoes_json"))
        item["chamada_realizada"] = int(item.get("chamada_realizada") or 0)
        item.setdefault("horario", None)
        item.setdefault("observacoes", None)
        item.setdefault("tipo_celebracao", None)
        item["total_participacoes"] = contagem.get(item["id"], 0)
        item["total_presentes"] = contagem_presentes.get(item["id"], 0)
        item["total_faltas"] = contagem_faltas.get(item["id"], 0)
        item["total_substituicoes"] = contagem_substituicoes.get(item["id"], 0)
        itens.append(item)
    itens.sort(key=lambda e: (str(e.get("data_missa") or ""), e["id"]), reverse=True)
    return itens


def _obter_participacoes_brutas_escala(eid: int) -> list[dict[str, Any]]:
    """Busca as participações cruas da escala, com fallback sem as colunas v8."""
    try:
        return _requisitar(
            "GET",
            "participacoes",
            params={
                "escala_id": f"eq.{eid}",
                "select": (
                    "id,escala_id,coroinha_id,funcao,status,"
                    "substituto_de_id,substituto_de_nome"
                ),
                "order": "id.asc",
            },
        ) or []
    except db.ErroBanco as exc:
        if not _erro_coluna_ausente(exc):
            raise
        return _requisitar(
            "GET",
            "participacoes",
            params={
                "escala_id": f"eq.{eid}",
                "select": "id,escala_id,coroinha_id,funcao,status",
                "order": "id.asc",
            },
        ) or []


def obter_participacoes_escala(escala_id: int) -> list[dict[str, Any]]:
    eid = db._para_int(escala_id, "escala_id")
    partes = _obter_participacoes_brutas_escala(eid)
    if not partes:
        return []
    ids = sorted({int(p["coroinha_id"]) for p in partes})
    filtro_ids = ",".join(str(i) for i in ids)
    pessoas = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"in.({filtro_ids})", "select": "id,nome,foto_path"},
    ) or []
    mapa = {int(c["id"]): c for c in pessoas}
    resultado: list[dict[str, Any]] = []
    for p in partes:
        cid = int(p["coroinha_id"])
        pessoa = mapa.get(cid, {})
        substituto_de_id = p.get("substituto_de_id")
        resultado.append(
            {
                "id": int(p["id"]),
                "escala_id": int(p["escala_id"]),
                "coroinha_id": cid,
                "nome": pessoa.get("nome"),
                "foto_path": pessoa.get("foto_path"),
                "funcao": p.get("funcao"),
                "status": p.get("status"),
                "substituto_de_id": (
                    int(substituto_de_id)
                    if substituto_de_id is not None
                    else None
                ),
                "substituto_de_nome": p.get("substituto_de_nome"),
            }
        )
    return resultado


def listar_participacoes() -> list[dict[str, Any]]:
    """Lista todas as participações com nome do coroinha e dados da escala."""
    partes = _requisitar(
        "GET",
        "participacoes",
        params={"select": "id,escala_id,coroinha_id,funcao,status"},
    ) or []
    pessoas = _requisitar("GET", "coroinhas", params={"select": "id,nome"}) or []
    escalas = _requisitar(
        "GET", "escalas", params={"select": "id,data_missa,capela"}
    ) or []
    mapa_pessoas = {int(c["id"]): c.get("nome") for c in pessoas}
    mapa_escalas = {
        int(e["id"]): (e.get("data_missa"), e.get("capela")) for e in escalas
    }
    resultado: list[dict[str, Any]] = []
    for p in partes:
        eid = int(p["escala_id"])
        cid = int(p["coroinha_id"])
        data_missa, capela = mapa_escalas.get(eid, (None, None))
        resultado.append(
            {
                "id": int(p["id"]),
                "escala_id": eid,
                "coroinha_id": cid,
                "nome": mapa_pessoas.get(cid),
                "data_missa": data_missa,
                "capela": capela,
                "funcao": p.get("funcao"),
                "status": p.get("status"),
            }
        )
    resultado.sort(key=lambda item: (str(item.get("data_missa") or ""), item["id"]))
    return resultado


def atualizar_presenca(participacao_id: int, status: str) -> bool:
    pid = db._para_int(participacao_id, "participacao_id")
    status_canonico = db._validar_status(status)
    participacao = _obter_participacao_bruta(pid)
    if participacao is None:
        return False
    if participacao.get("substituto_de_id") is not None:
        raise ValueError(
            "Esta vaga está substituída. Desfaça a substituição antes "
            "de alterar a presença."
        )
    resposta = _requisitar(
        "PATCH",
        "participacoes",
        params={"id": f"eq.{pid}", "select": "id,escala_id"},
        corpo={"status": status_canonico},
        prefer=_PREF_REPRESENTATION,
    )
    if not resposta:
        return False
    escala_id = resposta[0].get("escala_id")
    if escala_id is not None:
        _atualizar_chamada_realizada(int(escala_id), True, True)
    return True


def marcar_todos_presentes(escala_id: int) -> bool:
    """Marca como 'Presente' as vagas não substituídas e fecha a chamada."""
    eid = db._para_int(escala_id, "escala_id")
    existe = _requisitar(
        "GET", "escalas", params={"id": f"eq.{eid}", "select": "id"}
    ) or []
    if not existe:
        return False
    partes = _requisitar(
        "GET",
        "participacoes",
        params={"escala_id": f"eq.{eid}", "select": "id,status"},
    ) or []
    alteradas: list[tuple[int, str]] = []
    try:
        for p in partes:
            status_atual = str(p.get("status") or "Presente")
            if status_atual in ("Substituido", "Presente"):
                continue
            pid = int(p["id"])
            _requisitar(
                "PATCH",
                "participacoes",
                params={"id": f"eq.{pid}"},
                corpo={"status": "Presente"},
                prefer=_PREF_MINIMAL,
            )
            alteradas.append((pid, status_atual))
        _atualizar_chamada_realizada(eid, True, True)
    except db.ErroBanco:
        # Melhor esforço: restaura os status alterados antes de propagar.
        for pid, status_anterior in reversed(alteradas):
            try:
                _requisitar(
                    "PATCH",
                    "participacoes",
                    params={"id": f"eq.{pid}"},
                    corpo={"status": status_anterior},
                    prefer=_PREF_MINIMAL,
                )
            except db.ErroBanco:
                pass
        raise
    return True


def limpar_chamada(escala_id: int) -> bool:
    """Reabre a chamada: desfaz substituições e zera status para 'Presente'."""
    eid = db._para_int(escala_id, "escala_id")
    existe = _requisitar(
        "GET", "escalas", params={"id": f"eq.{eid}", "select": "id,funcoes_json"}
    ) or []
    if not existe:
        return False
    funcoes_json = existe[0].get("funcoes_json")
    partes = _obter_participacoes_brutas_escala(eid)
    pessoas = _requisitar(
        "GET", "coroinhas", params={"select": "id,nome"}
    ) or []
    mapa_nomes = {int(c["id"]): str(c.get("nome") or "") for c in pessoas}

    funcoes = db._parse_funcoes_json(funcoes_json) if funcoes_json else {}
    funcoes_alteradas = False
    for p in partes:
        pid = int(p["id"])
        if (
            str(p.get("status") or "") == "Substituido"
            and p.get("substituto_de_id") is not None
        ):
            original_id = int(p["substituto_de_id"])
            if original_id in mapa_nomes:
                nome_atual = mapa_nomes.get(int(p["coroinha_id"]), "")
                nome_original = mapa_nomes.get(original_id, "")
                corpo = {
                    "coroinha_id": original_id,
                    "status": "Presente",
                    "substituto_de_id": None,
                    "substituto_de_nome": None,
                }
                _requisitar(
                    "PATCH",
                    "participacoes",
                    params={"id": f"eq.{pid}"},
                    corpo=corpo,
                    prefer=_PREF_MINIMAL,
                )
                if nome_atual and nome_original and funcoes:
                    atualizadas = _funcoes_com_substituto(
                        funcoes,
                        str(p.get("funcao") or ""),
                        nome_atual,
                        nome_original,
                    )
                    if atualizadas is not None:
                        funcoes = atualizadas
                        funcoes_alteradas = True
                continue
        corpo_simples: dict[str, Any] = {"status": "Presente"}
        if "substituto_de_id" in p:
            corpo_simples["substituto_de_id"] = None
            corpo_simples["substituto_de_nome"] = None
        _requisitar(
            "PATCH",
            "participacoes",
            params={"id": f"eq.{pid}"},
            corpo=corpo_simples,
            prefer=_PREF_MINIMAL,
        )
    if funcoes_alteradas:
        _requisitar(
            "PATCH",
            "escalas",
            params={"id": f"eq.{eid}"},
            corpo={"funcoes_json": json.dumps(funcoes, ensure_ascii=False)},
            prefer=_PREF_MINIMAL,
        )
    _atualizar_chamada_realizada(eid, False, True)
    return True


def definir_chamada_realizada(escala_id: int, realizada: bool = True) -> bool:
    """Marca/reabre explicitamente a chamada (propaga erro de migração v8)."""
    eid = db._para_int(escala_id, "escala_id")
    existe = _requisitar(
        "GET", "escalas", params={"id": f"eq.{eid}", "select": "id"}
    ) or []
    if not existe:
        return False
    _atualizar_chamada_realizada(eid, realizada, False)
    return True


def _funcoes_com_substituto(
    funcoes: dict[str, Any],
    funcao: str,
    nome_original: str | None,
    nome_substituto: str,
) -> dict[str, Any] | None:
    """Troca o nome do coroinha original pelo do substituto em ``funcoes``."""
    if funcao not in funcoes:
        return None
    valor = funcoes[funcao]
    if isinstance(valor, list):
        novos: list[Any] = []
        for item in valor:
            if isinstance(item, str) and (
                nome_original is None or item.casefold() == nome_original.casefold()
            ):
                item = nome_substituto
            if item not in novos:
                novos.append(item)
        funcoes[funcao] = novos or [nome_substituto]
        return funcoes
    if isinstance(valor, str):
        if nome_original is None or valor.casefold() == nome_original.casefold():
            funcoes[funcao] = nome_substituto
            return funcoes
    return None


def _obter_participacao_bruta(pid: int) -> dict[str, Any] | None:
    try:
        partes = _requisitar(
            "GET",
            "participacoes",
            params={
                "id": f"eq.{pid}",
                "select": (
                    "id,escala_id,coroinha_id,funcao,status,"
                    "substituto_de_id,substituto_de_nome"
                ),
            },
        ) or []
    except db.ErroBanco as exc:
        if not _erro_coluna_ausente(exc):
            raise
        partes = _requisitar(
            "GET",
            "participacoes",
            params={
                "id": f"eq.{pid}",
                "select": "id,escala_id,coroinha_id,funcao,status",
            },
        ) or []
    return partes[0] if partes else None


def _atualizar_funcoes_escala_supabase(
    escala_id: int,
    funcao: str,
    nome_original: str | None,
    nome_substituto: str,
) -> None:
    escalas = _requisitar(
        "GET", "escalas", params={"id": f"eq.{escala_id}", "select": "id,funcoes_json"}
    ) or []
    if not (escalas and escalas[0].get("funcoes_json")):
        return
    funcoes = db._parse_funcoes_json(escalas[0]["funcoes_json"])
    atualizadas = _funcoes_com_substituto(
        funcoes, funcao, nome_original, nome_substituto
    )
    if atualizadas is None:
        return
    _requisitar(
        "PATCH",
        "escalas",
        params={"id": f"eq.{escala_id}"},
        corpo={"funcoes_json": json.dumps(atualizadas, ensure_ascii=False)},
        prefer=_PREF_MINIMAL,
    )


def registrar_substituicao(participacao_id: int, substituto_id: int) -> bool:
    pid = db._para_int(participacao_id, "participacao_id")
    sid = db._para_int(substituto_id, "substituto_id")

    participacao = _obter_participacao_bruta(pid)
    if participacao is None:
        return False
    if (
        str(participacao.get("status") or "") == "Substituido"
        or participacao.get("substituto_de_id") is not None
    ):
        raise ValueError(
            "Esta vaga já está substituída. Desfaça a substituição antes "
            "de registrar outra."
        )
    escala_id = int(participacao["escala_id"])
    original_id = int(participacao["coroinha_id"])
    funcao = str(participacao["funcao"])

    substitutos = _requisitar(
        "GET", "coroinhas", params={"id": f"eq.{sid}", "select": "id,nome"}
    ) or []
    if not substitutos:
        raise ValueError(f"Coroinha substituto com id {sid} não encontrado.")
    if sid == original_id:
        raise ValueError("O substituto deve ser diferente do coroinha escalado.")
    nome_substituto = str(substitutos[0]["nome"])

    colegas = _requisitar(
        "GET",
        "participacoes",
        params={"escala_id": f"eq.{escala_id}", "select": "id,coroinha_id"},
    ) or []
    for colega in colegas:
        if int(colega["coroinha_id"]) == sid and int(colega["id"]) != pid:
            raise ValueError(
                f"{nome_substituto} já está escalado(a) nesta mesma missa."
            )

    originais = _requisitar(
        "GET", "coroinhas", params={"id": f"eq.{original_id}", "select": "nome"}
    ) or []
    nome_original = str(originais[0]["nome"]) if originais else None

    _requisitar(
        "PATCH",
        "participacoes",
        params={"id": f"eq.{pid}"},
        corpo={
            "coroinha_id": sid,
            "status": "Substituido",
            "substituto_de_id": original_id,
            "substituto_de_nome": nome_original,
        },
        prefer=_PREF_MINIMAL,
    )
    _atualizar_funcoes_escala_supabase(
        escala_id, funcao, nome_original, nome_substituto
    )
    _atualizar_chamada_realizada(escala_id, True, True)
    return True


def desfazer_substituicao(participacao_id: int) -> bool:
    pid = db._para_int(participacao_id, "participacao_id")
    participacao = _obter_participacao_bruta(pid)
    if participacao is None:
        return False
    if (
        str(participacao.get("status") or "") != "Substituido"
        or participacao.get("substituto_de_id") is None
    ):
        raise ValueError(
            "Esta participação não possui substituição registrada para desfazer."
        )
    escala_id = int(participacao["escala_id"])
    original_id = int(participacao["substituto_de_id"])
    funcao = str(participacao["funcao"])

    originais = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"eq.{original_id}", "select": "id,nome"},
    ) or []
    if not originais:
        raise ValueError(
            f"O coroinha original (id {original_id}) não está mais no cadastro."
        )
    nome_original = str(originais[0].get("nome") or "")
    atuais = _requisitar(
        "GET",
        "coroinhas",
        params={"id": f"eq.{int(participacao['coroinha_id'])}", "select": "nome"},
    ) or []
    nome_atual = str(atuais[0].get("nome") or "") if atuais else ""

    _requisitar(
        "PATCH",
        "participacoes",
        params={"id": f"eq.{pid}"},
        corpo={
            "coroinha_id": original_id,
            "status": "Presente",
            "substituto_de_id": None,
            "substituto_de_nome": None,
        },
        prefer=_PREF_MINIMAL,
    )
    if nome_atual and nome_original:
        _atualizar_funcoes_escala_supabase(
            escala_id, funcao, nome_atual, nome_original
        )
    _atualizar_chamada_realizada(escala_id, True, True)
    return True


# ---------------------------------------------------------------------------
# Ranking de performance
# ---------------------------------------------------------------------------

def obter_ranking_performance(
    somente_ativos: bool = False,
    data_inicio: Any = None,
    data_fim: Any = None,
) -> list[dict[str, Any]]:
    inicio = db._normalizar_data(data_inicio)
    fim = db._normalizar_data(data_fim)
    coroinhas = listar_coroinhas(somente_ativos=somente_ativos)
    participacoes = _requisitar(
        "GET",
        "participacoes",
        params={"select": "coroinha_id,status,escala_id"},
    ) or []
    mapa_datas_escalas: dict[int, str] = {}
    if inicio or fim:
        escalas = _requisitar(
            "GET", "escalas", params={"select": "id,data_missa"}
        ) or []
        mapa_datas_escalas = {
            int(e["id"]): str(e.get("data_missa") or "") for e in escalas
        }
    # Agrupa por coroinha e missa: várias funções na mesma escala contam
    # como uma única missa servida. O mapa ``total`` guarda o histórico
    # completo para o cálculo das medalhas mesmo com filtro de período.
    status_por_missa: dict[int, dict[Any, set[str]]] = {}
    status_por_missa_total: dict[int, dict[Any, set[str]]] = {}
    for indice, p in enumerate(participacoes):
        status = p.get("status")
        if status not in db.STATUS_VALIDOS:
            continue
        cid = int(p["coroinha_id"])
        escala_id = p.get("escala_id")
        chave_missa: Any = escala_id if escala_id is not None else f"linha:{indice}"
        status_por_missa_total.setdefault(cid, {}).setdefault(
            chave_missa, set()
        ).add(status)
        if inicio or fim:
            if escala_id is None:
                continue
            data_escala = mapa_datas_escalas.get(int(escala_id), "")
            if inicio and data_escala < inicio:
                continue
            if fim and data_escala > fim:
                continue
        status_por_missa.setdefault(cid, {}).setdefault(chave_missa, set()).add(
            status
        )

    def _contar_status(
        mapa: dict[int, dict[Any, set[str]]]
    ) -> dict[int, dict[str, int]]:
        resultado: dict[int, dict[str, int]] = {}
        for cid, por_missa in mapa.items():
            registro = {"Presente": 0, "Faltou": 0, "Substituido": 0}
            for status_missa in por_missa.values():
                if "Presente" in status_missa:
                    registro["Presente"] += 1
                elif "Substituido" in status_missa:
                    registro["Substituido"] += 1
                elif "Faltou" in status_missa:
                    registro["Faltou"] += 1
            resultado[cid] = registro
        return resultado

    contagem = _contar_status(status_por_missa)
    contagem_total = (
        _contar_status(status_por_missa_total) if (inicio or fim) else contagem
    )

    presencas_reunioes = _requisitar(
        "GET",
        "presencas_reunioes",
        params={"select": "coroinha_id,presente,reuniao_id"},
    ) or []
    mapa_datas_reunioes: dict[int, str] = {}
    if inicio or fim:
        reunioes = _requisitar(
            "GET", "reunioes", params={"select": "id,data_reuniao"}
        ) or []
        mapa_datas_reunioes = {
            int(r["id"]): str(r.get("data_reuniao") or "") for r in reunioes
        }
    reunioes_por_coroinha: dict[int, set[Any]] = {}
    reunioes_total: dict[int, set[Any]] = {}
    for indice, presenca in enumerate(presencas_reunioes):
        if int(presenca.get("presente") or 0) != 1:
            continue
        reuniao_id = presenca.get("reuniao_id")
        cid = int(presenca["coroinha_id"])
        chave_reuniao: Any = (
            int(reuniao_id) if reuniao_id is not None else f"linha:{indice}"
        )
        reunioes_total.setdefault(cid, set()).add(chave_reuniao)
        if inicio or fim:
            if reuniao_id is None:
                continue
            data_reuniao = mapa_datas_reunioes.get(int(reuniao_id), "")
            if inicio and data_reuniao < inicio:
                continue
            if fim and data_reuniao > fim:
                continue
        reunioes_por_coroinha.setdefault(cid, set()).add(chave_reuniao)

    ranking: list[dict[str, Any]] = []
    for c in coroinhas:
        registro = contagem.get(c["id"], {"Presente": 0, "Faltou": 0, "Substituido": 0})
        presentes = registro["Presente"]
        substituicoes = registro["Substituido"]
        faltas = registro["Faltou"]
        serviu = presentes + substituicoes
        total_registros = serviu + faltas
        taxa = round(serviu / total_registros * 100, 1) if total_registros else 0.0
        reunioes_presentes = len(reunioes_por_coroinha.get(c["id"], set()))
        registro_hist = contagem_total.get(
            c["id"], {"Presente": 0, "Faltou": 0, "Substituido": 0}
        )
        presentes_hist = registro_hist["Presente"]
        substituicoes_hist = registro_hist["Substituido"]
        faltas_hist = registro_hist["Faltou"]
        serviu_hist = presentes_hist + substituicoes_hist
        total_hist = serviu_hist + faltas_hist
        reunioes_hist = len(reunioes_total.get(c["id"], set()))
        ranking.append(
            {
                "coroinha_id": c["id"],
                "nome": c["nome"],
                "foto_path": c["foto_path"],
                "ativo": c["ativo"],
                "presentes": presentes,
                "substituicoes": substituicoes,
                "faltas": faltas,
                "serviu": serviu,
                "total_registros": total_registros,
                "taxa_presenca": taxa,
                "pontos_quiz": int(c.get("pontos_quiz") or 0),
                "reunioes_presentes": reunioes_presentes,
                "medalhas": conquistas.calcular_medalhas(
                    serviu_hist, substituicoes_hist, faltas_hist,
                    total_hist, reunioes_hist,
                ),
                "proxima_medalha": conquistas.proxima_medalha(
                    serviu_hist, substituicoes_hist, faltas_hist,
                    total_hist, reunioes_hist,
                ),
            }
        )
    ranking.sort(
        key=lambda r: (
            -r["serviu"],
            r["faltas"],
            str(r["nome"] or "").casefold(),
            r["coroinha_id"],
        )
    )
    return ranking


# ---------------------------------------------------------------------------
# Fotos (coroinhas e fundos) — bucket público ``fotos`` do Supabase Storage
# ---------------------------------------------------------------------------

_MIMES_POR_EXTENSAO = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
_EXTENSOES_POR_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def _slug_arquivo(texto: Any, limite: int = 40) -> str:
    base = unicodedata.normalize("NFKD", str(texto or ""))
    base = base.encode("ascii", "ignore").decode("ascii").lower()
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return base[:limite].strip("_")


def _mime_por_extensao(caminho: str) -> str:
    return _MIMES_POR_EXTENSAO.get(Path(caminho).suffix.lower(), "image/jpeg")


def _mensagem_erro_storage(status: int | None, detalhe: str) -> str:
    detalhe = (detalhe or "").strip()
    minusculo = detalhe.lower()
    if status in (401, 403):
        base = (
            "O Supabase recusou o acesso ao Storage (verifique SUPABASE_KEY e as "
            "políticas do bucket 'fotos' do script supabase_schema.sql)."
        )
    elif status == 404 or "bucket not found" in minusculo or "nosuchbucket" in minusculo:
        base = (
            "Bucket público 'fotos' não encontrado no Supabase Storage. Execute o "
            "script supabase_schema.sql no SQL Editor do Supabase (ou crie o bucket "
            "'fotos' público em Storage > New bucket)."
        )
    elif status:
        base = f"Erro ao acessar o Storage do Supabase (HTTP {status})."
    else:
        base = "Erro ao acessar o Storage do Supabase."
    if detalhe:
        base += f" Detalhes: {detalhe[:240]}"
    return base


def _url_publica_storage(caminho: str, url_base: str | None = None) -> str:
    if url_base is None:
        url_base, _ = _config()
    return (
        f"{url_base}/storage/v1/object/public/{BUCKET_FOTOS}/"
        f"{urlparse.quote(caminho, safe='/')}"
    )


def salvar_foto_cloud(
    dados: bytes,
    mime: str = "image/jpeg",
    categoria: str = "coroinha",
    nome: str | None = None,
) -> str:
    """Envia a imagem para o bucket público ``fotos`` e devolve a URL pública."""
    if not dados:
        raise ValueError("Os dados da imagem estão vazios.")
    url_base, chave = _config()
    mime_limpo = (mime or "image/jpeg").strip().lower()
    pasta = _slug_arquivo(categoria) or "coroinha"
    nome_base = Path(str(nome or "")).stem or pasta
    slug = _slug_arquivo(nome_base) or "imagem"
    assinatura = hashlib.md5(dados).hexdigest()[:12]
    extensao = _EXTENSOES_POR_MIME.get(mime_limpo, ".jpg")
    caminho = f"{pasta}/{slug}_{assinatura}{extensao}"

    url = (
        f"{url_base}/storage/v1/object/{BUCKET_FOTOS}/"
        f"{urlparse.quote(caminho, safe='/')}"
    )
    headers = {
        "apikey": chave,
        "Authorization": f"Bearer {chave}",
        "Content-Type": mime_limpo,
        "Accept": "application/json",
        "x-upsert": "true",
    }
    requisicao = urlrequest.Request(url, data=dados, headers=headers, method="POST")
    try:
        with urlrequest.urlopen(requisicao, timeout=TIMEOUT_PADRAO) as resposta:
            resposta.read()
    except urlerror.HTTPError as exc:
        try:
            detalhe = exc.read().decode("utf-8", "replace")
        except Exception:
            detalhe = ""
        raise db.ErroBanco(_mensagem_erro_storage(exc.code, detalhe)) from exc
    except (urlerror.URLError, TimeoutError, OSError) as exc:
        motivo = getattr(exc, "reason", exc)
        raise db.ErroBanco(f"Não foi possível conectar ao Supabase: {motivo}") from exc
    return _url_publica_storage(caminho, url_base)


def obter_foto_cloud(referencia: str) -> tuple[bytes, str] | None:
    """Baixa uma imagem a partir da URL pública do bucket ``fotos``."""
    url = str(referencia or "").strip()
    if not url.lower().startswith(("http://", "https://")):
        return None
    requisicao = urlrequest.Request(url, headers={"Accept": "image/*,*/*"})
    try:
        with urlrequest.urlopen(requisicao, timeout=TIMEOUT_PADRAO) as resposta:
            dados = resposta.read()
            cabecalhos = getattr(resposta, "headers", None)
    except urlerror.HTTPError as exc:
        if exc.code == 404:
            return None
        try:
            detalhe = exc.read().decode("utf-8", "replace")
        except Exception:
            detalhe = ""
        raise db.ErroBanco(_mensagem_erro_storage(exc.code, detalhe)) from exc
    except (urlerror.URLError, TimeoutError, OSError) as exc:
        motivo = getattr(exc, "reason", exc)
        raise db.ErroBanco(f"Não foi possível conectar ao Supabase: {motivo}") from exc
    if not dados:
        return None
    mime = ""
    if cabecalhos is not None:
        try:
            mime = str(cabecalhos.get_content_type() or "")
        except Exception:
            mime = ""
    if not mime.startswith("image/"):
        mime = _mime_por_extensao(urlparse.urlparse(url).path)
    return dados, mime


def listar_fotos_cloud(categoria: str = "fundo") -> list[dict[str, Any]]:
    """Lista as imagens de uma pasta do bucket (ex.: ``fundo`` ou ``coroinha``)."""
    url_base, chave = _config()
    prefixo = _slug_arquivo(categoria) or "fundo"
    url = f"{url_base}/storage/v1/object/list/{BUCKET_FOTOS}"
    corpo = {
        "prefix": prefixo,
        "limit": 100,
        "offset": 0,
        "sortBy": {"column": "name", "order": "asc"},
    }
    headers = {
        "apikey": chave,
        "Authorization": f"Bearer {chave}",
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "application/json",
    }
    requisicao = urlrequest.Request(
        url,
        data=json.dumps(corpo).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlrequest.urlopen(requisicao, timeout=TIMEOUT_PADRAO) as resposta:
            texto = resposta.read().decode("utf-8")
    except urlerror.HTTPError as exc:
        try:
            detalhe = exc.read().decode("utf-8", "replace")
        except Exception:
            detalhe = ""
        raise db.ErroBanco(_mensagem_erro_storage(exc.code, detalhe)) from exc
    except (urlerror.URLError, TimeoutError, OSError) as exc:
        motivo = getattr(exc, "reason", exc)
        raise db.ErroBanco(f"Não foi possível conectar ao Supabase: {motivo}") from exc
    if not texto.strip():
        return []
    try:
        itens = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise db.ErroBanco("Resposta inesperada do Supabase Storage.") from exc
    if not isinstance(itens, list):
        return []
    resultado: list[dict[str, Any]] = []
    for item in itens:
        if not isinstance(item, dict):
            continue
        nome_obj = str(item.get("name") or "").strip()
        if not nome_obj:
            continue
        if not item.get("id") and not item.get("metadata"):
            continue  # pasta ou marcador de pasta vazia
        caminho = (
            nome_obj if nome_obj.startswith(prefixo + "/") else f"{prefixo}/{nome_obj}"
        )
        arquivo = caminho.rsplit("/", 1)[-1]
        if arquivo.startswith("."):
            continue
        exibicao = re.sub(r"_[0-9a-f]{12}(?=\.[A-Za-z0-9]+$)", "", arquivo)
        resultado.append(
            {
                "ref": _url_publica_storage(caminho, url_base),
                "nome": exibicao,
                "mime": _mime_por_extensao(arquivo),
            }
        )
    resultado.sort(key=lambda x: str(x["nome"]).casefold())
    return resultado
