"""Camada de acesso ao banco da Pastoral dos Coroinhas.

Dois backends são suportados automaticamente:

- **Supabase (nuvem)**: usado quando ``SUPABASE_URL`` e ``SUPABASE_KEY`` estão
  configurados em ``st.secrets`` (ou variáveis de ambiente). Os dados ficam nas
  tabelas ``coroinhas``, ``escalas`` e ``participacoes`` do Supabase, e as fotos
  (coroinhas e fundos) no bucket público ``fotos`` do Storage (a URL pública é
  gravada em ``foto_path``). Veja ``supabase_schema.sql``.
- **SQLite local** (padrão quando não há credenciais): ``pastoral.db``, criado
  na mesma pasta deste arquivo. Para testes, o caminho pode ser sobrescrito
  com a variável de ambiente ``PASTORAL_DB_PATH``.

As funções públicas são as mesmas nos dois modos; a implementação do Supabase
fica em ``supabase_backend.py``.

Tabelas
-------
- ``coroinhas``: cadastro dos coroinhas (com flag ``ativo``, tamanho da veste
  em ``tamanho_tunica``, pontos do quiz em ``pontos_quiz`` e data de
  ingresso/investidura na pastoral em ``data_ingresso``).
- ``escalas``: escalas de missa, com ``funcoes_json`` guardando o
  dicionário ``{função: nome(s) do(s) coroinha(s)}`` e o carimbo
  ``chamada_realizada`` (0 = pendente, 1 = chamada realizada).
- ``participacoes``: vínculo entre uma escala e um coroinha, com a função
  exercida, o status de presença ('Presente', 'Faltou' ou 'Substituido') e,
  quando houve substituição, ``substituto_de_id``/``substituto_de_nome``
  (quem foi substituído, para permitir desfazer).
- ``caixa_pastoral``: livro-caixa interno da pastoral (entradas e saídas).
- ``reunioes``: encontros de formação e ensaios (data, tema e observações).
- ``presencas_reunioes``: vínculo entre uma reunião e os coroinhas presentes
  (``presente = 1`` quando compareceu).

Convenções de status
--------------------
- ``Presente``: o coroinha escalado serviu normalmente.
- ``Faltou``: o coroinha escalado não compareceu.
- ``Substituido``: a vaga foi ocupada por um substituto; a participação
  passa a apontar para o coroinha substituto (que serviu no lugar do
  coroinha original).
"""

from __future__ import annotations

import json
import math
import numbers
import os
import re
import secrets
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator
from zoneinfo import ZoneInfo

import conquistas
import escala_utils as eu
import formacao_utils as fu

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "pastoral.db"

# Fuso oficial da pastoral: o "dia" do limite diário do Quiz vira à meia-noite
# de Brasília, mesmo quando o servidor (Streamlit Cloud) roda em UTC.
try:
    FUSO_PASTORAL = ZoneInfo("America/Sao_Paulo")
except Exception:  # pragma: no cover - ambiente sem tzdata
    FUSO_PASTORAL = timezone(timedelta(hours=-3))


def _agora_pastoral() -> datetime:
    """Data/hora atual no fuso da pastoral (Brasília)."""
    return datetime.now(FUSO_PASTORAL)


def _hoje_pastoral() -> date:
    """Data atual (AAAA-MM-DD) no fuso da pastoral."""
    return _agora_pastoral().date()


class ErroBanco(RuntimeError):
    """Falha de configuração ou de comunicação com o banco (ex.: Supabase)."""


STATUS_VALIDOS = ("Presente", "Faltou", "Substituido")
_STATUS_NORMALIZADO = {
    "presente": "Presente",
    "faltou": "Faltou",
    "substituido": "Substituido",
    "substituído": "Substituido",
}
DIAS_SEMANA = (
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
)
NIVEIS_EXPERIENCIA = ("Iniciante", "Intermediário", "Experiente")
NIVEL_EXPERIENCIA_PADRAO = "Intermediário"
TAMANHOS_TUNICA = ("PP", "P", "M", "G", "GG", "Própria")
TAMANHO_TUNICA_PADRAO = "Não informada"
CARGOS = (
    "Coroinha",
    "Cerimoniário(a)",
    "Coordenador(a)",
    "Coordenador(a) Geral",
)
CARGO_PADRAO = "Coroinha"
TIPOS_MOVIMENTO_CAIXA = ("Entrada", "Saída")
CATEGORIAS_CAIXA = (
    "Geral",
    "Rifa",
    "Doação",
    "Pastelada",
    "Material",
    "Lanche",
    "Evento",
    "Manutenção",
    "Outros",
)
FORMAS_PAGAMENTO = ("", "Dinheiro", "Pix", "Cartão", "Transferência", "Outro")
TIPOS_VESTE = ("Túnica", "Sobrepeliz")
TAMANHOS_ESTOQUE = ("PP", "P", "M", "G", "GG")
ESTADOS_CONSERVACAO = ("Ótimo", "Bom", "Regular", "Ruim")
ACOES_VESTE = ("Retirada", "Devolução")

# Colunas adicionadas nas migrações v2/v3/v4/v6/v7 (usadas também para atualizar
# bancos SQLite já existentes sem apagar dados).
_COLUNAS_COROINHAS_V2 = (
    ("nivel_experiencia", "TEXT DEFAULT 'Intermediário'"),
    ("restricoes_dias", "TEXT"),
    ("indisponivel_ate", "TEXT"),
)
_COLUNAS_COROINHAS_V3 = (
    ("pontos_quiz", "INTEGER DEFAULT 0"),
)
_COLUNAS_COROINHAS_V4 = (
    ("tamanho_tunica", "TEXT DEFAULT 'Não informada'"),
)
_COLUNAS_COROINHAS_V6 = (
    ("data_ingresso", "TEXT"),
)
_COLUNAS_COROINHAS_V7 = (
    ("cargo", "TEXT DEFAULT 'Coroinha'"),
)
_COLUNAS_COROINHAS_V11 = (
    ("tamanho_sobrepeliz", "TEXT DEFAULT 'Não informada'"),
)
_COLUNAS_CAIXA_V11 = (
    ("categoria", "TEXT DEFAULT 'Geral'"),
    ("forma_pagamento", "TEXT DEFAULT ''"),
    ("comprovante", "TEXT DEFAULT ''"),
    ("campanha_id", "INTEGER"),
    ("criado_em", "TEXT"),
    ("atualizado_em", "TEXT"),
)
_COLUNAS_ESCALAS_V8 = (
    ("chamada_realizada", "INTEGER NOT NULL DEFAULT 0"),
)
_COLUNAS_PARTICIPACOES_V8 = (
    ("substituto_de_id", "INTEGER"),
    ("substituto_de_nome", "TEXT"),
)
_COLUNAS_ESCALAS_V10 = (
    ("horario", "TEXT"),
    ("observacoes", "TEXT"),
    ("tipo_celebracao", "TEXT"),
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS coroinhas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    data_nascimento TEXT,
    data_ingresso TEXT,
    nome_pai TEXT,
    nome_mae TEXT,
    telefone_pais TEXT,
    foto_path TEXT,
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    nivel_experiencia TEXT DEFAULT 'Intermediário',
    restricoes_dias TEXT,
    indisponivel_ate TEXT,
    pontos_quiz INTEGER DEFAULT 0,
    tamanho_tunica TEXT DEFAULT 'Não informada',
    tamanho_sobrepeliz TEXT DEFAULT 'Não informada',
    cargo TEXT DEFAULT 'Coroinha'
);

CREATE TABLE IF NOT EXISTS escalas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data_missa TEXT NOT NULL,
    dia_semana TEXT,
    capela TEXT,
    responsaveis TEXT,
    funcoes_json TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    chamada_realizada INTEGER NOT NULL DEFAULT 0,
    horario TEXT,
    observacoes TEXT,
    tipo_celebracao TEXT
);

CREATE TABLE IF NOT EXISTS participacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    escala_id INTEGER NOT NULL,
    coroinha_id INTEGER NOT NULL,
    funcao TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Presente'
        CHECK (status IN ('Presente', 'Faltou', 'Substituido')),
    substituto_de_id INTEGER,
    substituto_de_nome TEXT,
    FOREIGN KEY (escala_id) REFERENCES escalas (id) ON DELETE CASCADE,
    FOREIGN KEY (coroinha_id) REFERENCES coroinhas (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_participacoes_escala
    ON participacoes (escala_id);
CREATE INDEX IF NOT EXISTS idx_participacoes_coroinha
    ON participacoes (coroinha_id);

CREATE TABLE IF NOT EXISTS caixa_pastoral (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data_movimento TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('Entrada', 'Saída')),
    descricao TEXT NOT NULL,
    valor REAL NOT NULL,
    responsavel TEXT,
    categoria TEXT DEFAULT 'Geral',
    forma_pagamento TEXT DEFAULT '',
    comprovante TEXT DEFAULT '',
    campanha_id INTEGER,
    criado_em TEXT,
    atualizado_em TEXT
);

CREATE INDEX IF NOT EXISTS idx_caixa_pastoral_data
    ON caixa_pastoral (data_movimento);

CREATE TABLE IF NOT EXISTS caixa_historico (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    movimento_id INTEGER,
    acao TEXT NOT NULL,
    data_hora TEXT NOT NULL,
    dados_anteriores TEXT,
    dados_novos TEXT
);

CREATE INDEX IF NOT EXISTS idx_caixa_historico_movimento
    ON caixa_historico (movimento_id);

CREATE TABLE IF NOT EXISTS campanhas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    descricao TEXT,
    meta REAL NOT NULL DEFAULT 0,
    data_inicio TEXT,
    data_fim TEXT,
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    criado_em TEXT
);

CREATE TABLE IF NOT EXISTS estoque_vestes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo_veste TEXT NOT NULL CHECK (tipo_veste IN ('Túnica', 'Sobrepeliz')),
    tamanho TEXT NOT NULL,
    quantidade INTEGER NOT NULL DEFAULT 0,
    em_lavagem INTEGER NOT NULL DEFAULT 0,
    UNIQUE (tipo_veste, tamanho)
);

CREATE TABLE IF NOT EXISTS movimentacoes_vestes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coroinha_id INTEGER,
    coroinha_nome TEXT,
    tipo_veste TEXT NOT NULL CHECK (tipo_veste IN ('Túnica', 'Sobrepeliz')),
    tamanho TEXT NOT NULL,
    acao TEXT NOT NULL CHECK (acao IN ('Retirada', 'Devolução')),
    data_movimento TEXT NOT NULL,
    estado_conservacao TEXT,
    observacoes TEXT,
    criado_em TEXT,
    FOREIGN KEY (coroinha_id) REFERENCES coroinhas (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_movimentacoes_vestes_coroinha
    ON movimentacoes_vestes (coroinha_id);

CREATE TABLE IF NOT EXISTS reunioes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data_reuniao TEXT NOT NULL,
    tema TEXT NOT NULL,
    observacoes TEXT
);

CREATE TABLE IF NOT EXISTS presencas_reunioes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reuniao_id INTEGER NOT NULL,
    coroinha_id INTEGER NOT NULL,
    presente INTEGER NOT NULL DEFAULT 1 CHECK (presente IN (0, 1)),
    FOREIGN KEY (reuniao_id) REFERENCES reunioes (id) ON DELETE CASCADE,
    FOREIGN KEY (coroinha_id) REFERENCES coroinhas (id) ON DELETE CASCADE,
    UNIQUE (reuniao_id, coroinha_id)
);

CREATE INDEX IF NOT EXISTS idx_presencas_reunioes_reuniao
    ON presencas_reunioes (reuniao_id);
CREATE INDEX IF NOT EXISTS idx_presencas_reunioes_coroinha
    ON presencas_reunioes (coroinha_id);

CREATE TABLE IF NOT EXISTS quiz_tentativas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coroinha_id INTEGER NOT NULL,
    data_hora TEXT NOT NULL,
    data_iso TEXT NOT NULL,
    nivel TEXT,
    acertos INTEGER NOT NULL DEFAULT 0,
    total INTEGER NOT NULL DEFAULT 0,
    vale_pontos INTEGER NOT NULL DEFAULT 1 CHECK (vale_pontos IN (0, 1)),
    pontos_creditados INTEGER NOT NULL DEFAULT 0,
    erros_json TEXT,
    FOREIGN KEY (coroinha_id) REFERENCES coroinhas (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_quiz_tentativas_coroinha
    ON quiz_tentativas (coroinha_id);
CREATE INDEX IF NOT EXISTS idx_quiz_tentativas_data
    ON quiz_tentativas (coroinha_id, data_iso);

CREATE TABLE IF NOT EXISTS guia_progresso (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coroinha_id INTEGER NOT NULL DEFAULT 0,
    item_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('estudei', 'revisar')),
    atualizado_em TEXT NOT NULL,
    UNIQUE (coroinha_id, item_id)
);

