# -*- coding: utf-8 -*-
"""Importação em massa de coroinhas por planilha Excel (.xlsx) ou CSV.

Módulo sem dependências de Streamlit: gera a planilha modelo com as colunas
exatas, lê arquivos ``.xlsx``/``.csv``, normaliza os campos e prepara a
importação ignorando nomes vazios, já cadastrados ou duplicados na planilha.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import database as db
import escala_inteligente as ei

COLUNAS_MODELO: tuple[str, ...] = (
    "nome",
    "data_nascimento",
    "nome_pai",
    "nome_mae",
    "telefone_pais",
    "nivel_experiencia",
    "restricoes_dias",
    "tamanho_tunica",
    "data_ingresso",
    "cargo",
)

_LARGURAS_COLUNAS: dict[str, int] = {
    "nome": 32,
    "data_nascimento": 16,
    "nome_pai": 28,
    "nome_mae": 28,
    "telefone_pais": 21,
    "nivel_experiencia": 20,
    "restricoes_dias": 20,
    "tamanho_tunica": 18,
    "data_ingresso": 18,
    "cargo": 22,
}

_ALIASES_CABECALHOS: dict[str, str] = {
    "nome_completo": "nome",
    "data_de_nascimento": "data_nascimento",
    "nascimento": "data_nascimento",
    "nome_do_pai": "nome_pai",
    "pai": "nome_pai",
    "nome_da_mae": "nome_mae",
    "mae": "nome_mae",
    "telefone": "telefone_pais",
    "telefone_whatsapp_dos_pais": "telefone_pais",
    "whatsapp": "telefone_pais",
    "nivel": "nivel_experiencia",
    "nivel_de_experiencia": "nivel_experiencia",
    "disponibilidade": "restricoes_dias",
    "disponibilidade_de_dias": "restricoes_dias",
    "restricoes_de_dias": "restricoes_dias",
    "tamanho_da_tunica": "tamanho_tunica",
    "tamanho_veste": "tamanho_tunica",
    "veste": "tamanho_tunica",
    "data_de_ingresso": "data_ingresso",
    "ingresso": "data_ingresso",
    "data_investidura": "data_ingresso",
    "data_de_investidura": "data_ingresso",
    "investidura": "data_ingresso",
    "data_ingresso_investidura": "data_ingresso",
    "cargo": "cargo",
    "funcao": "cargo",
    "funcao_na_pastoral": "cargo",
    "funcao_pastoral": "cargo",
    "coordenador": "cargo",
    "cerimoniario": "cargo",
    "cerimoniaria": "cargo",
    "cerimoniario_a": "cargo",
    "cerimoniaria_a": "cargo",
    "cerimoniarios": "cargo",
    "cerimoniarias": "cargo",
}

_FORMATOS_DATA: tuple[str, ...] = (
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d/%m/%y",
    "%d-%m-%y",
)

_DATA_MINIMA = date(1950, 1, 1)


# ---------------------------------------------------------------------------
# Planilha modelo
# ---------------------------------------------------------------------------

def gerar_modelo_xlsx() -> bytes:
    """Gera a planilha modelo (.xlsx) com as colunas exatas de importação."""
    workbook = Workbook()
    planilha = workbook.active
    planilha.title = "Coroinhas"
    planilha.append(list(COLUNAS_MODELO))

    estilo_cabecalho = Font(bold=True, color="FFFFFF")
    preenchimento = PatternFill("solid", fgColor="2F5D9E")
    for indice, coluna in enumerate(COLUNAS_MODELO, start=1):
        celula = planilha.cell(row=1, column=indice)
        celula.font = estilo_cabecalho
        celula.fill = preenchimento
        celula.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        planilha.column_dimensions[get_column_letter(indice)].width = _LARGURAS_COLUNAS.get(
            coluna, 18
        )
    planilha.freeze_panes = "A2"

    instrucoes = workbook.create_sheet(title="Instruções")
    instrucoes.append(["Coluna", "Como preencher"])
    linhas_instrucoes = [
        ("nome", "Obrigatório. Linhas com nome vazio são ignoradas."),
        (
            "data_nascimento",
            "Opcional. Use DD/MM/AAAA ou AAAA-MM-DD (ex.: 10/03/2012).",
        ),
        ("nome_pai", "Opcional."),
        ("nome_mae", "Opcional."),
        ("telefone_pais", "Opcional. Telefone/WhatsApp com DDD."),
        (
            "nivel_experiencia",
            "Iniciante, Intermediário ou Experiente. Se ficar vazio, usa Intermediário.",
        ),
        (
            "restricoes_dias",
            "Todos os dias, Apenas Domingos ou Apenas Sábados. Se ficar vazio, usa Todos os dias.",
        ),
        (
            "tamanho_tunica",
            "PP, P, M, G, GG ou Própria. Se ficar vazio, usa Não informada.",
        ),
        (
            "data_ingresso",
            "Opcional. Data de ingresso/investidura na pastoral "
            "(DD/MM/AAAA, AAAA-MM-DD ou apenas o ano AAAA).",
        ),
        (
            "cargo",
            "Opcional. Coroinha (padrão), Cerimoniário(a), Coordenador(a) ou "
            "Coordenador(a) Geral.",
        ),
        (
            "Observações",
            "A importação lê a primeira aba (Coroinhas). Nomes vazios, já cadastrados "
            "ou repetidos na planilha são ignorados. Cada novo coroinha recebe um "
            "avatar padrão com as iniciais.",
        ),
    ]
    for coluna, orientacao in linhas_instrucoes:
        instrucoes.append([coluna, orientacao])
    for celula in instrucoes[1]:
        celula.font = estilo_cabecalho
        celula.fill = preenchimento
        celula.alignment = Alignment(horizontal="center", vertical="center")
    instrucoes.column_dimensions["A"].width = 22
    instrucoes.column_dimensions["B"].width = 88
    for linha in instrucoes.iter_rows(min_row=2):
        for celula in linha:
            celula.alignment = Alignment(vertical="top", wrap_text=True)
    instrucoes.freeze_panes = "A2"

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Leitura de arquivos .xlsx / .csv
# ---------------------------------------------------------------------------

def _texto_celula(valor: Any) -> str:
    """Converte o conteúdo da célula em texto limpo (sem espaços nas pontas)."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sim" if valor else "Não"
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, float):
        if valor.is_integer():
            return str(int(valor))
        return str(valor).strip()
    return str(valor).replace("\xa0", " ").strip()


