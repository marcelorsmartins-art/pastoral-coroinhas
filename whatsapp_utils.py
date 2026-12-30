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


def mensagem_escala_individual(
    nome_responsavel: str,
    nome_coroinha: str,
    capela: str,
    data_missa: Any,
    dia_semana: str,
    funcao: str,
) -> str:
    """Mensagem pronta para avisar os pais de um coroinha escalado."""
    responsavel = str(nome_responsavel or "").strip() or "Responsável"
    coroinha = str(nome_coroinha or "").strip() or "Coroinha"
    local = str(capela or "").strip() or "capela"
    dia = str(dia_semana or "").strip()
    data_txt = formatar_data_curta(data_missa)
    sufixo_dia = f" ({dia})" if dia else ""
    return (
        f"Olá {responsavel}! A paz de Cristo e o amor de Maria 🙏. O(a) {coroinha} "
        f"está escalado(a) para servir na {local} no dia {data_txt}{sufixo_dia} "
        f"na função de {str(funcao or '').strip()}. Podemos confirmar a presença?"
    )


def mensagem_aniversario(nome_coroinha: str, frase: Any = None) -> str:
    """Mensagem de parabéns para acompanhar o cartão de aniversariante.

    ``frase`` permite usar a mesma bênção escolhida no cartão; sem ela, usa a
    frase padrão de São Tarcísio e São Sebastião.
    """
    nome = str(nome_coroinha or "").strip() or "Coroinha"
    texto = " ".join(str(frase or FRASE_ANIVERSARIO).split()) or FRASE_ANIVERSARIO
    return f"🎉 {nome}, {texto} 🎂🙏"