CREATE TABLE IF NOT EXISTS portal_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    coroinha_id INTEGER NOT NULL UNIQUE,
    token TEXT NOT NULL UNIQUE,
    criado_em TEXT NOT NULL,
    FOREIGN KEY (coroinha_id) REFERENCES coroinhas (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_portal_links_token
    ON portal_links (token);
"""


# ---------------------------------------------------------------------------
# Infraestrutura
# ---------------------------------------------------------------------------

def _db_path() -> Path:
    """Caminho do banco em uso (ambiente > padrão do projeto)."""
    return Path(os.environ.get("PASTORAL_DB_PATH") or DB_PATH)


def _ler_segredo(nome: str) -> str | None:
    """Lê um segredo de ``st.secrets`` (Streamlit Cloud) ou do ambiente."""
    try:
        import streamlit as st

        valor = st.secrets.get(nome)
        if valor:
            return str(valor).strip()
    except Exception:
        pass
    valor = os.environ.get(nome)
    if valor and str(valor).strip():
        return str(valor).strip()
    return None


def _config_supabase() -> tuple[str, str] | None:
    """Retorna ``(url, chave)`` do Supabase quando configurado, ou ``None``."""
    url = _ler_segredo("SUPABASE_URL")
    chave = _ler_segredo("SUPABASE_KEY")
    if url and chave:
        return url.rstrip("/"), chave
    if url or chave:
        raise ErroBanco(
            "Configuração do Supabase incompleta: defina SUPABASE_URL e SUPABASE_KEY "
            "(os dois) em st.secrets ou nas variáveis de ambiente."
        )
    return None


def usando_supabase() -> bool:
    """``True`` quando as credenciais do Supabase estão configuradas."""
    return _config_supabase() is not None


def backend_atual() -> str:
    """Nome do backend em uso: ``'supabase'`` ou ``'sqlite'``."""
    return "supabase" if usando_supabase() else "sqlite"


def descricao_backend() -> str:
    """Texto amigável indicando onde os dados estão salvos."""
    if usando_supabase():
        return "Supabase (nuvem) — dados e fotos salvos online"
    return "SQLite local (arquivo pastoral.db)"


def _modulo_supabase():
    """Importa o backend Supabase apenas quando necessário."""
    try:
        import supabase_backend
    except ImportError as exc:  # pragma: no cover - arquivo sempre presente no projeto
        raise ErroBanco(
            "O arquivo supabase_backend.py não foi encontrado junto do database.py."
        ) from exc
    return supabase_backend


@contextmanager
def _conectar() -> Iterator[sqlite3.Connection]:
    """Abre uma conexão, confirma (commit) ou desfaz (rollback) e fecha."""
    caminho = _db_path()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(caminho, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _para_int(valor: Any, campo: str = "id") -> int:
    """Converte ids (inclusive numpy.int64) para ``int`` com erro amigável."""
    try:
        return int(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{campo} inválido: {valor!r}") from exc


def _limpar_texto(valor: Any) -> str | None:
    """Remove espaços das pontas; texto vazio vira ``None``."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def _normalizar_data(valor: Any) -> str | None:
    """Converte ``date``/``datetime`` para ISO (YYYY-MM-DD); strings são mantidas."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    texto = str(valor).strip()
    return texto or None


def _normalizar_data_ingresso(valor: Any) -> str | None:
    """Valida a data de ingresso/investidura (opcional) em formato ISO.

    Aceita ``date``/``datetime``, ``AAAA-MM-DD``, ``DD/MM/AAAA`` ou apenas o
    ano ``AAAA`` (interpretado como 1º de janeiro daquele ano); vazio vira
    ``None``. Rejeita datas fora do intervalo de 1950 até hoje.
    """
    if valor is None:
        return None
    data_ingresso: date
    if isinstance(valor, datetime):
        data_ingresso = valor.date()
    elif isinstance(valor, date):
        data_ingresso = valor
    else:
        texto = str(valor).strip()
        if not texto:
            return None
        data_ingresso = None  # type: ignore[assignment]
        formatos: list[tuple[str, int]] = [
            ("%Y-%m-%d", 10),
            ("%d/%m/%Y", 10),
        ]
        if len(texto) == 4 and texto.isdigit():
            formatos.append(("%Y", 4))
        for formato, recorte in formatos:
            try:
                data_ingresso = datetime.strptime(
                    texto[:recorte], formato
                ).date()
                break
            except ValueError:
                continue
        if data_ingresso is None:
            raise ValueError(
                f"Data de ingresso inválida: {valor!r}. Use DD/MM/AAAA, "
                "AAAA-MM-DD ou apenas o ano (AAAA)."
            )
    if data_ingresso < date(1950, 1, 1) or data_ingresso > date.today():
        raise ValueError(
            "Data de ingresso fora do intervalo permitido (1950 até hoje)."
        )
    return data_ingresso.isoformat()


def _data_ingresso_segura(valor: Any) -> str | None:
    """Normaliza a data de ingresso lida do banco sem falhar com valor antigo."""
    try:
        return _normalizar_data_ingresso(valor)
    except ValueError:
        return None


def _sem_acento(texto: Any) -> str:
    """Devolve o texto em minúsculas e sem acentos (para comparações)."""
    base = unicodedata.normalize("NFKD", str(texto or ""))
    return "".join(c for c in base if not unicodedata.combining(c)).casefold()


def _chave_nome_coroinha(nome: Any) -> str:
    """Nome normalizado (sem acentos, caixa e espaços extras) para duplicidade."""
    limpo = _limpar_texto(nome) or ""
    return re.sub(r"\s+", " ", _sem_acento(limpo)).strip()


def _normalizar_telefone(telefone: Any) -> str | None:
    """Valida e padroniza o telefone/WhatsApp dos pais.

    Vazio/``None`` continua vazio. Aceita DDD + número com 10 ou 11 dígitos
    (com ou sem formatação e com prefixo +55 opcional) e devolve no formato
    ``(DD) XXXX-XXXX`` ou ``(DD) XXXXX-XXXX``.
    """
    if telefone is None:
        return None
    texto = str(telefone).strip()
    if not texto:
        return None
    digitos = re.sub(r"\D", "", texto)
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        digitos = digitos[2:]
    if len(digitos) == 10:
        return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"
    if len(digitos) == 11:
        return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
    raise ValueError(
        "Telefone/WhatsApp dos pais inválido: informe DDD + número com 10 ou "
        f"11 dígitos (recebido: {telefone!r})."
    )


_MSG_EXCLUSAO_COM_HISTORICO = (
    "Não é possível excluir este coroinha porque ele possui histórico em "
    "escalas, chamadas ou reuniões. Use a opção Inativar para preservar o "
    "histórico."
)


def _erro_nome_coroinha_duplicado(nome_existente: Any) -> ValueError:
    """Erro padronizado de nome repetido no cadastro de coroinhas."""
    return ValueError(
        f"Já existe um coroinha cadastrado com o nome "
        f"“{nome_existente}”. Verifique se não é um cadastro duplicado."
    )


def _validar_nome_coroinha_unico(
    conn: sqlite3.Connection, nome: str, ignorar_id: int | None = None
) -> None:
    """Impede dois cadastros com o mesmo nome (sem diferenciar acentos/caixa)."""
    chave = _chave_nome_coroinha(nome)
    if not chave:
        return
    if ignorar_id is None:
        linhas = conn.execute("SELECT id, nome FROM coroinhas").fetchall()
    else:
        linhas = conn.execute(
            "SELECT id, nome FROM coroinhas WHERE id <> ?", (int(ignorar_id),)
        ).fetchall()
    for linha in linhas:
        if _chave_nome_coroinha(linha["nome"]) == chave:
            raise _erro_nome_coroinha_duplicado(linha["nome"])


def _normalizar_nivel_experiencia(valor: Any) -> str:
    """Valida o nível de experiência; vazio assume 'Intermediário'."""
    if valor is None or not str(valor).strip():
        return NIVEL_EXPERIENCIA_PADRAO
    chave = _sem_acento(str(valor).strip())
    for nivel in NIVEIS_EXPERIENCIA:
        if _sem_acento(nivel) == chave:
            return nivel
    raise ValueError(
        f"Nível de experiência inválido: {valor!r}. "
        f"Valores aceitos: {', '.join(NIVEIS_EXPERIENCIA)}."
    )


def _nivel_experiencia_seguro(valor: Any) -> str:
    """Normaliza o nível lido do banco sem falhar com valor antigo/inválido."""
    try:
        return _normalizar_nivel_experiencia(valor)
    except ValueError:
        return NIVEL_EXPERIENCIA_PADRAO


def _normalizar_tamanho_tunica(valor: Any) -> str:
    """Valida o tamanho da veste; vazio assume 'Não informada'."""
    if valor is None or not str(valor).strip():
        return TAMANHO_TUNICA_PADRAO
    chave = _sem_acento(str(valor).strip())
    if chave == _sem_acento(TAMANHO_TUNICA_PADRAO):
        return TAMANHO_TUNICA_PADRAO
    for tamanho in TAMANHOS_TUNICA:
        if _sem_acento(tamanho) == chave:
            return tamanho
    raise ValueError(
        f"Tamanho da veste inválido: {valor!r}. "
        f"Valores aceitos: {', '.join(TAMANHOS_TUNICA)}."
    )


def _tamanho_tunica_seguro(valor: Any) -> str:
    """Normaliza o tamanho lido do banco sem falhar com valor inválido."""
    try:
        return _normalizar_tamanho_tunica(valor)
    except ValueError:
        return TAMANHO_TUNICA_PADRAO


def _normalizar_tamanho_sobrepeliz(valor: Any) -> str:
    """Valida o tamanho da sobrepeliz; vazio assume 'Não informada'."""
    return _normalizar_tamanho_tunica(valor)


def _tamanho_sobrepeliz_seguro(valor: Any) -> str:
    """Normaliza o tamanho da sobrepeliz lido do banco sem falhar."""
    try:
        return _normalizar_tamanho_sobrepeliz(valor)
    except ValueError:
        return TAMANHO_TUNICA_PADRAO


def _normalizar_categoria_caixa(valor: Any) -> str:
    """Normaliza a categoria do movimento (vazio = 'Geral')."""
    texto = " ".join(str(valor or "").split())
    if not texto:
        return "Geral"
    chave = _sem_acento(texto)
    for categoria in CATEGORIAS_CAIXA:
        if _sem_acento(categoria) == chave:
            return categoria
    if len(texto) > 60:
        raise ValueError("A categoria do movimento deve ter até 60 caracteres.")
    return texto


def _normalizar_forma_pagamento_caixa(valor: Any) -> str:
    """Normaliza a forma de pagamento (vazio é permitido)."""
    texto = " ".join(str(valor or "").split())
    if not texto:
        return ""
    chave = _sem_acento(texto)
    for forma in FORMAS_PAGAMENTO:
        if forma and _sem_acento(forma) == chave:
            return forma
    if len(texto) > 40:
        raise ValueError("A forma de pagamento deve ter até 40 caracteres.")
    return texto


def _normalizar_comprovante(valor: Any) -> str:
    """Limpa a referência do comprovante (nome do arquivo ou link)."""
    texto = " ".join(str(valor or "").split())
    if len(texto) > 300:
        raise ValueError("A referência do comprovante deve ter até 300 caracteres.")
    return texto


def _normalizar_tipo_veste(valor: Any) -> str:
    """Valida o tipo de veste ('Túnica' ou 'Sobrepeliz')."""
    chave = _sem_acento(valor)
    for tipo in TIPOS_VESTE:
        if _sem_acento(tipo) == chave:
            return tipo
    raise ValueError(
        f"Tipo de veste inválido: {valor!r}. Valores aceitos: {', '.join(TIPOS_VESTE)}."
    )


def _normalizar_tamanho_estoque(valor: Any) -> str:
    """Valida um tamanho de estoque (PP, P, M, G ou GG)."""
    chave = _sem_acento(valor).upper()
    for tamanho in TAMANHOS_ESTOQUE:
        if _sem_acento(tamanho).upper() == chave:
            return tamanho
    raise ValueError(
        f"Tamanho de estoque inválido: {valor!r}. "
        f"Valores aceitos: {', '.join(TAMANHOS_ESTOQUE)}."
    )


def _normalizar_acao_veste(valor: Any) -> str:
    """Valida a ação de vestes ('Retirada' ou 'Devolução')."""
    chave = _sem_acento(valor)
    for acao in ACOES_VESTE:
        if _sem_acento(acao) == chave:
            return acao
    raise ValueError(
        f"Ação de veste inválida: {valor!r}. "
        f"Valores aceitos: {', '.join(ACOES_VESTE)}."
    )


def _normalizar_estado_conservacao(valor: Any) -> str:
    """Normaliza o estado de conservação (vazio é permitido)."""
    texto = " ".join(str(valor or "").split())
    if not texto:
        return ""
    chave = _sem_acento(texto)
    for estado in ESTADOS_CONSERVACAO:
        if _sem_acento(estado) == chave:
            return estado
    raise ValueError(
        f"Estado de conservação inválido: {valor!r}. "
        f"Valores aceitos: {', '.join(ESTADOS_CONSERVACAO)}."
    )


def _agora_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


_CARGOS_ALIASES = {
    "coroinha": "Coroinha",
    "coroinhas": "Coroinha",
    "cerimoniario": "Cerimoniário(a)",
    "cerimoniaria": "Cerimoniário(a)",
    "cerimoniario(a)": "Cerimoniário(a)",
    "cerimoniaria(a)": "Cerimoniário(a)",
    "cerimoniarios": "Cerimoniário(a)",
    "cerimoniarias": "Cerimoniário(a)",
    "coordenador": "Coordenador(a)",
    "coordenadora": "Coordenador(a)",
    "coordenador(a)": "Coordenador(a)",
    "coordenadores": "Coordenador(a)",
    "coordenadoras": "Coordenador(a)",
    "coordenador geral": "Coordenador(a) Geral",
    "coordenadora geral": "Coordenador(a) Geral",
    "coordenador(a) geral": "Coordenador(a) Geral",
    "coordenadores geral": "Coordenador(a) Geral",
    "coordenadoras geral": "Coordenador(a) Geral",
    "coordenador(a) geral(a)": "Coordenador(a) Geral",
}


def _normalizar_cargo(valor: Any) -> str:
    """Valida a função/cargo na pastoral; vazio assume 'Coroinha'."""
    if valor is None or not str(valor).strip():
        return CARGO_PADRAO
    chave = " ".join(_sem_acento(str(valor).strip()).split())
    if chave in _CARGOS_ALIASES:
        return _CARGOS_ALIASES[chave]
    for cargo in CARGOS:
        if _sem_acento(cargo) == chave:
            return cargo
    raise ValueError(
        f"Função/cargo inválido: {valor!r}. "
        f"Valores aceitos: {', '.join(CARGOS)}."
    )


def _cargo_seguro(valor: Any) -> str:
    """Normaliza o cargo lido do banco sem falhar com valor antigo/inválido."""
    try:
        return _normalizar_cargo(valor)
    except ValueError:
        return CARGO_PADRAO


def eh_cerimoniario(coroinha: Any) -> bool:
    """Retorna True se o cadastro (dict ou cargo) for de Cerimoniário(a)."""
    cargo = coroinha.get("cargo") if isinstance(coroinha, dict) else coroinha
    return _cargo_seguro(cargo) == "Cerimoniário(a)"


def eh_coordenador(coroinha: Any) -> bool:
    """Retorna True se o cadastro (dict ou cargo) for de coordenação."""
    cargo = coroinha.get("cargo") if isinstance(coroinha, dict) else coroinha
    return _cargo_seguro(cargo) in ("Coordenador(a)", "Coordenador(a) Geral")


def eh_coordenador_geral(coroinha: Any) -> bool:
    """Retorna True se o cadastro (dict ou cargo) for de Coordenador(a) Geral."""
    cargo = coroinha.get("cargo") if isinstance(coroinha, dict) else coroinha
    return _cargo_seguro(cargo) == "Coordenador(a) Geral"


def _normalizar_tipo_movimento(tipo: Any) -> str:
    """Valida o tipo de movimento do caixa ('Entrada' ou 'Saída')."""
    chave = _sem_acento(str(tipo).strip()) if tipo is not None else ""
    for opcao in TIPOS_MOVIMENTO_CAIXA:
        if _sem_acento(opcao) == chave:
            return opcao
    raise ValueError(
        f"Tipo de movimento inválido: {tipo!r}. "
        f"Valores aceitos: {', '.join(TIPOS_MOVIMENTO_CAIXA)}."
    )


def _normalizar_valor_movimento(valor: Any) -> float:
    """Converte o valor do movimento para ``float`` positivo (2 casas)."""
    if isinstance(valor, bool) or valor is None:
        raise ValueError(f"Valor do movimento inválido: {valor!r}.")
    if isinstance(valor, str):
        texto = valor.replace("R$", "").replace(" ", "").strip()
        if not texto:
            raise ValueError("Informe o valor do movimento.")
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        try:
            numero = float(texto)
        except ValueError as exc:
            raise ValueError(f"Valor do movimento inválido: {valor!r}.") from exc
    else:
        try:
            numero = float(valor)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Valor do movimento inválido: {valor!r}.") from exc
    if not math.isfinite(numero):
        raise ValueError(f"Valor do movimento inválido: {valor!r}.")
    numero = round(numero, 2)
    if numero <= 0:
        raise ValueError("O valor do movimento deve ser maior que zero.")
    return numero


def _normalizar_data_movimento(valor: Any) -> str:
    """Valida a data do movimento no formato ISO (AAAA-MM-DD)."""
    data_iso = _normalizar_data(valor)
    if not data_iso:
        raise ValueError("A data do movimento é obrigatória.")
    try:
        datetime.strptime(data_iso, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(
            f"Data do movimento inválida: {valor!r}. Use o formato AAAA-MM-DD."
        ) from exc
    return data_iso


def _normalizar_data_reuniao(valor: Any) -> str:
    """Valida a data da reunião no formato ISO (AAAA-MM-DD)."""
    data_iso = _normalizar_data(valor)
    if not data_iso:
        raise ValueError("A data da reunião é obrigatória.")
    try:
        datetime.strptime(data_iso, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(
            f"Data da reunião inválida: {valor!r}. Use o formato AAAA-MM-DD."
        ) from exc
    return data_iso


def _dia_semana_por_data(data_iso: str) -> str | None:
    """Calcula o dia da semana em português a partir de uma data ISO."""
    try:
        return DIAS_SEMANA[datetime.strptime(data_iso[:10], "%Y-%m-%d").weekday()]
    except (TypeError, ValueError):
        return None


def _validar_status(status: Any) -> str:
    """Valida e devolve o status no formato canônico."""
    chave = str(status).strip().lower() if status is not None else ""
    if chave not in _STATUS_NORMALIZADO:
        raise ValueError(
            f"Status inválido: {status!r}. Valores aceitos: {', '.join(STATUS_VALIDOS)}."
        )
    return _STATUS_NORMALIZADO[chave]


def _normalizar_funcoes(valor: Any) -> dict[str, Any]:
    """Aceita um dicionário ou uma string JSON e devolve sempre um dicionário."""
    if valor is None:
        return {}
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return {}
        try:
            valor = json.loads(texto)
        except json.JSONDecodeError as exc:
            raise ValueError("funcoes_json inválido: não é um JSON válido.") from exc
    if not isinstance(valor, dict):
        raise ValueError("As funções devem ser um dicionário {função: coroinha}.")
    return dict(valor)


def _parse_funcoes_json(texto: Any) -> dict[str, Any]:
    """Lê ``funcoes_json`` do banco sem levantar erro (retorna {} se falhar)."""
    if not texto:
        return {}
    try:
        valor = json.loads(texto)
    except (TypeError, json.JSONDecodeError):
        return {}
    return valor if isinstance(valor, dict) else {}


def _resolver_coroinha(conn: sqlite3.Connection, referencia: Any) -> tuple[int, str]:
    """Resolve a referência de um coroinha (id ou nome) para ``(id, nome)``."""
    if isinstance(referencia, bool):
        raise ValueError(f"Referência de coroinha inválida: {referencia!r}")

    if isinstance(referencia, numbers.Integral):
        coroinha_id = int(referencia)
        linha = conn.execute(
            "SELECT id, nome FROM coroinhas WHERE id = ?", (coroinha_id,)
        ).fetchone()
        if linha is None:
            raise ValueError(f"Coroinha com id {coroinha_id} não encontrado.")
        return int(linha["id"]), str(linha["nome"])

    texto = str(referencia).strip()
    if not texto:
        raise ValueError("Referência de coroinha vazia.")
    if isinstance(referencia, float) and referencia.is_integer():
        texto = str(int(referencia))

    linha = conn.execute(
        "SELECT id, nome FROM coroinhas WHERE nome = ? COLLATE NOCASE ORDER BY id LIMIT 1",
        (texto,),
    ).fetchone()
    if linha is None and texto.lstrip("-").isdigit():
        linha = conn.execute(
            "SELECT id, nome FROM coroinhas WHERE id = ?", (int(texto),)
        ).fetchone()
    if linha is None:
        raise ValueError(f"Coroinha não encontrado: {referencia!r}")
    return int(linha["id"]), str(linha["nome"])


# ---------------------------------------------------------------------------
# Inicialização
# ---------------------------------------------------------------------------

def init_db() -> None:
    """Cria o banco e as tabelas (idempotente; pode ser chamada a cada início).

    No modo Supabase, apenas verifica se as credenciais e as tabelas estão
    acessíveis (as tabelas são criadas pelo script ``supabase_schema.sql``).
    """
    if _config_supabase() is not None:
        _modulo_supabase().verificar_conexao()
        return
    with _conectar() as conn:
        conn.executescript(_SCHEMA)
        _migrar_coroinhas_sqlite(conn)
        _migrar_escalas_sqlite(conn)
        _migrar_sacristia_sqlite(conn)


def _garantir_colunas_sqlite(
    conn: sqlite3.Connection, tabela: str, colunas: tuple[tuple[str, str], ...]
) -> bool:
    """Acrescenta as colunas que faltam em uma tabela; retorna se mudou algo."""
    existentes = {
        str(linha["name"]) for linha in conn.execute(f"PRAGMA table_info({tabela})")
    }
    alterou = False
    for coluna, definicao in colunas:
        if coluna not in existentes:
            conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
            alterou = True
    return alterou


def _migrar_coroinhas_sqlite(conn: sqlite3.Connection) -> None:
    """Acrescenta colunas novas em bancos SQLite antigos, sem apagar dados."""
    _garantir_colunas_sqlite(
        conn,
        "coroinhas",
        (
            *_COLUNAS_COROINHAS_V2,
            *_COLUNAS_COROINHAS_V3,
            *_COLUNAS_COROINHAS_V4,
            *_COLUNAS_COROINHAS_V6,
            *_COLUNAS_COROINHAS_V7,
            *_COLUNAS_COROINHAS_V11,
        ),
    )


def _migrar_sacristia_sqlite(conn: sqlite3.Connection) -> None:
    """Migração v11 (sobrepeliz, categorias do caixa, campanhas e vestes)."""
    _garantir_colunas_sqlite(conn, "caixa_pastoral", _COLUNAS_CAIXA_V11)


def _migrar_escalas_sqlite(conn: sqlite3.Connection) -> None:
    """Migração v8 (chamada/substituição) e v10 (horário/observações)."""
    adicionou_chamada = _garantir_colunas_sqlite(
        conn, "escalas", _COLUNAS_ESCALAS_V8
    )
    _garantir_colunas_sqlite(conn, "escalas", _COLUNAS_ESCALAS_V10)
    _garantir_colunas_sqlite(conn, "participacoes", _COLUNAS_PARTICIPACOES_V8)
    if adicionou_chamada:
        # Escalas antigas que já tinham faltas/substituições passam a constar
        # como chamadas realizadas (só o padrão 'Presente' segue pendente).
        conn.execute(
            """
            UPDATE escalas
            SET chamada_realizada = 1
            WHERE EXISTS (
                SELECT 1 FROM participacoes p
                WHERE p.escala_id = escalas.id AND p.status <> 'Presente'
            )
            """
        )


# ---------------------------------------------------------------------------
# Coroinhas
# ---------------------------------------------------------------------------

def adicionar_coroinha(
    nome: str,
    data_nascimento: Any = None,
    nome_pai: str | None = None,
    nome_mae: str | None = None,
    telefone_pais: str | None = None,
    foto_path: str | None = None,
    ativo: int | bool = 1,
    nivel_experiencia: str | None = NIVEL_EXPERIENCIA_PADRAO,
    restricoes_dias: str | None = None,
    indisponivel_ate: Any = None,
    tamanho_tunica: str | None = TAMANHO_TUNICA_PADRAO,
    data_ingresso: Any = None,
    cargo: str | None = CARGO_PADRAO,
    tamanho_sobrepeliz: str | None = TAMANHO_TUNICA_PADRAO,
) -> int:
    """Cadastra um coroinha e retorna o id gerado.

    ``nivel_experiencia`` aceita 'Iniciante', 'Intermediário' (padrão) ou
    'Experiente'. ``restricoes_dias`` guarda a disponibilidade de dias (ex.:
    'Apenas Domingos'; vazio = todos os dias) e ``indisponivel_ate`` é uma data
    ISO (YYYY-MM-DD) ou vazio. ``tamanho_tunica`` aceita 'PP', 'P', 'M', 'G',
    'GG' ou 'Própria' (padrão 'Não informada'). ``data_ingresso`` é a data
    opcional de ingresso/investidura na pastoral (ISO YYYY-MM-DD). ``cargo``
    aceita 'Coroinha' (padrão), 'Cerimoniário(a)', 'Coordenador(a)' ou
    'Coordenador(a) Geral'.
    """
    nivel = _normalizar_nivel_experiencia(nivel_experiencia)
    tamanho = _normalizar_tamanho_tunica(tamanho_tunica)
    tamanho_sobrepeliz_norm = _normalizar_tamanho_sobrepeliz(tamanho_sobrepeliz)
    data_ingresso_iso = _normalizar_data_ingresso(data_ingresso)
    cargo_normalizado = _normalizar_cargo(cargo)
    telefone_normalizado = _normalizar_telefone(telefone_pais)
    if _config_supabase() is not None:
        return _modulo_supabase().adicionar_coroinha(
            nome, data_nascimento, nome_pai, nome_mae, telefone_normalizado, foto_path,
            ativo, nivel, restricoes_dias, indisponivel_ate, tamanho,
            data_ingresso_iso, cargo_normalizado, tamanho_sobrepeliz_norm,
        )
    nome_limpo = _limpar_texto(nome)
    if not nome_limpo:
        raise ValueError("O nome do coroinha é obrigatório.")

    with _conectar() as conn:
        _validar_nome_coroinha_unico(conn, nome_limpo)
        cursor = conn.execute(
            """
            INSERT INTO coroinhas
                (nome, data_nascimento, data_ingresso, nome_pai, nome_mae,
                 telefone_pais, foto_path, ativo, nivel_experiencia,
                 restricoes_dias, indisponivel_ate, tamanho_tunica, cargo,
                 tamanho_sobrepeliz)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nome_limpo,
                _normalizar_data(data_nascimento),
                data_ingresso_iso,
                _limpar_texto(nome_pai),
                _limpar_texto(nome_mae),
                telefone_normalizado,
                _limpar_texto(foto_path),
                1 if ativo else 0,
                nivel,
                _limpar_texto(restricoes_dias),
                _normalizar_data(indisponivel_ate),
                tamanho,
                cargo_normalizado,
                tamanho_sobrepeliz_norm,
            ),
        )
        return int(cursor.lastrowid)


