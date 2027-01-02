# -*- coding: utf-8 -*-
"""Mensagens e links diretos de WhatsApp usados pelo app.

Módulo sem dependências de Streamlit/banco para facilitar os testes.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Mapping
from urllib.parse import quote

FRASE_ANIVERSARIO = (
    "Feliz Aniversário! Que São Tarcísio e São Sebastião abençoem sempre a sua "
    "vida e o seu serviço ao altar!"
)


def limpar_telefone_whatsapp(telefone: Any) -> str:
    """Devolve apenas os dígitos do telefone com o DDI 55 quando necessário."""
    digitos = re.sub(r"\D", "", str(telefone or ""))
    digitos = digitos.lstrip("0")
    if not digitos:
        return ""
    if len(digitos) in (10, 11):
        return "55" + digitos
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        return digitos
    return digitos


def url_whatsapp(telefone: Any, mensagem: str) -> str | None:
    """Monta ``https://wa.me/55...?text=...``; retorna None se não houver telefone."""
    numero = limpar_telefone_whatsapp(telefone)
    if not numero:
        return None
    return f"https://wa.me/{numero}?text={quote(mensagem, safe='')}"


def url_whatsapp_compartilhar(mensagem: str) -> str:
    """Link genérico do WhatsApp (sem destinatário fixo) com a mensagem pronta."""
    return f"https://wa.me/?text={quote(mensagem, safe='')}"


def formatar_data_curta(valor: Any) -> str:
    """Formata ``date``/ISO/``DD/MM/AAAA`` como ``DD/MM``."""
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m")
    if isinstance(valor, date):
        return valor.strftime("%d/%m")
    texto = str(valor or "").strip()
    if not texto:
        return ""
    for formato, recorte in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(texto[:recorte], formato).strftime("%d/%m")
        except ValueError:
            continue
    if re.match(r"^\d{2}/\d{2}(?:/\d{2,4})?$", texto):
        return texto[:5]
    return texto


def nome_responsavel(coroinha: Mapping[str, Any]) -> str:
    """Nome do pai (preferência) ou da mãe para iniciar a mensagem."""
    pai = str(coroinha.get("nome_pai") or "").strip()
    mae = str(coroinha.get("nome_mae") or "").strip()
    return pai or mae or "Responsável"


def descricao_pais(coroinha: Mapping[str, Any]) -> str:
    """Texto com os nomes de pai e/ou mãe cadastrados para exibir na lista."""
    partes: list[str] = []
    pai = str(coroinha.get("nome_pai") or "").strip()
    mae = str(coroinha.get("nome_mae") or "").strip()
    if pai:
        partes.append(f"Pai: {pai}")
    if mae:
        partes.append(f"Mãe: {mae}")
    return " • ".join(partes) if partes else "Pais/responsáveis não informados"


def _normalizar_horario_mensagem(valor: Any) -> str:
    texto = _limpar_texto(valor).lower().replace(" ", "")
    if not texto:
        return ""
    texto = texto.replace("horas", "h").replace("hora", "h")
    match = re.fullmatch(r"(\d{1,2})(?:[:h.](\d{1,2}))?h?", texto)
    if not match:
        return ""
    hora = int(match.group(1))
    minuto = int(match.group(2) or 0)
    if not (0 <= hora <= 23 and 0 <= minuto <= 59):
        return ""
    return f"{hora:02d}:{minuto:02d}"


def mensagem_escala_individual(
    nome_responsavel: str,
    nome_coroinha: str,
    capela: str,
    data_missa: Any,
    dia_semana: str,
    funcao: str,
    *,
    horario: Any = None,
    observacoes: Any = None,
    link_portal: Any = None,
) -> str:
    """Mensagem pronta para avisar os pais de um coroinha escalado.

    ``horario``, ``observacoes`` e ``link_portal`` são opcionais; quando
    informados, complementam a mensagem sem alterar o texto padrão.
    """
    responsavel = str(nome_responsavel or "").strip() or "Responsável"
    coroinha = str(nome_coroinha or "").strip() or "Coroinha"
    local = str(capela or "").strip() or "capela"
    dia = str(dia_semana or "").strip()
    data_txt = formatar_data_curta(data_missa)
    sufixo_dia = f" ({dia})" if dia else ""
    hora = _normalizar_horario_mensagem(horario)
    sufixo_hora = f" às {hora}" if hora else ""
    mensagem = (
        f"Olá {responsavel}! A paz de Cristo e o amor de Maria 🙏. O(a) {coroinha} "
        f"está escalado(a) para servir na {local} no dia {data_txt}{sufixo_dia}{sufixo_hora} "
        f"na função de {str(funcao or '').strip()}."
    )
    obs = _limpar_texto(observacoes)
    if obs:
        mensagem += f" Observações: {obs}."
    mensagem += " Podemos confirmar a presença?"
    link = str(link_portal or "").strip()
    if link:
        mensagem += f"\n\n📖 Álbum e portal do coroinha: {link}"
    return mensagem