def _limpar_nome(valor: Any) -> str:
    texto = _texto_celula(valor)
    return re.sub(r"\s+", " ", texto).strip()


def _normalizar_cabecalho(valor: Any) -> str:
    texto = db._sem_acento(_texto_celula(valor))
    chave = re.sub(r"[^a-z0-9]+", "_", texto).strip("_")
    return _ALIASES_CABECALHOS.get(chave, chave)


def _ler_csv(dados: bytes) -> list[list[Any]]:
    texto: str | None = None
    for codificacao in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            texto = dados.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    if texto is None:
        raise ValueError("Não foi possível ler o CSV: codificação não reconhecida.")
    if not texto.strip():
        raise ValueError("O arquivo CSV está vazio.")

    linhas_texto = texto.splitlines()
    amostra = "\n".join(linhas_texto[:20])
    try:
        dialeto = csv.Sniffer().sniff(amostra, delimiters=",;\t")
        delimitador = dialeto.delimiter
    except csv.Error:
        primeira = linhas_texto[0] if linhas_texto else ""
        if primeira.count(";") >= max(primeira.count(","), primeira.count("\t")):
            delimitador = ";"
        elif primeira.count("\t") > primeira.count(","):
            delimitador = "\t"
        else:
            delimitador = ","
    leitor = csv.reader(io.StringIO(texto), delimiter=delimitador)
    return [list(linha) for linha in leitor]