def listar_coroinhas(somente_ativos: bool = False) -> list[dict[str, Any]]:
    """Lista os coroinhas em ordem alfabética.

    Com ``somente_ativos=True``, retorna apenas os que têm ``ativo = 1``.
    """
    if _config_supabase() is not None:
        return _modulo_supabase().listar_coroinhas(somente_ativos)
    sql = (
        "SELECT id, nome, data_nascimento, data_ingresso, nome_pai, nome_mae, "
        "telefone_pais, foto_path, ativo, nivel_experiencia, restricoes_dias, "
        "indisponivel_ate, pontos_quiz, tamanho_tunica, tamanho_sobrepeliz, "
        "cargo FROM coroinhas"
    )
    if somente_ativos:
        sql += " WHERE ativo = 1"
    sql += " ORDER BY nome COLLATE NOCASE, id"

    with _conectar() as conn:
        linhas = conn.execute(sql).fetchall()
    return [_normalizar_coroinha_linha(linha) for linha in linhas]


def _normalizar_coroinha_linha(linha: Any) -> dict[str, Any]:
    """Normaliza uma linha/dicionário de coroinha lida do banco SQLite."""
    item = dict(linha)
    item["nivel_experiencia"] = _nivel_experiencia_seguro(item.get("nivel_experiencia"))
    item["pontos_quiz"] = int(item.get("pontos_quiz") or 0)
    item["tamanho_tunica"] = _tamanho_tunica_seguro(item.get("tamanho_tunica"))
    item["tamanho_sobrepeliz"] = _tamanho_sobrepeliz_seguro(
        item.get("tamanho_sobrepeliz")
    )
    item["data_ingresso"] = _data_ingresso_segura(item.get("data_ingresso"))
    item["cargo"] = _cargo_seguro(item.get("cargo"))
    return item