def mensagem_escala_mensal_coroinha(
    nome_responsavel: str,
    nome_coroinha: str,
    capela: str,
    ocorrencias: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    *,
    link_portal: Any = None,
) -> str:
    """Resumo mensal com todas as datas/funções de um coroinha."""
    responsavel = str(nome_responsavel or "").strip() or "Responsável"
    coroinha = str(nome_coroinha or "").strip() or "Coroinha"
    local = str(capela or "").strip() or "capela"
    linhas = [
        f"Olá {responsavel}! A paz de Cristo e o amor de Maria 🙏.",
        f"Seguem os dias em que o(a) {coroinha} está escalado(a) na {local}:",
    ]
    for ocorrencia in ocorrencias or []:
        data = ocorrencia.get("data")
        dia = str(ocorrencia.get("dia_semana") or "").strip()
        funcoes = ocorrencia.get("funcoes")
        if isinstance(funcoes, (list, tuple, set)):
            funcao_txt = " / ".join(str(f).strip() for f in funcoes if str(f).strip())
        else:
            funcao_txt = str(
                funcoes or ocorrencia.get("funcao") or ""
            ).strip()
        data_txt = formatar_data_curta(data)
        dia_txt = f" ({dia})" if dia else ""
        hora_txt = _normalizar_horario_mensagem(ocorrencia.get("horario"))
        horario_txt = f" às {hora_txt}" if hora_txt else ""
        linha = f"• {data_txt}{dia_txt}{horario_txt} — {funcao_txt or 'Servir'}"
        observacoes = _limpar_texto(ocorrencia.get("observacoes"))
        if observacoes:
            linha += f" ({observacoes})"
        linhas.append(linha)
    mensagem = "\n".join(linhas)
    mensagem += "\n\nPodemos confirmar a presença?"
    link = str(link_portal or "").strip()
    if link:
        mensagem += f"\n\n📖 Álbum e portal do coroinha: {link}"
    return mensagem


def mensagem_aniversario(nome_coroinha: str, frase: Any = None) -> str:
    """Mensagem de parabéns para acompanhar o cartão de aniversariante.

    ``frase`` permite usar a mesma bênção escolhida no cartão; sem ela, usa a
    frase padrão de São Tarcísio e São Sebastião.
    """
    nome = str(nome_coroinha or "").strip() or "Coroinha"
    texto = " ".join(str(frase or FRASE_ANIVERSARIO).split()) or FRASE_ANIVERSARIO
    return f"🎉 {nome}, {texto} 🎂🙏"


_DIAS_SEMANA_PT = (
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
)


def _interpretar_data(valor: Any) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor or "").strip()
    if not texto:
        return None
    for formato, recorte in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(texto[:recorte], formato).date()
        except ValueError:
            continue
    return None


def formatar_data_completa(valor: Any) -> str:
    """Formata ``date``/ISO/``DD/MM/AAAA`` como ``DD/MM/AAAA``."""
    data = _interpretar_data(valor)
    if data is None:
        return str(valor or "").strip()
    return data.strftime("%d/%m/%Y")


def dia_semana_reuniao(valor: Any) -> str:
    """Dia da semana em português para a data informada (vazio se inválida)."""
    data = _interpretar_data(valor)
    if data is None:
        return ""
    return _DIAS_SEMANA_PT[data.weekday()]


def _limpar_texto(valor: Any) -> str:
    return " ".join(str(valor or "").split())


def mensagem_convite_reuniao(
    nome_responsavel: str,
    nome_coroinha: str,
    data_reuniao: Any,
    tema: str,
    observacoes: Any = None,
) -> str:
    """Convite/lembrete individual aos pais com data e tema da reunião/ensaio."""
    responsavel = str(nome_responsavel or "").strip() or "Responsável"
    coroinha = str(nome_coroinha or "").strip() or "Coroinha"
    tema_txt = _limpar_texto(tema) or "Reunião / Ensaio"
    data_txt = formatar_data_completa(data_reuniao)
    dia = dia_semana_reuniao(data_reuniao)
    data_exib = f"{data_txt} ({dia})" if dia else data_txt
    mensagem = (
        f"Olá {responsavel}! A paz de Cristo e o amor de Maria 🙏. "
        f"Lembramos que haverá {tema_txt} no dia {data_exib}. "
        f"Contamos com a presença do(a) {coroinha}!"
    )
    obs = _limpar_texto(observacoes)
    if obs:
        mensagem += f" Observações: {obs}"
    return mensagem


def mensagem_reuniao_grupo(
    data_reuniao: Any,
    tema: str,
    observacoes: Any = None,
    capela: str | None = None,
) -> str:
    """Mensagem pronta para o grupo dos pais divulgando a reunião/ensaio."""
    tema_txt = _limpar_texto(tema) or "Reunião / Ensaio"
    data_txt = formatar_data_completa(data_reuniao)
    dia = dia_semana_reuniao(data_reuniao)
    data_exib = f"{data_txt} ({dia})" if dia else data_txt
    linhas = [
        "🙏 *PASTORAL DOS COROINHAS*",
        "",
        f"📅 *Data:* {data_exib}",
        f"📚 *Tema:* {tema_txt}",
    ]
    local = _limpar_texto(capela)
    if local:
        linhas.append(f"⛪ *Local:* {local}")
    obs = _limpar_texto(observacoes)
    if obs:
        linhas.append(f"📝 *Observações:* {obs}")
    linhas.extend(
        [
            "",
            "Contamos com a presença de todos os coroinhas e cerimoniários! "
            "Que Deus abençoe! 🙌",
        ]
    )
    return "\n".join(linhas)