def _ler_xlsx(dados: bytes) -> list[list[Any]]:
    try:
        workbook = load_workbook(io.BytesIO(dados), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError(
            "Não foi possível ler o arquivo .xlsx. Verifique se é uma planilha válida."
        ) from exc
    try:
        planilha = workbook.active or workbook.worksheets[0]
        return [list(linha) for linha in planilha.iter_rows(values_only=True)]
    except Exception as exc:
        raise ValueError("Não foi possível ler os dados da planilha .xlsx.") from exc
    finally:
        workbook.close()


def _matriz_para_registros(linhas: Sequence[Sequence[Any]]) -> list[dict[str, Any]]:
    indice_cabecalho: int | None = None
    for indice, linha in enumerate(linhas):
        if any(_texto_celula(celula) for celula in linha):
            indice_cabecalho = indice
            break
    if indice_cabecalho is None:
        raise ValueError("A planilha está vazia.")

    cabecalhos = linhas[indice_cabecalho]
    mapa_colunas: dict[str, int] = {}
    for indice, valor in enumerate(cabecalhos):
        coluna = _normalizar_cabecalho(valor)
        if coluna in COLUNAS_MODELO and coluna not in mapa_colunas:
            mapa_colunas[coluna] = indice
    if "nome" not in mapa_colunas:
        raise ValueError(
            "A planilha precisa ter a coluna 'nome' na primeira linha "
            f"(colunas esperadas: {', '.join(COLUNAS_MODELO)})."
        )

    registros: list[dict[str, Any]] = []
    for indice in range(indice_cabecalho + 1, len(linhas)):
        linha = linhas[indice]
        if not any(_texto_celula(celula) for celula in linha):
            continue
        registro: dict[str, Any] = {"_linha": indice + 1}
        for coluna in COLUNAS_MODELO:
            posicao = mapa_colunas.get(coluna)
            registro[coluna] = (
                linha[posicao] if posicao is not None and posicao < len(linha) else None
            )
        registros.append(registro)
    return registros


def ler_planilha(dados: bytes, nome_arquivo: str = "") -> list[dict[str, Any]]:
    """Lê um arquivo .xlsx ou .csv e devolve as linhas com as colunas do modelo.

    Cada item traz ``_linha`` (número da linha na planilha) e as chaves de
    ``COLUNAS_MODELO`` com os valores originais das células (ou ``None`` quando
    a coluna não existe no arquivo). Linhas totalmente vazias são ignoradas.
    """
    if not dados:
        raise ValueError("O arquivo enviado está vazio.")
    sufixo = Path(str(nome_arquivo or "")).suffix.lower()
    if sufixo == ".csv":
        linhas = _ler_csv(dados)
    elif sufixo in (".xlsx", ".xlsm"):
        linhas = _ler_xlsx(dados)
    else:
        raise ValueError(
            "Formato de arquivo não suportado. Envie uma planilha .xlsx ou .csv."
        )
    return _matriz_para_registros(linhas)


# ---------------------------------------------------------------------------
# Normalização e preparação para importação
# ---------------------------------------------------------------------------

def _chave_nome(nome: Any) -> str:
    return re.sub(r"\s+", " ", db._sem_acento(_limpar_nome(nome))).strip()


def _normalizar_data_nascimento(
    valor: Any, hoje: date
) -> tuple[str | None, str | None]:
    """Devolve ``(data_iso, erro)``; vazio é válido e vira ``(None, None)``."""
    if valor is None:
        return None, None
    data_nascimento: date | None = None
    if isinstance(valor, datetime):
        data_nascimento = valor.date()
    elif isinstance(valor, date):
        data_nascimento = valor
    else:
        if isinstance(valor, float) and valor.is_integer():
            valor = int(valor)
        texto = str(valor).replace("\xa0", " ").strip()
        if not texto:
            return None, None
        for formato in _FORMATOS_DATA:
            try:
                data_nascimento = datetime.strptime(texto, formato).date()
                break
            except ValueError:
                continue
        if data_nascimento is None and len(texto) >= 19 and "T" in texto:
            try:
                data_nascimento = datetime.fromisoformat(texto).date()
            except ValueError:
                data_nascimento = None
        if data_nascimento is None:
            return None, "Data de nascimento inválida"
    if data_nascimento < _DATA_MINIMA or data_nascimento > hoje:
        return None, "Data de nascimento fora do intervalo permitido (1950 até hoje)"
    return data_nascimento.isoformat(), None


def _normalizar_data_ingresso(
    valor: Any, hoje: date
) -> tuple[str | None, str | None]:
    """Devolve ``(data_iso, erro)`` para a data de ingresso; vazio é válido."""
    if valor is None:
        return None, None
    data_ingresso: date | None = None
    if isinstance(valor, datetime):
        data_ingresso = valor.date()
    elif isinstance(valor, date):
        data_ingresso = valor
    else:
        if isinstance(valor, float) and valor.is_integer():
            valor = int(valor)
        texto = str(valor).replace("\xa0", " ").strip()
        if not texto:
            return None, None
        for formato in (*_FORMATOS_DATA, "%Y"):
            try:
                data_ingresso = datetime.strptime(texto, formato).date()
                break
            except ValueError:
                continue
        if data_ingresso is None and len(texto) >= 19 and "T" in texto:
            try:
                data_ingresso = datetime.fromisoformat(texto).date()
            except ValueError:
                data_ingresso = None
        if data_ingresso is None:
            return None, "Data de ingresso inválida"
    if data_ingresso < _DATA_MINIMA or data_ingresso > hoje:
        return None, "Data de ingresso fora do intervalo permitido (1950 até hoje)"
    return data_ingresso.isoformat(), None


def preparar_importacao(
    linhas: Sequence[Mapping[str, Any]],
    nomes_existentes: Iterable[Any] = (),
    hoje: date | None = None,
) -> dict[str, Any]:
    """Classifica as linhas lidas em prontas para importar ou ignoradas.

    Ignora linhas com nome vazio, nomes já cadastrados (comparação sem
    diferenciar maiúsculas/acentos/espaços extras), duplicados na própria
    planilha e campos inválidos (data, nível de experiência ou tamanho da
    túnica). Devolve ``{"linhas", "prontos", "ignorados"}``.
    """
    referencia = hoje or date.today()
    existentes = {
        _chave_nome(nome)
        for nome in nomes_existentes
        if _chave_nome(nome)
    }
    vistos: set[str] = set()
    resultado: list[dict[str, Any]] = []

    def montar(
        numero_linha: int,
        nome: str,
        data_nascimento: str,
        data_ingresso: str,
        nome_pai: str,
        nome_mae: str,
        telefone_pais: str,
        nivel_experiencia: str,
        restricoes_dias: str | None,
        tamanho_tunica: str,
        pronto: bool,
        motivo: str = "",
        cargo: str = db.CARGO_PADRAO,
    ) -> dict[str, Any]:
        return {
            "linha": numero_linha,
            "nome": nome,
            "data_nascimento": data_nascimento,
            "data_ingresso": data_ingresso,
            "nome_pai": nome_pai,
            "nome_mae": nome_mae,
            "telefone_pais": telefone_pais,
            "nivel_experiencia": nivel_experiencia,
            "restricoes_dias": restricoes_dias,
            "tamanho_tunica": tamanho_tunica,
            "cargo": cargo,
            "pronto": pronto,
            "motivo": motivo,
        }

    for posicao, bruto in enumerate(linhas):
        numero_linha = int(bruto.get("_linha") or posicao + 2)
        nome = _limpar_nome(bruto.get("nome"))
        pai = _texto_celula(bruto.get("nome_pai"))
        mae = _texto_celula(bruto.get("nome_mae"))
        telefone = _texto_celula(bruto.get("telefone_pais"))
        nivel_bruto = _texto_celula(bruto.get("nivel_experiencia"))
        tamanho_bruto = _texto_celula(bruto.get("tamanho_tunica"))
        cargo_bruto = _texto_celula(bruto.get("cargo"))
        data_bruta = _texto_celula(bruto.get("data_nascimento"))
        data_ingresso_bruta = _texto_celula(bruto.get("data_ingresso"))
        disponibilidade = ei.classificar_disponibilidade(
            _texto_celula(bruto.get("restricoes_dias"))
        )
        restricao = (
            None
            if disponibilidade == ei.DISPONIBILIDADE_PADRAO
            else disponibilidade
        )

        if not nome:
            resultado.append(
                montar(
                    numero_linha, "", data_bruta, data_ingresso_bruta, pai, mae,
                    telefone, nivel_bruto, restricao, tamanho_bruto, False,
                    "Nome vazio",
                )
            )
            continue

        chave = _chave_nome(nome)
        if chave in existentes:
            resultado.append(
                montar(
                    numero_linha, nome, data_bruta, data_ingresso_bruta, pai,
                    mae, telefone, nivel_bruto, restricao, tamanho_bruto, False,
                    "Já cadastrado",
                )
            )
            continue

        data_iso, erro_data = _normalizar_data_nascimento(
            bruto.get("data_nascimento"), referencia
        )
        if erro_data:
            resultado.append(
                montar(
                    numero_linha, nome, data_bruta, data_ingresso_bruta, pai,
                    mae, telefone, nivel_bruto, restricao, tamanho_bruto, False,
                    erro_data,
                )
            )
            continue

        data_ingresso_iso, erro_ingresso = _normalizar_data_ingresso(
            bruto.get("data_ingresso"), referencia
        )
        if erro_ingresso:
            resultado.append(
                montar(
                    numero_linha, nome, data_iso or "", data_ingresso_bruta, pai,
                    mae, telefone, nivel_bruto, restricao, tamanho_bruto, False,
                    erro_ingresso,
                )
            )
            continue

        try:
            nivel = db._normalizar_nivel_experiencia(nivel_bruto or None)
        except ValueError:
            resultado.append(
                montar(
                    numero_linha, nome, data_iso or "", data_ingresso_iso or "",
                    pai, mae, telefone, nivel_bruto, restricao, tamanho_bruto,
                    False,
                    "Nível de experiência inválido (use Iniciante, Intermediário ou Experiente)",
                )
            )
            continue

        try:
            tamanho = db._normalizar_tamanho_tunica(tamanho_bruto or None)
        except ValueError:
            resultado.append(
                montar(
                    numero_linha, nome, data_iso or "", data_ingresso_iso or "",
                    pai, mae, telefone, nivel, restricao, tamanho_bruto, False,
                    "Tamanho da túnica inválido (use PP, P, M, G, GG ou Própria)",
                )
            )
            continue

        try:
            cargo = db._normalizar_cargo(cargo_bruto or None)
        except ValueError:
            resultado.append(
                montar(
                    numero_linha, nome, data_iso or "", data_ingresso_iso or "",
                    pai, mae, telefone, nivel, restricao, tamanho, False,
                    "Função/cargo inválido (use Coroinha, Cerimoniário(a), "
                    "Coordenador(a) ou Coordenador(a) Geral)",
                )
            )
            continue

        if chave in vistos:
            resultado.append(
                montar(
                    numero_linha, nome, data_iso or "", data_ingresso_iso or "",
                    pai, mae, telefone, nivel, restricao, tamanho, False,
                    "Duplicado na planilha",
                    cargo=cargo,
                )
            )
            continue

        vistos.add(chave)
        resultado.append(
            montar(
                numero_linha, nome, data_iso or "", data_ingresso_iso or "",
                pai, mae, telefone, nivel, restricao, tamanho, True,
                cargo=cargo,
            )
        )

    prontos = [linha for linha in resultado if linha["pronto"]]
    ignorados = [linha for linha in resultado if not linha["pronto"]]
    return {"linhas": resultado, "prontos": prontos, "ignorados": ignorados}


def importar_coroinhas(
    prontos: Sequence[Mapping[str, Any]],
    adicionar_coroinha: Callable[..., int],
    criar_avatar: Callable[[str], str | None] | None = None,
) -> dict[str, Any]:
    """Cadastra os coroinhas já preparados usando a função de banco informada.

    ``criar_avatar`` recebe o nome e devolve o ``foto_path`` do avatar padrão
    (ou ``None`` se falhar; nesse caso o app ainda exibe o avatar com iniciais).
    Devolve ``{"criados": [{"id", "nome"}], "erros": ["Nome: motivo"]}``.
    """
    criados: list[dict[str, Any]] = []
    erros: list[str] = []
    for item in prontos:
        nome = _limpar_nome(item.get("nome"))
        foto_path: str | None = None
        if criar_avatar is not None and nome:
            try:
                foto_path = criar_avatar(nome)
            except Exception:
                foto_path = None
        try:
            coroinha_id = adicionar_coroinha(
                nome=nome,
                data_nascimento=item.get("data_nascimento") or None,
                data_ingresso=item.get("data_ingresso") or None,
                nome_pai=item.get("nome_pai") or None,
                nome_mae=item.get("nome_mae") or None,
                telefone_pais=item.get("telefone_pais") or None,
                foto_path=foto_path,
                nivel_experiencia=item.get("nivel_experiencia")
                or db.NIVEL_EXPERIENCIA_PADRAO,
                restricoes_dias=item.get("restricoes_dias") or None,
                tamanho_tunica=item.get("tamanho_tunica") or db.TAMANHO_TUNICA_PADRAO,
                cargo=item.get("cargo") or db.CARGO_PADRAO,
            )
        except (ValueError, db.ErroBanco) as exc:
            erros.append(f"{nome}: {exc}")
        else:
            criados.append({"id": int(coroinha_id), "nome": nome})
    return {"criados": criados, "erros": erros}