def atualizar_status_coroinha(coroinha_id: int, ativo: int | bool) -> bool:
    """Ativa (``ativo=1``) ou desativa (``ativo=0``) um coroinha.

    Retorna ``True`` se o coroinha existe e foi atualizado; ``False`` caso contrário.
    """
    coroinha_id = _para_int(coroinha_id, "coroinha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().atualizar_status_coroinha(coroinha_id, ativo)
    with _conectar() as conn:
        cursor = conn.execute(
            "UPDATE coroinhas SET ativo = ? WHERE id = ?",
            (1 if ativo else 0, coroinha_id),
        )
        return cursor.rowcount > 0


# Sentinela usada em ``atualizar_coroinha`` para diferenciar "não alterar este
# campo" de "limpar este campo" (None ou string vazia).
_NAO_INFORMADO: Any = object()


def atualizar_coroinha(
    coroinha_id: int,
    nome: Any = _NAO_INFORMADO,
    data_nascimento: Any = _NAO_INFORMADO,
    nome_pai: Any = _NAO_INFORMADO,
    nome_mae: Any = _NAO_INFORMADO,
    telefone_pais: Any = _NAO_INFORMADO,
    foto_path: Any = _NAO_INFORMADO,
    nivel_experiencia: Any = _NAO_INFORMADO,
    restricoes_dias: Any = _NAO_INFORMADO,
    indisponivel_ate: Any = _NAO_INFORMADO,
    tamanho_tunica: Any = _NAO_INFORMADO,
    data_ingresso: Any = _NAO_INFORMADO,
    cargo: Any = _NAO_INFORMADO,
    tamanho_sobrepeliz: Any = _NAO_INFORMADO,
) -> bool:
    """Atualiza os dados cadastrais de um coroinha (só os campos informados).

    Campos não passados ficam como estão. Passar ``None`` ou ``""`` limpa o
    campo (ex.: remover telefone ou foto); em ``nivel_experiencia``, vazio
    volta ao padrão 'Intermediário' e em ``cargo``, vazio volta a 'Coroinha'.
    ``nome``, quando informado, não pode ficar vazio. Retorna ``True`` se o
    coroinha existe e foi atualizado; ``False`` caso não exista ou se nenhum
    campo tenha sido informado.
    """
    coroinha_id = _para_int(coroinha_id, "coroinha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().atualizar_coroinha(
            coroinha_id,
            nome=nome,
            data_nascimento=data_nascimento,
            nome_pai=nome_pai,
            nome_mae=nome_mae,
            telefone_pais=telefone_pais,
            foto_path=foto_path,
            nivel_experiencia=nivel_experiencia,
            restricoes_dias=restricoes_dias,
            indisponivel_ate=indisponivel_ate,
            tamanho_tunica=tamanho_tunica,
            data_ingresso=data_ingresso,
            cargo=cargo,
            tamanho_sobrepeliz=tamanho_sobrepeliz,
        )

    alteracoes: dict[str, Any] = {}
    if nome is not _NAO_INFORMADO:
        nome_limpo = _limpar_texto(nome)
        if not nome_limpo:
            raise ValueError("O nome do coroinha é obrigatório.")
        alteracoes["nome"] = nome_limpo
    if data_nascimento is not _NAO_INFORMADO:
        alteracoes["data_nascimento"] = _normalizar_data(data_nascimento)
    if nome_pai is not _NAO_INFORMADO:
        alteracoes["nome_pai"] = _limpar_texto(nome_pai)
    if nome_mae is not _NAO_INFORMADO:
        alteracoes["nome_mae"] = _limpar_texto(nome_mae)
    if telefone_pais is not _NAO_INFORMADO:
        alteracoes["telefone_pais"] = telefone_pais
    if foto_path is not _NAO_INFORMADO:
        alteracoes["foto_path"] = _limpar_texto(foto_path)
    if nivel_experiencia is not _NAO_INFORMADO:
        alteracoes["nivel_experiencia"] = _normalizar_nivel_experiencia(nivel_experiencia)
    if restricoes_dias is not _NAO_INFORMADO:
        alteracoes["restricoes_dias"] = _limpar_texto(restricoes_dias)
    if indisponivel_ate is not _NAO_INFORMADO:
        alteracoes["indisponivel_ate"] = _normalizar_data(indisponivel_ate)
    if tamanho_tunica is not _NAO_INFORMADO:
        alteracoes["tamanho_tunica"] = _normalizar_tamanho_tunica(tamanho_tunica)
    if data_ingresso is not _NAO_INFORMADO:
        alteracoes["data_ingresso"] = _normalizar_data_ingresso(data_ingresso)
    if cargo is not _NAO_INFORMADO:
        alteracoes["cargo"] = _normalizar_cargo(cargo)
    if tamanho_sobrepeliz is not _NAO_INFORMADO:
        alteracoes["tamanho_sobrepeliz"] = _normalizar_tamanho_sobrepeliz(
            tamanho_sobrepeliz
        )
    if not alteracoes:
        return False

    with _conectar() as conn:
        atual = conn.execute(
            "SELECT nome, telefone_pais FROM coroinhas WHERE id = ?",
            (coroinha_id,),
        ).fetchone()
        if "nome" in alteracoes:
            if atual is None or _chave_nome_coroinha(
                alteracoes["nome"]
            ) != _chave_nome_coroinha(atual["nome"]):
                _validar_nome_coroinha_unico(
                    conn, alteracoes["nome"], ignorar_id=coroinha_id
                )
        if telefone_pais is not _NAO_INFORMADO:
            try:
                alteracoes["telefone_pais"] = _normalizar_telefone(telefone_pais)
            except ValueError:
                if atual is not None and str(
                    telefone_pais or ""
                ).strip() == str(atual["telefone_pais"] or "").strip():
                    # Dados legados: mantém o telefone antigo sem alteração.
                    alteracoes["telefone_pais"] = atual["telefone_pais"]
                else:
                    raise
        colunas = ", ".join(f"{campo} = ?" for campo in alteracoes)
        cursor = conn.execute(
            f"UPDATE coroinhas SET {colunas} WHERE id = ?",
            (*alteracoes.values(), coroinha_id),
        )
        return cursor.rowcount > 0


def excluir_coroinha(coroinha_id: int) -> bool:
    """Remove definitivamente um coroinha sem histórico.

    Retorna ``True`` se ele existia e foi removido; ``False`` caso não exista.
    Levanta ``ValueError`` quando há participações em escalas/chamadas ou
    presenças em reuniões (inclusive como coroinha substituído), para preservar
    o histórico; nesses casos o correto é inativar o cadastro.
    """
    coroinha_id = _para_int(coroinha_id, "coroinha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().excluir_coroinha(coroinha_id)
    with _conectar() as conn:
        existe = conn.execute(
            "SELECT id FROM coroinhas WHERE id = ?", (coroinha_id,)
        ).fetchone()
        if existe is None:
            return False
        tem_escala = conn.execute(
            "SELECT 1 FROM participacoes WHERE coroinha_id = ? "
            "OR substituto_de_id = ? LIMIT 1",
            (coroinha_id, coroinha_id),
        ).fetchone()
        tem_reuniao = conn.execute(
            "SELECT 1 FROM presencas_reunioes WHERE coroinha_id = ? LIMIT 1",
            (coroinha_id,),
        ).fetchone()
        if tem_escala or tem_reuniao:
            raise ValueError(_MSG_EXCLUSAO_COM_HISTORICO)
        conn.execute(
            "DELETE FROM guia_progresso WHERE coroinha_id = ?", (coroinha_id,)
        )
        cursor = conn.execute("DELETE FROM coroinhas WHERE id = ?", (coroinha_id,))
        return cursor.rowcount > 0


def atualizar_tamanho_tunica(coroinha_id: int, tamanho: Any) -> bool:
    """Atualiza só o tamanho da veste (``tamanho_tunica``) de um coroinha.

    Aceita 'PP', 'P', 'M', 'G', 'GG', 'Própria' ou 'Não informada' (vazio
    também volta para 'Não informada'). Retorna ``True`` se o coroinha existe
    e foi atualizado; ``False`` caso não exista.
    """
    return atualizar_coroinha(coroinha_id, tamanho_tunica=tamanho)


def atualizar_tamanho_sobrepeliz(coroinha_id: int, tamanho: Any) -> bool:
    """Atualiza só o tamanho da sobrepeliz (``tamanho_sobrepeliz``)."""
    return atualizar_coroinha(coroinha_id, tamanho_sobrepeliz=tamanho)


def adicionar_pontos_quiz(coroinha_id: int, pontos: int) -> int:
    """Soma ``pontos`` ao placar do Quiz dos Coroinhas e devolve o total novo.

    Os pontos do quiz são um bônus separado no ranking e não alteram a
    contagem oficial de missas servidas. Levanta ``ValueError`` se a pontuação
    for inválida/negativa ou se o coroinha não existir.
    """
    coroinha_id = _para_int(coroinha_id, "coroinha_id")
    if isinstance(pontos, bool):
        raise ValueError(f"Pontuação do quiz inválida: {pontos!r}.")
    try:
        pontos_int = int(pontos)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Pontuação do quiz inválida: {pontos!r}.") from exc
    if pontos_int < 0:
        raise ValueError("A pontuação do quiz não pode ser negativa.")
    if _config_supabase() is not None:
        return _modulo_supabase().adicionar_pontos_quiz(coroinha_id, pontos_int)
    with _conectar() as conn:
        linha = conn.execute(
            "SELECT COALESCE(pontos_quiz, 0) AS total FROM coroinhas WHERE id = ?",
            (coroinha_id,),
        ).fetchone()
        if linha is None:
            raise ValueError(f"Coroinha com id {coroinha_id} não encontrado.")
        novo_total = int(linha["total"]) + pontos_int
        conn.execute(
            "UPDATE coroinhas SET pontos_quiz = ? WHERE id = ?",
            (novo_total, coroinha_id),
        )
        return novo_total


# ---------------------------------------------------------------------------
# Quiz: histórico de tentativas, limite diário e estatísticas
# ---------------------------------------------------------------------------

def _preparar_momento_quiz(quando: Any = None) -> tuple[str, str]:
    """Devolve ``(data_hora_iso, data_iso)`` para registrar uma tentativa.

    Datas/horas com fuso (aware) são convertidas para o fuso da pastoral
    (Brasília). Datas/horas sem fuso são tratadas como horário local da
    pastoral. Quando ``quando`` é omitido, usa o relógio de Brasília.
    """
    if quando is None:
        momento = _agora_pastoral()
    elif isinstance(quando, datetime):
        momento = quando
    elif isinstance(quando, date):
        momento = datetime.combine(quando, datetime.min.time())
    elif isinstance(quando, str) and quando.strip():
        try:
            momento = datetime.fromisoformat(quando.strip())
        except ValueError as exc:
            raise ValueError(f"Data/hora inválida: {quando!r}.") from exc
    else:
        raise ValueError(f"Data/hora inválida: {quando!r}.")
    if momento.tzinfo is not None:
        momento = momento.astimezone(FUSO_PASTORAL)
    return momento.strftime("%Y-%m-%d %H:%M:%S"), momento.date().isoformat()


def _normalizar_erros_quiz(erros: Any, limite: int | None = None) -> list[int]:
    """Valida e devolve a lista de índices de perguntas erradas (sem repetir).

    ``limite`` é a quantidade de perguntas do banco (padrão: 82 do Quiz); os
    índices gravados são os IDs globais das perguntas, não a posição na rodada.
    """
    if erros is None or erros == "":
        return []
    if isinstance(erros, str):
        try:
            erros = json.loads(erros)
        except json.JSONDecodeError as exc:
            raise ValueError("Lista de erros do quiz inválida.") from exc
    if not isinstance(erros, (list, tuple)):
        raise ValueError("As perguntas erradas devem ser uma lista de índices.")
    indices: list[int] = []
    for valor in erros:
        if isinstance(valor, bool):
            raise ValueError(f"Índice de pergunta inválido: {valor!r}.")
        try:
            indice = int(valor)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Índice de pergunta inválido: {valor!r}.") from exc
        if indice < 0:
            raise ValueError(f"Índice de pergunta inválido: {valor!r}.")
        limite_efetivo = len(fu.PERGUNTAS) if limite is None else int(limite)
        if indice >= limite_efetivo:
            raise ValueError(
                f"Índice de pergunta inválido: {valor!r} "
                f"(o banco tem {limite_efetivo} perguntas)."
            )
        if indice not in indices:
            indices.append(indice)
    return indices


def _ler_erros_quiz_salvos(valor: Any) -> list[int]:
    """Lê a coluna ``erros_json`` sem falhar se o conteúdo estiver corrompido."""
    if isinstance(valor, list):
        bruto = valor
    else:
        texto = str(valor or "").strip()
        if not texto:
            return []
        try:
            bruto = json.loads(texto)
        except (TypeError, json.JSONDecodeError):
            return []
    if not isinstance(bruto, list):
        return []
    indices: list[int] = []
    for item in bruto:
        try:
            indice = int(item)
        except (TypeError, ValueError):
            continue
        if indice >= 0 and indice not in indices:
            indices.append(indice)
    return indices


def _validar_tentativa_quiz(acertos: Any, total: Any) -> tuple[int, int]:
    """Valida os números de acertos/total de uma tentativa do Quiz."""
    if isinstance(acertos, bool) or isinstance(total, bool):
        raise ValueError("Acertos e total do quiz devem ser números inteiros.")
    try:
        acertos_int = int(acertos)
        total_int = int(total)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Resultado do quiz inválido: acertos={acertos!r}, total={total!r}."
        ) from exc
    if total_int < 1:
        raise ValueError("O total de perguntas da rodada deve ser maior que zero.")
    if acertos_int < 0 or acertos_int > total_int:
        raise ValueError(
            "Os acertos devem estar entre 0 e o total de perguntas da rodada."
        )
    return acertos_int, total_int


def registrar_tentativa_quiz(
    coroinha_id: Any,
    nivel: Any,
    acertos: Any,
    total: Any,
    *,
    vale_pontos: bool = True,
    erros: Any = None,
    quando: Any = None,
) -> dict[str, Any]:
    """Registra uma tentativa do Quiz, aplica o limite diário e soma os pontos.

    A tentativa fica guardada no histórico mesmo quando ``vale_pontos=False``
    ("praticar sem valer pontos") ou quando o limite diário já foi atingido;
    nesses casos ``pontos_creditados`` é 0. Com ``vale_pontos=True``, os
    acertos da rodada só são creditados até completar
    ``formacao_utils.LIMITE_PONTOS_DIA`` pontos no mesmo dia.

    Devolve um dicionário com os dados da tentativa, ``pontos_creditados``,
    ``total_pontos`` (placar atualizado) e ``limite_diario``.
    """
    cid = _para_int(coroinha_id, "coroinha_id")
    acertos_int, total_int = _validar_tentativa_quiz(acertos, total)
    erros_lista = _normalizar_erros_quiz(erros)
    nivel_norm = _limpar_texto(nivel) or "Todos os níveis"
    vale_bool = _para_bool_banco(vale_pontos)
    data_hora_iso, data_iso = _preparar_momento_quiz(quando)

    if _config_supabase() is not None:
        return _modulo_supabase().registrar_tentativa_quiz(
            cid,
            nivel_norm,
            acertos_int,
            total_int,
            vale_pontos=vale_bool,
            erros=erros_lista,
            data_hora_iso=data_hora_iso,
            data_iso=data_iso,
        )

    with _conectar() as conn:
        # BEGIN IMMEDIATE reserva a escrita antes de ler o saldo e o total do
        # dia: duas sessões simultâneas não conseguem creditar além do limite.
        conn.execute("BEGIN IMMEDIATE")
        linha = conn.execute(
            "SELECT COALESCE(pontos_quiz, 0) AS total FROM coroinhas WHERE id = ?",
            (cid,),
        ).fetchone()
        if linha is None:
            raise ValueError(f"Coroinha com id {cid} não encontrado.")
        pontos_atuais = int(linha["total"])
        ja_hoje_row = conn.execute(
            """
            SELECT COALESCE(SUM(pontos_creditados), 0) AS total
            FROM quiz_tentativas
            WHERE coroinha_id = ? AND data_iso = ?
            """,
            (cid, data_iso),
        ).fetchone()
        pontos_ja_hoje = int(ja_hoje_row["total"] or 0)
        pontos_creditados = fu.calcular_pontos_rodada(
            acertos_int,
            pontos_ja_hoje,
            vale_pontos=vale_bool,
            limite=fu.LIMITE_PONTOS_DIA,
        )
        cursor = conn.execute(
            """
            INSERT INTO quiz_tentativas
                (coroinha_id, data_hora, data_iso, nivel, acertos, total,
                 vale_pontos, pontos_creditados, erros_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                data_hora_iso,
                data_iso,
                nivel_norm,
                acertos_int,
                total_int,
                1 if vale_bool else 0,
                pontos_creditados,
                json.dumps(erros_lista),
            ),
        )
        tentativa_id = int(cursor.lastrowid)
        if pontos_creditados:
            conn.execute(
                """
                UPDATE coroinhas
                SET pontos_quiz = COALESCE(pontos_quiz, 0) + ?
                WHERE id = ?
                """,
                (pontos_creditados, cid),
            )
            atualizado = conn.execute(
                "SELECT COALESCE(pontos_quiz, 0) AS total FROM coroinhas WHERE id = ?",
                (cid,),
            ).fetchone()
            total_pontos = int(atualizado["total"]) if atualizado else pontos_atuais
        else:
            total_pontos = pontos_atuais
        return {
            "id": tentativa_id,
            "coroinha_id": cid,
            "data_hora": data_hora_iso,
            "data_iso": data_iso,
            "nivel": nivel_norm,
            "acertos": acertos_int,
            "total": total_int,
            "vale_pontos": vale_bool,
            "pontos_creditados": pontos_creditados,
            "total_pontos": total_pontos,
            "limite_diario": fu.LIMITE_PONTOS_DIA,
            "erros": erros_lista,
        }


def _para_bool_banco(valor: Any) -> bool:
    """Converte 0/1, bool ou texto ('false', '0', 'sim') lido do banco."""
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return bool(valor)
    texto = str(valor or "").strip().casefold()
    if not texto:
        return False
    if texto in ("0", "false", "nao", "não", "off"):
        return False
    return True


def _normalizar_tentativa_quiz(linha: Any) -> dict[str, Any]:
    """Normaliza uma tentativa lida do banco (SQLite ou Supabase)."""
    item = dict(linha)
    return {
        "id": int(item.get("id") or 0),
        "coroinha_id": int(item.get("coroinha_id") or 0),
        "data_hora": str(item.get("data_hora") or ""),
        "data_iso": str(item.get("data_iso") or ""),
        "nivel": str(item.get("nivel") or "Todos os níveis"),
        "acertos": int(item.get("acertos") or 0),
        "total": int(item.get("total") or 0),
        "vale_pontos": _para_bool_banco(item.get("vale_pontos", 1)),
        "pontos_creditados": int(item.get("pontos_creditados") or 0),
        "erros": _ler_erros_quiz_salvos(
            item.get("erros", item.get("erros_json"))
        ),
    }


def listar_tentativas_quiz(
    coroinha_id: Any = None,
) -> list[dict[str, Any]]:
    """Lista as tentativas do Quiz em ordem cronológica (mais antigas primeiro)."""
    cid: int | None = None
    if coroinha_id is not None:
        cid = _para_int(coroinha_id, "coroinha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().listar_tentativas_quiz(cid)
    sql = """
        SELECT id, coroinha_id, data_hora, data_iso, nivel, acertos, total,
               vale_pontos, pontos_creditados, erros_json
        FROM quiz_tentativas
    """
    parametros: tuple[Any, ...] = ()
    if cid is not None:
        sql += " WHERE coroinha_id = ?"
        parametros = (cid,)
    sql += " ORDER BY data_hora ASC, id ASC"
    with _conectar() as conn:
        linhas = conn.execute(sql, parametros).fetchall()
    return [_normalizar_tentativa_quiz(linha) for linha in linhas]


def pontos_quiz_hoje(coroinha_id: Any, data_iso: Any = None) -> int:
    """Total de pontos do Quiz já creditados para o coroinha em um dia."""
    cid = _para_int(coroinha_id, "coroinha_id")
    if data_iso is None or not str(data_iso).strip():
        dia = _hoje_pastoral().isoformat()
    else:
        texto = str(data_iso).strip()
        try:
            dia = datetime.strptime(texto, "%Y-%m-%d").date().isoformat()
        except ValueError as exc:
            raise ValueError(f"Data inválida: {data_iso!r}. Use AAAA-MM-DD.") from exc
    if _config_supabase() is not None:
        return _modulo_supabase().pontos_quiz_hoje(cid, dia)
    with _conectar() as conn:
        linha = conn.execute(
            """
            SELECT COALESCE(SUM(pontos_creditados), 0) AS total
            FROM quiz_tentativas
            WHERE coroinha_id = ? AND data_iso = ?
            """,
            (cid, dia),
        ).fetchone()
        return int(linha["total"] or 0)


# ---------------------------------------------------------------------------
# Progresso de estudo do Guia de Formação
# ---------------------------------------------------------------------------

_STATUS_GUIA_ALIASES = {
    "estudei": "estudei",
    "ja estudei": "estudei",
    "estudado": "estudei",
    "concluido": "estudei",
    "revisar": "revisar",
    "quero revisar": "revisar",
    "revisao": "revisar",
}


def _normalizar_status_guia(status: Any) -> str | None:
    """Valida o status do guia ('estudei'/'revisar'); vazio remove a marcação."""
    if status is None:
        return None
    texto = str(status).strip()
    if not texto:
        return None
    chave = _sem_acento(texto)
    if chave not in _STATUS_GUIA_ALIASES:
        raise ValueError(
            f"Status de estudo inválido: {status!r}. "
            "Use 'estudei' ou 'revisar'."
        )
    return _STATUS_GUIA_ALIASES[chave]


def obter_progresso_guia(coroinha_id: Any = 0) -> dict[str, str]:
    """Devolve ``{item_id: 'estudei'|'revisar'}`` do progresso no guia."""
    cid = 0 if coroinha_id is None else _para_int(coroinha_id, "coroinha_id")
    if cid < 0:
        raise ValueError("coroinha_id inválido para o progresso do guia.")
    if _config_supabase() is not None:
        return _modulo_supabase().obter_progresso_guia(cid)
    with _conectar() as conn:
        linhas = conn.execute(
            "SELECT item_id, status FROM guia_progresso WHERE coroinha_id = ?",
            (cid,),
        ).fetchall()
    return {
        str(linha["item_id"]): str(linha["status"])
        for linha in linhas
        if str(linha["status"]) in fu.STATUS_GUIA_VALIDOS
    }


def definir_progresso_guia(
    coroinha_id: Any, item_id: Any, status: Any
) -> bool:
    """Grava ou remove a marcação de um item do guia.

    ``status`` aceita ``'estudei'``/``'revisar'``; ``None`` ou vazio remove a
    marcação. Devolve ``True`` quando o item ficou marcado e ``False`` quando
    a marcação foi removida.
    """
    cid = 0 if coroinha_id is None else _para_int(coroinha_id, "coroinha_id")
    if cid < 0:
        raise ValueError("coroinha_id inválido para o progresso do guia.")
    item_limpo = str(item_id or "").strip()
    if not item_limpo:
        raise ValueError("Informe o item do guia.")
    status_norm = _normalizar_status_guia(status)
    if _config_supabase() is not None:
        return _modulo_supabase().definir_progresso_guia(
            cid, item_limpo, status_norm
        )
    agora = _agora_pastoral().strftime("%Y-%m-%d %H:%M:%S")
    with _conectar() as conn:
        if cid > 0 and status_norm is not None:
            existe = conn.execute(
                "SELECT id FROM coroinhas WHERE id = ?", (cid,)
            ).fetchone()
            if existe is None:
                raise ValueError(f"Coroinha com id {cid} não encontrado.")
        if status_norm is None:
            conn.execute(
                "DELETE FROM guia_progresso WHERE coroinha_id = ? AND item_id = ?",
                (cid, item_limpo),
            )
            return False
        cursor = conn.execute(
            """
            UPDATE guia_progresso
            SET status = ?, atualizado_em = ?
            WHERE coroinha_id = ? AND item_id = ?
            """,
            (status_norm, agora, cid, item_limpo),
        )
        if cursor.rowcount == 0:
            conn.execute(
                """
                INSERT INTO guia_progresso
                    (coroinha_id, item_id, status, atualizado_em)
                VALUES (?, ?, ?, ?)
                """,
                (cid, item_limpo, status_norm, agora),
            )
        return True


# ---------------------------------------------------------------------------
# Portal Público do Coroinha: links com token aleatório/opaco
# ---------------------------------------------------------------------------

def _token_portal_seguro(token: Any) -> str:
    """Devolve o token se tiver formato aceitável; senão, string vazia."""
    texto = str(token or "").strip()
    if len(texto) < 16 or len(texto) > 256:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", texto):
        return ""
    return texto


def _novo_token_portal() -> str:
    return secrets.token_urlsafe(24)


def _inserir_novo_token_sqlite(
    conn: sqlite3.Connection, coroinha_id: int
) -> str:
    token = ""
    for _ in range(10):
        candidato = _novo_token_portal()
        colisao = conn.execute(
            "SELECT 1 FROM portal_links WHERE token = ?", (candidato,)
        ).fetchone()
        if colisao is None:
            token = candidato
            break
    if not token:
        raise ErroBanco("Não foi possível gerar um token único para o portal.")
    agora = _agora_pastoral().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO portal_links (coroinha_id, token, criado_em)
        VALUES (?, ?, ?)
        ON CONFLICT(coroinha_id)
        DO UPDATE SET token = excluded.token, criado_em = excluded.criado_em
        """,
        (coroinha_id, token, agora),
    )
    return token


def obter_token_portal(coroinha_id: Any) -> str | None:
    """Token público já existente do coroinha (ou ``None`` se ainda não há)."""
    cid = _para_int(coroinha_id, "coroinha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().obter_token_portal(cid)
    with _conectar() as conn:
        linha = conn.execute(
            "SELECT token FROM portal_links WHERE coroinha_id = ?", (cid,)
        ).fetchone()
    if linha is None:
        return None
    token = _token_portal_seguro(linha["token"])
    return token or None


def garantir_token_portal(coroinha_id: Any) -> str:
    """Devolve o token do coroinha, gerando-o na primeira vez."""
    cid = _para_int(coroinha_id, "coroinha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().garantir_token_portal(cid)
    with _conectar() as conn:
        existe = conn.execute(
            "SELECT id FROM coroinhas WHERE id = ?", (cid,)
        ).fetchone()
        if existe is None:
            raise ValueError(f"Coroinha com id {cid} não encontrado.")
        linha = conn.execute(
            "SELECT token FROM portal_links WHERE coroinha_id = ?", (cid,)
        ).fetchone()
        if linha is not None:
            token = _token_portal_seguro(linha["token"])
            if token:
                return token
        return _inserir_novo_token_sqlite(conn, cid)


def gerar_novo_token_portal(coroinha_id: Any) -> str:
    """Gera um novo token opaco e invalida o link anterior do coroinha."""
    cid = _para_int(coroinha_id, "coroinha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().gerar_novo_token_portal(cid)
    with _conectar() as conn:
        existe = conn.execute(
            "SELECT id FROM coroinhas WHERE id = ?", (cid,)
        ).fetchone()
        if existe is None:
            raise ValueError(f"Coroinha com id {cid} não encontrado.")
        return _inserir_novo_token_sqlite(conn, cid)


def coroinha_por_token_portal(token: Any) -> dict[str, Any] | None:
    """Localiza o coroinha dono de um token válido do Portal Público."""
    token_limpo = _token_portal_seguro(token)
    if not token_limpo:
        return None
    if _config_supabase() is not None:
        return _modulo_supabase().coroinha_por_token_portal(token_limpo)
    with _conectar() as conn:
        linha = conn.execute(
            """
            SELECT c.id, c.nome, c.data_nascimento, c.data_ingresso,
                   c.nome_pai, c.nome_mae, c.telefone_pais, c.foto_path,
                   c.ativo, c.nivel_experiencia, c.restricoes_dias,
                   c.indisponivel_ate, c.pontos_quiz, c.tamanho_tunica, c.cargo
            FROM portal_links p
            JOIN coroinhas c ON c.id = p.coroinha_id
            WHERE p.token = ?
            """,
            (token_limpo,),
        ).fetchone()
    if linha is None:
        return None
    return _normalizar_coroinha_linha(linha)


# ---------------------------------------------------------------------------
# Caixa pastoral (livro-caixa interno)
# ---------------------------------------------------------------------------

def _normalizar_movimento_caixa_linha(linha: Any) -> dict[str, Any]:
    """Normaliza uma linha do caixa (SQLite) para o formato usado no app."""
    item = dict(linha)
    item["id"] = int(item["id"])
    item["valor"] = float(item.get("valor") or 0)
    item["responsavel"] = item.get("responsavel")
    item["categoria"] = str(item.get("categoria") or "Geral")
    item["forma_pagamento"] = str(item.get("forma_pagamento") or "")
    item["comprovante"] = str(item.get("comprovante") or "")
    campanha = item.get("campanha_id")
    if campanha in (None, ""):
        item["campanha_id"] = None
    else:
        try:
            item["campanha_id"] = int(campanha)
        except (TypeError, ValueError):
            item["campanha_id"] = None
    item.setdefault("criado_em", None)
    item.setdefault("atualizado_em", None)
    return item


def _dados_caixa_para_historico(movimento: dict[str, Any]) -> str:
    campos = (
        "id",
        "data_movimento",
        "tipo",
        "descricao",
        "valor",
        "responsavel",
        "categoria",
        "forma_pagamento",
        "comprovante",
        "campanha_id",
    )
    return json.dumps(
        {campo: movimento.get(campo) for campo in campos},
        ensure_ascii=False,
    )


def _registrar_historico_caixa(
    conn: sqlite3.Connection,
    movimento_id: int,
    acao: str,
    anteriores: dict[str, Any] | None,
    novos: dict[str, Any] | None,
) -> None:
    conn.execute(
        """
        INSERT INTO caixa_historico
            (movimento_id, acao, data_hora, dados_anteriores, dados_novos)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            int(movimento_id) if movimento_id is not None else None,
            acao,
            _agora_iso(),
            _dados_caixa_para_historico(anteriores) if anteriores else None,
            _dados_caixa_para_historico(novos) if novos else None,
        ),
    )


def _campanha_existe_sqlite(conn: sqlite3.Connection, campanha_id: int | None) -> None:
    if campanha_id is None:
        return
    linha = conn.execute(
        "SELECT id FROM campanhas WHERE id = ?", (int(campanha_id),)
    ).fetchone()
    if linha is None:
        raise ValueError(f"Campanha não encontrada: id {campanha_id}.")


def _validar_campos_caixa(
    data_movimento: Any,
    tipo: Any,
    descricao: Any,
    valor: Any,
    responsavel: Any,
    categoria: Any,
    forma_pagamento: Any,
    comprovante: Any,
    campanha_id: Any,
) -> dict[str, Any]:
    data_iso = _normalizar_data_movimento(data_movimento)
    tipo_norm = _normalizar_tipo_movimento(tipo)
    descricao_limpa = _limpar_texto(descricao)
    if not descricao_limpa:
        raise ValueError("A descrição do movimento é obrigatória.")
    valor_norm = _normalizar_valor_movimento(valor)
    responsavel_limpo = _limpar_texto(responsavel)
    categoria_norm = _normalizar_categoria_caixa(categoria)
    forma_norm = _normalizar_forma_pagamento_caixa(forma_pagamento)
    comprovante_norm = _normalizar_comprovante(comprovante)
    campanha_norm: int | None = None
    if campanha_id not in (None, ""):
        if isinstance(campanha_id, bool):
            raise ValueError("Campanha inválida.")
        campanha_norm = _para_int(campanha_id, "campanha_id")
    return {
        "data_movimento": data_iso,
        "tipo": tipo_norm,
        "descricao": descricao_limpa,
        "valor": valor_norm,
        "responsavel": responsavel_limpo,
        "categoria": categoria_norm,
        "forma_pagamento": forma_norm,
        "comprovante": comprovante_norm,
        "campanha_id": campanha_norm,
    }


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
    """Lança uma movimentação no caixa da pastoral e retorna o id gerado.

    ``tipo`` deve ser 'Entrada' ou 'Saída'; ``valor`` é um número positivo
    (aceita também texto no formato brasileiro, ex.: '12,50'); ``descricao`` é
    obrigatória. ``categoria``, ``forma_pagamento``, ``comprovante`` e
    ``campanha_id`` são opcionais. Toda inclusão fica registrada no histórico.
    """
    dados = _validar_campos_caixa(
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
    if _config_supabase() is not None:
        return _modulo_supabase().adicionar_movimento_caixa(
            dados["data_movimento"],
            dados["tipo"],
            dados["descricao"],
            dados["valor"],
            dados["responsavel"],
            dados["categoria"],
            dados["forma_pagamento"],
            dados["comprovante"],
            dados["campanha_id"],
        )
    with _conectar() as conn:
        _campanha_existe_sqlite(conn, dados["campanha_id"])
        agora = _agora_iso()
        cursor = conn.execute(
            """
            INSERT INTO caixa_pastoral
                (data_movimento, tipo, descricao, valor, responsavel, categoria,
                 forma_pagamento, comprovante, campanha_id, criado_em, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dados["data_movimento"],
                dados["tipo"],
                dados["descricao"],
                dados["valor"],
                dados["responsavel"],
                dados["categoria"],
                dados["forma_pagamento"],
                dados["comprovante"],
                dados["campanha_id"],
                agora,
                agora,
            ),
        )
        novo_id = int(cursor.lastrowid)
        novo = {**dados, "id": novo_id}
        _registrar_historico_caixa(conn, novo_id, "criado", None, novo)
        return novo_id


def listar_movimentos_caixa() -> list[dict[str, Any]]:
    """Lista as movimentações do caixa (mais recentes primeiro)."""
    if _config_supabase() is not None:
        return _modulo_supabase().listar_movimentos_caixa()
    with _conectar() as conn:
        linhas = conn.execute(
            """
            SELECT id, data_movimento, tipo, descricao, valor, responsavel,
                   categoria, forma_pagamento, comprovante, campanha_id,
                   criado_em, atualizado_em
            FROM caixa_pastoral
            ORDER BY data_movimento DESC, id DESC
            """
        ).fetchall()
    return [_normalizar_movimento_caixa_linha(linha) for linha in linhas]


def obter_movimento_caixa(movimento_id: int) -> dict[str, Any] | None:
    """Retorna um lançamento do caixa pelo id (ou ``None`` se não existir)."""
    if _config_supabase() is not None:
        return _modulo_supabase().obter_movimento_caixa(movimento_id)
    mid = _para_int(movimento_id, "movimento_id")
    with _conectar() as conn:
        linha = conn.execute(
            """
            SELECT id, data_movimento, tipo, descricao, valor, responsavel,
                   categoria, forma_pagamento, comprovante, campanha_id,
                   criado_em, atualizado_em
            FROM caixa_pastoral WHERE id = ?
            """,
            (mid,),
        ).fetchone()
    return _normalizar_movimento_caixa_linha(linha) if linha is not None else None


def _mesclar_campos_caixa_atuais(
    anterior: dict[str, Any],
    responsavel: Any,
    categoria: Any,
    forma_pagamento: Any,
    comprovante: Any,
    campanha_id: Any,
) -> tuple[Any, Any, Any, Any, Any]:
    """Preserva campos opcionais não informados em edições parciais."""
    if responsavel is _NAO_INFORMADO:
        responsavel = anterior.get("responsavel")
    if categoria is _NAO_INFORMADO:
        categoria = anterior.get("categoria") or "Geral"
    if forma_pagamento is _NAO_INFORMADO:
        forma_pagamento = anterior.get("forma_pagamento") or ""
    if comprovante is _NAO_INFORMADO:
        comprovante = anterior.get("comprovante") or ""
    if campanha_id is _NAO_INFORMADO:
        campanha_id = anterior.get("campanha_id")
    return responsavel, categoria, forma_pagamento, comprovante, campanha_id


def atualizar_movimento_caixa(
    movimento_id: int,
    data_movimento: Any,
    tipo: Any,
    descricao: Any,
    valor: Any,
    responsavel: Any = _NAO_INFORMADO,
    categoria: Any = _NAO_INFORMADO,
    forma_pagamento: Any = _NAO_INFORMADO,
    comprovante: Any = _NAO_INFORMADO,
    campanha_id: Any = _NAO_INFORMADO,
) -> bool:
    """Edita um lançamento do caixa e guarda a versão anterior no histórico.

    Campos opcionais não informados (omissão) preservam o valor atual; para
    limpar um campo envie explicitamente ``None`` ou ``""``. Retorna ``True``
    se o lançamento existia e foi atualizado; ``False`` caso não exista.
    """
    mid = _para_int(movimento_id, "movimento_id")
    if _config_supabase() is not None:
        return _modulo_supabase().atualizar_movimento_caixa(
            mid,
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
    with _conectar() as conn:
        existente = conn.execute(
            "SELECT * FROM caixa_pastoral WHERE id = ?", (mid,)
        ).fetchone()
        if existente is None:
            return False
        anterior = _normalizar_movimento_caixa_linha(existente)
        responsavel, categoria, forma_pagamento, comprovante, campanha_id = (
            _mesclar_campos_caixa_atuais(
                anterior,
                responsavel,
                categoria,
                forma_pagamento,
                comprovante,
                campanha_id,
            )
        )
        dados = _validar_campos_caixa(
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
        _campanha_existe_sqlite(conn, dados["campanha_id"])
        agora = _agora_iso()
        conn.execute(
            """
            UPDATE caixa_pastoral
            SET data_movimento = ?, tipo = ?, descricao = ?, valor = ?,
                responsavel = ?, categoria = ?, forma_pagamento = ?,
                comprovante = ?, campanha_id = ?, atualizado_em = ?
            WHERE id = ?
            """,
            (
                dados["data_movimento"],
                dados["tipo"],
                dados["descricao"],
                dados["valor"],
                dados["responsavel"],
                dados["categoria"],
                dados["forma_pagamento"],
                dados["comprovante"],
                dados["campanha_id"],
                agora,
                mid,
            ),
        )
        novo = {**dados, "id": mid}
        _registrar_historico_caixa(conn, mid, "editado", anterior, novo)
        return True


def excluir_movimento_caixa(movimento_id: int) -> bool:
    """Remove um lançamento do caixa. Retorna ``True`` se ele existia."""
    mid = _para_int(movimento_id, "movimento_id")
    if _config_supabase() is not None:
        return _modulo_supabase().excluir_movimento_caixa(mid)
    with _conectar() as conn:
        existente = conn.execute(
            "SELECT * FROM caixa_pastoral WHERE id = ?", (mid,)
        ).fetchone()
        if existente is None:
            return False
        anterior = _normalizar_movimento_caixa_linha(existente)
        cursor = conn.execute(
            "DELETE FROM caixa_pastoral WHERE id = ?", (mid,)
        )
        if cursor.rowcount <= 0:
            return False
        _registrar_historico_caixa(conn, mid, "excluido", anterior, None)
        return True


def listar_historico_caixa(
    movimento_id: int | None = None,
) -> list[dict[str, Any]]:
    """Histórico de criações/edições/exclusões do livro-caixa (mais novo 1º)."""
    if _config_supabase() is not None:
        return _modulo_supabase().listar_historico_caixa(movimento_id)
    filtro_id: int | None = None
    if movimento_id not in (None, ""):
        filtro_id = _para_int(movimento_id, "movimento_id")
    with _conectar() as conn:
        if filtro_id is None:
            linhas = conn.execute(
                """
                SELECT id, movimento_id, acao, data_hora, dados_anteriores,
                       dados_novos
                FROM caixa_historico
                ORDER BY id DESC
                """
            ).fetchall()
        else:
            linhas = conn.execute(
                """
                SELECT id, movimento_id, acao, data_hora, dados_anteriores,
                       dados_novos
                FROM caixa_historico
                WHERE movimento_id = ?
                ORDER BY id DESC
                """,
                (filtro_id,),
            ).fetchall()
    itens: list[dict[str, Any]] = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        if item.get("movimento_id") is not None:
            item["movimento_id"] = int(item["movimento_id"])
        for campo in ("dados_anteriores", "dados_novos"):
            bruto = item.get(campo)
            if bruto:
                try:
                    item[campo] = json.loads(bruto)
                except (TypeError, json.JSONDecodeError):
                    item[campo] = None
            else:
                item[campo] = None
        itens.append(item)
    return itens


def resumo_caixa(
    movimentos: list[dict[str, Any]] | None = None,
) -> dict[str, float]:
    """Calcula totais de entradas, saídas e o saldo atual do caixa.

    Se ``movimentos`` não for informado, lê do banco em uso. Os valores são
    arredondados em 2 casas decimais.
    """
    if movimentos is None:
        movimentos = listar_movimentos_caixa()
    total_entradas = 0.0
    total_saidas = 0.0
    for movimento in movimentos:
        try:
            valor = _normalizar_valor_movimento(movimento.get("valor"))
        except (TypeError, ValueError):
            continue
        if movimento.get("tipo") == "Entrada":
            total_entradas += valor
        elif movimento.get("tipo") == "Saída":
            total_saidas += valor
    total_entradas = round(total_entradas, 2)
    total_saidas = round(total_saidas, 2)
    return {
        "total_entradas": total_entradas,
        "total_saidas": total_saidas,
        "saldo": round(total_entradas - total_saidas, 2),
    }


# ---------------------------------------------------------------------------
# Campanhas / metas do caixa
# ---------------------------------------------------------------------------

def _normalizar_meta_campanha(valor: Any) -> float:
    """Converte a meta da campanha para ``float`` não negativo (2 casas)."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return 0.0
    if isinstance(valor, bool):
        raise ValueError(f"Meta da campanha inválida: {valor!r}.")
    if isinstance(valor, str):
        texto = valor.replace("R$", "").replace(" ", "").strip()
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        try:
            numero = float(texto)
        except ValueError as exc:
            raise ValueError(f"Meta da campanha inválida: {valor!r}.") from exc
    else:
        try:
            numero = float(valor)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Meta da campanha inválida: {valor!r}.") from exc
    if not math.isfinite(numero):
        raise ValueError(f"Meta da campanha inválida: {valor!r}.")
    numero = round(numero, 2)
    if numero < 0:
        raise ValueError("A meta da campanha não pode ser negativa.")
    return numero


def _normalizar_data_campanha(valor: Any) -> str | None:
    """Valida a data da campanha (opcional) e devolve no formato ISO."""
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    texto = str(valor).strip()
    if not texto:
        return None
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto[:10], formato).date().isoformat()
        except ValueError:
            continue
    raise ValueError(
        f"Data da campanha inválida: {valor!r}. Use o formato AAAA-MM-DD."
    )


def _validar_campanha(
    nome: Any,
    descricao: Any,
    meta: Any,
    data_inicio: Any,
    data_fim: Any,
) -> dict[str, Any]:
    nome_limpo = _limpar_texto(nome)
    if not nome_limpo:
        raise ValueError("O nome da campanha é obrigatório.")
    meta_norm = _normalizar_meta_campanha(meta)
    inicio_iso = _normalizar_data_campanha(data_inicio)
    fim_iso = _normalizar_data_campanha(data_fim)
    if inicio_iso and fim_iso and fim_iso < inicio_iso:
        raise ValueError("A data final da campanha não pode ser anterior à inicial.")
    return {
        "nome": nome_limpo,
        "descricao": _limpar_texto(descricao),
        "meta": meta_norm,
        "data_inicio": inicio_iso,
        "data_fim": fim_iso,
    }


def _normalizar_campanha_linha(linha: Any) -> dict[str, Any]:
    item = dict(linha)
    item["id"] = int(item["id"])
    item["meta"] = float(item.get("meta") or 0)
    item["ativo"] = int(item.get("ativo") or 0)
    return item


def adicionar_campanha(
    nome: str,
    meta: Any,
    descricao: str | None = None,
    data_inicio: Any = None,
    data_fim: Any = None,
) -> int:
    """Cadastra uma campanha/meta do caixa e retorna o id gerado."""
    dados = _validar_campanha(nome, descricao, meta, data_inicio, data_fim)
    if _config_supabase() is not None:
        return _modulo_supabase().adicionar_campanha(
            dados["nome"],
            dados["meta"],
            dados["descricao"],
            dados["data_inicio"],
            dados["data_fim"],
        )
    with _conectar() as conn:
        cursor = conn.execute(
            """
            INSERT INTO campanhas
                (nome, descricao, meta, data_inicio, data_fim, ativo, criado_em)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            """,
            (
                dados["nome"],
                dados["descricao"],
                dados["meta"],
                dados["data_inicio"],
                dados["data_fim"],
                _agora_iso(),
            ),
        )
        return int(cursor.lastrowid)


def listar_campanhas(somente_ativas: bool = False) -> list[dict[str, Any]]:
    if _config_supabase() is not None:
        return _modulo_supabase().listar_campanhas(somente_ativas)
    sql = (
        "SELECT id, nome, descricao, meta, data_inicio, data_fim, ativo, "
        "criado_em FROM campanhas"
    )
    if somente_ativas:
        sql += " WHERE ativo = 1"
    sql += " ORDER BY ativo DESC, data_inicio DESC, id DESC"
    with _conectar() as conn:
        linhas = conn.execute(sql).fetchall()
    return [_normalizar_campanha_linha(linha) for linha in linhas]


def atualizar_campanha(
    campanha_id: int,
    nome: Any = _NAO_INFORMADO,
    descricao: Any = _NAO_INFORMADO,
    meta: Any = _NAO_INFORMADO,
    data_inicio: Any = _NAO_INFORMADO,
    data_fim: Any = _NAO_INFORMADO,
    ativo: Any = _NAO_INFORMADO,
) -> bool:
    """Atualiza os campos informados de uma campanha (e ativa/encerra)."""
    cid = _para_int(campanha_id, "campanha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().atualizar_campanha(
            cid,
            nome=nome,
            descricao=descricao,
            meta=meta,
            data_inicio=data_inicio,
            data_fim=data_fim,
            ativo=ativo,
        )
    alteracoes: dict[str, Any] = {}
    if nome is not _NAO_INFORMADO:
        nome_limpo = _limpar_texto(nome)
        if not nome_limpo:
            raise ValueError("O nome da campanha é obrigatório.")
        alteracoes["nome"] = nome_limpo
    if descricao is not _NAO_INFORMADO:
        alteracoes["descricao"] = _limpar_texto(descricao)
    if meta is not _NAO_INFORMADO:
        alteracoes["meta"] = _normalizar_meta_campanha(meta)
    if data_inicio is not _NAO_INFORMADO:
        alteracoes["data_inicio"] = _normalizar_data_campanha(data_inicio)
    if data_fim is not _NAO_INFORMADO:
        alteracoes["data_fim"] = _normalizar_data_campanha(data_fim)
    if ativo is not _NAO_INFORMADO:
        alteracoes["ativo"] = 1 if ativo else 0
    if not alteracoes:
        return False
    with _conectar() as conn:
        atual = conn.execute(
            "SELECT data_inicio, data_fim FROM campanhas WHERE id = ?", (cid,)
        ).fetchone()
        if atual is None:
            return False
        inicio = alteracoes.get("data_inicio", atual["data_inicio"])
        fim = alteracoes.get("data_fim", atual["data_fim"])
        if inicio and fim and str(fim) < str(inicio):
            raise ValueError("A data final da campanha não pode ser anterior à inicial.")
        colunas = ", ".join(f"{campo} = ?" for campo in alteracoes)
        cursor = conn.execute(
            f"UPDATE campanhas SET {colunas} WHERE id = ?",
            (*alteracoes.values(), cid),
        )
        return cursor.rowcount > 0


def excluir_campanha(campanha_id: int) -> bool:
    """Exclui uma campanha e desvincula os lançamentos ligados a ela."""
    cid = _para_int(campanha_id, "campanha_id")
    if _config_supabase() is not None:
        return _modulo_supabase().excluir_campanha(cid)
    with _conectar() as conn:
        existe = conn.execute(
            "SELECT id FROM campanhas WHERE id = ?", (cid,)
        ).fetchone()
        if existe is None:
            return False
        conn.execute(
            "UPDATE caixa_pastoral SET campanha_id = NULL WHERE campanha_id = ?",
            (cid,),
        )
        conn.execute("DELETE FROM campanhas WHERE id = ?", (cid,))
        return True


# ---------------------------------------------------------------------------
# Estoque de vestes e histórico de retirada/devolução
# ---------------------------------------------------------------------------

def listar_estoque_vestes() -> list[dict[str, Any]]:
    """Lista o estoque físico cadastrado (tipo, tamanho, quantidade, lavagem)."""
    if _config_supabase() is not None:
        return _modulo_supabase().listar_estoque_vestes()
    with _conectar() as conn:
        linhas = conn.execute(
            """
            SELECT id, tipo_veste, tamanho, quantidade, em_lavagem
            FROM estoque_vestes
            ORDER BY tipo_veste, tamanho
            """
        ).fetchall()
    itens = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        item["quantidade"] = int(item.get("quantidade") or 0)
        item["em_lavagem"] = int(item.get("em_lavagem") or 0)
        itens.append(item)
    return itens


def definir_estoque_veste(
    tipo_veste: str,
    tamanho: str,
    quantidade: Any,
    em_lavagem: Any = 0,
) -> int:
    """Cria/atualiza a linha de estoque de um tipo/tamanho e devolve o id."""
    tipo_norm = _normalizar_tipo_veste(tipo_veste)
    tamanho_norm = _normalizar_tamanho_estoque(tamanho)
    try:
        if isinstance(quantidade, bool) or quantidade is None:
            raise ValueError
        qtd = int(quantidade)
    except (TypeError, ValueError) as exc:
        raise ValueError("Quantidade de estoque inválida.") from exc
    if str(quantidade).strip() != str(qtd):
        try:
            if float(quantidade) != qtd:
                raise ValueError("Quantidade de estoque inválida.")
        except (TypeError, ValueError) as exc:
            raise ValueError("Quantidade de estoque inválida.") from exc
    if qtd < 0:
        raise ValueError("A quantidade de estoque não pode ser negativa.")
    try:
        if isinstance(em_lavagem, bool) or em_lavagem is None:
            raise ValueError
        lav = int(em_lavagem)
    except (TypeError, ValueError) as exc:
        raise ValueError("Quantidade em lavagem inválida.") from exc
    if str(em_lavagem).strip() != str(lav):
        try:
            if float(em_lavagem) != lav:
                raise ValueError("Quantidade em lavagem inválida.")
        except (TypeError, ValueError) as exc:
            raise ValueError("Quantidade em lavagem inválida.") from exc
    if lav < 0:
        raise ValueError("A quantidade em lavagem não pode ser negativa.")
    if _config_supabase() is not None:
        return _modulo_supabase().definir_estoque_veste(
            tipo_norm, tamanho_norm, qtd, lav
        )
    with _conectar() as conn:
        existente = conn.execute(
            "SELECT id FROM estoque_vestes WHERE tipo_veste = ? AND tamanho = ?",
            (tipo_norm, tamanho_norm),
        ).fetchone()
        if existente is not None:
            conn.execute(
                "UPDATE estoque_vestes SET quantidade = ?, em_lavagem = ? "
                "WHERE id = ?",
                (qtd, lav, int(existente["id"])),
            )
            return int(existente["id"])
        cursor = conn.execute(
            "INSERT INTO estoque_vestes (tipo_veste, tamanho, quantidade, em_lavagem) "
            "VALUES (?, ?, ?, ?)",
            (tipo_norm, tamanho_norm, qtd, lav),
        )
        return int(cursor.lastrowid)


def registrar_movimentacao_veste(
    coroinha_id: int,
    tipo_veste: str,
    tamanho: str,
    acao: str,
    data_movimento: Any = None,
    estado_conservacao: str | None = "",
    observacoes: str | None = None,
) -> int:
    """Registra a retirada/devolução de uma veste para um coroinha."""
    cid = _para_int(coroinha_id, "coroinha_id")
    tipo_norm = _normalizar_tipo_veste(tipo_veste)
    tamanho_norm = _normalizar_tamanho_tunica(tamanho)
    acao_norm = _normalizar_acao_veste(acao)
    estado_norm = _normalizar_estado_conservacao(estado_conservacao)
    data_iso = _normalizar_data_movimento(
        data_movimento if data_movimento not in (None, "") else date.today()
    )
    obs_limpa = _limpar_texto(observacoes)
    if _config_supabase() is not None:
        return _modulo_supabase().registrar_movimentacao_veste(
            cid, tipo_norm, tamanho_norm, acao_norm, data_iso, estado_norm, obs_limpa
        )
    with _conectar() as conn:
        coroinha = conn.execute(
            "SELECT nome FROM coroinhas WHERE id = ?", (cid,)
        ).fetchone()
        if coroinha is None:
            raise ValueError(f"Coroinha com id {cid} não encontrado.")
        cursor = conn.execute(
            """
            INSERT INTO movimentacoes_vestes
                (coroinha_id, coroinha_nome, tipo_veste, tamanho, acao,
                 data_movimento, estado_conservacao, observacoes, criado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                str(coroinha["nome"]),
                tipo_norm,
                tamanho_norm,
                acao_norm,
                data_iso,
                estado_norm or None,
                obs_limpa,
                _agora_iso(),
            ),
        )
        return int(cursor.lastrowid)


def listar_movimentacoes_vestes(
    coroinha_id: int | None = None,
) -> list[dict[str, Any]]:
    """Histórico de retiradas/devoluções de vestes (mais recentes primeiro)."""
    if _config_supabase() is not None:
        return _modulo_supabase().listar_movimentacoes_vestes(coroinha_id)
    filtro = None
    if coroinha_id not in (None, ""):
        filtro = _para_int(coroinha_id, "coroinha_id")
    sql = (
        "SELECT m.id, m.coroinha_id, COALESCE(c.nome, m.coroinha_nome) AS nome, "
        "m.tipo_veste, m.tamanho, m.acao, m.data_movimento, m.estado_conservacao, "
        "m.observacoes, m.criado_em, m.coroinha_nome "
        "FROM movimentacoes_vestes m "
        "LEFT JOIN coroinhas c ON c.id = m.coroinha_id"
    )
    params: tuple[Any, ...] = ()
    if filtro is not None:
        sql += " WHERE m.coroinha_id = ?"
        params = (filtro,)
    sql += " ORDER BY m.data_movimento DESC, m.id DESC"
    with _conectar() as conn:
        linhas = conn.execute(sql, params).fetchall()
    itens = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        if item.get("coroinha_id") is not None:
            item["coroinha_id"] = int(item["coroinha_id"])
        item["nome"] = item.get("nome") or item.get("coroinha_nome") or "—"
        itens.append(item)
    return itens


def _normalizar_ids_presentes(presentes: Any) -> list[int]:
    """Valida a coleção de ids de presentes (sem duplicados e sem bool)."""
    ids_presentes: list[int] = []
    if presentes is None:
        return ids_presentes
    if isinstance(presentes, (str, bytes)):
        raise ValueError("Lista de presentes inválida.")
    try:
        iteravel = list(presentes)
    except TypeError as exc:
        raise ValueError("Lista de presentes inválida.") from exc
    vistos: set[int] = set()
    for referencia in iteravel:
        if isinstance(referencia, bool):
            raise ValueError(f"Referência de coroinha inválida: {referencia!r}")
        cid = _para_int(referencia, "coroinha_id")
        if cid not in vistos:
            vistos.add(cid)
            ids_presentes.append(cid)
    return ids_presentes


def salvar_reuniao(
    data_reuniao: Any,
    tema: str,
    observacoes: str | None = None,
    presentes: Any = None,
) -> int:
    """Registra uma reunião/ensaio e os coroinhas presentes; retorna o id.

    ``presentes`` é uma coleção de ids de coroinhas que compareceram (cada um
    é gravado em ``presencas_reunioes`` com ``presente = 1``). Datas inválidas,
    tema vazio ou coroinha inexistente levantam ``ValueError``.
    """
    data_iso = _normalizar_data_reuniao(data_reuniao)
    tema_limpo = _limpar_texto(tema)
    if not tema_limpo:
        raise ValueError("O tema da reunião é obrigatório.")
    observacoes_limpa = _limpar_texto(observacoes)
    ids_presentes = _normalizar_ids_presentes(presentes)

    if _config_supabase() is not None:
        return _modulo_supabase().salvar_reuniao(
            data_iso, tema_limpo, observacoes_limpa, ids_presentes
        )

    with _conectar() as conn:
        if ids_presentes:
            marcadores = ",".join("?" * len(ids_presentes))
            existentes = {
                int(linha["id"])
                for linha in conn.execute(
                    f"SELECT id FROM coroinhas WHERE id IN ({marcadores})",
                    ids_presentes,
                )
            }
            for cid in ids_presentes:
                if cid not in existentes:
                    raise ValueError(f"Coroinha com id {cid} não encontrado.")
        cursor = conn.execute(
            "INSERT INTO reunioes (data_reuniao, tema, observacoes) VALUES (?, ?, ?)",
            (data_iso, tema_limpo, observacoes_limpa),
        )
        reuniao_id = int(cursor.lastrowid)
        if ids_presentes:
            conn.executemany(
                """
                INSERT INTO presencas_reunioes (reuniao_id, coroinha_id, presente)
                VALUES (?, ?, 1)
                """,
                [(reuniao_id, cid) for cid in ids_presentes],
            )
        return reuniao_id


def atualizar_reuniao(
    reuniao_id: int,
    data_reuniao: Any,
    tema: str,
    observacoes: str | None = None,
    presentes: Any = None,
) -> bool:
    """Atualiza uma reunião/ensaio e substitui a lista de presentes.

    Retorna ``False`` se a reunião não existir. Levanta ``ValueError`` para
    data/tema inválidos, lista de presentes inválida ou coroinha inexistente.
    """
    rid = _para_int(reuniao_id, "reuniao_id")
    data_iso = _normalizar_data_reuniao(data_reuniao)
    tema_limpo = _limpar_texto(tema)
    if not tema_limpo:
        raise ValueError("O tema da reunião é obrigatório.")
    observacoes_limpa = _limpar_texto(observacoes)
    ids_presentes = _normalizar_ids_presentes(presentes)

    if _config_supabase() is not None:
        return _modulo_supabase().atualizar_reuniao(
            rid, data_iso, tema_limpo, observacoes_limpa, ids_presentes
        )

    with _conectar() as conn:
        existe = conn.execute(
            "SELECT id FROM reunioes WHERE id = ?", (rid,)
        ).fetchone()
        if existe is None:
            return False
        if ids_presentes:
            marcadores = ",".join("?" * len(ids_presentes))
            existentes = {
                int(linha["id"])
                for linha in conn.execute(
                    f"SELECT id FROM coroinhas WHERE id IN ({marcadores})",
                    ids_presentes,
                )
            }
            for cid in ids_presentes:
                if cid not in existentes:
                    raise ValueError(f"Coroinha com id {cid} não encontrado.")
        conn.execute(
            """
            UPDATE reunioes
            SET data_reuniao = ?, tema = ?, observacoes = ?
            WHERE id = ?
            """,
            (data_iso, tema_limpo, observacoes_limpa, rid),
        )
        conn.execute("DELETE FROM presencas_reunioes WHERE reuniao_id = ?", (rid,))
        if ids_presentes:
            conn.executemany(
                """
                INSERT INTO presencas_reunioes (reuniao_id, coroinha_id, presente)
                VALUES (?, ?, 1)
                """,
                [(rid, cid) for cid in ids_presentes],
            )
        return True


def listar_reunioes() -> list[dict[str, Any]]:
    """Lista as reuniões/ensaios (mais recentes primeiro).

    Cada item traz ``id``, ``data_reuniao``, ``tema``, ``observacoes`` e
    ``total_presentes`` (quantidade de coroinhas marcados como presentes).
    """
    if _config_supabase() is not None:
        return _modulo_supabase().listar_reunioes()
    with _conectar() as conn:
        linhas = conn.execute(
            """
            SELECT r.id, r.data_reuniao, r.tema, r.observacoes,
                   (SELECT COUNT(*) FROM presencas_reunioes pr
                    WHERE pr.reuniao_id = r.id AND pr.presente = 1)
                       AS total_presentes
            FROM reunioes r
            ORDER BY r.data_reuniao DESC, r.id DESC
            """
        ).fetchall()
    itens: list[dict[str, Any]] = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        item["total_presentes"] = int(item.get("total_presentes") or 0)
        itens.append(item)
    return itens


def listar_presencas_reunioes() -> list[dict[str, Any]]:
    """Lista as presenças de reuniões com o nome do coroinha.

    Chaves: ``id``, ``reuniao_id``, ``coroinha_id``, ``presente`` e ``nome``.
    """
    if _config_supabase() is not None:
        return _modulo_supabase().listar_presencas_reunioes()
    with _conectar() as conn:
        linhas = conn.execute(
            """
            SELECT pr.id, pr.reuniao_id, pr.coroinha_id, pr.presente,
                   c.nome AS nome
            FROM presencas_reunioes pr
            LEFT JOIN coroinhas c ON c.id = pr.coroinha_id
            ORDER BY pr.reuniao_id, c.nome COLLATE NOCASE, pr.id
            """
        ).fetchall()
    itens: list[dict[str, Any]] = []
    for linha in linhas:
        item = dict(linha)
        item["id"] = int(item["id"])
        item["reuniao_id"] = int(item["reuniao_id"])
        item["coroinha_id"] = int(item["coroinha_id"])
        item["presente"] = int(item.get("presente") or 0)
        itens.append(item)
    return itens


def excluir_reuniao(reuniao_id: int) -> bool:
    """Remove uma reunião/ensaio e suas presenças. ``True`` se ela existia."""
    rid = _para_int(reuniao_id, "reuniao_id")
    if _config_supabase() is not None:
        return _modulo_supabase().excluir_reuniao(rid)
    with _conectar() as conn:
        cursor = conn.execute("DELETE FROM reunioes WHERE id = ?", (rid,))
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Escalas e participações
# ---------------------------------------------------------------------------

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
    """Salva uma escala e cria as participações dos coroinhas escalados.

    Parâmetros
    ----------
    data_missa:
        Data da missa (``date``/``datetime`` ou string; recomendado ``YYYY-MM-DD``).
    dia_semana:
        Dia da semana por extenso. Se vazio e ``data_missa`` for ISO, é calculado.
    capela:
        Local da celebração.
    responsaveis:
        Texto livre ou lista de nomes dos responsáveis pela escala.
    funcoes / funcoes_json:
        Dicionário ``{função: coroinha}`` (ou string JSON equivalente).
        O valor de cada função pode ser:
        - o id (int) de um coroinha;
        - o nome (str) de um coroinha;
        - uma lista de ids/nomes (vários coroinhas na mesma função);
        - ``None``/``""`` (função sem coroinha escalado, ignorada).

    O ``funcoes_json`` é gravado com os nomes resolvidos dos coroinhas e cada
    participação é criada com status inicial ``'Presente'``.

    Retorna o id da escala criada. Levanta ``ValueError`` se a data estiver
    vazia, se alguma função não for um dicionário ou se algum coroinha
    referenciado não existir no cadastro.
    """
    if _config_supabase() is not None:
        return _modulo_supabase().salvar_escala(
            data_missa,
            dia_semana,
            capela,
            responsaveis,
            funcoes,
            funcoes_json,
            horario=horario,
            observacoes=observacoes,
            tipo_celebracao=tipo_celebracao,
        )
    data_iso = _normalizar_data(data_missa)
    if not data_iso:
        raise ValueError("A data da missa é obrigatória.")

    dia = _limpar_texto(dia_semana) or _dia_semana_por_data(data_iso)
    horario_txt = eu.normalizar_horario(horario, estrito=True) or None
    observacoes_txt = _limpar_texto(observacoes)

    if isinstance(responsaveis, (list, tuple, set)):
        nomes_responsaveis = [str(r).strip() for r in responsaveis if str(r).strip()]
        responsaveis_txt = ", ".join(nomes_responsaveis) or None
    else:
        responsaveis_txt = _limpar_texto(responsaveis)

    if funcoes is None:
        funcoes = funcoes_json
    funcoes_dict = _normalizar_funcoes(funcoes)
    tipo_txt = _limpar_texto(tipo_celebracao)
    if not tipo_txt and eu.eh_escala_solene({"funcoes": funcoes_dict}):
        tipo_txt = "Missa Solene"

    with _conectar() as conn:
        funcoes_para_json: dict[str, Any] = {}
        participacoes: list[tuple[int, str]] = []

        for chave, valor in funcoes_dict.items():
            nome_funcao = _limpar_texto(chave)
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
                    coroinha_id, nome = _resolver_coroinha(conn, referencia)
                    if coroinha_id not in ids_vistos:
                        ids_vistos.add(coroinha_id)
                        resolvidos.append((coroinha_id, nome))
                if not resolvidos:
                    continue
                nomes = [nome for _, nome in resolvidos]
                funcoes_para_json[nome_funcao] = nomes if len(nomes) > 1 else nomes[0]
                for coroinha_id, _ in resolvidos:
                    participacoes.append((coroinha_id, nome_funcao))
            else:
                coroinha_id, nome = _resolver_coroinha(conn, valor)
                funcoes_para_json[nome_funcao] = nome
                participacoes.append((coroinha_id, nome_funcao))

        criado_em = _agora_pastoral().strftime("%Y-%m-%d %H:%M:%S")
        cursor = conn.execute(
            """
            INSERT INTO escalas
                (data_missa, dia_semana, capela, responsaveis, funcoes_json,
                 criado_em, horario, observacoes, tipo_celebracao)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data_iso,
                dia,
                _limpar_texto(capela),
                responsaveis_txt,
                json.dumps(funcoes_para_json, ensure_ascii=False),
                criado_em,
                horario_txt,
                observacoes_txt,
                tipo_txt,
            ),
        )
        escala_id = int(cursor.lastrowid)

        conn.executemany(
            """
            INSERT INTO participacoes (escala_id, coroinha_id, funcao, status)
            VALUES (?, ?, ?, 'Presente')
            """,
            [(escala_id, coroinha_id, funcao) for coroinha_id, funcao in participacoes],
        )
        return escala_id


def atualizar_escala(
    escala_id: Any,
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
    """Atualiza uma escala existente e, se ``funcoes`` for informado, refaz
    as participações da escala (voltando a chamada para pendente)."""
    eid = _para_int(escala_id, "escala_id")
    if _config_supabase() is not None:
        return _modulo_supabase().atualizar_escala(
            eid,
            data_missa,
            dia_semana,
            capela,
            responsaveis,
            funcoes,
            funcoes_json,
            horario=horario,
            observacoes=observacoes,
            tipo_celebracao=tipo_celebracao,
        )
    horario_txt = eu.normalizar_horario(horario, estrito=True) or None
    observacoes_txt = _limpar_texto(observacoes)
    tipo_txt = _limpar_texto(tipo_celebracao)
    atualizar_funcoes = funcoes is not None or funcoes_json is not None
    funcoes_dict = _normalizar_funcoes(
        funcoes if funcoes is not None else funcoes_json
    ) if atualizar_funcoes else {}
    if not tipo_txt and atualizar_funcoes and tipo_celebracao is None:
        # Sem tipo informado, acompanha as novas funções (Solene x Comum).
        tipo_txt = (
            "Missa Solene"
            if eu.eh_escala_solene({"funcoes": funcoes_dict})
            else "Missa Comum"
        )

    with _conectar() as conn:
        atual = conn.execute(
            "SELECT * FROM escalas WHERE id = ?", (eid,)
        ).fetchone()
        if atual is None:
            return False
        data_iso = _normalizar_data(data_missa) if data_missa is not None else None
        if data_missa is not None and not data_iso:
            raise ValueError("A data da missa é inválida.")
        data_final = data_iso or str(atual["data_missa"] or "")
        dia = (
            _limpar_texto(dia_semana)
            or (data_iso and _dia_semana_por_data(data_iso))
            or atual["dia_semana"]
        )
        if isinstance(responsaveis, (list, tuple, set)):
            responsaveis_txt = ", ".join(
                str(r).strip() for r in responsaveis if str(r).strip()
            ) or None
        else:
            responsaveis_txt = _limpar_texto(responsaveis)

        funcoes_para_json = atual["funcoes_json"]
        participacoes: list[tuple[int, str]] = []
        if atualizar_funcoes:
            resolvidas: dict[str, Any] = {}
            for chave, valor in funcoes_dict.items():
                nome_funcao = _limpar_texto(chave)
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
                            isinstance(referencia, str)
                            and not referencia.strip()
                        ):
                            continue
                        cid, nome = _resolver_coroinha(conn, referencia)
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
                    cid, nome = _resolver_coroinha(conn, valor)
                    resolvidas[nome_funcao] = nome
                    participacoes.append((cid, nome_funcao))
            funcoes_para_json = json.dumps(resolvidas, ensure_ascii=False)
            conn.execute(
                "DELETE FROM participacoes WHERE escala_id = ?", (eid,)
            )
            conn.executemany(
                """
                INSERT INTO participacoes (escala_id, coroinha_id, funcao, status)
                VALUES (?, ?, ?, 'Presente')
                """,
                [
                    (eid, coroinha_id, funcao)
                    for coroinha_id, funcao in participacoes
                ],
            )

        capela_final = (
            _limpar_texto(capela) if capela is not None else atual["capela"]
        )
        responsaveis_final = (
            responsaveis_txt if responsaveis is not None else atual["responsaveis"]
        )
        horario_final = (
            horario_txt if horario is not None else atual["horario"]
        )
        observacoes_final = (
            observacoes_txt if observacoes is not None else atual["observacoes"]
        )
        if tipo_celebracao is not None or atualizar_funcoes:
            tipo_final = tipo_txt
        else:
            tipo_final = atual["tipo_celebracao"]
        conn.execute(
            """
            UPDATE escalas
            SET data_missa = ?, dia_semana = ?, capela = ?, responsaveis = ?,
                funcoes_json = ?, horario = ?, observacoes = ?,
                tipo_celebracao = ?,
                chamada_realizada = CASE WHEN ? THEN 0 ELSE chamada_realizada END
            WHERE id = ?
            """,
            (
                data_final,
                dia,
                capela_final,
                responsaveis_final,
                funcoes_para_json,
                horario_final,
                observacoes_final,
                tipo_final,
                1 if atualizar_funcoes else 0,
                eid,
            ),
        )
        return True


def obter_escala(escala_id: Any) -> dict[str, Any] | None:
    """Retorna uma escala pelo id (com ``funcoes`` decodificado) ou ``None``."""
    eid = _para_int(escala_id, "escala_id")
    if _config_supabase() is not None:
        return _modulo_supabase().obter_escala(eid)
    with _conectar() as conn:
        linha = conn.execute(
            """
            SELECT e.*,
                   (SELECT COUNT(*) FROM participacoes p WHERE p.escala_id = e.id)
                       AS total_participacoes
            FROM escalas e WHERE e.id = ?
            """,
            (eid,),
        ).fetchone()
    if linha is None:
        return None
    item = dict(linha)
    item["funcoes"] = _parse_funcoes_json(item.get("funcoes_json"))
    return item


def listar_escalas(
    capela: str | None = None,
    data_inicio: Any = None,
    data_fim: Any = None,
) -> list[dict[str, Any]]:
    """Lista as escalas (mais recentes primeiro), com filtros opcionais.

    Cada item traz as colunas da tabela ``escalas``, a chave adicional
    ``funcoes`` (o JSON já decodificado em dicionário) e ``total_participacoes``.
    """
    if _config_supabase() is not None:
        return _modulo_supabase().listar_escalas(capela, data_inicio, data_fim)
    condicoes: list[str] = []
    params: list[Any] = []

    if capela is not None and str(capela).strip():
        condicoes.append("e.capela = ? COLLATE NOCASE")
        params.append(str(capela).strip())
    inicio = _normalizar_data(data_inicio)
    if inicio:
        condicoes.append("e.data_missa >= ?")
        params.append(inicio)
    fim = _normalizar_data(data_fim)
    if fim:
        condicoes.append("e.data_missa <= ?")
        params.append(fim)

    sql = """
        SELECT e.id, e.data_missa, e.dia_semana, e.capela, e.responsaveis,
               e.funcoes_json, e.criado_em, e.chamada_realizada,
               e.horario, e.observacoes, e.tipo_celebracao,
               (SELECT COUNT(*) FROM participacoes p WHERE p.escala_id = e.id)
                   AS total_participacoes,
               (SELECT COUNT(*) FROM participacoes p
                    WHERE p.escala_id = e.id AND p.status = 'Presente')
                   AS total_presentes,
               (SELECT COUNT(*) FROM participacoes p
                    WHERE p.escala_id = e.id AND p.status = 'Faltou')
                   AS total_faltas,
               (SELECT COUNT(*) FROM participacoes p
                    WHERE p.escala_id = e.id AND p.status = 'Substituido')
                   AS total_substituicoes
        FROM escalas e
    """
    if condicoes:
        sql += " WHERE " + " AND ".join(condicoes)
    sql += " ORDER BY e.data_missa DESC, e.id DESC"

    with _conectar() as conn:
        linhas = conn.execute(sql, params).fetchall()

    escalas: list[dict[str, Any]] = []
    for linha in linhas:
        item = dict(linha)
        item["funcoes"] = _parse_funcoes_json(item.get("funcoes_json"))
        escalas.append(item)
    return escalas


def obter_participacoes_escala(escala_id: int) -> list[dict[str, Any]]:
    """Retorna as participações de uma escala, com nome e foto do coroinha.

    Chaves: ``id``, ``escala_id``, ``coroinha_id``, ``nome``, ``foto_path``,
    ``funcao``, ``status``, ``substituto_de_id`` e ``substituto_de_nome``.
    Ordenadas pela ordem de criação.
    """
    escala_id = _para_int(escala_id, "escala_id")
    if _config_supabase() is not None:
        return _modulo_supabase().obter_participacoes_escala(escala_id)
    with _conectar() as conn:
        linhas = conn.execute(
            """
            SELECT p.id, p.escala_id, p.coroinha_id, c.nome AS nome,
                   c.foto_path AS foto_path, p.funcao, p.status,
                   p.substituto_de_id, p.substituto_de_nome
            FROM participacoes p
            LEFT JOIN coroinhas c ON c.id = p.coroinha_id
            WHERE p.escala_id = ?
            ORDER BY p.id
            """,
            (escala_id,),
        ).fetchall()
    return [dict(linha) for linha in linhas]


def listar_participacoes() -> list[dict[str, Any]]:
    """Lista todas as participações com nome do coroinha e dados da escala.

    Chaves: ``id``, ``escala_id``, ``coroinha_id``, ``nome``, ``data_missa``,
    ``capela``, ``funcao`` e ``status``. Ordenadas por data da missa e id.
    """
    if _config_supabase() is not None:
        return _modulo_supabase().listar_participacoes()
    with _conectar() as conn:
        linhas = conn.execute(
            """
            SELECT p.id, p.escala_id, p.coroinha_id, c.nome AS nome,
                   e.data_missa AS data_missa, e.capela AS capela,
                   p.funcao, p.status
            FROM participacoes p
            LEFT JOIN coroinhas c ON c.id = p.coroinha_id
            LEFT JOIN escalas e ON e.id = p.escala_id
            ORDER BY e.data_missa, p.id
            """
        ).fetchall()
    return [dict(linha) for linha in linhas]


def atualizar_presenca(participacao_id: int, status: str) -> bool:
    """Atualiza o status de uma participação ('Presente', 'Faltou' ou 'Substituido').

    Retorna ``True`` se a participação existe e foi atualizada; ``False`` caso
    contrário. Levanta ``ValueError`` para status inválido ou quando a vaga
    está substituída (é preciso desfazer a substituição antes).
    """
    if _config_supabase() is not None:
        return _modulo_supabase().atualizar_presenca(participacao_id, status)
    participacao_id = _para_int(participacao_id, "participacao_id")
    status_canonico = _validar_status(status)
    with _conectar() as conn:
        atual = conn.execute(
            "SELECT status, substituto_de_id FROM participacoes WHERE id = ?",
            (participacao_id,),
        ).fetchone()
        if atual is None:
            return False
        if atual["substituto_de_id"] is not None:
            raise ValueError(
                "Esta vaga está substituída. Desfaça a substituição antes "
                "de alterar a presença."
            )
        cursor = conn.execute(
            "UPDATE participacoes SET status = ? WHERE id = ?",
            (status_canonico, participacao_id),
        )
        if cursor.rowcount > 0:
            conn.execute(
                """
                UPDATE escalas SET chamada_realizada = 1
                WHERE id = (
                    SELECT escala_id FROM participacoes WHERE id = ?
                )
                """,
                (participacao_id,),
            )
            return True
        return False


def marcar_todos_presentes(escala_id: int) -> bool:
    """Marca como 'Presente' todas as vagas não substituídas da escala.

    As participações com status ``'Substituido'`` são preservadas (quem
    substituiu continua contando como presente na vaga). A chamada da escala
    é marcada como realizada. Retorna ``False`` se a escala não existir.
    """
    escala_id = _para_int(escala_id, "escala_id")
    if _config_supabase() is not None:
        return _modulo_supabase().marcar_todos_presentes(escala_id)
    with _conectar() as conn:
        existe = conn.execute(
            "SELECT id FROM escalas WHERE id = ?", (escala_id,)
        ).fetchone()
        if existe is None:
            return False
        conn.execute(
            """
            UPDATE participacoes
            SET status = 'Presente'
            WHERE escala_id = ? AND status <> 'Substituido'
            """,
            (escala_id,),
        )
        conn.execute(
            "UPDATE escalas SET chamada_realizada = 1 WHERE id = ?",
            (escala_id,),
        )
        return True


def limpar_chamada(escala_id: int) -> bool:
    """Reabre a chamada da escala (status volta ao padrão 'Presente').

    Desfaz também eventuais substituições registradas, devolvendo cada vaga ao
    coroinha original e restaurando o ``funcoes_json``. ``chamada_realizada``
    volta para 0 (chamada pendente). Retorna ``False`` se a escala não existir.
    """
    escala_id = _para_int(escala_id, "escala_id")
    if _config_supabase() is not None:
        return _modulo_supabase().limpar_chamada(escala_id)
    with _conectar() as conn:
        existe = conn.execute(
            "SELECT id FROM escalas WHERE id = ?", (escala_id,)
        ).fetchone()
        if existe is None:
            return False
        linhas = conn.execute(
            """
            SELECT p.id, p.coroinha_id, p.funcao, p.status,
                   p.substituto_de_id, p.substituto_de_nome,
                   c.nome AS nome_atual
            FROM participacoes p
            LEFT JOIN coroinhas c ON c.id = p.coroinha_id
            WHERE p.escala_id = ?
            ORDER BY p.id
            """,
            (escala_id,),
        ).fetchall()
        for p in linhas:
            if p["status"] == "Substituido" and p["substituto_de_id"] is not None:
                original = conn.execute(
                    "SELECT id, nome FROM coroinhas WHERE id = ?",
                    (int(p["substituto_de_id"]),),
                ).fetchone()
                nome_atual = str(p["nome_atual"] or "")
                if original is not None:
                    nome_original = str(original["nome"] or "")
                    conn.execute(
                        """
                        UPDATE participacoes
                        SET coroinha_id = ?, status = 'Presente',
                            substituto_de_id = NULL, substituto_de_nome = NULL
                        WHERE id = ?
                        """,
                        (int(original["id"]), int(p["id"])),
                    )
                    if nome_atual and nome_original:
                        _atualizar_funcoes_json_substituicao(
                            conn,
                            escala_id,
                            str(p["funcao"]),
                            nome_atual,
                            nome_original,
                        )
                    continue
            conn.execute(
                """
                UPDATE participacoes
                SET status = 'Presente',
                    substituto_de_id = NULL, substituto_de_nome = NULL
                WHERE id = ?
                """,
                (int(p["id"]),),
            )
        conn.execute(
            "UPDATE escalas SET chamada_realizada = 0 WHERE id = ?",
            (escala_id,),
        )
        return True


def definir_chamada_realizada(escala_id: int, realizada: bool = True) -> bool:
    """Marca (``True``) ou reabre (``False``) a chamada de uma escala."""
    escala_id = _para_int(escala_id, "escala_id")
    if _config_supabase() is not None:
        return _modulo_supabase().definir_chamada_realizada(escala_id, realizada)
    flag = 1 if realizada else 0
    with _conectar() as conn:
        cursor = conn.execute(
            "UPDATE escalas SET chamada_realizada = ? WHERE id = ?",
            (flag, escala_id),
        )
        return cursor.rowcount > 0


def _atualizar_funcoes_json_substituicao(
    conn: sqlite3.Connection,
    escala_id: int,
    funcao: str,
    nome_original: str | None,
    nome_substituto: str,
) -> None:
    """Troca o nome do coroinha original pelo do substituto no ``funcoes_json``."""
    linha = conn.execute(
        "SELECT funcoes_json FROM escalas WHERE id = ?", (escala_id,)
    ).fetchone()
    if linha is None or not linha["funcoes_json"]:
        return

    funcoes = _parse_funcoes_json(linha["funcoes_json"])
    if funcao not in funcoes:
        return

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
        if not novos:
            novos = [nome_substituto]
        funcoes[funcao] = novos
    elif isinstance(valor, str):
        if nome_original is None or valor.casefold() == nome_original.casefold():
            funcoes[funcao] = nome_substituto
    else:
        return

    conn.execute(
        "UPDATE escalas SET funcoes_json = ? WHERE id = ?",
        (json.dumps(funcoes, ensure_ascii=False), escala_id),
    )


def registrar_substituicao(participacao_id: int, substituto_id: int) -> bool:
    """Registra que o coroinha escalado foi substituído por outro.

    A participação passa a apontar para o coroinha substituto com status
    ``'Substituido'`` (ou seja, o substituto serviu no lugar do original) e o
    ``funcoes_json`` da escala é atualizado com o nome do substituto.

    Retorna ``False`` se a participação não existir. Levanta ``ValueError``
    se o substituto não existir no cadastro ou for o próprio coroinha escalado.
    """
    if _config_supabase() is not None:
        return _modulo_supabase().registrar_substituicao(participacao_id, substituto_id)
    participacao_id = _para_int(participacao_id, "participacao_id")
    substituto_id = _para_int(substituto_id, "substituto_id")

    with _conectar() as conn:
        participacao = conn.execute(
            """
            SELECT id, escala_id, coroinha_id, funcao, status, substituto_de_id
            FROM participacoes WHERE id = ?
            """,
            (participacao_id,),
        ).fetchone()
        if participacao is None:
            return False

        if (
            str(participacao["status"] or "") == "Substituido"
            or participacao["substituto_de_id"] is not None
        ):
            raise ValueError(
                "Esta vaga já está substituída. Desfaça a substituição antes "
                "de registrar outra."
            )

        escala_id = int(participacao["escala_id"])
        original_id = int(participacao["coroinha_id"])
        substituto = conn.execute(
            "SELECT id, nome FROM coroinhas WHERE id = ?", (substituto_id,)
        ).fetchone()
        if substituto is None:
            raise ValueError(f"Coroinha substituto com id {substituto_id} não encontrado.")
        if substituto_id == original_id:
            raise ValueError("O substituto deve ser diferente do coroinha escalado.")
        nome_substituto = str(substituto["nome"])

        ja_escalado = conn.execute(
            """
            SELECT p.id, c.nome FROM participacoes p
            LEFT JOIN coroinhas c ON c.id = p.coroinha_id
            WHERE p.escala_id = ? AND p.coroinha_id = ? AND p.id <> ?
            LIMIT 1
            """,
            (escala_id, substituto_id, participacao_id),
        ).fetchone()
        if ja_escalado is not None:
            raise ValueError(
                f"{nome_substituto} já está escalado(a) nesta mesma missa."
            )

        original = conn.execute(
            "SELECT nome FROM coroinhas WHERE id = ?", (original_id,)
        ).fetchone()
        nome_original = str(original["nome"]) if original is not None else None

        conn.execute(
            """
            UPDATE participacoes
            SET coroinha_id = ?, status = 'Substituido',
                substituto_de_id = ?, substituto_de_nome = ?
            WHERE id = ?
            """,
            (substituto_id, original_id, nome_original, participacao_id),
        )
        _atualizar_funcoes_json_substituicao(
            conn,
            escala_id,
            str(participacao["funcao"]),
            nome_original,
            nome_substituto,
        )
        conn.execute(
            "UPDATE escalas SET chamada_realizada = 1 WHERE id = ?",
            (escala_id,),
        )
        return True


def desfazer_substituicao(participacao_id: int) -> bool:
    """Desfaz a substituição registrada, devolvendo a vaga ao coroinha original.

    Restaura ``coroinha_id``, volta o status para ``'Presente'``, limpa os
    campos de substituição e atualiza o ``funcoes_json`` da escala. Retorna
    ``False`` se a participação não existir e levanta ``ValueError`` se não
    houver substituição registrada para desfazer.
    """
    if _config_supabase() is not None:
        return _modulo_supabase().desfazer_substituicao(participacao_id)
    participacao_id = _para_int(participacao_id, "participacao_id")
    with _conectar() as conn:
        participacao = conn.execute(
            """
            SELECT p.id, p.escala_id, p.coroinha_id, p.funcao, p.status,
                   p.substituto_de_id, p.substituto_de_nome,
                   c.nome AS nome_atual
            FROM participacoes p
            LEFT JOIN coroinhas c ON c.id = p.coroinha_id
            WHERE p.id = ?
            """,
            (participacao_id,),
        ).fetchone()
        if participacao is None:
            return False
        if (
            str(participacao["status"] or "") != "Substituido"
            or participacao["substituto_de_id"] is None
        ):
            raise ValueError(
                "Esta participação não possui substituição registrada para desfazer."
            )
        original_id = int(participacao["substituto_de_id"])
        original = conn.execute(
            "SELECT id, nome FROM coroinhas WHERE id = ?", (original_id,)
        ).fetchone()
        if original is None:
            raise ValueError(
                f"O coroinha original (id {original_id}) não está mais no cadastro."
            )
        nome_original = str(original["nome"] or "")
        nome_atual = str(participacao["nome_atual"] or "")
        conn.execute(
            """
            UPDATE participacoes
            SET coroinha_id = ?, status = 'Presente',
                substituto_de_id = NULL, substituto_de_nome = NULL
            WHERE id = ?
            """,
            (original_id, participacao_id),
        )
        if nome_atual and nome_original:
            _atualizar_funcoes_json_substituicao(
                conn,
                int(participacao["escala_id"]),
                str(participacao["funcao"]),
                nome_atual,
                nome_original,
            )
        conn.execute(
            "UPDATE escalas SET chamada_realizada = 1 WHERE id = ?",
            (int(participacao["escala_id"]),),
        )
        return True


# ---------------------------------------------------------------------------
# Ranking de performance
# ---------------------------------------------------------------------------

def obter_ranking_performance(
    somente_ativos: bool = False,
    data_inicio: Any = None,
    data_fim: Any = None,
) -> list[dict[str, Any]]:
    """Monta o ranking de participação dos coroinhas.

    Cada missa (escala) conta uma única vez por coroinha, mesmo que ele tenha
    sido escalado em várias funções na mesma celebração. Se houver mais de uma
    participação na mesma missa, prevalece 'Presente', depois 'Substituido' e
    por fim 'Faltou'.

    Os filtros opcionais ``data_inicio`` e ``data_fim`` (inclusivos, em
    qualquer formato aceito por ``_normalizar_data``) limitam as missas e as
    reuniões/ensaios considerados. Os pontos do Quiz continuam sendo o total
    acumulado do cadastro.

    Para cada coroinha:
    - ``presentes``: missas em que serviu com status 'Presente';
    - ``substituicoes``: missas em que serviu como substituto ('Substituido');
    - ``faltas``: missas com status 'Faltou';
    - ``serviu``: total de missas em que serviu (``presentes + substituicoes``);
    - ``total_registros``: ``serviu + faltas``;
    - ``taxa_presenca``: percentual de missas em que serviu (0 a 100, 1 casa);
    - ``pontos_quiz``: bônus do Quiz dos Coroinhas (não altera ``serviu``);
    - ``reunioes_presentes``: reuniões/ensaios de formação em que compareceu;
    - ``medalhas``: medalhas/conquistas calculadas automaticamente por ``conquistas.py``
      (sempre sobre o histórico completo, mesmo com filtro de período);
    - ``proxima_medalha``: próxima medalha alcançável e seu progresso (ou ``None``),
      também calculada sobre o histórico completo.

    Ordenado por ``serviu`` (desc), ``faltas`` (asc) e ``nome`` (asc).
    Por padrão inclui também coroinhas inativos (com zeros, se não tiverem
    participações); use ``somente_ativos=True`` para filtrar.
    """
    inicio = _normalizar_data(data_inicio)
    fim = _normalizar_data(data_fim)
    if _config_supabase() is not None:
        return _modulo_supabase().obter_ranking_performance(
            somente_ativos, data_inicio=inicio, data_fim=fim
        )
    filtro_escala = ""
    params_escala: list[Any] = []
    if inicio:
        filtro_escala += " AND e.data_missa >= ?"
        params_escala.append(inicio)
    if fim:
        filtro_escala += " AND e.data_missa <= ?"
        params_escala.append(fim)
    sql = """
        WITH participacao_por_missa AS (
            SELECT p.coroinha_id,
                   p.escala_id,
                   MAX(CASE WHEN p.status = 'Presente' THEN 1 ELSE 0 END) AS presente,
                   MAX(CASE WHEN p.status = 'Substituido' THEN 1 ELSE 0 END) AS substituido,
                   MAX(CASE WHEN p.status = 'Faltou' THEN 1 ELSE 0 END) AS faltou
            FROM participacoes p
            JOIN escalas e ON e.id = p.escala_id
            WHERE 1 = 1
    """ + filtro_escala + """
            GROUP BY p.coroinha_id, p.escala_id
        )
        SELECT c.id AS coroinha_id,
               c.nome AS nome,
               c.foto_path AS foto_path,
               c.ativo AS ativo,
               c.pontos_quiz AS pontos_quiz,
               COALESCE(SUM(CASE WHEN pm.presente = 1 THEN 1 ELSE 0 END), 0)
                   AS presentes,
               COALESCE(SUM(CASE WHEN pm.presente = 0 AND pm.substituido = 1
                                 THEN 1 ELSE 0 END), 0)
                   AS substituicoes,
               COALESCE(SUM(CASE WHEN pm.presente = 0 AND pm.substituido = 0
                                  AND pm.faltou = 1 THEN 1 ELSE 0 END), 0)
                   AS faltas
        FROM coroinhas c
        LEFT JOIN participacao_por_missa pm ON pm.coroinha_id = c.id
    """
    if somente_ativos:
        sql += " WHERE c.ativo = 1"
    sql += """
        GROUP BY c.id, c.nome, c.foto_path, c.ativo, c.pontos_quiz
        ORDER BY (presentes + substituicoes) DESC, faltas ASC, c.nome COLLATE NOCASE ASC
    """

    filtro_reuniao = ""
    params_reuniao: list[Any] = []
    if inicio:
        filtro_reuniao += " AND r.data_reuniao >= ?"
        params_reuniao.append(inicio)
    if fim:
        filtro_reuniao += " AND r.data_reuniao <= ?"
        params_reuniao.append(fim)

    with _conectar() as conn:
        linhas = conn.execute(sql, params_escala).fetchall()
        reunioes_por_coroinha = {
            int(linha["coroinha_id"]): int(linha["total"])
            for linha in conn.execute(
                """
                SELECT pr.coroinha_id, COUNT(DISTINCT pr.reuniao_id) AS total
                FROM presencas_reunioes pr
                JOIN reunioes r ON r.id = pr.reuniao_id
                WHERE pr.presente = 1
                """ + filtro_reuniao + """
                GROUP BY pr.coroinha_id
                """,
                params_reuniao,
            )
        }
        historico_por_coroinha: dict[int, tuple[int, int, int]] = {}
        reunioes_historico: dict[int, int] = {}
        if inicio or fim:
            # Medalhas e próxima medalha são sempre calculadas sobre o
            # histórico completo, mesmo quando o ranking está filtrado por data.
            for linha in conn.execute(
                """
                WITH participacao_por_missa AS (
                    SELECT coroinha_id,
                           escala_id,
                           MAX(CASE WHEN status = 'Presente' THEN 1 ELSE 0 END) AS presente,
                           MAX(CASE WHEN status = 'Substituido' THEN 1 ELSE 0 END) AS substituido,
                           MAX(CASE WHEN status = 'Faltou' THEN 1 ELSE 0 END) AS faltou
                    FROM participacoes
                    GROUP BY coroinha_id, escala_id
                )
                SELECT coroinha_id,
                       SUM(CASE WHEN presente = 1 THEN 1 ELSE 0 END) AS presentes,
                       SUM(CASE WHEN presente = 0 AND substituido = 1
                                THEN 1 ELSE 0 END) AS substituicoes,
                       SUM(CASE WHEN presente = 0 AND substituido = 0
                                      AND faltou = 1 THEN 1 ELSE 0 END) AS faltas
                FROM participacao_por_missa
                GROUP BY coroinha_id
                """
            ):
                historico_por_coroinha[int(linha["coroinha_id"])] = (
                    int(linha["presentes"] or 0),
                    int(linha["substituicoes"] or 0),
                    int(linha["faltas"] or 0),
                )
            reunioes_historico = {
                int(linha["coroinha_id"]): int(linha["total"])
                for linha in conn.execute(
                    """
                    SELECT pr.coroinha_id, COUNT(DISTINCT pr.reuniao_id) AS total
                    FROM presencas_reunioes pr
                    JOIN reunioes r ON r.id = pr.reuniao_id
                    WHERE pr.presente = 1
                    GROUP BY pr.coroinha_id
                    """
                )
            }

    ranking: list[dict[str, Any]] = []
    for linha in linhas:
        item = dict(linha)
        presentes = int(item["presentes"])
        substituicoes = int(item["substituicoes"])
        faltas = int(item["faltas"])
        serviu = presentes + substituicoes
        total_registros = serviu + faltas
        taxa = round(serviu / total_registros * 100, 1) if total_registros else 0.0
        cid = int(item["coroinha_id"])
        reunioes_presentes = reunioes_por_coroinha.get(cid, 0)
        if inicio or fim:
            pres_hist, sub_hist, falt_hist = historico_por_coroinha.get(
                cid, (0, 0, 0)
            )
            reunioes_hist = reunioes_historico.get(cid, 0)
        else:
            pres_hist, sub_hist, falt_hist = presentes, substituicoes, faltas
            reunioes_hist = reunioes_presentes
        serviu_hist = pres_hist + sub_hist
        total_hist = serviu_hist + falt_hist
        ranking.append(
            {
                "coroinha_id": cid,
                "nome": item["nome"],
                "foto_path": item["foto_path"],
                "ativo": int(item["ativo"]),
                "presentes": presentes,
                "substituicoes": substituicoes,
                "faltas": faltas,
                "serviu": serviu,
                "total_registros": total_registros,
                "taxa_presenca": taxa,
                "pontos_quiz": int(item.get("pontos_quiz") or 0),
                "reunioes_presentes": reunioes_presentes,
                "medalhas": conquistas.calcular_medalhas(
                    serviu_hist, sub_hist, falt_hist,
                    serviu_hist + falt_hist, reunioes_hist,
                ),
                "proxima_medalha": conquistas.proxima_medalha(
                    serviu_hist, sub_hist, falt_hist,
                    serviu_hist + falt_hist, reunioes_hist,
                ),
            }
        )
    return ranking


# ---------------------------------------------------------------------------
# Fotos na nuvem (Supabase) — fotos dos coroinhas e fundos enviados
# ---------------------------------------------------------------------------

def eh_foto_cloud(referencia: Any) -> bool:
    """``True`` quando a referência é uma URL pública (http/https) de foto na nuvem."""
    if not isinstance(referencia, str):
        return False
    return referencia.strip().lower().startswith(("http://", "https://"))


def salvar_foto_cloud(
    dados: bytes,
    mime: str = "image/jpeg",
    categoria: str = "coroinha",
    nome: str | None = None,
) -> str:
    """Envia uma imagem para o bucket público ``fotos`` do Supabase Storage.

    Devolve a URL pública gerada (para gravar em ``foto_path``).
    ``categoria`` é ``'coroinha'`` para fotos de cadastro ou ``'fundo'`` para
    imagens de fundo enviadas pelo usuário. Levanta ``ErroBanco`` quando o
    Supabase não está configurado ou falha.
    """
    if _config_supabase() is None:
        raise ErroBanco("Supabase não configurado: não é possível salvar fotos na nuvem.")
    return _modulo_supabase().salvar_foto_cloud(dados, mime=mime, categoria=categoria, nome=nome)


def obter_foto_cloud(referencia: str) -> tuple[bytes, str] | None:
    """Baixa uma imagem de uma URL pública do Supabase: ``(dados, mime)`` ou ``None``."""
    if _config_supabase() is None or not eh_foto_cloud(referencia):
        return None
    return _modulo_supabase().obter_foto_cloud(referencia)


def listar_fotos_cloud(categoria: str = "fundo") -> list[dict[str, Any]]:
    """Lista imagens de uma categoria no Supabase: ``[{ref, nome, mime}]``."""
    if _config_supabase() is None:
        return []
    return _modulo_supabase().listar_fotos_cloud(categoria)
