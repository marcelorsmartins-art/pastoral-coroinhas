# -*- coding: utf-8 -*-
"""App Streamlit — Pastoral dos Coroinhas.

Gestão completa em 6 abas:
1. "📅 Montar Escala & WhatsApp" — duas sub-abas: "Missa Única" (formulário
   da escala, arte personalizável, pré-visualização, salvamento no banco,
   download do PNG, texto para WhatsApp e aviso individual aos pais) e
   "🗓️ Escala do Mês Inteiro" (gera todas as missas do mês com rodízio,
   tabela editável, salvamento em lote e PDF mensal para mural/WhatsApp).
2. "✅ Chamada / Presença" — duas sub-abas: "Chamada das Missas" (marcação de
   presença/falta e registro de substituições) e "📋 Chamada de Reuniões /
   Ensaios" (registro de reuniões de formação/ensaios com os presentes).
3. "🏆 Ranking & Performance" — pódio, gráfico Plotly e tabela de assiduidade
   (com o bônus de pontos do Quiz).
4. "👦👧 Cadastro de Coroinhas" — cadastro com foto, importação em massa por
   planilha Excel/CSV e galeria em cards.
5. "📖 Formação & Quiz" — três sub-abas: "Álbum de 20 Figurinhas & Passaporte"
   (20 figurinhas de Jesus, Nossa Senhora e Santos em grade 5×4, progresso,
   imagem 1080×1350 para WhatsApp, passaporte PDF com 4 cartões por folha A4,
   botão de WhatsApp dos pais e portal público do coroinha), "Quiz dos
   Coroinhas" (82 perguntas em três níveis, 5 sorteadas por rodada, pontos
   salvos) e "Guia de Formação Litúrgica" (6 categorias com utensílios da
   Eucaristia, objetos de incensação e ritos, vestes, mobiliário/livros,
   partes da Santa Missa e cores litúrgicas). O Portal Público do Coroinha usa
   as mesmas três sub-abas dentro de Formação & Quiz.
6. "⛪ Sacristia & Caixa" — controle de vestes (tamanho da túnica por
   coroinha ativo) e livro-caixa interno da pastoral (entradas, saídas e saldo).

O acesso é protegido por uma senha simples (APP_PASSWORD nos Secrets; padrão
"coroinhas2026") e a aba de ranking oferece backup completo em Excel (.xlsx).

Executar com:  streamlit run app.py
"""

from __future__ import annotations

import base64
import calendar
import hashlib
import html
import io
import json
import os
import re
import secrets
import unicodedata
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from PIL import Image, ImageDraw, ImageOps
from streamlit_cropper import st_cropper

import album_figurinhas as album
import avatar_generator as avatar_gen
import backup
import birthday_card as bc
import cadastro_utils as cau
import card_generator as cg
import certificado
import chamada_utils as cu
import conquistas
import database as db
import escala_inteligente as ei
import escala_mensal as em
import escala_utils as eu
import formacao
import formacao_utils as fu
import importacao_coroinhas as importacao
import liturgia
import passaporte
import quiz
import ranking_utils as ru
import relatorio_album as ralb
import relatorio_cadastro as rcad
import relatorio_chamada as rc
import relatorio_formacao as rform
import relatorio_ranking as rr
import relatorio_sacristia as rsac
import sacristia_utils as su
import whatsapp_utils as wu

BASE_DIR = Path(__file__).resolve().parent
BOOTSTRAP_ICONS_CDN = (
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css">'
)
PASTA_FOTOS = BASE_DIR / "fotos_coroinhas"
PASTA_FUNDOS = BASE_DIR / "fundos"
PASTA_CONFIG = BASE_DIR / "config"
CAMINHO_LOGO_PAROQUIA = PASTA_CONFIG / "logo_paroquia.png"
PASTA_COMPROVANTES = BASE_DIR / "comprovantes_caixa"

TAMANHO_FOTO = 480
CAPELA_PADRAO = "Capela São Sebastião"
SENHA_PADRAO = "coroinhas2026"
TIPO_MISSA_COMUM = "Missa Comum (9 funções)"
TIPO_MISSA_SOLENE = "Missa Solene / Festa do Padroeiro (15 funções)"
OPCOES_TIPO_CELEBRACAO = (TIPO_MISSA_COMUM, TIPO_MISSA_SOLENE)
CORES_TEXTO_ARTE = {
    "Preto com fundo claro": "preto",
    "Branco com fundo escuro": "branco",
}
EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
PALETA_AVATAR = (
    (47, 93, 158), (46, 125, 90), (140, 40, 60),
    (176, 132, 52), (95, 70, 150), (120, 85, 60), (30, 110, 125),
)

TEMA_PADRAO = "1. Bordô Litúrgico (Padrão)"
TEMAS: dict[str, dict[str, str]] = {
    "1. Bordô Litúrgico (Padrão)": {
        "cor_escura": "#450a0a",
        "cor_principal": "#7f1d1d",
        "cor_hover": "#991b1b",
        "cor_destaque": "#f59e0b",
        "fundo_app": "#faf8f5",
        "subtitulo_cor": "#fef3c7",
    },
    "2. Azul Mariano": {
        "cor_escura": "#0f172a",
        "cor_principal": "#1e3a8a",
        "cor_hover": "#1d4ed8",
        "cor_destaque": "#f59e0b",
        "fundo_app": "#f1f5f9",
        "subtitulo_cor": "#dbeafe",
    },
    "3. Verde Tempo Comum": {
        "cor_escura": "#052e16",
        "cor_principal": "#166534",
        "cor_hover": "#15803d",
        "cor_destaque": "#eab308",
        "fundo_app": "#f4f8f5",
        "subtitulo_cor": "#dcfce7",
    },
    "4. Roxo Advento / Quaresma": {
        "cor_escura": "#2e1065",
        "cor_principal": "#581c87",
        "cor_hover": "#6b21a8",
        "cor_destaque": "#f59e0b",
        "fundo_app": "#f7f5fa",
        "subtitulo_cor": "#f3e8ff",
    },
    "5. Dourado & Marfim (Solenidade)": {
        "cor_escura": "#422006",
        "cor_principal": "#92400e",
        "cor_hover": "#b45309",
        "cor_destaque": "#fbbf24",
        "fundo_app": "#fcfaf6",
        "subtitulo_cor": "#fef3c7",
    },
    "6. Vermelho Mártires / Pentecostes": {
        "cor_escura": "#450a0a",
        "cor_principal": "#b91c1c",
        "cor_hover": "#dc2626",
        "cor_destaque": "#fcd34d",
        "fundo_app": "#fdf7f7",
        "subtitulo_cor": "#fee2e2",
    },
    "7. Azul Petróleo Moderno": {
        "cor_escura": "#042f2e",
        "cor_principal": "#115e59",
        "cor_hover": "#0f766e",
        "cor_destaque": "#f59e0b",
        "fundo_app": "#f2f8f8",
        "subtitulo_cor": "#ccfbf1",
    },
    "8. Grafite & Ouro (Minimalista)": {
        "cor_escura": "#09090b",
        "cor_principal": "#27272a",
        "cor_hover": "#3f3f46",
        "cor_destaque": "#f59e0b",
        "fundo_app": "#f4f4f5",
        "subtitulo_cor": "#e4e4e7",
    },
    "9. Terracota Acolhedor": {
        "cor_escura": "#431407",
        "cor_principal": "#9a3412",
        "cor_hover": "#c2410c",
        "cor_destaque": "#fbbf24",
        "fundo_app": "#fbf7f5",
        "subtitulo_cor": "#ffedd5",
    },
    "10. Rosa Gaudete / Laetare": {
        "cor_escura": "#500724",
        "cor_principal": "#9d174d",
        "cor_hover": "#be185d",
        "cor_destaque": "#f59e0b",
        "fundo_app": "#fdf5f8",
        "subtitulo_cor": "#fce7f3",
    },
}


def _hex_para_rgb(cor: str) -> tuple[int, int, int]:
    """Converte uma cor hexadecimal (#rrggbb) em uma tupla (r, g, b)."""
    valor = str(cor or "").strip().lstrip("#")
    if len(valor) == 3:
        valor = "".join(ch * 2 for ch in valor)
    if len(valor) != 6:
        return (15, 23, 42)
    try:
        return tuple(int(valor[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (15, 23, 42)


def _escurecer_hex(cor: str, fator: float = 0.15) -> str:
    """Escurece levemente uma cor hexadecimal (usado em gradientes/botões)."""
    r, g, b = _hex_para_rgb(cor)
    multiplicador = max(0.0, min(1.0, 1.0 - float(fator)))
    return "#{:02x}{:02x}{:02x}".format(
        round(r * multiplicador),
        round(g * multiplicador),
        round(b * multiplicador),
    )


_CSS = """
<style>
/* ----- badges de status ----- */
.pc-badge { display:inline-block; padding:2px 10px; border-radius:999px; font-size:.82rem; font-weight:600; white-space:nowrap; }
.pc-badge-presente { color:#2da44e; background:rgba(46,164,78,.14); }
.pc-badge-faltou { color:#e5534b; background:rgba(229,83,75,.14); }
.pc-badge-substituido { color:#d29922; background:rgba(210,153,34,.16); }
.pc-badge-pendente { color:#9a6700; background:rgba(210,153,34,.16); }
.pc-badge-realizada { color:#2da44e; background:rgba(46,164,78,.14); }
/* ----- pódio ----- */
.pc-podio { display:flex; justify-content:center; align-items:stretch; gap:18px; margin:6px 0 4px; }
.pc-podio-card { flex:1 1 0; max-width:280px; min-width:0; display:flex; flex-direction:column; align-items:center; text-align:center; background:var(--secondary-background-color); border:1px solid rgba(128,128,128,.22); border-radius:20px; padding:16px 14px 0; overflow:hidden; }
.pc-podio-card.pc-ouro { border-color:rgba(212,160,23,.65); box-shadow:0 10px 26px rgba(212,160,23,.18); }
.pc-podio-medalha { font-size:2rem; line-height:1; margin-bottom:4px; }
.pc-podio-foto { width:112px; height:112px; border-radius:50%; object-fit:cover; border:4px solid #d4a017; margin-bottom:10px; background:rgba(128,128,128,.18); }
.pc-prata .pc-podio-foto { width:94px; height:94px; border-color:#9aa4b2; }
.pc-bronze .pc-podio-foto { width:94px; height:94px; border-color:#b87333; }
.pc-podio-nome { font-weight:700; font-size:1.05rem; line-height:1.25; overflow-wrap:anywhere; }
.pc-podio-total { opacity:.8; font-size:.92rem; margin:2px 0 6px; }
.pc-podio-bloco { width:calc(100% + 28px); margin-top:auto; padding:10px 0 12px; font-weight:700; color:#fff; font-size:.95rem; letter-spacing:.02em; }
.pc-ouro .pc-podio-bloco { background:linear-gradient(180deg,#e3b23c,#b8860b); padding-top:22px; }
.pc-prata .pc-podio-bloco { background:linear-gradient(180deg,#9aa4b2,#6b7280); }
.pc-bronze .pc-podio-bloco { background:linear-gradient(180deg,#c98a4b,#8a5a2b); }
@media (max-width:640px) {
  .pc-podio { gap:8px; }
  .pc-podio-card { padding:10px 6px 0; border-radius:14px; }
  .pc-podio-foto { width:68px; height:68px; border-width:3px; }
  .pc-prata .pc-podio-foto, .pc-bronze .pc-podio-foto { width:60px; height:60px; }
  .pc-podio-nome { font-size:.82rem; }
  .pc-podio-medalha { font-size:1.4rem; }
  .pc-podio-bloco { width:calc(100% + 12px); font-size:.78rem; padding:8px 0 9px; }
  .pc-ouro .pc-podio-bloco { padding-top:16px; }
}
/* ----- tabela de ranking ----- */
.pc-tabela-wrap { overflow-x:auto; border:1px solid rgba(128,128,128,.22); border-radius:14px; }
table.pc-tabela { width:100%; border-collapse:collapse; font-size:.95rem; }
table.pc-tabela th { text-align:left; padding:11px 12px; background:var(--secondary-background-color); font-weight:700; white-space:nowrap; border-bottom:1px solid rgba(128,128,128,.25); }
table.pc-tabela td { padding:9px 12px; border-bottom:1px solid rgba(128,128,128,.16); vertical-align:middle; }
table.pc-tabela tr:last-child td { border-bottom:none; }
table.pc-tabela th.pc-num, table.pc-tabela td.pc-num { text-align:center; }
.pc-tabela-foto { width:42px; height:42px; border-radius:50%; object-fit:cover; display:block; background:rgba(128,128,128,.18); }
.pc-taxa { display:inline-block; padding:2px 10px; border-radius:999px; font-weight:700; font-size:.86rem; white-space:nowrap; }
.pc-taxa-otima { color:#2da44e; background:rgba(46,164,78,.14); }
.pc-taxa-media { color:#d29922; background:rgba(210,153,34,.16); }
.pc-taxa-baixa { color:#e5534b; background:rgba(229,83,75,.14); }
.pc-taxa-neutra { opacity:.7; background:rgba(128,128,128,.14); }
/* ----- cards de cadastro ----- */
.pc-card-info { font-size:.9rem; line-height:1.55; opacity:.92; margin:2px 0 8px; overflow-wrap:anywhere; }
.pc-inativo { font-size:.78rem; font-weight:600; padding:1px 8px; border-radius:999px; color:#e5534b; background:rgba(229,83,75,.14); }
.pc-lista-topo { display:flex; flex-wrap:wrap; align-items:center; gap:6px; line-height:1.35; }
.pc-lista-nome { font-size:1rem; font-weight:700; overflow-wrap:anywhere; }
.pc-lista-idade { font-size:.82rem; opacity:.78; white-space:nowrap; }
.pc-lista-info { font-size:.84rem; line-height:1.45; opacity:.9; margin-top:2px; overflow-wrap:anywhere; }
.pc-tags { display:flex; flex-wrap:wrap; gap:6px; margin:6px 0 4px; }
.pc-tag { display:inline-block; padding:2px 9px; border-radius:999px; font-size:.78rem; font-weight:700; line-height:1.45; white-space:nowrap; }
.pc-tag-experiente { color:#8a5a00; background:rgba(212,160,23,.18); border:1px solid rgba(212,160,23,.45); }
.pc-tag-intermediario { color:#1f6feb; background:rgba(56,139,253,.14); border:1px solid rgba(56,139,253,.35); }
.pc-tag-iniciante { color:#2da44e; background:rgba(46,164,78,.14); border:1px solid rgba(46,164,78,.35); }
.pc-tag-dia { color:#8250df; background:rgba(130,80,223,.14); border:1px solid rgba(130,80,223,.35); }
.pc-tag-indisponivel { color:#e5534b; background:rgba(229,83,75,.14); border:1px solid rgba(229,83,75,.35); }
.pc-tag-pendencia { color:#b26a00; background:rgba(178,106,0,.14); border:1px solid rgba(178,106,0,.4); }
.pc-tag-tunica { color:#0f5132; background:rgba(25,135,84,.14); border:1px solid rgba(25,135,84,.35); }
.pc-tag-novato { color:#0b7285; background:rgba(11,114,133,.14); border:1px solid rgba(11,114,133,.4); }
.pc-tag-veterano { color:#8a5a00; background:rgba(212,160,23,.2); border:1px solid rgba(184,134,11,.55); }
.pc-tag-veterano-ouro { color:#7a4a00; background:linear-gradient(180deg,#f9e7a8,#e3b23c); border:1px solid #b8860b; }
.pc-tag-cargo { font-size:.82rem; }
.pc-tag-cerimoniario { color:#fff7e6; background:linear-gradient(180deg,#8b1e3f,#5c0f28); border:1px solid #d4a017; box-shadow:0 1px 2px rgba(0,0,0,.14); }
.pc-tag-coordenador { color:#fff; background:linear-gradient(180deg,#5b21b6,#4c1d95); border:1px solid #3b0f7a; }
.pc-tag-coordenador-geral { color:#422006; background:linear-gradient(180deg,#fde68a,#f59e0b); border:1px solid #b45309; }
/* ----- medalhas / conquistas ----- */
.pc-medalhas { display:flex; flex-wrap:wrap; gap:5px; margin:4px 0 2px; }
.pc-medalha { display:inline-flex; align-items:center; gap:3px; padding:2px 8px; border-radius:999px; font-size:.77rem; font-weight:700; line-height:1.45; white-space:nowrap; background:linear-gradient(180deg,#f7e3a8,#d9b25c); color:#4a3500; border:1px solid #b8860b; box-shadow:0 1px 2px rgba(0,0,0,.08); }
.pc-podio-medalhas { justify-content:center; margin:0 0 9px; }
.pc-podio-medalhas .pc-medalha { font-size:.68rem; padding:1px 6px; }
.pc-podio-taxa { font-size:.84rem; opacity:.88; margin:-3px 0 4px; }
.pc-podio-principal { font-size:.72rem; font-weight:700; color:#4a3500; background:linear-gradient(180deg,#f7e3a8,#e3c16b); border:1px solid #b8860b; border-radius:999px; padding:1px 9px; margin-bottom:5px; max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
/* ----- progresso de medalhas / quase lá ----- */
.pc-progresso-medalha { margin-top:5px; font-size:.74rem; line-height:1.3; opacity:.92; min-width:150px; }
.pc-progresso-barra { height:6px; border-radius:999px; background:rgba(128,128,128,.18); overflow:hidden; margin-top:3px; }
.pc-progresso-barra > span { display:block; height:100%; border-radius:999px; background:linear-gradient(90deg,#e3b23c,#b8860b); }
/* ----- líderes por categoria ----- */
.pc-lideres-grid, .pc-quase-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:12px; margin:8px 0 14px; }
.pc-lider-card { background:var(--secondary-background-color); border:1px solid rgba(128,128,128,.22); border-left:5px solid var(--pc-cor-destaque,#d4a017); border-radius:14px; padding:12px 14px; display:flex; flex-direction:column; gap:3px; overflow:hidden; min-width:0; }
.pc-lider-topo { display:flex; align-items:center; gap:7px; font-size:.76rem; font-weight:700; letter-spacing:.02em; text-transform:uppercase; opacity:.82; line-height:1.3; }
.pc-lider-icone { font-size:1.12rem; line-height:1; }
.pc-lider-corpo { display:flex; align-items:center; gap:10px; margin-top:4px; min-width:0; }
.pc-lider-foto { width:42px; height:42px; border-radius:50%; object-fit:cover; flex:0 0 auto; border:2px solid rgba(212,160,23,.8); background:rgba(128,128,128,.18); }
.pc-lider-textos { min-width:0; }
.pc-lider-nome { font-weight:700; font-size:.98rem; line-height:1.25; overflow-wrap:anywhere; }
.pc-lider-valor { font-weight:800; font-size:.92rem; color:var(--pc-cor-principal); margin-top:2px; overflow-wrap:anywhere; }
.pc-lider-detalhe { font-size:.78rem; opacity:.82; line-height:1.35; overflow-wrap:anywhere; }
.pc-quase-card { border-left-color:#9aa4b2; }
.pc-quase-card .pc-lider-detalhe { margin-top:5px; }
/* ----- selo do tempo litúrgico ----- */
.pc-liturgia { display:inline-block; padding:4px 12px; border-radius:999px; font-size:.86rem; font-weight:700; letter-spacing:.01em; margin:2px 0 6px; }
.pc-liturgia-verde { color:#fff; background:#2e7d32; }
.pc-liturgia-roxo { color:#fff; background:#6a3d9a; }
.pc-liturgia-branco { color:#5a4300; background:#f4e3ae; border:1px solid #c9a227; }
.pc-liturgia-vermelho { color:#fff; background:#b3261e; }
/* ----- banner de aniversariantes ----- */
.pc-aniversario-banner { background:linear-gradient(120deg,#8e2d67,#d95a54 55%,#e7a23c); color:#fff; border-radius:16px; padding:14px 18px; margin:6px 0 10px; box-shadow:0 8px 22px rgba(142,45,103,.22); }
.pc-aniversario-banner h4 { margin:0 0 4px; color:#fff; font-size:1.12rem; }
.pc-aniversario-banner p { margin:0; opacity:.95; font-size:.92rem; }
/* ----- formação & quiz ----- */
.pc-formacao-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(230px, 1fr)); gap:14px; margin:10px 0 6px; }
.pc-formacao-card { background:var(--secondary-background-color); border:1px solid rgba(128,128,128,.22); border-radius:18px; padding:16px 16px 14px; display:flex; flex-direction:column; gap:6px; }
.pc-formacao-icone { font-size:2rem; line-height:1; }
.pc-formacao-foto { width:100%; height:auto; aspect-ratio:3/2; object-fit:cover; border-radius:12px; display:block; border:1px solid rgba(128,128,128,.18); }
.pc-formacao-nome { font-weight:700; font-size:1.05rem; display:flex; align-items:center; gap:8px; }
.pc-formacao-quando { font-size:.8rem; font-weight:700; letter-spacing:.02em; text-transform:uppercase; opacity:.78; }
.pc-formacao-desc { font-size:.9rem; line-height:1.55; opacity:.92; overflow-wrap:anywhere; }
.pc-formacao-card--estudei { border-color:#2f7a3e; box-shadow:0 0 0 2px rgba(47,122,62,.22); background:rgba(47,122,62,.06); }
.pc-formacao-card--revisar { border-color:#c9821f; box-shadow:0 0 0 2px rgba(201,130,31,.22); background:rgba(201,130,31,.06); }
.pc-formacao-status { display:inline-block; align-self:flex-start; margin-top:2px; padding:2px 10px; border-radius:999px; font-size:.76rem; font-weight:700; background:rgba(128,128,128,.15); }
.pc-formacao-card--estudei .pc-formacao-status { color:#1f5e2e; background:rgba(47,122,62,.16); }
.pc-formacao-card--revisar .pc-formacao-status { color:#8a5a10; background:rgba(201,130,31,.18); }
.pc-cor-swatch { display:inline-block; width:18px; height:18px; border-radius:50%; border:2px solid rgba(128,128,128,.35); vertical-align:middle; flex:0 0 auto; }
.pc-quiz-progresso { font-size:.84rem; font-weight:700; letter-spacing:.04em; text-transform:uppercase; color:var(--pc-cor-principal); margin:6px 0 2px; }
.pc-quiz-pontos { display:inline-block; padding:5px 14px; border-radius:999px; font-weight:700; font-size:.9rem; color:var(--pc-cor-escura); background:rgba(var(--pc-destaque-rgb), .2); border:1px solid rgba(var(--pc-destaque-rgb), .55); margin:4px 0 10px; }
.pc-bonus { display:inline-block; padding:2px 10px; border-radius:999px; font-weight:700; font-size:.86rem; white-space:nowrap; color:var(--pc-cor-escura); background:rgba(var(--pc-destaque-rgb), .2); border:1px solid rgba(var(--pc-destaque-rgb), .5); }
/* ----- sacristia & caixa ----- */
.pc-veste-resumo { display:grid; grid-template-columns:repeat(auto-fit, minmax(118px, 1fr)); gap:10px; margin:8px 0 16px; }
.pc-veste-chip { background:var(--secondary-background-color); border:1px solid rgba(128,128,128,.22); border-radius:16px; padding:10px 12px; text-align:center; display:flex; flex-direction:column; gap:2px; }
.pc-veste-chip-tam { font-size:.8rem; font-weight:700; letter-spacing:.04em; text-transform:uppercase; opacity:.78; }
.pc-veste-chip-qtd { font-size:1.7rem; font-weight:800; line-height:1.1; color:var(--pc-cor-principal); }
.pc-veste-chip-rotulo { font-size:.72rem; opacity:.7; }
.pc-caixa-cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:14px; margin:8px 0 16px; }
.pc-caixa-card { background:var(--secondary-background-color); border:1px solid rgba(128,128,128,.22); border-left:5px solid var(--pc-cor-principal); border-radius:18px; padding:14px 18px; display:flex; flex-direction:column; gap:4px; }
.pc-caixa-rotulo { font-size:.82rem; font-weight:700; letter-spacing:.03em; text-transform:uppercase; opacity:.78; }
.pc-caixa-valor { font-size:1.55rem; font-weight:800; line-height:1.15; overflow-wrap:anywhere; }
.pc-caixa-entrada { border-left-color:#2da44e; }
.pc-caixa-entrada .pc-caixa-valor { color:#1a7f37; }
.pc-caixa-saida { border-left-color:#e5534b; }
.pc-caixa-saida .pc-caixa-valor { color:#cf222e; }
.pc-caixa-saldo { border-left-color:var(--pc-cor-destaque); }
.pc-caixa-saldo .pc-caixa-valor { color:var(--pc-cor-escura); }
.pc-caixa-saldo.pc-caixa-negativo { border-left-color:#e5534b; }
.pc-caixa-saldo.pc-caixa-negativo .pc-caixa-valor { color:#cf222e; }
.pc-caixa-tag { display:inline-block; padding:2px 10px; border-radius:999px; font-size:.8rem; font-weight:700; white-space:nowrap; }
.pc-caixa-tag-entrada { color:#1a7f37; background:rgba(46,164,78,.14); }
.pc-caixa-tag-saida { color:#cf222e; background:rgba(229,83,75,.14); }
.pc-caixa-valor-entrada { color:#1a7f37; font-weight:700; white-space:nowrap; }
.pc-caixa-valor-saida { color:#cf222e; font-weight:700; white-space:nowrap; }
/* ----- ícones vetoriais (Bootstrap Icons) ----- */
.bi { display:inline-block; line-height:1; vertical-align:-0.125em; }
.pc-secao-titulo { display:flex; align-items:center; gap:.5rem; margin:0 0 .35rem; line-height:1.2; font-weight:700; }
.pc-secao-h3 { font-size:1.55rem; }
.pc-secao-h4 { font-size:1.25rem; }
.pc-secao-h5 { font-size:1.02rem; }
.pc-secao-icone { color:var(--pc-cor-principal); font-size:.92em; line-height:1; flex:0 0 auto; }
.pc-info-icone { color:var(--pc-cor-principal); display:inline-block; vertical-align:-0.125em; margin-right:.25rem; font-size:.95em; line-height:1; }
.pc-card-info .pc-info-icone,
.pc-lista-info .pc-info-icone { opacity:.85; }
.pc-lista-idade { display:inline-flex; align-items:center; gap:.22rem; }
.pc-caption-secao { font-size:.875rem; line-height:1.4; color:#6b7280; margin:0; }
.pc-chamada-titulo { font-weight:700; font-size:1.05rem; line-height:1.4; margin:0 0 .2rem; }
.pc-banner-titulo { display:flex; align-items:center; gap:.75rem; min-width:0; }
.pc-banner-emblem { width:2.85rem; height:2.85rem; min-width:2.85rem; border-radius:50%; display:inline-flex; align-items:center; justify-content:center; overflow:hidden; color:var(--pc-cor-destaque); background:rgba(var(--pc-destaque-rgb), .16); background-image:var(--pc-emblem-foto, none); background-size:cover; background-position:center 58%; background-repeat:no-repeat; border:1.5px solid rgba(var(--pc-destaque-rgb), .78); box-shadow:0 0 0 4px rgba(var(--pc-destaque-rgb), .1), inset 0 0 14px rgba(var(--pc-destaque-rgb), .14); backdrop-filter:blur(4px); -webkit-backdrop-filter:blur(4px); flex:0 0 auto; }
.pc-banner-emblem .bi { display:var(--pc-emblem-icone, inline-block); font-size:1.5rem; line-height:1; filter:drop-shadow(0 2px 5px rgba(0,0,0,.28)); }
.pc-aniversario-icone { color:var(--pc-cor-destaque) !important; margin-right:.45rem; }
.pc-login-footer .bi { margin-right:.35rem; }
@media (max-width:640px) {
  .pc-banner-titulo { gap:.55rem; }
  .pc-banner-emblem { width:2.3rem; height:2.3rem; min-width:2.3rem; }
  .pc-banner-emblem .bi { font-size:1.2rem; }
  .pc-secao-h3 { font-size:1.35rem; }
  .pc-secao-h4 { font-size:1.12rem; }
}
/* ----- ícones monotrásticos das abas (Bootstrap Icons) ----- */
.stApp:has(.st-key-pc_banner) :is(.st-key-pc_abas_principais, .st-key-pc_sub_abas_escala, .st-key-pc_sub_abas_chamada, .st-key-pc_sub_abas_formacao, .st-key-pc_sub_abas_sacristia) [data-testid="stTab"],
.stApp:has(.st-key-pc_banner) :is(.st-key-pc_abas_principais, .st-key-pc_sub_abas_escala, .st-key-pc_sub_abas_chamada, .st-key-pc_sub_abas_formacao, .st-key-pc_sub_abas_sacristia) button[data-baseweb="tab"] {
    display:inline-flex; align-items:center;
}
.stApp:has(.st-key-pc_banner) :is(.st-key-pc_abas_principais, .st-key-pc_sub_abas_escala, .st-key-pc_sub_abas_chamada, .st-key-pc_sub_abas_formacao, .st-key-pc_sub_abas_sacristia) [data-testid="stTab"]::before,
.stApp:has(.st-key-pc_banner) :is(.st-key-pc_abas_principais, .st-key-pc_sub_abas_escala, .st-key-pc_sub_abas_chamada, .st-key-pc_sub_abas_formacao, .st-key-pc_sub_abas_sacristia) button[data-baseweb="tab"]::before {
    font-family:"bootstrap-icons" !important;
    font-style:normal;
    font-weight:400 !important;
    font-variant:normal;
    line-height:1;
    display:inline-block;
    margin-right:.42rem;
    color:currentColor;
    opacity:.9;
}
.st-key-pc_abas_principais [data-testid="stTab"]:nth-child(1)::before,
.st-key-pc_abas_principais button[data-baseweb="tab"]:nth-child(1)::before { content:"\\f209"; }
.st-key-pc_abas_principais [data-testid="stTab"]:nth-child(2)::before,
.st-key-pc_abas_principais button[data-baseweb="tab"]:nth-child(2)::before { content:"\\f271"; }
.st-key-pc_abas_principais [data-testid="stTab"]:nth-child(3)::before,
.st-key-pc_abas_principais button[data-baseweb="tab"]:nth-child(3)::before { content:"\\f5e7"; }
.st-key-pc_abas_principais [data-testid="stTab"]:nth-child(4)::before,
.st-key-pc_abas_principais button[data-baseweb="tab"]:nth-child(4)::before { content:"\\f4d0"; }
.st-key-pc_abas_principais [data-testid="stTab"]:nth-child(5)::before,
.st-key-pc_abas_principais button[data-baseweb="tab"]:nth-child(5)::before { content:"\\f194"; }
.st-key-pc_abas_principais [data-testid="stTab"]:nth-child(6)::before,
.st-key-pc_abas_principais button[data-baseweb="tab"]:nth-child(6)::before { content:"\\f653"; }
.st-key-pc_sub_abas_escala [data-testid="stTab"]:nth-child(1)::before,
.st-key-pc_sub_abas_escala button[data-baseweb="tab"]:nth-child(1)::before { content:"\\f1e8"; }
.st-key-pc_sub_abas_escala [data-testid="stTab"]:nth-child(2)::before,
.st-key-pc_sub_abas_escala button[data-baseweb="tab"]:nth-child(2)::before { content:"\\f209"; }
.st-key-pc_sub_abas_chamada [data-testid="stTab"]:nth-child(1)::before,
.st-key-pc_sub_abas_chamada button[data-baseweb="tab"]:nth-child(1)::before { content:"\\f271"; }
.st-key-pc_sub_abas_chamada [data-testid="stTab"]:nth-child(2)::before,
.st-key-pc_sub_abas_chamada button[data-baseweb="tab"]:nth-child(2)::before { content:"\\f28b"; }
.st-key-pc_sub_abas_formacao [data-testid="stTab"]:nth-child(1)::before,
.st-key-pc_sub_abas_formacao button[data-baseweb="tab"]:nth-child(1)::before { content:"\\f3d4"; }
.st-key-pc_sub_abas_formacao [data-testid="stTab"]:nth-child(2)::before,
.st-key-pc_sub_abas_formacao button[data-baseweb="tab"]:nth-child(2)::before { content:"\\f4be"; }
.st-key-pc_sub_abas_formacao [data-testid="stTab"]:nth-child(3)::before,
.st-key-pc_sub_abas_formacao button[data-baseweb="tab"]:nth-child(3)::before { content:"\\f194"; }
.st-key-pc_sub_abas_sacristia [data-testid="stTab"]:nth-child(1)::before,
.st-key-pc_sub_abas_sacristia button[data-baseweb="tab"]:nth-child(1)::before { content:"\\f171"; }
.st-key-pc_sub_abas_sacristia [data-testid="stTab"]:nth-child(2)::before,
.st-key-pc_sub_abas_sacristia button[data-baseweb="tab"]:nth-child(2)::before { content:"\\f632"; }
</style>
"""

_CSS_TEMA = """
<style>
/* ===== Tema visual selecionável (variáveis injetadas em :root) ===== */
:root {
    --primary-color: var(--pc-cor-principal);
    --background-color: var(--pc-fundo-app);
    --secondary-background-color: rgba(var(--pc-principal-rgb), 0.07);
    --text-color: #1f2937;
}

/* ===== Aplicação autenticada (fora da tela de login) ===== */
.stApp:has(.st-key-pc_banner) {
    background: var(--pc-fundo-app) !important;
    color: #1f2937;
}

.stApp:has(.st-key-pc_banner) [data-testid="stAppViewContainer"],
.stApp:has(.st-key-pc_banner) [data-testid="stMain"] {
    background: var(--pc-fundo-app) !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stMarkdownContainer"] {
    color: #1f2937;
}

.stApp:has(.st-key-pc_banner) [data-testid="stMarkdownContainer"] h1,
.stApp:has(.st-key-pc_banner) [data-testid="stMarkdownContainer"] h2,
.stApp:has(.st-key-pc_banner) [data-testid="stMarkdownContainer"] h3,
.stApp:has(.st-key-pc_banner) [data-testid="stMarkdownContainer"] h4,
.stApp:has(.st-key-pc_banner) [data-testid="stMarkdownContainer"] h5,
.stApp:has(.st-key-pc_banner) [data-testid="stMarkdownContainer"] h6,
.stApp:has(.st-key-pc_banner) [data-testid="stHeading"] h1,
.stApp:has(.st-key-pc_banner) [data-testid="stHeading"] h2,
.stApp:has(.st-key-pc_banner) [data-testid="stHeading"] h3,
.stApp:has(.st-key-pc_banner) [data-testid="stHeading"] h4,
.stApp:has(.st-key-pc_banner) [data-testid="stHeading"] h5,
.stApp:has(.st-key-pc_banner) [data-testid="stHeading"] h6,
.stApp:has(.st-key-pc_banner) [data-testid="stHeadingWithActionElements"] h1,
.stApp:has(.st-key-pc_banner) [data-testid="stHeadingWithActionElements"] h2,
.stApp:has(.st-key-pc_banner) [data-testid="stHeadingWithActionElements"] h3 {
    color: var(--pc-cor-escura) !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stCaptionContainer"],
.stApp:has(.st-key-pc_banner) [data-testid="stCaptionContainer"] p {
    color: #6b7280 !important;
}

.stApp:has(.st-key-pc_banner) label[data-testid="stWidgetLabel"] p {
    color: #374151 !important;
    font-weight: 600;
}

/* ----- Banner institucional do topo ----- */
.stApp:has(.st-key-pc_banner) .st-key-pc_banner {
    background: linear-gradient(120deg, var(--pc-cor-escura) 0%, var(--pc-cor-principal) 58%, var(--pc-cor-hover) 100%) !important;
    border: 1px solid rgba(var(--pc-destaque-rgb), 0.42) !important;
    border-radius: 20px !important;
    padding: 1.1rem 1.4rem 1rem !important;
    box-shadow: 0 14px 30px rgba(var(--pc-escura-rgb), 0.26) !important;
    margin-bottom: 0.45rem;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner h1 {
    color: var(--pc-subtitulo-cor) !important;
    font-size: 2.05rem !important;
    line-height: 1.15 !important;
    padding: 0 !important;
    margin: 0 0 0.15rem !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stCaptionContainer"],
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stCaptionContainer"] p {
    color: var(--pc-subtitulo-cor) !important;
    opacity: 0.84;
    font-size: 0.9rem !important;
    margin: 0 !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner label[data-testid="stWidgetLabel"] p {
    color: var(--pc-subtitulo-cor) !important;
    font-size: 0.8rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.02em;
}

/* Seletor de tema (React Aria no Streamlit atual + fallback BaseWeb) */
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] .react-aria-ComboBox > div[role="group"],
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-baseweb="select"] > div {
    background-color: rgba(255, 255, 255, 0.13) !important;
    border: 1px solid rgba(var(--pc-destaque-rgb), 0.55) !important;
    border-radius: 12px !important;
    color: var(--pc-subtitulo-cor) !important;
    min-height: 2.55rem;
    box-shadow: none !important;
    transition: border-color 0.18s ease, background-color 0.18s ease !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] .react-aria-ComboBox > div[role="group"]:hover,
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] .react-aria-ComboBox[data-open="true"] > div[role="group"],
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] .react-aria-ComboBox > div[role="group"]:focus-within,
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-baseweb="select"] > div:hover,
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-baseweb="select"] > div:focus-within {
    background-color: rgba(255, 255, 255, 0.19) !important;
    border-color: var(--pc-cor-destaque) !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] input[role="combobox"] {
    background: transparent !important;
    border: none !important;
    outline: none !important;
    color: var(--pc-subtitulo-cor) !important;
    -webkit-text-fill-color: var(--pc-subtitulo-cor) !important;
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    padding: 0 0.65rem !important;
    caret-color: transparent !important;
    cursor: pointer;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] input[role="combobox"]::placeholder {
    color: var(--pc-subtitulo-cor) !important;
    opacity: 0.75;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] .react-aria-ComboBox button {
    background: transparent !important;
    border: none !important;
    color: var(--pc-subtitulo-cor) !important;
    box-shadow: none !important;
    min-height: 0 !important;
    padding: 0 0.6rem !important;
    border-radius: 0 10px 10px 0 !important;
    transition: background-color 0.18s ease !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] .react-aria-ComboBox button:hover {
    background: rgba(var(--pc-destaque-rgb), 0.2) !important;
    border: none !important;
    color: #ffffff !important;
    transform: none !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] .react-aria-ComboBox button svg {
    fill: currentColor !important;
    color: inherit !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] [data-testid="stTooltipIcon"] button {
    background: transparent !important;
    border: none !important;
    border-radius: 50% !important;
    color: var(--pc-subtitulo-cor) !important;
    min-height: 0 !important;
    padding: 0.1rem !important;
    box-shadow: none !important;
    opacity: 0.85;
    transform: none !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] [data-testid="stTooltipIcon"] button:hover {
    background: rgba(var(--pc-destaque-rgb), 0.22) !important;
    color: #ffffff !important;
    transform: none !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stSelectbox"] [data-testid="stTooltipIcon"] button svg {
    color: var(--pc-subtitulo-cor) !important;
    stroke: currentColor !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-baseweb="select"] div,
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-baseweb="select"] span {
    color: var(--pc-subtitulo-cor) !important;
    font-size: 0.88rem !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-baseweb="select"] svg {
    fill: var(--pc-subtitulo-cor) !important;
}

/* Botão Sair / Bloquear dentro do banner */
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stBaseButton-secondary"] {
    background: rgba(255, 255, 255, 0.11) !important;
    color: var(--pc-subtitulo-cor) !important;
    border: 1px solid rgba(var(--pc-destaque-rgb), 0.55) !important;
    border-radius: 12px !important;
    min-height: 2.55rem;
    font-weight: 700 !important;
    box-shadow: none !important;
    transition: background-color 0.18s ease, border-color 0.18s ease, transform 0.18s ease !important;
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stBaseButton-secondary"]:hover {
    background: rgba(var(--pc-destaque-rgb), 0.24) !important;
    border-color: var(--pc-cor-destaque) !important;
    color: #ffffff !important;
    transform: translateY(-1px);
}

.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stBaseButton-secondary"] p,
.stApp:has(.st-key-pc_banner) .st-key-pc_banner [data-testid="stBaseButton-secondary"] span {
    color: inherit !important;
}

/* Lista suspensa do seletor de tema (portaled para o body) */
[data-testid="stSelectboxVirtualDropdown"] {
    background: #ffffff !important;
    border: 1px solid rgba(var(--pc-principal-rgb), 0.25) !important;
    border-radius: 12px !important;
    box-shadow: 0 14px 32px rgba(var(--pc-escura-rgb), 0.2) !important;
    padding: 0.35rem !important;
}

[data-testid="stSelectboxVirtualDropdown"] [role="listbox"] {
    background: transparent !important;
}

[data-testid="stSelectboxVirtualDropdown"] [role="option"] {
    color: #1f2937 !important;
    border-radius: 8px !important;
    cursor: pointer;
}

[data-testid="stSelectboxVirtualDropdown"] [role="option"] div,
[data-testid="stSelectboxVirtualDropdown"] [role="option"] span {
    color: inherit !important;
}

[data-testid="stSelectboxVirtualDropdown"] [role="option"]:hover,
[data-testid="stSelectboxVirtualDropdown"] [role="option"][data-focused="true"],
[data-testid="stSelectboxVirtualDropdown"] [role="option"][data-focus-visible="true"] {
    background: rgba(var(--pc-principal-rgb), 0.08) !important;
    color: var(--pc-cor-principal) !important;
}

[data-testid="stSelectboxVirtualDropdown"] [role="option"][aria-selected="true"] {
    background: rgba(var(--pc-principal-rgb), 0.13) !important;
    color: var(--pc-cor-principal) !important;
    font-weight: 700 !important;
}

/* ----- Abas (React Aria no Streamlit atual + fallback BaseWeb) ----- */
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [role="tablist"],
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-baseweb="tab-list"] {
    gap: 0.35rem;
    border-bottom: 1px solid rgba(var(--pc-principal-rgb), 0.18) !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-testid="stTab"],
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] button[role="tab"],
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] button[data-baseweb="tab"] {
    color: #4b5563 !important;
    font-weight: 600 !important;
    padding: 0.65rem 1rem !important;
    border-radius: 10px 10px 0 0 !important;
    cursor: pointer;
    transition: background-color 0.18s ease, color 0.18s ease !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-testid="stTab"] [data-testid="stMarkdownContainer"],
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-testid="stTab"] p,
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] button[role="tab"] p {
    color: inherit !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-testid="stTab"]:hover,
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] button[role="tab"]:hover,
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] button[data-baseweb="tab"]:hover {
    color: var(--pc-cor-principal) !important;
    background: rgba(var(--pc-principal-rgb), 0.07) !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"],
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] button[role="tab"][aria-selected="true"],
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--pc-cor-principal) !important;
    font-weight: 800 !important;
    background: rgba(var(--pc-principal-rgb), 0.09) !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] .react-aria-SelectionIndicator,
.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
    background-color: var(--pc-cor-destaque) !important;
    height: 3px !important;
    border-radius: 999px !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stTabs"] [data-baseweb="tab-border"] {
    background-color: rgba(var(--pc-principal-rgb), 0.15) !important;
}

/* ----- Botões primários ----- */
.stApp:has(.st-key-pc_banner) button[kind="primary"],
.stApp:has(.st-key-pc_banner) button[kind="primaryFormSubmit"],
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-primary"],
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-primaryFormSubmit"],
.stApp:has(.st-key-pc_banner) [data-testid="stFormSubmitButton"] button[kind="primaryFormSubmit"] {
    background: linear-gradient(90deg, var(--pc-cor-principal), var(--pc-cor-hover)) !important;
    color: #ffffff !important;
    border: 1px solid rgba(var(--pc-destaque-rgb), 0.35) !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    box-shadow: 0 6px 16px rgba(var(--pc-principal-rgb), 0.28) !important;
    transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease !important;
}

.stApp:has(.st-key-pc_banner) button[kind="primary"]:hover,
.stApp:has(.st-key-pc_banner) button[kind="primaryFormSubmit"]:hover,
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-primary"]:hover,
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-primaryFormSubmit"]:hover,
.stApp:has(.st-key-pc_banner) [data-testid="stFormSubmitButton"] button[kind="primaryFormSubmit"]:hover {
    background: linear-gradient(90deg, var(--pc-cor-hover), var(--pc-cor-principal)) !important;
    transform: translateY(-1px);
    box-shadow: 0 10px 22px rgba(var(--pc-principal-rgb), 0.36) !important;
}

.stApp:has(.st-key-pc_banner) button[kind="primary"] p,
.stApp:has(.st-key-pc_banner) button[kind="primary"] span,
.stApp:has(.st-key-pc_banner) button[kind="primaryFormSubmit"] p,
.stApp:has(.st-key-pc_banner) button[kind="primaryFormSubmit"] span,
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-primary"] p,
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-primaryFormSubmit"] p {
    color: #ffffff !important;
}

/* ----- Botões secundários e downloads ----- */
.stApp:has(.st-key-pc_banner) button[kind="secondary"],
.stApp:has(.st-key-pc_banner) button[kind="secondaryFormSubmit"],
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-secondary"],
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-secondaryFormSubmit"],
.stApp:has(.st-key-pc_banner) [data-testid="stDownloadButton"] button {
    background: #ffffff !important;
    color: var(--pc-cor-principal) !important;
    border: 1px solid rgba(var(--pc-principal-rgb), 0.35) !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    box-shadow: 0 2px 8px rgba(var(--pc-escura-rgb), 0.06) !important;
    transition: background-color 0.18s ease, border-color 0.18s ease, transform 0.18s ease !important;
}

.stApp:has(.st-key-pc_banner) button[kind="secondary"]:hover,
.stApp:has(.st-key-pc_banner) button[kind="secondaryFormSubmit"]:hover,
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-secondary"]:hover,
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-secondaryFormSubmit"]:hover,
.stApp:has(.st-key-pc_banner) [data-testid="stDownloadButton"] button:hover {
    background: rgba(var(--pc-principal-rgb), 0.08) !important;
    border-color: var(--pc-cor-principal) !important;
    color: var(--pc-cor-hover) !important;
    transform: translateY(-1px);
}

.stApp:has(.st-key-pc_banner) button[kind="secondary"] p,
.stApp:has(.st-key-pc_banner) button[kind="secondary"] span,
.stApp:has(.st-key-pc_banner) button[kind="secondaryFormSubmit"] p,
.stApp:has(.st-key-pc_banner) button[data-testid="stBaseButton-secondary"] p,
.stApp:has(.st-key-pc_banner) [data-testid="stDownloadButton"] button p,
.stApp:has(.st-key-pc_banner) [data-testid="stDownloadButton"] button span {
    color: inherit !important;
}

/* ----- Cartões, formulários e tabelas ----- */
.stApp:has(.st-key-pc_banner) [data-testid="stVerticalBlockBorderWrapper"] {
    background: #ffffff !important;
    border-color: rgba(var(--pc-principal-rgb), 0.22) !important;
    border-radius: 16px !important;
    box-shadow: 0 6px 18px rgba(var(--pc-escura-rgb), 0.06) !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stForm"] {
    background: #ffffff !important;
    border: 1px solid rgba(var(--pc-principal-rgb), 0.22) !important;
    border-radius: 16px !important;
    box-shadow: 0 6px 18px rgba(var(--pc-escura-rgb), 0.06) !important;
    padding: 1.25rem !important;
}

.stApp:has(.st-key-pc_banner) .pc-podio-card {
    background: #ffffff !important;
    border: 1px solid rgba(var(--pc-principal-rgb), 0.18) !important;
    box-shadow: 0 8px 22px rgba(var(--pc-escura-rgb), 0.08) !important;
}

.stApp:has(.st-key-pc_banner) .pc-podio-card.pc-ouro {
    border-color: rgba(var(--pc-destaque-rgb), 0.75) !important;
    box-shadow: 0 10px 26px rgba(var(--pc-destaque-rgb), 0.22) !important;
}

.stApp:has(.st-key-pc_banner) .pc-formacao-card {
    background: #ffffff !important;
    border-color: rgba(var(--pc-principal-rgb), 0.18) !important;
    box-shadow: 0 6px 18px rgba(var(--pc-escura-rgb), 0.06) !important;
}

.stApp:has(.st-key-pc_banner) .pc-veste-chip {
    background: #ffffff !important;
    border-color: rgba(var(--pc-principal-rgb), 0.18) !important;
    box-shadow: 0 6px 18px rgba(var(--pc-escura-rgb), 0.06) !important;
}

.stApp:has(.st-key-pc_banner) .pc-caixa-card {
    background: #ffffff !important;
    border-top-color: rgba(var(--pc-principal-rgb), 0.18) !important;
    border-right-color: rgba(var(--pc-principal-rgb), 0.18) !important;
    border-bottom-color: rgba(var(--pc-principal-rgb), 0.18) !important;
    box-shadow: 0 6px 18px rgba(var(--pc-escura-rgb), 0.06) !important;
}

.stApp:has(.st-key-pc_banner) .pc-caixa-entrada {
    border-left-color: #2da44e !important;
}

.stApp:has(.st-key-pc_banner) .pc-caixa-saida,
.stApp:has(.st-key-pc_banner) .pc-caixa-saldo.pc-caixa-negativo {
    border-left-color: #e5534b !important;
}

.stApp:has(.st-key-pc_banner) .pc-caixa-saldo {
    border-left-color: var(--pc-cor-destaque) !important;
}

.stApp:has(.st-key-pc_banner) .pc-tabela-wrap {
    background: #ffffff !important;
    border-color: rgba(var(--pc-principal-rgb), 0.25) !important;
}

.stApp:has(.st-key-pc_banner) table.pc-tabela th {
    background: rgba(var(--pc-principal-rgb), 0.08) !important;
    color: var(--pc-cor-escura) !important;
    border-bottom-color: rgba(var(--pc-principal-rgb), 0.25) !important;
}

.stApp:has(.st-key-pc_banner) table.pc-tabela td {
    border-bottom-color: rgba(var(--pc-principal-rgb), 0.12) !important;
}

.stApp:has(.st-key-pc_banner) .pc-aniversario-banner {
    background: linear-gradient(120deg, var(--pc-cor-escura) 0%, var(--pc-cor-principal) 55%, var(--pc-cor-hover) 100%) !important;
    border: 1px solid rgba(var(--pc-destaque-rgb), 0.35);
    box-shadow: 0 10px 24px rgba(var(--pc-escura-rgb), 0.22) !important;
}

.stApp:has(.st-key-pc_banner) .pc-aniversario-banner h4 {
    color: #ffffff !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stExpander"] details {
    border-color: rgba(var(--pc-principal-rgb), 0.22) !important;
    border-radius: 14px !important;
    background: #ffffff !important;
}

.stApp:has(.st-key-pc_banner) [data-testid="stExpander"] summary:hover {
    color: var(--pc-cor-principal) !important;
}

/* Foco e seleção dos campos do app */
.stApp:has(.st-key-pc_banner) [data-testid="stTextInputRootElement"]:focus-within,
.stApp:has(.st-key-pc_banner) [data-testid="stSelectbox"] .react-aria-ComboBox > div[role="group"]:focus-within,
.stApp:has(.st-key-pc_banner) [data-baseweb="select"] > div:focus-within,
.stApp:has(.st-key-pc_banner) [data-baseweb="textarea"]:focus-within {
    border-color: var(--pc-cor-principal) !important;
    box-shadow: 0 0 0 3px rgba(var(--pc-principal-rgb), 0.16) !important;
}

/* Slider / checkbox / radio usam a cor principal */
.stApp:has(.st-key-pc_banner) [data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"] {
    background-color: var(--pc-cor-principal) !important;
    border-color: var(--pc-cor-destaque) !important;
}
</style>
"""

_CSS_LOGIN = """
<style>
/* ===== Tela de login — identidade litúrgica ===== */
/* Aplicado somente enquanto o usuário não está autenticado. */
header, [data-testid="stHeader"],
[data-testid="stToolbar"], [data-testid="stDecoration"],
#MainMenu, footer, [data-testid="stFooter"] {
    display: none !important;
    visibility: hidden !important;
}

.stApp,
[data-testid="stAppViewContainer"] {
    background:
        radial-gradient(ellipse at 50% 42%, rgba(255, 255, 255, 0.07) 0%, rgba(255, 255, 255, 0) 45%, rgba(0, 0, 0, 0.32) 100%),
        linear-gradient(135deg, var(--pc-cor-escura) 0%, var(--pc-cor-principal) 50%, var(--pc-cor-escura) 100%) !important;
    min-height: 100vh;
}

[data-testid="stMain"], .main {
    background: transparent !important;
    position: relative;
    z-index: 3;
}

[data-testid="stMainBlockContainer"], .block-container {
    max-width: 100% !important;
    min-height: 100vh !important;
    padding: 1.5rem 1rem !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: center !important;
    align-items: center !important;
}

[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
    justify-content: center !important;
    align-items: center !important;
    gap: 0 !important;
    width: 100%;
}

.st-key-pc_login_wrap {
    width: 100%;
    max-width: clamp(520px, 37vw, 700px);
    margin: 0 auto;
}

.st-key-pc_login_wrap [data-testid="stVerticalBlock"] {
    width: 100%;
}

/* Cartão do formulário (glassmorphism + elevação) */
.st-key-pc_login_wrap [data-testid="stForm"],
[data-testid="stForm"] {
    width: 100%;
    max-width: clamp(520px, 37vw, 700px);
    margin: 0 auto;
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.1) 0%, rgba(255, 255, 255, 0.05) 100%) !important;
    border: 1px solid rgba(var(--pc-destaque-rgb), 0.4) !important;
    border-radius: 24px !important;
    box-shadow:
        0 24px 60px rgba(0, 0, 0, 0.45),
        inset 0 1px 0 rgba(255, 255, 255, 0.12) !important;
    padding: 2.4rem 2.8rem 2.2rem !important;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    gap: 0.65rem;
}

/* Cabeçalho do cartão */
.pc-login-header {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    width: 100%;
    margin: 0 0 1.05rem;
}

.pc-login-emblem {
    width: clamp(68px, 5.7vw, 108px);
    height: clamp(68px, 5.7vw, 108px);
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    overflow: hidden;
    font-size: clamp(1.9rem, 3.2vw, 3rem);
    line-height: 1;
    color: var(--pc-cor-destaque);
    background: rgba(var(--pc-destaque-rgb), 0.14);
    background-image: var(--pc-emblem-foto, none);
    background-size: cover;
    background-position: center 58%;
    background-repeat: no-repeat;
    border: 2px solid rgba(var(--pc-destaque-rgb), 0.82);
    box-shadow:
        0 0 0 6px rgba(var(--pc-destaque-rgb), 0.12),
        0 10px 24px rgba(0, 0, 0, 0.35),
        inset 0 0 18px rgba(var(--pc-destaque-rgb), 0.16);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    margin-bottom: 0.75rem;
}

.pc-login-emblem .bi {
    display: var(--pc-emblem-icone, inline-block);
    font-size: clamp(1.8rem, 3vw, 2.9rem);
    line-height: 1;
    color: var(--pc-cor-destaque);
    filter: drop-shadow(0 3px 8px rgba(0, 0, 0, 0.35));
}

.pc-login-title {
    font-family: Georgia, 'Times New Roman', serif;
    font-size: clamp(1.35rem, 2.5vw, 2.75rem);
    font-weight: 700;
    letter-spacing: 0.01em;
    line-height: 1.18;
    color: #f8fafc;
}

.pc-login-subtitle {
    margin-top: 0.35rem;
    font-size: clamp(0.8rem, 1.1vw, 1.25rem);
    line-height: 1.4;
    letter-spacing: 0.02em;
    color: var(--pc-subtitulo-cor);
    opacity: 0.88;
}

.pc-login-divider {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    margin: 1.05rem 0 0.25rem;
    color: var(--pc-cor-destaque);
    font-size: 0.7rem;
    line-height: 1;
}

.pc-login-divider span {
    flex: 1;
    height: 1px;
    background: linear-gradient(90deg, rgba(var(--pc-destaque-rgb), 0), rgba(var(--pc-destaque-rgb), 0.55));
}

.pc-login-divider span:last-child {
    background: linear-gradient(90deg, rgba(var(--pc-destaque-rgb), 0.55), rgba(var(--pc-destaque-rgb), 0));
}

.pc-login-divider i {
    font-style: normal;
    opacity: 0.85;
}

/* Campo de senha */
.st-key-pc_login_wrap [data-testid="stForm"] label,
[data-testid="stForm"] label,
[data-testid="stForm"] [data-testid="stWidgetLabel"] p {
    color: #e2e8f0 !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    letter-spacing: 0.02em;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stTextInputRootElement"],
.st-key-pc_login_wrap [data-testid="stForm"] div[data-baseweb="input"],
[data-testid="stForm"] [data-testid="stTextInputRootElement"],
[data-testid="stForm"] div[data-baseweb="input"] {
    background: rgba(var(--pc-escura-rgb), 0.55) !important;
    border: 1px solid rgba(var(--pc-destaque-rgb), 0.3) !important;
    border-radius: 12px !important;
    min-height: clamp(3rem, 3.4vw, 4rem);
    box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.25) !important;
    transition: border-color 0.18s ease, box-shadow 0.18s ease !important;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stTextInputRootElement"]:focus-within,
.st-key-pc_login_wrap [data-testid="stForm"] div[data-baseweb="input"]:focus-within,
[data-testid="stForm"] [data-testid="stTextInputRootElement"]:focus-within,
[data-testid="stForm"] div[data-baseweb="input"]:focus-within {
    border-color: var(--pc-cor-destaque) !important;
    box-shadow: 0 0 0 3px rgba(var(--pc-destaque-rgb), 0.18) !important;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-baseweb="base-input"],
[data-testid="stForm"] [data-baseweb="base-input"] {
    background: transparent !important;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stTextInputField"],
.st-key-pc_login_wrap [data-testid="stForm"] div[data-baseweb="input"] input,
[data-testid="stForm"] [data-testid="stTextInputField"],
[data-testid="stForm"] div[data-baseweb="input"] input {
    background: transparent !important;
    color: #f8fafc !important;
    caret-color: var(--pc-cor-destaque) !important;
    padding: 0.6rem 0.8rem !important;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stTextInputField"]::placeholder,
.st-key-pc_login_wrap [data-testid="stForm"] div[data-baseweb="input"] input::placeholder,
[data-testid="stForm"] [data-testid="stTextInputField"]::placeholder,
[data-testid="stForm"] div[data-baseweb="input"] input::placeholder {
    color: rgba(203, 213, 225, 0.55) !important;
}

.st-key-pc_login_wrap [data-testid="stTextInputRootElement"] button {
    color: #cbd5e1 !important;
    background: transparent !important;
    transition: color 0.18s ease !important;
}

.st-key-pc_login_wrap [data-testid="stTextInputRootElement"] button:hover,
.st-key-pc_login_wrap [data-testid="stTextInputRootElement"] button:focus-visible {
    color: var(--pc-cor-destaque) !important;
}

/* Botão Entrar */
.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stFormSubmitButton"] button,
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primaryFormSubmit"],
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primary"],
.st-key-pc_login_wrap [data-testid="stForm"] button[type="submit"],
[data-testid="stForm"] [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(90deg, var(--pc-destaque-escuro), var(--pc-cor-destaque)) !important;
    color: var(--pc-cor-escura) !important;
    border: none !important;
    border-radius: 999px !important;
    min-height: clamp(3rem, 3.4vw, 4rem);
    margin-top: 0.35rem;
    font-weight: 800 !important;
    font-size: clamp(1rem, 1.2vw, 1.35rem) !important;
    letter-spacing: 0.03em;
    box-shadow: 0 10px 22px rgba(var(--pc-destaque-rgb), 0.35) !important;
    transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease !important;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stFormSubmitButton"] button:hover,
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primaryFormSubmit"]:hover,
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primary"]:hover,
.st-key-pc_login_wrap [data-testid="stForm"] button[type="submit"]:hover,
[data-testid="stForm"] [data-testid="stFormSubmitButton"] button:hover {
    transform: translateY(-1px);
    filter: brightness(1.07);
    box-shadow: 0 14px 28px rgba(var(--pc-destaque-rgb), 0.45) !important;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stFormSubmitButton"] button:active,
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primaryFormSubmit"]:active,
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primary"]:active,
.st-key-pc_login_wrap [data-testid="stForm"] button[type="submit"]:active,
[data-testid="stForm"] [data-testid="stFormSubmitButton"] button:active {
    transform: translateY(0);
    filter: brightness(0.97);
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stFormSubmitButton"] button:focus-visible,
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primaryFormSubmit"]:focus-visible,
.st-key-pc_login_wrap [data-testid="stForm"] button[kind="primary"]:focus-visible,
.st-key-pc_login_wrap [data-testid="stForm"] button[type="submit"]:focus-visible,
[data-testid="stForm"] [data-testid="stFormSubmitButton"] button:focus-visible {
    outline: 3px solid rgba(var(--pc-destaque-rgb), 0.45);
    outline-offset: 2px;
}

.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stFormSubmitButton"] button p,
.st-key-pc_login_wrap [data-testid="stForm"] [data-testid="stFormSubmitButton"] button span,
[data-testid="stForm"] [data-testid="stFormSubmitButton"] button p {
    color: var(--pc-cor-escura) !important;
    font-weight: 800 !important;
}

/* Alertas (ex.: senha incorreta) */
.st-key-pc_login_wrap [data-testid="stAlert"],
[data-testid="stForm"] ~ div [data-testid="stAlert"] {
    background: rgba(127, 29, 29, 0.45) !important;
    border: 1px solid rgba(248, 113, 113, 0.35) !important;
    border-radius: 12px !important;
    margin-top: 0.75rem;
}

.st-key-pc_login_wrap [data-testid="stAlert"] p,
.st-key-pc_login_wrap [data-testid="stAlert"] div {
    color: #fecaca !important;
}

/* Rodapé discreto */
.pc-login-footer {
    width: 100%;
    text-align: center;
    margin-top: 1.15rem;
    color: rgba(203, 213, 225, 0.6);
    font-size: 0.82rem;
    letter-spacing: 0.02em;
}

@media (max-width: 960px), (max-height: 600px) {
    .stApp::before,
    .stApp::after {
        display: none !important;
    }
}

@media (max-width: 560px) {
    [data-testid="stMainBlockContainer"], .block-container {
        padding: 1rem 0.85rem !important;
    }
    .st-key-pc_login_wrap { max-width: 100%; }
    .st-key-pc_login_wrap [data-testid="stForm"],
    [data-testid="stForm"] {
        padding: 1.5rem 1.25rem !important;
        border-radius: 20px !important;
    }
    .pc-login-header { margin-bottom: 0.85rem; }
    .pc-login-emblem { width: 68px; height: 68px; font-size: 1.9rem; margin-bottom: 0.6rem; }
    .pc-login-footer { font-size: 0.76rem; margin-top: 1rem; }
}
</style>
"""


# ---------------------------------------------------------------------------
# Inicialização e utilitários gerais
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def _inicializar() -> bool:
    """Cria o banco e garante os fundos padrão (uma vez por processo)."""
    db.init_db()
    cg.gerar_fundos_padrao(PASTA_FUNDOS)
    return True


def _garantir_tema_atual() -> str:
    """Garante que o tema salvo na sessão existe (senão usa o Bordô padrão)."""
    tema = st.session_state.get("tema_atual")
    if tema not in TEMAS:
        tema = TEMA_PADRAO
        st.session_state["tema_atual"] = tema
    return tema


def _tema_atual() -> dict[str, str]:
    """Retorna o dicionário de cores do tema escolhido no momento."""
    return TEMAS[_garantir_tema_atual()]


def _css_variaveis_tema(tema: dict[str, str]) -> str:
    """Injeta as variáveis CSS da paleta selecionada em ``:root``."""
    def _rgb(cor: str) -> str:
        r, g, b = _hex_para_rgb(cor)
        return f"{r}, {g}, {b}"

    return (
        "<style>:root {"
        f"--pc-cor-escura: {tema['cor_escura']};"
        f"--pc-cor-principal: {tema['cor_principal']};"
        f"--pc-cor-hover: {tema['cor_hover']};"
        f"--pc-cor-destaque: {tema['cor_destaque']};"
        f"--pc-destaque-escuro: {_escurecer_hex(tema['cor_destaque'])};"
        f"--pc-fundo-app: {tema['fundo_app']};"
        f"--pc-subtitulo-cor: {tema['subtitulo_cor']};"
        f"--pc-escura-rgb: {_rgb(tema['cor_escura'])};"
        f"--pc-principal-rgb: {_rgb(tema['cor_principal'])};"
        f"--pc-hover-rgb: {_rgb(tema['cor_hover'])};"
        f"--pc-destaque-rgb: {_rgb(tema['cor_destaque'])};"
        "}</style>"
    )


def _aplicar_estilos() -> None:
    tema = _tema_atual()
    st.markdown(BOOTSTRAP_ICONS_CDN, unsafe_allow_html=True)
    st.markdown(_css_variaveis_tema(tema), unsafe_allow_html=True)
    st.markdown(_css_emblema_capela(), unsafe_allow_html=True)
    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown(_CSS_TEMA, unsafe_allow_html=True)


_TRADUCAO_SCRIPT = """
<script>
(function () {
  function aplicar(doc) {
    if (!doc || !doc.documentElement) return;
    doc.documentElement.setAttribute("translate", "no");
    doc.documentElement.classList.add("notranslate");
    if (doc.body) {
      doc.body.setAttribute("translate", "no");
      doc.body.classList.add("notranslate");
    }
    var head = doc.head || doc.documentElement;
    ["google", "robots"].forEach(function (nome) {
      if (!doc.querySelector('meta[name="' + nome + '"]')) {
        var meta = doc.createElement("meta");
        meta.setAttribute("name", nome);
        meta.setAttribute("content", "notranslate");
        head.appendChild(meta);
      }
    });
  }
  try { aplicar(window.parent.document); } catch (e) {}
  try { aplicar(window.top.document); } catch (e) {}
  try { aplicar(document); } catch (e) {}
})();
</script>
"""


def _proteger_contra_traducao() -> None:
    """Impede a tradução automática do navegador de alterar o DOM do Streamlit.

    O Google Tradutor troca nós de texto do React e provoca o erro
    ``NotFoundError: removeChild``; marcar o documento com ``translate="no"`` e
    ``<meta name="google" content="notranslate">`` evita esse problema.
    """
    st.markdown(
        '<meta name="google" content="notranslate">'
        '<meta name="robots" content="notranslate">',
        unsafe_allow_html=True,
    )
    # iframe inline com mesma origem (acesso ao document do app) e altura mínima.
    st.iframe(_TRADUCAO_SCRIPT, height=1)


def _ler_config_senha() -> tuple[str, bool]:
    """Lê APP_PASSWORD de ``st.secrets`` (ou do ambiente).

    Retorna ``(senha, usando_padrao)``. Quando APP_PASSWORD não está
    configurada, usa a senha padrão e sinaliza que ela deve ser trocada.
    """
    valor: Any = None
    try:
        valor = st.secrets.get("APP_PASSWORD")
    except Exception:
        valor = None
    if not valor:
        valor = os.environ.get("APP_PASSWORD")
    senha = str(valor).strip() if valor else ""
    if not senha:
        return SENHA_PADRAO, True
    return senha, False


@lru_cache(maxsize=1)
def _css_emblema_capela() -> str:
    """Injeta a foto da capela no emblema circular do login e do cabeçalho."""
    caminho = BASE_DIR / "login_imagens" / "capela_sao_sebastiao.jpg"
    try:
        dados = base64.b64encode(caminho.read_bytes()).decode("ascii")
    except OSError:
        return "<style>:root{--pc-emblem-foto:none;--pc-emblem-icone:inline-block;}</style>"
    return (
        "<style>:root{"
        f'--pc-emblem-foto:url("data:image/jpeg;base64,{dados}");'
        "--pc-emblem-icone:none;"
        "}</style>"
    )


def _render_login() -> None:
    """Tela de login exibida antes de carregar qualquer dado do banco."""
    # O CSS da tela de login só é injetado aqui: depois de autenticado, o app
    # volta ao layout normal do Streamlit.
    st.markdown(_CSS_LOGIN, unsafe_allow_html=True)
    st.markdown(_css_emblema_capela(), unsafe_allow_html=True)
    senha_correta, _ = _ler_config_senha()

    with st.container(key="pc_login_wrap"):
        with st.form("form_login", border=True):
            st.markdown(
                """
                <div class="pc-login-header">
                  <div class="pc-login-emblem" aria-hidden="true"><i class="bi bi-brightness-high-fill"></i></div>
                  <div class="pc-login-title">Pastoral dos Coroinhas</div>
                  <div class="pc-login-subtitle">Capela São Sebastião • Acesso da Coordenação</div>
                  <div class="pc-login-divider"><span></span><i>✦</i><span></span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            senha_digitada = st.text_input(
                "Senha",
                type="password",
                key="login_senha",
                placeholder="Digite a senha da pastoral",
            )
            entrar = st.form_submit_button("Entrar", type="primary", width="stretch")
        if entrar:
            if secrets.compare_digest(
                (senha_digitada or "").encode("utf-8"), senha_correta.encode("utf-8")
            ):
                st.session_state["_autenticado"] = True
                st.rerun()
            else:
                st.error("Senha incorreta. Tente novamente.")
        st.markdown(
            '<div class="pc-login-footer">'
            '<i class="bi bi-lock-fill" aria-hidden="true"></i>'
            " Área restrita aos coordenadores da pastoral</div>",
            unsafe_allow_html=True,
        )


def _definir_flash(tipo: str, texto: str) -> None:
    st.session_state["_flash"] = {"tipo": tipo, "texto": texto}


def _mostrar_flash() -> None:
    flash = st.session_state.pop("_flash", None)
    if flash:
        getattr(st, flash.get("tipo", "info"), st.info)(flash.get("texto", ""))


def _slug(texto: str) -> str:
    """Converte texto em um identificador seguro para nomes de arquivo."""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", str(texto)) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-zA-Z0-9]+", "_", sem_acento).strip("_").lower()


def _titulo_secao(icone: str, texto: str, nivel: int = 4) -> None:
    """Renderiza um título de seção com ícone vetorial do Bootstrap Icons."""
    tag = "h3" if nivel == 3 else "h5" if nivel >= 5 else "h4"
    st.markdown(
        f'<{tag} class="pc-secao-titulo pc-secao-{tag}">'
        f'<i class="bi bi-{icone} pc-secao-icone" aria-hidden="true"></i>'
        f"<span>{html.escape(str(texto))}</span></{tag}>",
        unsafe_allow_html=True,
    )


def _dia_semana_pt(valor: date) -> str:
    return cg.DIAS_SEMANA[valor.weekday()]


def _html_selo_liturgico(tempo: liturgia.TempoLiturgico) -> str:
    """Selo colorido do Tempo Litúrgico detectado para a data da missa."""
    return (
        f'<span class="pc-liturgia pc-liturgia-{tempo.classe_css}">'
        f"{tempo.emoji} Tempo Litúrgico: {html.escape(tempo.nome)} — "
        f"{html.escape(tempo.cor)}</span>"
    )


def _data_br_curta(valor: Any) -> str:
    """Formata uma data como 'DD/MM' para etiquetas visuais."""
    texto = _data_br(valor)
    return texto[:5] if len(texto) == 10 and texto != "—" else texto


def _data_ingresso_para_date(valor: Any) -> date | None:
    """Converte a data de ingresso (date/datetime ou texto ISO/BR) em ``date``."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    formatos: list[tuple[str, int]] = [
        ("%Y-%m-%d", 10),
        ("%d/%m/%Y", 10),
    ]
    if len(texto) == 4 and texto.isdigit():
        formatos.append(("%Y", 4))
    for formato, recorte in formatos:
        try:
            return datetime.strptime(texto[:recorte], formato).date()
        except ValueError:
            continue
    return None


def calcular_tempo_pastoral(data_ingresso: Any) -> str | None:
    """Calcula há quanto tempo o coroinha serve na capela (anos e meses).

    Exemplos: ``"5 anos e 2 meses"``, ``"3 meses"``, ``"menos de 1 mês"``.
    Devolve ``None`` quando a data está vazia, é inválida ou está no futuro.
    """
    inicio = _data_ingresso_para_date(data_ingresso)
    if inicio is None:
        return None
    resultado = _meses_desde(inicio)
    if resultado is None:
        return None
    anos, meses = resultado
    if anos == 0 and meses == 0:
        return "menos de 1 mês"
    partes: list[str] = []
    if anos:
        partes.append(f"{anos} ano" + ("" if anos == 1 else "s"))
    if meses:
        partes.append(f"{meses} " + ("mês" if meses == 1 else "meses"))
    return " e ".join(partes)


def _meses_totais_pastoral(data_ingresso: Any) -> int | None:
    """Total de meses completos desde o ingresso (``None`` se não informado)."""
    inicio = _data_ingresso_para_date(data_ingresso)
    if inicio is None:
        return None
    resultado = _meses_desde(inicio)
    if resultado is None:
        return None
    anos, meses = resultado
    return anos * 12 + meses


def _selo_tempo_pastoral(data_ingresso: Any) -> tuple[str, str] | None:
    """Selo automático conforme o tempo de pastoral: (texto, classe CSS)."""
    total_meses = _meses_totais_pastoral(data_ingresso)
    if total_meses is None:
        return None
    if total_meses < 6:
        return "🆕 Novato", "pc-tag-novato"
    if total_meses >= 60:
        return "👑 Veterano Ouro (5+ anos)", "pc-tag-veterano-ouro"
    if total_meses >= 36:
        return "🎖️ Veterano (3+ anos)", "pc-tag-veterano"
    return None


def _texto_tempo_pastoral(data_ingresso: Any) -> str | None:
    """Texto curto do tempo de serviço, ex.: ``⛪ 5 anos e 2 meses na pastoral``."""
    tempo = calcular_tempo_pastoral(data_ingresso)
    if not tempo:
        return None
    return f"⛪ {tempo} na pastoral"


def _html_selo_tempo_pastoral(data_ingresso: Any) -> str:
    selo = _selo_tempo_pastoral(data_ingresso)
    if not selo:
        return ""
    texto, classe = selo
    return f'<span class="pc-tag {classe}">{html.escape(texto)}</span>'


def _html_texto_tempo_pastoral(data_ingresso: Any) -> str:
    """Versão com ícone vetorial do tempo de serviço para cards e listas."""
    tempo = calcular_tempo_pastoral(data_ingresso)
    if not tempo:
        return ""
    return (
        '<i class="bi bi-house-door pc-info-icone" aria-hidden="true"></i> '
        f"{html.escape(tempo)} na pastoral"
    )


def _html_selo_cargo(coroinha: dict[str, Any]) -> str:
    """Selo destacado de cargo (vazio para coroinhas)."""
    cargo = db._cargo_seguro(coroinha.get("cargo"))
    if cargo == "Cerimoniário(a)":
        return (
            '<span class="pc-tag pc-tag-cargo pc-tag-cerimoniario">'
            "🕯️ Cerimoniário(a)</span>"
        )
    if cargo == "Coordenador(a) Geral":
        return (
            '<span class="pc-tag pc-tag-cargo pc-tag-coordenador-geral">'
            "👑 Coordenador(a) Geral</span>"
        )
    if cargo == "Coordenador(a)":
        return (
            '<span class="pc-tag pc-tag-cargo pc-tag-coordenador">'
            "👔 Coordenador(a)</span>"
        )
    return ""


def _html_tags_coroinha(coroinha: dict[str, Any]) -> str:
    """Etiquetas visuais de experiência, tempo de pastoral, disponibilidade e viagem."""
    nivel = db._nivel_experiencia_seguro(coroinha.get("nivel_experiencia"))
    icone_nivel = '<i class="bi bi-award" aria-hidden="true"></i>'
    _, classe_nivel = {
        "Experiente": (icone_nivel, "pc-tag-experiente"),
        "Intermediário": (icone_nivel, "pc-tag-intermediario"),
        "Iniciante": (icone_nivel, "pc-tag-iniciante"),
    }.get(nivel, (icone_nivel, "pc-tag-intermediario"))
    tags: list[str] = []
    selo_cargo = _html_selo_cargo(coroinha)
    if selo_cargo:
        tags.append(selo_cargo)
    tags.append(
        f'<span class="pc-tag {classe_nivel}">{icone_nivel} {html.escape(nivel)}</span>'
    )
    selo_tempo = _selo_tempo_pastoral(coroinha.get("data_ingresso"))
    if selo_tempo:
        texto_selo, classe_selo = selo_tempo
        tags.append(
            f'<span class="pc-tag {classe_selo}">{html.escape(texto_selo)}</span>'
        )
    disponibilidade = ei.classificar_disponibilidade(coroinha.get("restricoes_dias"))
    if disponibilidade != ei.DISPONIBILIDADE_PADRAO:
        tags.append(
            '<span class="pc-tag pc-tag-dia">'
            '<i class="bi bi-calendar-event" aria-hidden="true"></i> '
            f"{html.escape(disponibilidade)}</span>"
        )
    if coroinha.get("indisponivel_ate"):
        tags.append(
            '<span class="pc-tag pc-tag-indisponivel">'
            '<i class="bi bi-airplane-fill" aria-hidden="true"></i> Indisponível até '
            f"{html.escape(_data_br_curta(coroinha.get('indisponivel_ate')))}</span>"
        )
    tag_tunica = _html_tag_tunica(coroinha)
    if tag_tunica:
        tags.append(tag_tunica)
    tag_pendencia = _html_pendencias_coroinha(coroinha)
    if tag_pendencia:
        tags.append(tag_pendencia)
    return '<div class="pc-tags">' + "".join(tags) + "</div>"


def _html_medalhas(
    medalhas: Any, classe: str = "pc-medalhas"
) -> str:
    """Etiquetas douradas das medalhas/conquistas conquistadas pelo coroinha."""
    itens: list[str] = []
    for medalha in medalhas or []:
        if isinstance(medalha, dict):
            icone = str(medalha.get("icone") or "🏅")
            nome = str(medalha.get("nome") or "").strip()
            descricao = str(medalha.get("descricao") or "").strip()
        else:
            icone, nome, descricao = "🏅", str(medalha or "").strip(), ""
        if not nome:
            continue
        itens.append(
            f'<span class="pc-medalha" title="{html.escape(descricao, quote=True)}">'
            f"{html.escape(icone)} {html.escape(nome)}</span>"
        )
    if not itens:
        return ""
    return f'<div class="{classe}">' + "".join(itens) + "</div>"


def _data_br(valor: Any) -> str:
    """Formata 'YYYY-MM-DD' (ou date) como 'DD/MM/AAAA'."""
    if valor is None or str(valor).strip() == "":
        return "—"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor).strip()
    for formato, recorte in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10), ("%Y-%m-%d %H:%M:%S", 19)):
        try:
            return datetime.strptime(texto[:recorte], formato).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return texto


def _formatar_reais(valor: Any) -> str:
    """Formata um valor em reais no padrão brasileiro (ex.: 'R$ 1.234,56')."""
    try:
        numero = float(valor or 0)
    except (TypeError, ValueError):
        numero = 0.0
    sinal = "-" if numero < 0 else ""
    texto = f"{abs(numero):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sinal}R$ {texto}"


def _resolver_caminho(caminho: str | Path) -> Path:
    p = Path(caminho)
    return p if p.is_absolute() else BASE_DIR / p


def _meses_desde(data_nascimento: date | None) -> tuple[int, int] | None:
    """Retorna (anos, meses) completos desde a data de nascimento."""
    if data_nascimento is None:
        return None
    hoje = date.today()
    anos = hoje.year - data_nascimento.year
    meses = hoje.month - data_nascimento.month
    if hoje.day < data_nascimento.day:
        meses -= 1
    if meses < 0:
        anos -= 1
        meses += 12
    if anos < 0:
        return None
    return anos, meses


def _data_nascimento_de_texto(valor: Any) -> date | None:
    if not valor:
        return None
    try:
        return datetime.strptime(str(valor)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _whatsapp_url(telefone: str | None, nome: str) -> str | None:
    """Monta o link wa.me com DDI 55 quando o número tem DDD (10 ou 11 dígitos)."""
    digitos = re.sub(r"\D", "", telefone or "")
    if not digitos:
        return None
    if len(digitos) in (10, 11):
        digitos = "55" + digitos
    mensagem = (
        f"Olá! Aqui é da Pastoral dos Coroinhas. "
        f"Gostaríamos de falar com os responsáveis por {nome}."
    )
    return f"https://wa.me/{digitos}?text={quote(mensagem)}"


# ---------------------------------------------------------------------------
# Fotos, avatares e uploads
# ---------------------------------------------------------------------------

MODOS_FOTO: tuple[str, str] = (
    "📷 Enviar Foto Real",
    "🎨 Criar Avatar Personalizado",
)
MODO_FOTO_REAL = MODOS_FOTO[0]
MODO_AVATAR = MODOS_FOTO[1]


def _iniciais(nome: str) -> str:
    palavras = [p for p in str(nome or "").split() if p]
    if not palavras:
        return "?"
    if len(palavras) == 1:
        return palavras[0][0].upper()
    return (palavras[0][0] + palavras[-1][0]).upper()


@lru_cache(maxsize=128)
def _avatar_placeholder(nome: str) -> Image.Image:
    """Avatar quadrado com as iniciais do coroinha (usado quando não há foto)."""
    base = PALETA_AVATAR[int(hashlib.md5(str(nome).encode("utf-8")).hexdigest(), 16) % len(PALETA_AVATAR)]
    fundo = cg._misturar_cor(base, (255, 255, 255), 0.18)
    imagem = Image.new("RGB", (TAMANHO_FOTO, TAMANHO_FOTO), fundo)
    desenho = ImageDraw.Draw(imagem)
    margem = int(TAMANHO_FOTO * 0.07)
    desenho.ellipse(
        (margem, margem, TAMANHO_FOTO - margem, TAMANHO_FOTO - margem), fill=base
    )
    iniciais = _iniciais(nome)
    tamanho_fonte = int(TAMANHO_FOTO * (0.36 if len(iniciais) == 1 else 0.30))
    fonte = cg._carregar_fonte(tamanho_fonte, "negrito")
    desenho.text(
        (TAMANHO_FOTO / 2, TAMANHO_FOTO / 2), iniciais, font=fonte,
        fill=(255, 255, 255), anchor="mm",
    )
    return imagem


def _mime_por_sufixo(sufixo: str) -> str:
    sufixo = sufixo.lower()
    if sufixo == ".png":
        return "image/png"
    if sufixo == ".webp":
        return "image/webp"
    if sufixo == ".gif":
        return "image/gif"
    return "image/jpeg"


@st.cache_data(show_spinner=False, max_entries=256, ttl=3600)
def _carregar_foto_cache(caminho_str: str, mtime_ns: int, nome: str) -> tuple[bytes, str]:
    """Lê a foto local ou baixa da URL pública do Supabase (validando) ou devolve o avatar."""
    if caminho_str and db.eh_foto_cloud(caminho_str):
        try:
            resultado = db.obter_foto_cloud(caminho_str)
            if resultado is not None:
                dados, mime = resultado
                with Image.open(io.BytesIO(dados)) as imagem:
                    imagem.verify()
                return dados, mime
        except Exception:
            pass
    elif caminho_str:
        try:
            dados = Path(caminho_str).read_bytes()
            with Image.open(io.BytesIO(dados)) as imagem:
                imagem.verify()
            return dados, _mime_por_sufixo(Path(caminho_str).suffix)
        except Exception:
            pass
    buffer = io.BytesIO()
    _avatar_placeholder(nome or "Coroinha").save(buffer, format="PNG")
    return buffer.getvalue(), "image/png"


def _foto_do_coroinha(foto_path: str | None, nome: str) -> tuple[bytes, str]:
    """Retorna (bytes_da_imagem, mime) da foto do coroinha ou do avatar padrão."""
    if foto_path and db.eh_foto_cloud(foto_path):
        return _carregar_foto_cache(str(foto_path), 0, nome or "Coroinha")
    caminho_str, mtime_ns = "", 0
    if foto_path:
        caminho = _resolver_caminho(foto_path)
        try:
            if caminho.is_file():
                caminho_str, mtime_ns = str(caminho), caminho.stat().st_mtime_ns
        except OSError:
            pass
    return _carregar_foto_cache(caminho_str, mtime_ns, nome or "Coroinha")


def _data_uri(foto_path: str | None, nome: str) -> str:
    """Devolve a URL pública (foto no Supabase) ou um data URI (foto local/avatar)."""
    if foto_path and db.eh_foto_cloud(foto_path):
        return str(foto_path).strip()
    dados, mime = _foto_do_coroinha(foto_path, nome)
    return f"data:{mime};base64,{base64.b64encode(dados).decode('ascii')}"


def _mostrar_foto(foto_path: str | None, nome: str, width: int | str = 84) -> None:
    """Exibe a foto com ``st.image``: URL pública do Supabase ou arquivo/avatar local."""
    if foto_path and db.eh_foto_cloud(foto_path):
        st.image(str(foto_path).strip(), width=width)
        return
    dados, _ = _foto_do_coroinha(foto_path, nome)
    st.image(dados, width=width)


@st.cache_data(show_spinner=False, max_entries=128)
def _avatar_png_cached(
    estilo: str,
    tom_pele: str,
    estilo_cabelo: str,
    cor_cabelo: str,
    vestimenta: str,
    expressao: str,
    cruz: bool,
    usa_oculos: bool,
) -> bytes:
    """Gera (com cache) o PNG do avatar rápido (Ilustração Instantânea)."""
    return avatar_gen.gerar_avatar_png(
        estilo=estilo,
        tom_pele=tom_pele,
        estilo_cabelo=estilo_cabelo,
        cor_cabelo=cor_cabelo,
        vestimenta=vestimenta,
        expressao=expressao,
        cruz=cruz,
        usa_oculos=usa_oculos,
    )


def _imagem_para_png(imagem: Image.Image) -> bytes:
    """Codifica uma imagem PIL como PNG (usado no avatar 3D gerado pela IA)."""
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _render_avatar_builder(prefixo: str) -> dict[str, Any]:
    """Controles do Criador de Avatar lado a lado com a prévia.

    Modos:
    - ``🎨 Ilustração Rápida (Instantâneo)``: avatar vetorial (Pillow), gerado na
      hora e com pré-visualização em tempo real (funciona offline);
    - ``✨ Estilo 3D Animação (Disney/Pixar)``: gera a imagem somente ao clicar
      em ``🪄 Gerar Avatar 3D`` (API gratuita do Pollinations.ai), guardando o
      resultado na sessão para não repetir chamadas a cada mudança de opção.

    Devolve ``{"opcoes", "png", "modo"}``; em 3D, ``png`` é ``None`` enquanto o
    avatar ainda não tiver sido gerado para as opções atuais.
    """
    _titulo_secao("palette", "Criar Avatar Personalizado", 5)
    padrao = avatar_gen.OPCOES_PADRAO
    modo_avatar = st.radio(
        "Estilo do avatar",
        options=list(avatar_gen.MODOS_AVATAR),
        horizontal=True,
        key=f"{prefixo}_modo_avatar",
        help=(
            "A Ilustração Rápida é vetorial, instantânea e funciona offline. "
            "O Estilo 3D Animação usa a API gratuita do Pollinations.ai e precisa "
            "de internet; a imagem só é gerada quando você clica no botão."
        ),
    )
    col_controles, col_previa = st.columns(
        [1.55, 1.0], gap="medium", vertical_alignment="top"
    )
    with col_controles:
        col_estilo, col_pele = st.columns(2)
        with col_estilo:
            estilo = st.selectbox(
                "Estilo / Gênero",
                options=list(avatar_gen.ESTILOS_GENERO),
                index=list(avatar_gen.ESTILOS_GENERO).index(padrao["estilo"]),
                key=f"{prefixo}_estilo",
            )
        with col_pele:
            tom_pele = st.selectbox(
                "Tom de pele",
                options=list(avatar_gen.TONS_PELE),
                index=list(avatar_gen.TONS_PELE).index(padrao["tom_pele"]),
                key=f"{prefixo}_pele",
            )
        col_cabelo, col_cor = st.columns(2)
        with col_cabelo:
            estilo_cabelo = st.selectbox(
                "Estilo do cabelo",
                options=list(avatar_gen.ESTILOS_CABELO),
                index=list(avatar_gen.ESTILOS_CABELO).index(padrao["estilo_cabelo"]),
                key=f"{prefixo}_cabelo",
            )
        with col_cor:
            cor_cabelo = st.selectbox(
                "Cor do cabelo",
                options=list(avatar_gen.CORES_CABELO),
                index=list(avatar_gen.CORES_CABELO).index(padrao["cor_cabelo"]),
                key=f"{prefixo}_cor_cabelo",
            )
        col_vest, col_exp = st.columns([1.55, 1.0])
        with col_vest:
            vestimenta = st.selectbox(
                "Túnica / Vestimenta Litúrgica",
                options=list(avatar_gen.VESTIMENTAS),
                index=list(avatar_gen.VESTIMENTAS).index(padrao["vestimenta"]),
                key=f"{prefixo}_vestimenta",
            )
        with col_exp:
            expressao = st.selectbox(
                "Expressão",
                options=list(avatar_gen.EXPRESSOES),
                index=list(avatar_gen.EXPRESSOES).index(padrao["expressao"]),
                key=f"{prefixo}_expressao",
            )
        col_cruz, col_oculos = st.columns([1.45, 1.0])
        with col_cruz:
            cruz = st.checkbox(
                "Adicionar pequena cruz dourada no peito",
                value=bool(padrao["cruz"]),
                key=f"{prefixo}_cruz",
            )
        with col_oculos:
            usa_oculos = st.checkbox(
                "👓 Usa óculos",
                value=bool(padrao["usa_oculos"]),
                key=f"{prefixo}_oculos",
            )
    opcoes = {
        "estilo": estilo,
        "tom_pele": tom_pele,
        "estilo_cabelo": estilo_cabelo,
        "cor_cabelo": cor_cabelo,
        "vestimenta": vestimenta,
        "expressao": expressao,
        "cruz": bool(cruz),
        "usa_oculos": bool(usa_oculos),
    }

    png: bytes | None = None
    with col_previa:
        with st.container(border=True):
            if modo_avatar == avatar_gen.AVATAR_RAPIDO:
                png = _avatar_png_cached(**opcoes)
                st.image(
                    png,
                    caption="Pré-visualização em tempo real",
                    width=240,
                )
            else:
                assinatura = (
                    opcoes["estilo"],
                    opcoes["tom_pele"],
                    opcoes["estilo_cabelo"],
                    opcoes["cor_cabelo"],
                    opcoes["vestimenta"],
                    opcoes["expressao"],
                    opcoes["cruz"],
                    opcoes["usa_oculos"],
                )
                chave_resultado = f"{prefixo}_avatar_3d_gerado"
                gerar_3d = st.button(
                    "🪄 Gerar Avatar 3D",
                    key=f"{prefixo}_gerar_3d",
                    type="primary",
                    width="stretch",
                )
                if gerar_3d:
                    try:
                        with st.spinner(
                            "Gerando avatar 3D... isso pode levar até 30 segundos."
                        ):
                            imagem_3d = avatar_gen.gerar_avatar_3d_ia(
                                genero=opcoes["estilo"],
                                tom_pele=opcoes["tom_pele"],
                                cor_cabelo=opcoes["cor_cabelo"],
                                estilo_cabelo=opcoes["estilo_cabelo"],
                                vestimenta=opcoes["vestimenta"],
                                expressao=opcoes["expressao"],
                                com_cruz=opcoes["cruz"],
                                usa_oculos=opcoes["usa_oculos"],
                            )
                            png_gerado = _imagem_para_png(imagem_3d)
                    except avatar_gen.ErroAvatarIA as exc:
                        st.error(str(exc))
                    except Exception:
                        st.error(
                            "Não foi possível gerar o avatar 3D agora. Tente "
                            "novamente em instantes ou use o modo rápido "
                            f"'{avatar_gen.AVATAR_RAPIDO}'."
                        )
                    else:
                        st.session_state[chave_resultado] = {
                            "assinatura": assinatura,
                            "png": png_gerado,
                        }
                resultado_3d = st.session_state.get(chave_resultado)
                if resultado_3d and resultado_3d.get("assinatura") == assinatura:
                    png = resultado_3d.get("png")
                    if png:
                        st.image(
                            png,
                            caption="Pré-visualização do avatar 3D (Disney/Pixar)",
                            width=240,
                        )
                elif resultado_3d:
                    st.info(
                        "As opções mudaram. Clique em **🪄 Gerar Avatar 3D** para "
                        "atualizar a imagem."
                    )
                else:
                    st.caption(
                        "Clique em **🪄 Gerar Avatar 3D** para criar o retrato. "
                        "A imagem é gerada apenas quando você clicar."
                    )
    return {"opcoes": opcoes, "png": png, "modo": modo_avatar}


def _avatar_inicial_png(nome: str) -> bytes:
    """Gera o PNG do avatar padrão com as iniciais do coroinha."""
    buffer = io.BytesIO()
    _avatar_placeholder(nome or "Coroinha").save(buffer, format="PNG")
    return buffer.getvalue()


def _salvar_avatar_coroinha(dados_png: bytes, nome: str) -> str:
    """Salva o PNG do avatar gerado no Supabase (bucket ``fotos``) ou localmente.

    Devolve a URL pública (modo Supabase) ou o caminho em ``fotos_coroinhas/``
    para gravar em ``foto_path``.
    """
    if not dados_png or not bytes(dados_png).startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Não foi possível gerar a imagem do avatar.")
    if db.usando_supabase():
        return db.salvar_foto_cloud(
            dados_png,
            mime="image/png",
            categoria="coroinha",
            nome=f"avatar {nome}",
        )
    PASTA_FOTOS.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d%H%M%S")
    nome_arquivo = f"avatar_{_slug(nome) or 'coroinha'}_{carimbo}_{secrets.token_hex(3)}.png"
    destino = PASTA_FOTOS / nome_arquivo
    destino.write_bytes(dados_png)
    try:
        return destino.relative_to(BASE_DIR).as_posix()
    except ValueError:
        return destino.as_posix()


def _normalizar_imagem_foto(imagem: Image.Image) -> Image.Image:
    """Converte a imagem para RGB, achatando transparência sobre fundo branco."""
    if imagem.mode == "P" and "transparency" in imagem.info:
        imagem = imagem.convert("RGBA")
    if imagem.mode in ("RGBA", "LA"):
        rgba = imagem.convert("RGBA")
        fundo = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        imagem = Image.alpha_composite(fundo, rgba)
    return imagem.convert("RGB")


def _imagem_pil_de_foto(origem: Any) -> Image.Image:
    """Abre upload/bytes/PIL e devolve imagem RGB com orientação corrigida."""
    if isinstance(origem, Image.Image):
        return _normalizar_imagem_foto(origem.copy())
    if isinstance(origem, (bytes, bytearray, memoryview)):
        dados = bytes(origem)
    else:
        dados = origem.getvalue()
    if not dados:
        raise ValueError("O arquivo de foto está vazio.")
    try:
        with Image.open(io.BytesIO(dados)) as aberta:
            imagem = ImageOps.exif_transpose(aberta)
            imagem.load()
            imagem = imagem.copy()
    except Exception as exc:
        raise ValueError(
            "Não foi possível ler a foto. Envie uma imagem PNG, JPG ou WEBP."
        ) from exc
    return _normalizar_imagem_foto(imagem)


def ajustar_enquadramento_foto(
    imagem_pil: Image.Image, key_prefix: str
) -> Image.Image | None:
    """Mostra o recortador interativo e a pré-visualização quadrada final.

    O usuário pode arrastar e redimensionar o quadrado de corte sobre o rosto
    da criança (proporção 1:1). Ao lado é exibida a pré-visualização final
    redimensionada para 400x400 px em PNG. Devolve a imagem final em RGB
    400x400, ou ``None`` se o componente não devolver imagem.
    """
    imagem = _normalizar_imagem_foto(imagem_pil)
    col_corte, col_previa = st.columns(
        [1.4, 1.0], gap="medium", vertical_alignment="top"
    )
    with col_corte:
        st.caption(
            "✂️ Arraste o quadrado de corte e use as alças para dar zoom no rosto. "
            "O quadrado mostra o enquadramento final 1:1."
        )
        recorte = st_cropper(
            imagem,
            realtime_update=True,
            box_color="#f59e0b",
            aspect_ratio=(1, 1),
            return_type="image",
            key=f"{key_prefix}_cropper",
        )
    final: Image.Image | None = None
    if isinstance(recorte, Image.Image):
        final = recorte.convert("RGB").resize(
            (400, 400), Image.Resampling.LANCZOS
        )
    with col_previa:
        st.markdown("**Pré-visualização final**")
        if final is not None:
            st.image(
                _imagem_para_png(final),
                caption="Foto quadrada 400 × 400 px (PNG)",
                width=240,
            )
        else:
            st.info(
                "Ajuste o quadrado de corte para visualizar a pré-visualização."
            )
    return final


def _carregar_foto_para_recorte(
    foto_path: str | None, nome: str
) -> Image.Image | None:
    """Carrega a foto atual (URL do Supabase ou pasta local) como PIL Image."""
    if not foto_path:
        return None
    try:
        dados, _ = _foto_do_coroinha(foto_path, nome)
        return _imagem_pil_de_foto(dados)
    except Exception:
        return None


def _salvar_foto_coroinha(arquivo: Any, nome: str) -> str:
    """Recorta a foto em 480x480 e devolve o caminho/referência.

    Aceita upload, bytes ou uma imagem PIL (inclusive o recorte já enquadrado
    pelo recortador interativo). Com o Supabase configurado, a foto é enviada
    para o bucket público ``fotos`` e a URL pública gerada é devolvida; caso
    contrário, é salva em ``fotos_coroinhas/``.
    """
    imagem = _imagem_pil_de_foto(arquivo)
    if imagem.width == imagem.height:
        imagem = imagem.resize(
            (TAMANHO_FOTO, TAMANHO_FOTO), Image.Resampling.LANCZOS
        )
    else:
        imagem = ImageOps.fit(
            imagem, (TAMANHO_FOTO, TAMANHO_FOTO),
            method=Image.Resampling.LANCZOS, centering=(0.5, 0.35),
        )
    buffer_foto = io.BytesIO()
    imagem.save(buffer_foto, format="JPEG", quality=88, optimize=True)
    dados_jpeg = buffer_foto.getvalue()
    if db.usando_supabase():
        return db.salvar_foto_cloud(
            dados_jpeg, mime="image/jpeg", categoria="coroinha", nome=nome
        )
    PASTA_FOTOS.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d%H%M%S")
    nome_arquivo = f"{_slug(nome) or 'coroinha'}_{carimbo}_{secrets.token_hex(3)}.jpg"
    destino = PASTA_FOTOS / nome_arquivo
    destino.write_bytes(dados_jpeg)
    try:
        return destino.relative_to(BASE_DIR).as_posix()
    except ValueError:
        return destino.as_posix()


def _salvar_fundo_upload(arquivo: Any) -> str:
    """Salva a imagem de fundo enviada e devolve o caminho local ou URL pública.

    Com o Supabase configurado, vai para o bucket público ``fotos`` (pasta
    ``fundo``); caso contrário, é salva em ``fundos/`` com nome estável pelo hash.
    """
    dados = arquivo.getvalue()
    if not dados:
        raise ValueError("O arquivo enviado está vazio.")
    try:
        with Image.open(io.BytesIO(dados)) as imagem:
            formato = (imagem.format or "").upper()
            imagem.verify()
    except Exception as exc:
        raise ValueError("Arquivo de imagem inválido. Envie PNG, JPG ou WEBP.") from exc
    nome_original = str(getattr(arquivo, "name", "") or "fundo")
    if db.usando_supabase():
        mimes = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
        return db.salvar_foto_cloud(
            dados,
            mime=mimes.get(formato, "image/png"),
            categoria="fundo",
            nome=nome_original,
        )
    extensoes = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}
    extensao = extensoes.get(formato, Path(nome_original).suffix.lower() or ".png")
    PASTA_FUNDOS.mkdir(parents=True, exist_ok=True)
    destino = PASTA_FUNDOS / f"upload_{hashlib.md5(dados).hexdigest()[:8]}{extensao}"
    if not destino.exists():
        destino.write_bytes(dados)
    return str(destino)


@st.cache_data(show_spinner=False, max_entries=24, ttl=900)
def _carregar_fundo_cloud(referencia: str) -> bytes | None:
    """Baixa os bytes de um fundo guardado no Supabase (URL pública, com cache)."""
    try:
        resultado = db.obter_foto_cloud(referencia)
    except Exception:
        return None
    return resultado[0] if resultado else None


# ---------------------------------------------------------------------------
# Aba 1 — Montar Escala & WhatsApp
# ---------------------------------------------------------------------------

def _ao_mudar_data_missa() -> None:
    """Callback do calendário: atualiza o dia da semana automaticamente."""
    valor = st.session_state.get("escala_data")
    if isinstance(valor, date):
        st.session_state["escala_dia_semana"] = _dia_semana_pt(valor)
    st.session_state.pop("escala_criar_duplicada", None)


def _ao_mudar_capela_missa() -> None:
    """Ao trocar a capela, volta a perguntar antes de duplicar uma escala."""
    st.session_state.pop("escala_criar_duplicada", None)


def _nome_fundo(caminho: str) -> str:
    nome = Path(caminho).name
    for arquivo, exibicao in cg.FUNDOS_PADRAO:
        if nome == arquivo:
            return exibicao
    return Path(nome).stem.replace("_", " ").replace("-", " ").title()


def _aplicar_sugestao_fundo_liturgico(
    opcoes_fundo: list[str], tempo: liturgia.TempoLiturgico, houve_upload: bool = False
) -> str | None:
    """Sugere e seleciona automaticamente o fundo da cor litúrgica do dia.

    A sugestão é aplicada na primeira abertura e sempre que o Tempo Litúrgico
    (cor/fundo sugerido) mudar; uma escolha manual do usuário é preservada
    enquanto a celebração continuar no mesmo tempo litúrgico.
    """
    if not opcoes_fundo:
        return None
    fundo_sugerido = next(
        (ref for ref in opcoes_fundo if Path(ref).name == tempo.fundo_arquivo),
        None,
    )
    if (
        fundo_sugerido
        and not houve_upload
        and st.session_state.get("_liturgia_fundo_auto") != tempo.fundo_arquivo
    ):
        st.session_state["fundo_escolhido"] = fundo_sugerido
        st.session_state["_liturgia_fundo_auto"] = tempo.fundo_arquivo
    if houve_upload:
        st.session_state["_liturgia_fundo_auto"] = tempo.fundo_arquivo
    if st.session_state.get("fundo_escolhido") not in opcoes_fundo:
        st.session_state["fundo_escolhido"] = fundo_sugerido or opcoes_fundo[0]
    return fundo_sugerido


def _limpar_selecao_multiselect(chave: str, opcoes_validas: list[int]) -> None:
    """Remove da seleção ids que não estão mais entre os coroinhas ativos."""
    atual = st.session_state.get(chave)
    if isinstance(atual, list):
        filtrado = [v for v in atual if v in opcoes_validas]
        if filtrado != atual:
            st.session_state[chave] = filtrado


def _montar_texto_whatsapp(dados_escala: dict[str, Any]) -> str:
    """Monta a mensagem formatada (com negrito do WhatsApp) pronta para copiar."""
    conteudo = cg._preparar_conteudo(dados_escala)
    linhas: list[str] = ["🙏 *ESCALA DOS COROINHAS*", ""]
    if conteudo.cabecalho:
        linhas.append(f"📅 *{conteudo.cabecalho}*")
    linhas.append(f"👥 *Responsáveis da Equipe:* {conteudo.responsaveis}")
    if conteudo.observacoes:
        linhas.append(f"📝 *Observações:* {conteudo.observacoes}")
    linhas.append("")
    for funcao, nomes in conteudo.funcoes:
        nomes_txt = " / ".join(nomes) if nomes else "—"
        linhas.append(f"• *{funcao}:* {nomes_txt}")
    return "\n".join(linhas)


def _montar_texto_whatsapp_mensal(
    registros: list[dict[str, Any]],
    *,
    mes: int,
    ano: int,
    capela: str,
) -> str:
    """Mensagem consolidada do mês com datas, horários e funções."""
    nome_mes = em.MESES[int(mes) - 1].capitalize()
    linhas: list[str] = [
        "🙏 *ESCALA DOS COROINHAS*",
        f"📅 *{nome_mes} de {int(ano)}*",
    ]
    if str(capela or "").strip():
        linhas.append(f"📍 {str(capela).strip()}")
    linhas.append("")
    for registro in registros:
        data = registro.get("data")
        if not isinstance(data, date):
            convertida = em.parse_data(data)
            if convertida is None:
                continue
            data = convertida
        dia = str(registro.get("dia_semana") or "").strip()
        horario = eu.normalizar_horario(registro.get("horario"), estrito=False)
        if not re.fullmatch(r"\d{2}:\d{2}", horario):
            horario = ""
        cabecalho = f"{data:%d/%m}"
        if dia:
            cabecalho += f" - {dia}"
        if horario:
            cabecalho += f" • {horario}"
        linhas.append(f"📅 *{cabecalho}*")
        for funcao, valor in (registro.get("funcoes") or {}).items():
            nomes = em.dividir_nomes_celula(valor)
            if nomes:
                linhas.append(f"• *{funcao}:* {' / '.join(nomes)}")
        obs = str(registro.get("observacoes") or "").strip()
        if obs:
            linhas.append(f"📝 *Observações:* {obs}")
        linhas.append("")
    return "\n".join(linhas).rstrip()


def _json_seguro_script(valor: Any) -> str:
    """Serializa JSON para dentro de <script> sem permitir fechar a tag (XSS)."""
    return (
        json.dumps(valor, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _botao_copiar_texto(texto: str, chave: str) -> None:
    """Mostra um botão que copia ``texto`` para a área de transferência."""
    identificador = re.sub(r"[^a-zA-Z0-9_]", "_", str(chave or "texto"))
    id_botao = f"pc_copiar_{identificador}"
    id_status = f"{id_botao}_status"
    texto_js = _json_seguro_script(str(texto or ""))
    id_js = _json_seguro_script(id_botao)
    status_js = _json_seguro_script(id_status)
    st.iframe(
        f"""
<div style="font-family: sans-serif; display:flex; align-items:center; gap:10px;">
  <button id="{id_botao}" style="cursor:pointer; border:1px solid #8a1c2b;
    background:#8a1c2b; color:#fff; border-radius:8px; padding:8px 14px;
    font-size:14px; font-weight:600;">📋 Copiar mensagem</button>
  <span id="{id_status}" style="color:#2e7d32; font-size:13px;"></span>
</div>
<script>
(function() {{
  const botao = document.getElementById({id_js});
  const status = document.getElementById({status_js});
  if (!botao) return;
  botao.addEventListener('click', async function() {{
    const texto = {texto_js};
    try {{
      await navigator.clipboard.writeText(texto);
    }} catch (erro) {{
      const area = document.createElement('textarea');
      area.value = texto;
      area.style.position = 'fixed';
      area.style.opacity = '0';
      document.body.appendChild(area);
      area.select();
      try {{ document.execCommand('copy'); }} catch (e) {{}}
      area.remove();
    }}
    status.textContent = 'Mensagem copiada!';
    setTimeout(function() {{ status.textContent = ''; }}, 2000);
  }});
}})();
</script>
""",
        height=52,
    )


def _render_aviso_pais_individual(
    itens: list[dict[str, Any]],
    *,
    capela: str,
    data_missa: Any,
    dia_semana: str,
    contexto: str,
    horario: Any = "",
    observacoes: Any = "",
) -> None:
    """Lista os escalados com link direto do WhatsApp, card e mensagem aos pais."""
    _titulo_secao("whatsapp", "Avisar Pais Individualmente", 4)
    if not itens:
        st.info(
            "Selecione coroinhas nas funções para gerar os avisos individuais aos pais."
        )
        return
    st.caption(
        "Cada botão abre a conversa do WhatsApp com o responsável e a mensagem de "
        "confirmação já preenchida."
    )
    col_opt1, col_opt2 = st.columns(2)
    with col_opt1:
        incluir_portal = st.checkbox(
            "📖 Incluir link do Portal Público / Álbum na mensagem",
            value=True,
            key=f"aviso_incluir_portal_{contexto}",
            help="Inclui o link do Álbum de Figurinhas do coroinha (com token "
                 "próprio) para os pais acompanharem o portal.",
        )
    with col_opt2:
        gerar_cards = st.checkbox(
            "🖼️ Preparar card individual (PNG) para os pais",
            value=False,
            key=f"aviso_cards_{contexto}",
            help="Gera uma imagem individual com foto/avatar, função, data, "
                 "horário e capela para enviar junto com o aviso.",
        )
    token_por_coroinha: dict[int, str] = {}
    if incluir_portal:
        try:
            for item in itens:
                cid_item = int(item["coroinha"].get("id") or 0)
                if cid_item and cid_item not in token_por_coroinha:
                    token_por_coroinha[cid_item] = (
                        _garantir_token_portal_cache(cid_item)
                    )
        except (ValueError, db.ErroBanco) as exc:
            st.caption(
                "⚠️ Não foi possível gerar os links do Portal Público agora: "
                f"{exc}"
            )
            token_por_coroinha = {}
    for indice, item in enumerate(itens):
        coroinha = item["coroinha"]
        cid = int(coroinha.get("id") or 0)
        nome = str(coroinha.get("nome") or "—")
        funcao = str(item.get("funcao") or "—")
        responsavel = wu.nome_responsavel(coroinha)
        data_item = item.get("data_missa") or data_missa
        dia_item = item.get("dia_semana") or dia_semana
        horario_item = item.get("horario") or horario
        obs_item = item.get("observacoes") or observacoes
        link_portal = None
        if incluir_portal and cid in token_por_coroinha:
            link_portal = _url_portal_publico_album(token_por_coroinha[cid])
        mensagem = wu.mensagem_escala_individual(
            responsavel,
            nome,
            capela,
            data_item,
            dia_item,
            funcao,
            horario=horario_item,
            observacoes=obs_item,
            link_portal=link_portal,
        )
        url = wu.url_whatsapp(coroinha.get("telefone_pais"), mensagem)
        with st.container(border=True):
            col_nome, col_pais, col_acao = st.columns(
                [1.8, 2.4, 1.7], vertical_alignment="center", gap="medium"
            )
            with col_nome:
                st.markdown(
                    f"**{html.escape(nome)}**<br>"
                    f"<span style='opacity:.8'>{html.escape(funcao)}</span>",
                    unsafe_allow_html=True,
                )
            with col_pais:
                st.markdown(
                    f"<span style='font-size:.92rem'>"
                    f"{html.escape(wu.descricao_pais(coroinha))}</span>",
                    unsafe_allow_html=True,
                )
            with col_acao:
                if url:
                    st.link_button(
                        "📲 Avisar no WhatsApp",
                        url,
                        width="stretch",
                        key=f"link_aviso_pais_{contexto}_{cid}_{indice}",
                    )
                else:
                    st.caption("📵 Sem telefone cadastrado para o WhatsApp.")
            if gerar_cards:
                try:
                    card_bytes = _card_individual_cache(
                        coroinha,
                        nome,
                        funcao,
                        data_item,
                        dia_item,
                        capela,
                        horario_item,
                        obs_item,
                    )
                except Exception as exc:
                    st.caption(f"⚠️ Não foi possível gerar o card: {exc}")
                else:
                    dia_arquivo = ""
                    if isinstance(data_item, date):
                        dia_arquivo = data_item.strftime("%Y-%m-%d")
                    elif data_item is not None:
                        dia_arquivo = str(data_item)[:10]
                    nome_arquivo_card = (
                        f"card_{_slug(nome) or 'coroinha'}_{dia_arquivo or 'missa'}.png"
                    )
                    st.download_button(
                        "⬇️ Baixar Card Individual (PNG)",
                        data=card_bytes,
                        file_name=nome_arquivo_card,
                        mime="image/png",
                        key=f"download_card_pais_{contexto}_{cid}_{indice}",
                    )


def _limpar_funcoes_formulario_escala() -> None:
    for indice in range(len(cg.FUNCOES_MISSA_SOLENE)):
        chave = f"escala_funcao_{indice}"
        if chave in st.session_state:
            st.session_state[chave] = []


def _carregar_escala_no_formulario() -> None:
    """Callback: carrega no formulário a escala salva selecionada."""
    selecionado = st.session_state.get("escala_selecionada_id")
    if not selecionado:
        return
    try:
        eid = int(selecionado)
    except (TypeError, ValueError):
        return
    try:
        escala = db.obter_escala(eid)
    except db.ErroBanco:
        escala = None
    if not escala:
        return
    data_valor = em.parse_data(escala.get("data_missa")) or date.today()
    solene = eu.eh_escala_solene(escala)
    st.session_state["escala_editando_id"] = eid
    st.session_state["_escala_funcoes_carregadas"] = {}
    st.session_state["escala_nomes_nao_encontrados"] = []
    st.session_state.pop("escala_criar_duplicada", None)
    st.session_state["escala_data"] = data_valor
    st.session_state["escala_dia_semana"] = str(
        escala.get("dia_semana") or _dia_semana_pt(data_valor)
    )
    st.session_state["escala_capela"] = str(escala.get("capela") or CAPELA_PADRAO)
    st.session_state["escala_horario"] = str(escala.get("horario") or "")
    st.session_state["escala_observacoes"] = str(escala.get("observacoes") or "")
    st.session_state["escala_tipo_celebracao"] = (
        TIPO_MISSA_SOLENE if solene else TIPO_MISSA_COMUM
    )
    responsaveis = escala.get("responsaveis")
    if isinstance(responsaveis, str):
        lista_resp = [
            parte.strip()
            for parte in re.split(r"[,/]", responsaveis)
            if parte.strip()
        ]
    elif isinstance(responsaveis, (list, tuple)):
        lista_resp = [str(p).strip() for p in responsaveis if str(p).strip()]
    else:
        lista_resp = []
    st.session_state["escala_responsaveis"] = lista_resp

    try:
        todos = db.listar_coroinhas()
    except db.ErroBanco:
        todos = []

    def _chave_nome(valor: Any) -> str:
        return " ".join(eu._sem_acento(valor).split())

    id_por_nome = {
        _chave_nome(c.get("nome")): int(c["id"])
        for c in todos
        if c.get("id") is not None and str(c.get("nome") or "").strip()
    }
    mapa_funcoes = escala.get("funcoes") or {}
    mapa_normalizado: dict[str, Any] = {}
    for chave, valor in mapa_funcoes.items():
        mapa_normalizado[_chave_nome(chave)] = valor
        mapa_normalizado[_chave_nome(cg.nome_funcao_exibicao(chave))] = valor
    funcoes_ativas = cg.FUNCOES_MISSA_SOLENE if solene else cg.FUNCOES_LITURGICAS
    snapshot: dict[str, list[int]] = {}
    nao_encontrados: list[tuple[str, str]] = []
    for indice, funcao in enumerate(cg.FUNCOES_MISSA_SOLENE):
        chave_campo = f"escala_funcao_{indice}"
        ids: list[int] = []
        if funcao in funcoes_ativas:
            valor = mapa_normalizado.get(
                _chave_nome(funcao),
                mapa_normalizado.get(_chave_nome(cg.nome_funcao_exibicao(funcao))),
            )
            if valor:
                nomes = valor if isinstance(valor, (list, tuple)) else [valor]
                for nome in nomes:
                    for parte in str(nome).split("/"):
                        nome_parte = parte.strip()
                        if not nome_parte:
                            continue
                        cid = id_por_nome.get(_chave_nome(nome_parte))
                        if cid is not None:
                            if cid not in ids:
                                ids.append(cid)
                        else:
                            nao_encontrados.append((funcao, nome_parte))
        st.session_state[chave_campo] = ids
        if ids:
            snapshot[funcao] = sorted(ids)
    st.session_state["_escala_funcoes_carregadas"] = snapshot
    st.session_state["escala_nomes_nao_encontrados"] = nao_encontrados


def _nova_escala_formulario() -> None:
    """Callback: sai do modo de edição e limpa os campos da escala."""
    st.session_state["escala_editando_id"] = None
    st.session_state["escala_selecionada_id"] = None
    st.session_state["escala_horario"] = ""
    st.session_state["escala_observacoes"] = ""
    st.session_state["escala_responsaveis"] = []
    st.session_state["_escala_funcoes_carregadas"] = {}
    st.session_state["escala_nomes_nao_encontrados"] = []
    st.session_state.pop("escala_criar_duplicada", None)
    _limpar_funcoes_formulario_escala()


def _render_escala_missa_unica() -> None:
    st.session_state.setdefault("escala_data", date.today())
    st.session_state.setdefault("escala_dia_semana", _dia_semana_pt(st.session_state["escala_data"]))
    st.session_state.setdefault("escala_capela", CAPELA_PADRAO)
    st.session_state.setdefault("escala_responsaveis", [])
    st.session_state.setdefault("escala_tipo_celebracao", TIPO_MISSA_COMUM)
    st.session_state.setdefault("escala_horario", "")
    st.session_state.setdefault("escala_observacoes", "")
    st.session_state.setdefault("escala_editando_id", None)
    st.session_state.setdefault("escala_selecionada_id", None)
    st.session_state.setdefault("_escala_funcoes_carregadas", {})
    st.session_state.setdefault("escala_nomes_nao_encontrados", [])

    data_escala = st.session_state.get("escala_data") or date.today()
    if not isinstance(data_escala, date):
        data_escala = date.today()
    tempo_atual = liturgia.tempo_liturgico(data_escala)

    try:
        escalas_salvas = db.listar_escalas()
    except db.ErroBanco:
        escalas_salvas = []
    try:
        participacoes_historico = db.listar_participacoes()
    except db.ErroBanco:
        participacoes_historico = []
    historico_recente = eu.resumir_historico_recente(
        participacoes_historico, data_escala, dias=60
    )
    servidas_recentes = {
        cid: info["recentes"] for cid, info in historico_recente.items()
    }
    funcoes_servidas = {
        cid: info["por_funcao"] for cid, info in historico_recente.items()
    }

    ranking = {r["coroinha_id"]: r for r in db.obter_ranking_performance()}
    todos_coroinhas = db.listar_coroinhas()
    nome_por_id = {c["id"]: c["nome"] for c in todos_coroinhas}
    coroinha_por_id = {c["id"]: c for c in todos_coroinhas}
    ativos = [c for c in todos_coroinhas if c["ativo"]]

    def total_serviu(coroinha: dict[str, Any]) -> int:
        return int(ranking.get(coroinha["id"], {}).get("serviu", 0) or 0)

    def rotulo_coroinha(coroinha_id: int) -> str:
        total = ranking.get(coroinha_id, {}).get("serviu", 0)
        dados_coroinha = coroinha_por_id.get(coroinha_id) or {}
        nivel = db._nivel_experiencia_seguro(dados_coroinha.get("nivel_experiencia"))
        rotulo = (
            f"{nome_por_id.get(coroinha_id, f'ID {coroinha_id}')} ({total}x) · "
            f"{nivel}"
        )
        tempo_pastoral = calcular_tempo_pastoral(dados_coroinha.get("data_ingresso"))
        if tempo_pastoral:
            rotulo += f" · {tempo_pastoral} na pastoral"
        selo_tempo = _selo_tempo_pastoral(dados_coroinha.get("data_ingresso"))
        if selo_tempo:
            rotulo += f" · {selo_tempo[0]}"
        if db.eh_cerimoniario(dados_coroinha):
            rotulo += " · 🕯️ Cerimoniário(a)"
        motivos = ei.motivos_indisponibilidade(dados_coroinha, data_escala)
        if motivos:
            rotulo += " ⚠️ " + " / ".join(motivos)
        return rotulo

    col_form, col_arte = st.columns([1.02, 1], gap="large")

    # ------------------------- Formulário da escala -------------------------
    with col_form:
        _titulo_secao("calendar-event", "Dados da Missa", 3)
        mapa_escalas_rotulos = {
            int(item["id"]): (
                f"#{int(item['id'])} — {str(item.get('data_missa') or '')[:10]} • "
                f"{item.get('capela') or 'Sem capela'} • "
                f"{len(item.get('funcoes') or {})} função(ões)"
            )
            for item in escalas_salvas
        }
        with st.expander("📂 Carregar escala salva para editar", expanded=False):
            st.selectbox(
                "Escolha uma escala já salva",
                options=[None, *mapa_escalas_rotulos.keys()],
                format_func=lambda valor: (
                    "Selecione uma escala salva..."
                    if valor is None
                    else mapa_escalas_rotulos.get(int(valor), f"#{valor}")
                ),
                key="escala_selecionada_id",
                on_change=_carregar_escala_no_formulario,
            )
            if st.session_state.get("escala_editando_id"):
                st.caption(
                    f"✏️ Editando a escala #{st.session_state.get('escala_editando_id')}. "
                    "Ao salvar, os dados existentes serão atualizados (sem duplicar)."
                )
                nomes_ignorados = st.session_state.get("escala_nomes_nao_encontrados") or []
                if nomes_ignorados:
                    detalhes = "; ".join(
                        f"{nome} ({funcao})" for funcao, nome in nomes_ignorados
                    )
                    st.warning(
                        "⚠️ Nome(s) da escala não encontrado(s) no cadastro atual: "
                        f"{detalhes}. Eles não aparecem nas funções e serão "
                        "removidos ao salvar funções alteradas."
                    )
                st.button(
                    "🆕 Limpar edição / Nova escala",
                    key="btn_nova_escala_limpar",
                    on_click=_nova_escala_formulario,
                    width="stretch",
                )
        c_data, c_dia = st.columns(2)
        with c_data:
            st.date_input(
                "Data da Missa", format="DD/MM/YYYY", key="escala_data",
                on_change=_ao_mudar_data_missa,
            )
        with c_dia:
            st.text_input(
                "Dia da Semana", key="escala_dia_semana",
                help="Preenchido automaticamente pela data da missa; edite se precisar.",
            )
        st.markdown(_html_selo_liturgico(tempo_atual), unsafe_allow_html=True)
        st.selectbox(
            "Tipo de Celebração",
            options=list(OPCOES_TIPO_CELEBRACAO),
            key="escala_tipo_celebracao",
            help="Missa Comum usa as 9 funções do dia a dia. Missa Solene / Festa do "
                 "Padroeiro libera também Turiferário, Naveteiro, 2º Librífero, Báculo, Mitra e Cerimoniário.",
        )
        missa_solene = (
            st.session_state.get("escala_tipo_celebracao") == TIPO_MISSA_SOLENE
        )
        st.text_input(
            "Capela",
            key="escala_capela",
            on_change=_ao_mudar_capela_missa,
        )
        c_horario, c_obs = st.columns([1, 2])
        with c_horario:
            st.text_input(
                "Horário da Missa (opcional)",
                key="escala_horario",
                placeholder="Ex.: 19:30",
                help="Aparece no card PNG, no PDF mensal, no lembrete (.ics) e "
                     "nas mensagens do WhatsApp.",
            )
        with c_obs:
            st.text_input(
                "Observações (opcional)",
                key="escala_observacoes",
                placeholder="Ex.: Procissão após a Missa",
                help="Texto curto exibido no card, no PDF mensal e nas mensagens.",
            )
        horario_bruto = str(st.session_state.get("escala_horario") or "").strip()
        try:
            horario_valor = eu.normalizar_horario(horario_bruto, estrito=True)
        except ValueError as exc:
            horario_valor = eu.normalizar_horario(horario_bruto, estrito=False)
            st.warning(f"⚠️ {exc}")
        observacoes_valor = " ".join(
            str(st.session_state.get("escala_observacoes") or "").split()
        )
        nomes_coordenadores = sorted(
            {
                str(c.get("nome") or "").strip()
                for c in todos_coroinhas
                if db.eh_coordenador(c) and str(c.get("nome") or "").strip()
            },
            key=str.casefold,
        )
        responsaveis_atuais = st.session_state.get("escala_responsaveis")
        if isinstance(responsaveis_atuais, str):
            responsaveis_atuais = [
                parte.strip()
                for parte in responsaveis_atuais.split("/")
                if parte.strip()
            ]
        elif not isinstance(responsaveis_atuais, list):
            responsaveis_atuais = []
        else:
            responsaveis_atuais = [
                str(parte).strip()
                for parte in responsaveis_atuais
                if str(parte).strip()
            ]
        opcoes_responsaveis = list(
            dict.fromkeys([*nomes_coordenadores, *responsaveis_atuais])
        )
        st.session_state["escala_responsaveis"] = responsaveis_atuais
        st.multiselect(
            "Responsáveis da Equipe",
            options=opcoes_responsaveis,
            key="escala_responsaveis",
            accept_new_options=True,
            placeholder="Selecione os coordenadores ou digite outro nome...",
            help="Os coordenadores cadastrados aparecem como opções. Você também "
                 "pode digitar outros nomes pressionando Enter.",
        )
        incluir_coordenadores = st.checkbox(
            "Incluir coordenadores nas funções",
            value=False,
            key="escala_incluir_coordenadores",
            help="Por padrão os coordenadores não entram no sorteio automático "
                 "nem nas listas das funções litúrgicas. Marque para permitir "
                 "escalá-los nas funções.",
        )
        ativos_funcoes = [
            c
            for c in ativos
            if incluir_coordenadores or not db.eh_coordenador(c)
        ]
        # Ordena dos que menos serviram para os que mais serviram (rodízio justo)
        ativos_ordenados = sorted(
            ativos_funcoes,
            key=lambda c: (total_serviu(c), c["nome"].casefold(), int(c["id"])),
        )
        disponiveis = [
            c for c in ativos_ordenados if ei.coroinha_disponivel(c, data_escala)
        ]
        indisponiveis = [
            c for c in ativos_ordenados if not ei.coroinha_disponivel(c, data_escala)
        ]

        _titulo_secao("person-badge", "Funções Litúrgicas", 3)
        st.caption(
            "O número entre parênteses indica quantas vezes o coroinha já serviu no total e, "
            "ao lado, aparece o nível de experiência (Iniciante, Intermediário ou "
            "Experiente) e, quando cadastrada, a data de ingresso com o tempo de "
            "pastoral e os selos Novato, Veterano (3+ anos) ou Veterano Ouro "
            "(5+ anos), para facilitar a escolha da função. A lista está ordenada de "
            "quem menos serviu para quem mais serviu, para ajudar no rodízio justo. "
            "Quem tem o cargo 🕯️ Cerimoniário(a) tem prioridade máxima nas funções de "
            "liderança (Cerimoniário, Missal, Turíbulo e Portador da comunhão) e atua "
            "como mentor(a) nas Missas Solenes."
        )
        if missa_solene:
            st.caption(
                "Missa Solene: 15 funções (as 9 comuns + Turiferário, Naveteiro, 2º Librífero, "
                "Báculo, Mitra e Cerimoniário)."
            )
        if not ativos_funcoes:
            st.warning(
                "Nenhum coroinha ativo cadastrado. Cadastre ou ative coroinhas na aba "
                "'Coroinhas' para montar a escala (ou marque 'Incluir coordenadores nas funções')."
            )

        mostrar_indisponiveis = st.checkbox(
            "Mostrar indisponíveis mesmo assim",
            value=False,
            key="escala_mostrar_indisponiveis",
            help="Permite escalar também coroinhas em viagem/indisponíveis ou com "
                 "restrição de dia incompatível com a data da missa.",
        )
        if indisponiveis:
            detalhes_indisponiveis = "; ".join(
                f"{c['nome']} ({' / '.join(ei.motivos_indisponibilidade(c, data_escala))})"
                for c in indisponiveis
            )
            st.info(
                f"Para {data_escala:%d/%m/%Y}, {len(indisponiveis)} coroinha(s) "
                f"indisponível(is): {detalhes_indisponiveis}."
            )

        opcoes_visiveis = ativos_ordenados if mostrar_indisponiveis else disponiveis
        ids_opcoes = [c["id"] for c in opcoes_visiveis]
        # Ao editar uma escala salva, mantém nas opções quem já estava escalado
        # mesmo que esteja inativo, indisponível ou seja coordenador (oculto por
        # padrão): assim a edição não remove essas pessoas silenciosamente.
        ids_extras: list[int] = []
        for indice_funcao in range(len(cg.FUNCOES_MISSA_SOLENE)):
            atuais = st.session_state.get(f"escala_funcao_{indice_funcao}")
            if not isinstance(atuais, list):
                continue
            for cid_atual in atuais:
                if (
                    cid_atual in coroinha_por_id
                    and cid_atual not in ids_opcoes
                    and cid_atual not in ids_extras
                ):
                    ids_extras.append(cid_atual)
        if ids_extras:
            opcoes_visiveis = [coroinha_por_id[i] for i in ids_extras] + list(
                opcoes_visiveis
            )
            ids_opcoes = [c["id"] for c in opcoes_visiveis]
        if ativos_funcoes and not disponiveis and not mostrar_indisponiveis:
            st.warning(
                "Todos os coroinhas ativos estão indisponíveis para esta data. "
                "Marque 'Mostrar indisponíveis mesmo assim' para forçar."
            )

        funcoes_disponiveis = (
            cg.FUNCOES_MISSA_SOLENE if missa_solene else cg.FUNCOES_LITURGICAS
        )
        clicou_sugerir = st.button(
            "🪄 Sugerir Escala Automaticamente",
            key="btn_sugerir_escala",
            help="Preenche as funções com os coroinhas disponíveis que menos serviram, "
                 "sem repetir a mesma pessoa na missa. Ceruferários (Entrada / Evangelho) "
                 "recebe 4 coroinhas e Ofertório recebe 3, com prioridade para os "
                 "Iniciantes. Librífero, Turiferário e Cerimoniário recebem apenas "
                 "coroinhas Intermediário ou Experiente. Cerimoniário(a) tem prioridade "
                 "máxima nas funções de liderança e atua como mentor(a) na Missa Solene.",
            disabled=not ativos_funcoes,
        )
        if clicou_sugerir:
            sugestao = ei.sugerir_escala(
                ativos_funcoes,
                {c["id"]: total_serviu(c) for c in ativos_funcoes},
                funcoes_disponiveis,
                data_escala,
                servidas_recentes=servidas_recentes,
                funcoes_servidas=funcoes_servidas,
            )
            for indice, funcao in enumerate(funcoes_disponiveis):
                ids_sugeridos = sugestao.get(funcao) or []
                st.session_state[f"escala_funcao_{indice}"] = list(ids_sugeridos)
            if not disponiveis:
                st.warning(
                    "Não há coroinhas disponíveis para esta data; nenhuma função foi preenchida."
                )
            else:
                sem_sugestao = [
                    funcao
                    for funcao in funcoes_disponiveis
                    if not sugestao.get(funcao)
                ]
                if sem_sugestao:
                    st.info(
                        "Sugestão aplicada. Sem coroinha disponível/qualificado para: "
                        + ", ".join(sem_sugestao) + "."
                    )

        selecoes: dict[str, list[int]] = {}
        for indice, funcao in enumerate(funcoes_disponiveis):
            chave = f"escala_funcao_{indice}"
            _limpar_selecao_multiselect(chave, ids_opcoes)
            selecoes[funcao] = st.multiselect(
                funcao,
                options=ids_opcoes,
                format_func=rotulo_coroinha,
                key=chave,
                placeholder="Selecione o(s) coroinha(s)...",
                disabled=not ids_opcoes,
            )
        funcoes_escolhidas: dict[str, list[int]] = {
            funcao: list(ids) for funcao, ids in selecoes.items() if ids
        }

        nomes_por_funcao_conflito = {
            funcao: [nome_por_id.get(cid, str(cid)) for cid in ids]
            for funcao, ids in selecoes.items()
            if ids
        }
        capela_preview = str(st.session_state.get("escala_capela") or "").strip()
        id_edicao_preview = st.session_state.get("escala_editando_id")
        id_ignorar_alertas = id_edicao_preview
        if not id_edicao_preview:
            duplicada_preview = next(
                (
                    item
                    for item in escalas_salvas
                    if str(item.get("data_missa") or "")[:10]
                    == f"{data_escala:%Y-%m-%d}"
                    and str(item.get("capela") or "").strip().casefold()
                    == capela_preview.casefold()
                ),
                None,
            )
            if (
                duplicada_preview is not None
                and not st.session_state.get("escala_criar_duplicada", False)
            ):
                id_ignorar_alertas = duplicada_preview.get("id")
        alertas_agenda = eu.alertas_conflito_agenda(
            nomes_por_funcao_conflito,
            data_escala,
            escalas_salvas,
            ignorar_escala_id=id_ignorar_alertas,
        )
        for alerta_agenda in alertas_agenda:
            st.warning(f"⚠️ {alerta_agenda}")

        # Alerta amarelo: Iniciante sozinho em função complexa.
        for funcao in ei.FUNCOES_COMPLEXAS:
            ids_funcao = selecoes.get(funcao) or []
            if len(ids_funcao) != 1:
                continue
            dados = coroinha_por_id.get(ids_funcao[0]) or {}
            nivel = db._nivel_experiencia_seguro(dados.get("nivel_experiencia"))
            if nivel == ei.NIVEL_INICIANTE:
                st.warning(
                    f"⚠️ {dados.get('nome', 'Coroinha')} é Iniciante e está escalado(a) "
                    f"sozinho(a) em {funcao}, uma função complexa. Considere escalar um "
                    "coroinha Intermediário ou Experiente (ou mais de um coroinha)."
                )

        # Alerta quando o usuário força um coroinha indisponível.
        escalados_indisponiveis: list[str] = []
        for funcao, ids_funcao in selecoes.items():
            for cid in ids_funcao:
                dados = coroinha_por_id.get(cid) or {}
                motivos = ei.motivos_indisponibilidade(dados, data_escala)
                if motivos:
                    escalados_indisponiveis.append(
                        f"{dados.get('nome', f'ID {cid}')} em {funcao} "
                        f"({' / '.join(motivos)})"
                    )
        if escalados_indisponiveis:
            st.warning(
                "⚠️ Coroinha(s) indisponível(is) escalado(s) mesmo assim: "
                + "; ".join(escalados_indisponiveis) + "."
            )

    # --------------------- Personalização e pré-visualização ---------------------
    with col_arte:
        _titulo_secao("palette", "Personalizar Arte para WhatsApp", 3)

        houve_upload = False
        upload_fundo = st.file_uploader(
            "Enviar nova imagem de fundo",
            type=["png", "jpg", "jpeg", "webp"],
            key="upload_fundo",
            help="A imagem enviada fica disponível para as próximas escalas "
                 "(salva em fundos/ localmente ou no Supabase, quando configurado).",
        )
        if upload_fundo is not None:
            dados_upload = upload_fundo.getvalue()
            assinatura = (
                upload_fundo.name,
                len(dados_upload),
                hashlib.md5(dados_upload).hexdigest(),
            )
            if st.session_state.get("_upload_fundo_assinatura") != assinatura:
                try:
                    ref_enviada = _salvar_fundo_upload(upload_fundo)
                except (ValueError, db.ErroBanco) as exc:
                    st.error(str(exc))
                else:
                    st.session_state["_upload_fundo_assinatura"] = assinatura
                    st.session_state["fundo_escolhido"] = ref_enviada
                    st.session_state["_liturgia_fundo_auto"] = tempo_atual.fundo_arquivo
                    houve_upload = True

        fundos = cg.gerar_fundos_padrao(PASTA_FUNDOS)
        opcoes_fundo = [str(p) for p in fundos]
        rotulos_fundo = {str(p): _nome_fundo(str(p)) for p in fundos}
        try:
            fundos_nuvem = db.listar_fotos_cloud("fundo")
        except db.ErroBanco as exc:
            fundos_nuvem = []
            st.warning(f"Não foi possível carregar os fundos do Supabase: {exc}")
        for item in fundos_nuvem:
            if item["ref"] not in rotulos_fundo:
                opcoes_fundo.append(item["ref"])
                rotulos_fundo[item["ref"]] = f"☁️ {item['nome']}"
        if opcoes_fundo:
            fundo_sugerido = _aplicar_sugestao_fundo_liturgico(
                opcoes_fundo, tempo_atual, houve_upload
            )
            caminho_fundo = st.selectbox(
                "Imagem de fundo", options=opcoes_fundo,
                format_func=lambda ref: rotulos_fundo.get(ref, ref),
                key="fundo_escolhido",
            )
            if fundo_sugerido:
                if caminho_fundo == fundo_sugerido:
                    st.caption(
                        f"🎨 Fundo sugerido pelo Tempo Litúrgico "
                        f"({tempo_atual.nome} — {tempo_atual.cor})."
                    )
                else:
                    st.caption(
                        f"💡 Sugestão para {tempo_atual.nome} ({tempo_atual.cor}): "
                        f"{rotulos_fundo.get(fundo_sugerido, fundo_sugerido)}."
                    )
        else:
            caminho_fundo = None
            st.info("Nenhuma imagem disponível em fundos/. Envie uma imagem de fundo acima.")

        c_pelicula, c_fonte = st.columns(2)
        with c_pelicula:
            opacidade = st.slider(
                "Contraste / película do fundo",
                min_value=0.0, max_value=1.0, value=0.45, step=0.05,
                format="%.2f", key="arte_pelicula",
                help="0 = fundo original; 1 = fundo totalmente coberto pela película. "
                     "Valores maiores aumentam o contraste do texto.",
            )
        with c_fonte:
            tamanho_fonte = st.slider(
                "Tamanho da fonte", min_value=24, max_value=64, value=38, step=2,
                key="arte_fonte",
            )
        cor_rotulo = st.radio(
            "Cor do texto", options=list(CORES_TEXTO_ARTE.keys()),
            horizontal=True, key="arte_cor",
        )
        cor_texto = CORES_TEXTO_ARTE[cor_rotulo]

        dia_semana = str(st.session_state.get("escala_dia_semana") or "").strip() or _dia_semana_pt(data_escala)
        capela = str(st.session_state.get("escala_capela") or "").strip()
        responsaveis_valor = st.session_state.get("escala_responsaveis")
        if isinstance(responsaveis_valor, (list, tuple)):
            responsaveis = " / ".join(
                str(nome).strip() for nome in responsaveis_valor if str(nome).strip()
            )
        else:
            responsaveis = str(responsaveis_valor or "").strip()
        # A pré-visualização, a arte e a mensagem do WhatsApp usam os NOMES dos
        # coroinhas (os widgets trabalham com ids; o banco resolve os ids ao salvar).
        funcoes_para_exibicao: dict[str, list[str]] = {
            funcao: [nome_por_id.get(cid, str(cid)) for cid in ids]
            for funcao, ids in funcoes_escolhidas.items()
        }
        dados_escala: dict[str, Any] = {
            "data_missa": data_escala,
            "dia_semana": dia_semana,
            "capela": capela,
            "responsaveis": responsaveis,
            "funcoes": funcoes_para_exibicao,
            "missa_solene": missa_solene,
            "horario": horario_valor,
            "observacoes": observacoes_valor,
            "tipo_celebracao": (
                "Missa Solene" if missa_solene else "Missa Comum"
            ),
        }

        imagem = None
        png_bytes: bytes | None = None
        fundo_para_card: Any = caminho_fundo
        if caminho_fundo and db.eh_foto_cloud(caminho_fundo):
            dados_fundo = _carregar_fundo_cloud(caminho_fundo)
            if dados_fundo:
                try:
                    with Image.open(io.BytesIO(dados_fundo)) as img_fundo:
                        fundo_para_card = ImageOps.exif_transpose(img_fundo).convert("RGB")
                except Exception:
                    fundo_para_card = None
                    st.warning(
                        "Não foi possível ler a imagem de fundo escolhida; usando o fundo padrão."
                    )
            else:
                fundo_para_card = None
                st.warning(
                    "Não foi possível carregar a imagem de fundo do Supabase; usando o fundo padrão."
                )
        try:
            imagem, png_bytes = cg.gerar_imagem_escala(
                dados_escala, fundo_para_card,
                opacidade_pelicula=opacidade, cor_texto=cor_texto, tamanho_fonte=tamanho_fonte,
            )
        except Exception as exc:
            st.error(f"Não foi possível gerar a pré-visualização: {exc}")

        if imagem is not None:
            st.image(imagem, caption="Pré-visualização da arte (1080 × 1080)", width="stretch")

        id_editando_bruto = st.session_state.get("escala_editando_id")
        try:
            id_editando = (
                int(id_editando_bruto) if id_editando_bruto else None
            )
        except (TypeError, ValueError):
            id_editando = None
        escalas_mesma_data_capela = [
            item
            for item in escalas_salvas
            if str(item.get("data_missa") or "")[:10]
            == f"{data_escala:%Y-%m-%d}"
            and str(item.get("capela") or "").strip().casefold()
            == capela.strip().casefold()
        ]
        conflito_edicao = False
        criar_nova_mesmo = False
        id_alvo = id_editando
        if id_editando is not None:
            conflito = next(
                (
                    item
                    for item in escalas_mesma_data_capela
                    if int(item["id"]) != id_editando
                ),
                None,
            )
            if conflito is not None:
                conflito_edicao = True
                st.error(
                    f"⚠️ Já existe OUTRA escala salva (ID {conflito['id']}) para "
                    f"{data_escala:%d/%m/%Y} em {capela or 'capela'}. Para não "
                    "duplicar, altere a data/capela ou carregue essa escala para "
                    "editar."
                )
            rotulo_salvar = "🔄 Atualizar Escala Salva"
        else:
            escala_duplicada = (
                escalas_mesma_data_capela[0] if escalas_mesma_data_capela else None
            )
            if escala_duplicada is not None:
                st.warning(
                    f"⚠️ Já existe uma escala salva para {data_escala:%d/%m/%Y} em "
                    f"{capela or 'capela'} (ID {escala_duplicada['id']}). O botão de "
                    "salvar vai ATUALIZAR a escala existente em vez de criar outra."
                )
                criar_nova_mesmo = st.checkbox(
                    "Criar uma nova escala mesmo assim",
                    key="escala_criar_duplicada",
                )
                if not criar_nova_mesmo:
                    id_alvo = int(escala_duplicada["id"])
            if id_alvo is not None:
                rotulo_salvar = "🔄 Atualizar Escala Salva"
            elif criar_nova_mesmo:
                rotulo_salvar = "Salvar como Nova Escala"
            else:
                rotulo_salvar = "Salvar Escala no Banco"

        ics_bytes: bytes | None = None
        try:
            ics_bytes = eu.gerar_ics_escala(dados_escala)
        except ValueError:
            ics_bytes = None

        col_salvar, col_baixar, col_ics = st.columns([1.15, 1.2, 1.15])
        with col_salvar:
            salvar = st.button(
                rotulo_salvar, type="primary", width="stretch",
                key="btn_salvar_escala",
                disabled=imagem is None or conflito_edicao,
            )
        with col_baixar:
            nome_arquivo = f"escala_{data_escala:%Y-%m-%d}_{_slug(capela) or 'missa'}.png"
            st.download_button(
                "Baixar Imagem PNG para WhatsApp",
                data=png_bytes or b"",
                file_name=nome_arquivo,
                mime="image/png",
                width="stretch",
                key="btn_baixar_card",
                disabled=png_bytes is None,
            )
        with col_ics:
            st.download_button(
                "📅 Baixar Lembrete (.ics)",
                data=ics_bytes or b"",
                file_name=eu.nome_arquivo_ics_escala(data_escala, capela),
                mime="text/calendar",
                width="stretch",
                key="btn_baixar_ics_escala",
                disabled=ics_bytes is None,
                help="Abre no Google Agenda / Apple Calendário com lembrete "
                     "automático (1 hora antes, ou véspera para missas sem horário).",
            )

        if salvar:
            if conflito_edicao:
                st.error(
                    "Já existe outra escala salva para esta data e capela. "
                    "Altere a data/capela ou carregue a escala existente para editar."
                )
            elif not funcoes_escolhidas:
                st.error("Selecione pelo menos um coroinha em alguma função antes de salvar a escala.")
            elif not capela:
                st.error("Informe o nome da capela antes de salvar.")
            else:
                horario_salvar = ""
                horario_ok = True
                try:
                    horario_salvar = eu.normalizar_horario(
                        horario_bruto, estrito=True
                    )
                except ValueError as exc:
                    horario_ok = False
                    st.error(str(exc))
                if horario_ok:
                    tipo_celebracao_salvar = (
                        "Missa Solene" if missa_solene else "Missa Comum"
                    )

                    def _canon_funcoes(mapa: Any) -> dict[str, list[int]]:
                        if not isinstance(mapa, dict):
                            return {}
                        canon: dict[str, list[int]] = {}
                        for nome_f, ids_f in mapa.items():
                            if not ids_f:
                                continue
                            canon[str(nome_f)] = sorted(
                                int(item) for item in ids_f
                            )
                        return canon

                    try:
                        if id_alvo is not None and not criar_nova_mesmo:
                            funcoes_carregadas = st.session_state.get(
                                "_escala_funcoes_carregadas"
                            )
                            # Só refaz participações/chamada quando as funções
                            # realmente mudaram; editar horário/observações
                            # preserva faltas e substituições já lançadas.
                            if isinstance(funcoes_carregadas, dict) and funcoes_carregadas:
                                funcoes_mudaram = _canon_funcoes(
                                    funcoes_escolhidas
                                ) != _canon_funcoes(funcoes_carregadas)
                            else:
                                funcoes_mudaram = True
                            atualizada = db.atualizar_escala(
                                id_alvo,
                                data_missa=data_escala,
                                dia_semana=dia_semana,
                                capela=capela,
                                responsaveis=responsaveis,
                                funcoes=(
                                    funcoes_escolhidas if funcoes_mudaram else None
                                ),
                                horario=horario_salvar,
                                observacoes=observacoes_valor,
                                tipo_celebracao=tipo_celebracao_salvar,
                            )
                            if atualizada:
                                st.session_state["escala_editando_id"] = id_alvo
                                st.session_state["_escala_funcoes_carregadas"] = (
                                    _canon_funcoes(funcoes_escolhidas)
                                )
                                st.session_state["escala_nomes_nao_encontrados"] = []
                                detalhe_participacoes = (
                                    "As participações foram refeitas e a chamada "
                                    "voltou para pendente."
                                    if funcoes_mudaram
                                    else "As participações e a chamada foram preservadas."
                                )
                                st.success(
                                    f"Escala atualizada com sucesso! (ID {id_alvo}) "
                                    + detalhe_participacoes
                                )
                            else:
                                st.error(
                                    "A escala que estava sendo editada não foi "
                                    "encontrada no banco. Tente recarregá-la."
                                )
                        else:
                            escala_id = db.salvar_escala(
                                data_missa=data_escala,
                                dia_semana=dia_semana,
                                capela=capela,
                                responsaveis=responsaveis,
                                funcoes=funcoes_escolhidas,
                                horario=horario_salvar,
                                observacoes=observacoes_valor,
                                tipo_celebracao=tipo_celebracao_salvar,
                            )
                            st.session_state["escala_editando_id"] = escala_id
                            st.session_state["_escala_funcoes_carregadas"] = (
                                _canon_funcoes(funcoes_escolhidas)
                            )
                            st.session_state["escala_nomes_nao_encontrados"] = []
                            st.success(
                                f"Escala salva com sucesso! (ID {escala_id}) Ela já aparece na aba "
                                "'Chamada & Reuniões' e entra no ranking após a chamada."
                            )
                    except (ValueError, db.ErroBanco) as exc:
                        st.error(f"Não foi possível salvar a escala: {exc}")

        texto_whatsapp_escala = _montar_texto_whatsapp(dados_escala)
        st.text_area(
            "Mensagem pronta para o WhatsApp (copie e cole)",
            value=texto_whatsapp_escala,
            height=330,
            help="Selecione o texto e copie (Ctrl+C) para colar no grupo do WhatsApp.",
        )
        _botao_copiar_texto(texto_whatsapp_escala, "escala_unica")

    participacoes_vestes_escala = [
        {
            "coroinha_id": cid,
            "nome": nome_por_id.get(cid, str(cid)),
            "funcao": cg.nome_funcao_exibicao(funcao),
        }
        for funcao, ids in funcoes_escolhidas.items()
        for cid in ids
        if cid in coroinha_por_id
    ]
    _render_vestes_necessarias_escala(
        participacoes_vestes_escala,
        coroinha_por_id,
        {
            "data_missa": data_escala,
            "dia_semana": dia_semana,
            "capela": capela,
            "horario": horario_valor,
            "tipo_celebracao": (
                "Missa Solene" if missa_solene else "Missa Comum"
            ),
        },
        contexto="escala_unica",
    )
    itens_aviso_escala = [
        {"coroinha": coroinha_por_id[cid], "funcao": cg.nome_funcao_exibicao(funcao)}
        for funcao, ids in funcoes_escolhidas.items()
        for cid in ids
        if cid in coroinha_por_id
    ]
    _render_aviso_pais_individual(
        itens_aviso_escala,
        capela=capela,
        data_missa=data_escala,
        dia_semana=dia_semana,
        contexto="escala",
        horario=horario_valor,
        observacoes=observacoes_valor,
    )


def _df_excecoes_mes_vazio() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Data": pd.Series(dtype="str"),
            "Situação": pd.Series(dtype="str"),
            "Horário": pd.Series(dtype="str"),
            "Observações": pd.Series(dtype="str"),
        }
    )


def _render_escala_mes_inteiro() -> None:
    """Gera a escala de todas as missas do mês, com tabela editável e PDF."""
    hoje = date.today()
    st.session_state.setdefault("mensal_mes", hoje.month)
    st.session_state.setdefault("mensal_ano", hoje.year)
    st.session_state.setdefault("mensal_dias", ["Domingo"])
    st.session_state.setdefault("mensal_capela", CAPELA_PADRAO)
    st.session_state.setdefault("mensal_horario", "")
    st.session_state.setdefault("_mensal_versao", 0)
    st.session_state.setdefault("_mensal_excecoes_df", _df_excecoes_mes_vazio())

    _titulo_secao("calendar2-week", "Escala do Mês Inteiro", 3)
    st.caption(
        "Escolha o mês, os dias das missas e a capela. O app encontra todas as "
        "datas do mês e distribui as 9 funções respeitando restrições de dia, "
        "férias/indisponibilidade, nível de experiência (Iniciante não fica "
        "no Librífero nem em funções complexas) e o rodízio para não repetir em fins de semana "
        "consecutivos. Depois é só ajustar a tabela, salvar tudo de uma vez e "
        "baixar o PDF para o mural ou o grupo do WhatsApp."
    )

    col_mes, col_ano, col_capela = st.columns([1.3, 0.9, 2.3])
    with col_mes:
        st.selectbox(
            "Mês",
            options=list(range(1, 13)),
            format_func=lambda m: em.MESES[int(m) - 1].capitalize(),
            key="mensal_mes",
        )
    with col_ano:
        st.number_input(
            "Ano", min_value=2000, max_value=2100, step=1, format="%d",
            key="mensal_ano",
        )
    with col_capela:
        st.text_input("Capela", key="mensal_capela")
    st.multiselect(
        "Dias da Semana das Missas",
        options=list(cg.DIAS_SEMANA),
        key="mensal_dias",
        placeholder="Escolha os dias das missas...",
        help="Ex.: selecione apenas 'Domingo' para todas as missas dominicais, "
             "ou 'Sábado' e 'Domingo' para o fim de semana completo.",
    )
    st.text_input(
        "Horário padrão das missas (opcional)",
        key="mensal_horario",
        placeholder="Ex.: 10:00",
        help="Aplicado a todas as celebrações do mês; pode ser diferente em "
             "datas específicas usando as exceções abaixo.",
    )
    referencia_excecoes = (
        int(st.session_state.get("mensal_ano") or hoje.year),
        int(st.session_state.get("mensal_mes") or hoje.month),
    )
    referencia_anterior = st.session_state.get("_mensal_excecoes_ref")
    if (
        referencia_anterior is not None
        and referencia_anterior != referencia_excecoes
    ):
        st.session_state["_mensal_excecoes_df"] = _df_excecoes_mes_vazio()
    st.session_state["_mensal_excecoes_ref"] = referencia_excecoes
    with st.expander("🗓️ Exceções do mês (Missa Solene, sem missa, horários e celebrações extras)", expanded=False):
        st.caption(
            "Adicione linhas para datas específicas: informe a data no formato "
            "DD/MM, escolha a situação (Missa Comum, Missa Solene com 15 funções, "
            "Sem missa ou Celebração extra), e opcionalmente horário e observações. "
            "Datas de celebração extra entram mesmo que não estejam nos dias escolhidos."
        )
        df_excecoes = st.data_editor(
            st.session_state.get("_mensal_excecoes_df"),
            column_config={
                "Data": st.column_config.TextColumn(
                    "Data", width="small", help="Formato DD/MM (ex.: 12/10)."
                ),
                "Situação": st.column_config.SelectboxColumn(
                    "Situação",
                    options=list(eu.ROTULOS_EXCECAO.values()),
                    width="medium",
                ),
                "Horário": st.column_config.TextColumn(
                    "Horário", width="small", help="HH:MM (ex.: 19:30)."
                ),
                "Observações": st.column_config.TextColumn(
                    "Observações", width="large"
                ),
            },
            num_rows="dynamic",
            hide_index=True,
            width="stretch",
            key=(
                f"editor_excecoes_mensal_{referencia_excecoes[0]}_"
                f"{referencia_excecoes[1]}"
            ),
        )
    if isinstance(df_excecoes, pd.DataFrame):
        st.session_state["_mensal_excecoes_df"] = df_excecoes

    try:
        todos_coroinhas = db.listar_coroinhas()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar os coroinhas: {exc}")
        return
    incluir_coordenadores_mensal = st.checkbox(
        "Incluir coordenadores nas funções",
        value=False,
        key="mensal_incluir_coordenadores",
        help="Por padrão os coordenadores ficam apenas como responsáveis da "
             "equipe e não entram no sorteio automático das funções. Marque "
             "para incluí-los também nas funções litúrgicas.",
    )
    coroinhas_elegiveis = [
        c
        for c in todos_coroinhas
        if incluir_coordenadores_mensal or not db.eh_coordenador(c)
    ]
    ativos = [c for c in coroinhas_elegiveis if bool(c.get("ativo", 1))]
    if not ativos:
        st.warning(
            "Nenhum coroinha ativo cadastrado. Cadastre ou ative coroinhas na aba "
            "'Coroinhas' para gerar a escala do mês (ou marque 'Incluir coordenadores nas funções')."
        )

    if st.button(
        "🪄 Gerar Escala de Todo o Mês",
        type="primary",
        key="btn_gerar_escala_mensal",
        disabled=not ativos,
        help="Lista todas as datas do mês nos dias escolhidos e preenche as 9 "
             "funções de cada missa com rodízio justo (Ceruferários com 4 coroinhas e "
             "Ofertório com 3, com prioridade para os Iniciantes). Cerimoniário(a) "
             "tem prioridade máxima nas funções de liderança.",
    ):
        dias_escolhidos = list(st.session_state.get("mensal_dias") or [])
        capela_informada = str(st.session_state.get("mensal_capela") or "").strip()
        if not dias_escolhidos:
            st.error("Escolha pelo menos um dia da semana para as missas.")
        elif not capela_informada:
            st.error("Informe o nome da capela antes de gerar a escala.")
        else:
            try:
                ano_alvo = int(st.session_state["mensal_ano"])
                mes_alvo = int(st.session_state["mensal_mes"])
                horario_padrao_bruto = str(
                    st.session_state.get("mensal_horario") or ""
                ).strip()
                horario_padrao = eu.normalizar_horario(
                    horario_padrao_bruto, estrito=True
                )
                registros_excecoes = (
                    df_excecoes.to_dict("records")
                    if isinstance(df_excecoes, pd.DataFrame)
                    else []
                )
                excecoes_normalizadas = eu.normalizar_excecoes_mes(
                    registros_excecoes, ano_alvo, mes_alvo
                )
                ranking = db.obter_ranking_performance()
                ranking_serviu = {
                    int(item["coroinha_id"]): int(item.get("serviu") or 0)
                    for item in ranking
                }
                participacoes_recentes = db.listar_participacoes()
                resumo_historico = eu.resumir_historico_recente(
                    participacoes_recentes, date.today(), dias=60
                )
                servidas_recentes = {
                    cid: info["recentes"]
                    for cid, info in resumo_historico.items()
                }
                funcoes_servidas = {
                    cid: info["por_funcao"]
                    for cid, info in resumo_historico.items()
                }
                resultado = em.gerar_escala_mensal(
                    coroinhas_elegiveis,
                    ranking_serviu,
                    ano_alvo,
                    mes_alvo,
                    dias_escolhidos,
                    excecoes=excecoes_normalizadas,
                    horario_padrao=horario_padrao,
                    funcoes_solene=cg.FUNCOES_MISSA_SOLENE,
                    servidas_recentes=servidas_recentes,
                    funcoes_servidas=funcoes_servidas,
                )
            except (ValueError, db.ErroBanco) as exc:
                st.error(f"Não foi possível gerar a escala mensal: {exc}")
            else:
                st.session_state["_mensal_resultado"] = {
                    "ano": int(resultado["ano"]),
                    "mes": int(resultado["mes"]),
                    "capela": capela_informada,
                    "funcoes": list(resultado["funcoes"]),
                    "linhas": [
                        {
                            "data": linha["data"],
                            "dia_semana": linha["dia_semana"],
                            "horario": linha.get("horario") or "",
                            "observacoes": linha.get("observacoes") or "",
                            "tipo_celebracao": linha.get("tipo_celebracao") or "",
                            "funcoes": dict(linha["funcoes"]),
                        }
                        for linha in resultado["linhas"]
                    ],
                    "avisos": list(resultado["avisos"]),
                }
                st.session_state["_mensal_versao"] = (
                    int(st.session_state.get("_mensal_versao", 0)) + 1
                )

    resultado_salvo = st.session_state.get("_mensal_resultado")
    if not isinstance(resultado_salvo, dict) or not resultado_salvo.get("linhas"):
        st.info(
            "Escolha o mês, os dias das missas e a capela e clique em "
            "'🪄 Gerar Escala de Todo o Mês' para montar a tabela."
        )
        return

    funcoes = [str(f) for f in resultado_salvo.get("funcoes") or em.FUNCOES_MENSAIS]
    linhas_geradas = list(resultado_salvo.get("linhas") or [])
    ano_gerado = int(resultado_salvo.get("ano") or hoje.year)
    mes_gerado = int(resultado_salvo.get("mes") or hoje.month)
    capela_gerada = str(resultado_salvo.get("capela") or CAPELA_PADRAO).strip()
    avisos_geracao = list(resultado_salvo.get("avisos") or [])

    st.caption(
        f"**Escala gerada:** {len(linhas_geradas)} celebração(ões) em "
        f"{em.MESES[mes_gerado - 1].capitalize()} de {ano_gerado} • "
        f"{capela_gerada} • {len(funcoes)} funções por missa."
    )
    if avisos_geracao:
        with st.expander(
            f"⚠️ Avisos da geração automática ({len(avisos_geracao)})",
            expanded=len(avisos_geracao) <= 6,
        ):
            for aviso in avisos_geracao:
                st.markdown(f"- {aviso}")

    vazio = em.PLACEHOLDER_VAZIO
    nomes_ativos = sorted(
        {
            str(c.get("nome") or "").strip()
            for c in ativos
            if str(c.get("nome") or "").strip()
        },
        key=str.casefold,
    )
    dados_tabela: list[dict[str, str]] = []
    for linha in linhas_geradas:
        registro = {
            "Data": _data_br_curta(linha.get("data")),
            "Dia": str(linha.get("dia_semana") or ""),
            "Horário": eu.normalizar_horario(
                linha.get("horario"), estrito=False
            ),
            "Observações": str(linha.get("observacoes") or "").strip(),
        }
        funcoes_linha = linha.get("funcoes") or {}
        for funcao in funcoes:
            valor = str(funcoes_linha.get(funcao) or "").strip()
            registro[funcao] = valor if valor else vazio
        dados_tabela.append(registro)
    df_tabela = pd.DataFrame(
        dados_tabela,
        columns=["Data", "Dia", "Horário", "Observações", *funcoes],
    )

    config_colunas: dict[str, Any] = {
        "Data": st.column_config.TextColumn("Data", width="small"),
        "Dia": st.column_config.TextColumn("Dia", width="small"),
        "Horário": st.column_config.TextColumn(
            "Horário", width="small", help="Formato HH:MM (ex.: 19:30)."
        ),
        "Observações": st.column_config.TextColumn(
            "Observações", width="medium"
        ),
    }
    opcoes_celula = [vazio, *nomes_ativos]
    for funcao in funcoes:
        if ei.vagas_para_funcao(funcao) > 1:
            config_colunas[funcao] = st.column_config.TextColumn(
                funcao,
                width="medium",
                help="Separe os coroinhas por ' / ' (ex.: Ana / Bia / Caio / Duda) "
                     "ou use '—' para deixar a função vazia.",
            )
        else:
            config_colunas[funcao] = st.column_config.SelectboxColumn(
                funcao,
                options=opcoes_celula,
                width="medium",
                help="Escolha o coroinha ou '—' para deixar a função vazia.",
            )

    st.caption(
        "✏️ **Ajustes manuais:** clique em qualquer célula das funções para "
        "trocar o coroinha ou escolher '—' para deixar vazio. Em Ceruferários e "
        "Ofertório, separe vários nomes com ' / '. As alterações valem para o "
        "salvamento e para o PDF."
    )
    editado = st.data_editor(
        df_tabela,
        column_config=config_colunas,
        disabled=["Data", "Dia"],
        hide_index=True,
        num_rows="fixed",
        width="stretch",
        key=f"editor_escala_mensal_{int(st.session_state.get('_mensal_versao', 0))}",
    )

    registros: list[dict[str, Any]] = []
    horarios_invalidos: list[str] = []
    for indice, linha in enumerate(linhas_geradas):
        funcoes_editadas: dict[str, str] = {}
        for funcao in funcoes:
            if indice < len(editado):
                valor = editado.at[indice, funcao]
            else:
                valor = ""
            if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
                valor = ""
            valor = str(valor).strip()
            if valor == vazio or valor == "-":
                valor = ""
            funcoes_editadas[funcao] = valor
        horario_linha = ""
        obs_linha = ""
        if indice < len(editado):
            horario_celula = editado.at[indice, "Horário"]
            if horario_celula is not None and (
                isinstance(horario_celula, str) or not pd.isna(horario_celula)
            ):
                bruto_horario = str(horario_celula).strip()
                if bruto_horario and bruto_horario != vazio:
                    horario_linha = eu.normalizar_horario(
                        bruto_horario, estrito=False
                    )
                    if not horario_linha:
                        horarios_invalidos.append(
                            f"{_data_br_curta(linha.get('data'))}: {bruto_horario}"
                        )
            if horario_linha == vazio:
                horario_linha = ""
            obs_celula = editado.at[indice, "Observações"]
            if obs_celula is not None and (
                isinstance(obs_celula, str) or not pd.isna(obs_celula)
            ):
                obs_linha = " ".join(str(obs_celula).split())
            if obs_linha == vazio:
                obs_linha = ""
        registros.append(
            {
                "data": linha.get("data"),
                "dia_semana": linha.get("dia_semana") or "",
                "horario": horario_linha,
                "observacoes": obs_linha,
                "tipo_celebracao": str(
                    linha.get("tipo_celebracao") or ""
                ),
                "funcoes": funcoes_editadas,
            }
        )

    for horario_invalido in horarios_invalidos:
        st.warning(
            "⚠️ Horário inválido ignorado (use HH:MM, ex.: 19:30): "
            + horario_invalido
        )

    alertas = em.validar_escala_mensal(todos_coroinhas, registros)
    for alerta in alertas[:15]:
        st.warning(f"⚠️ {alerta}")
    if len(alertas) > 15:
        st.caption(f"... e mais {len(alertas) - 15} alerta(s) de revisão.")

    tema_pdf = _tema_atual()
    pdf_bytes: bytes | None = None
    erro_pdf: str | None = None
    try:
        pdf_bytes = em.gerar_pdf_mensal(
            registros,
            ano=ano_gerado,
            mes=mes_gerado,
            capela=capela_gerada,
            funcoes=funcoes,
            cor_principal=tema_pdf["cor_principal"],
            cor_escura=tema_pdf["cor_escura"],
            cor_destaque=tema_pdf["cor_destaque"],
            cor_fundo=tema_pdf["fundo_app"],
            cor_clara=tema_pdf["subtitulo_cor"],
        )
    except Exception as exc:
        erro_pdf = str(exc)

    texto_mensal_whatsapp = _montar_texto_whatsapp_mensal(
        registros,
        mes=mes_gerado,
        ano=ano_gerado,
        capela=capela_gerada,
    )
    ics_mensal_bytes: bytes | None = None
    try:
        ics_mensal_bytes = eu.gerar_ics_mensal(
            [
                {
                    **registro,
                    "data_missa": registro.get("data"),
                    "capela": capela_gerada,
                }
                for registro in registros
            ],
            nome_calendario=(
                f"Escala {em.MESES[mes_gerado - 1].capitalize()} "
                f"{ano_gerado} - {capela_gerada}"
            ),
        )
    except ValueError:
        ics_mensal_bytes = None

    col_salvar, col_pdf, col_ics = st.columns([1.2, 1.2, 1.1])
    with col_salvar:
        clicou_salvar = st.button(
            "💾 Salvar Todas as Escalas do Mês no Banco",
            type="primary",
            width="stretch",
            key="btn_salvar_escala_mensal",
            help="Salva cada missa do mês como uma escala no banco, para "
                 "aparecerem na aba 'Chamada & Reuniões'.",
        )
    with col_pdf:
        st.download_button(
            "📄 Baixar Tabela Mensal em PDF (Mural / WhatsApp)",
            data=pdf_bytes or b"",
            file_name=em.nome_arquivo_pdf_mensal(
                ano_gerado, mes_gerado, capela_gerada
            ),
            mime="application/pdf",
            width="stretch",
            key="btn_baixar_pdf_mensal",
            disabled=pdf_bytes is None,
        )
        if erro_pdf:
            st.error(f"Não foi possível gerar o PDF mensal: {erro_pdf}")
    with col_ics:
        st.download_button(
            "📅 Baixar Escala do Mês (.ics)",
            data=ics_mensal_bytes or b"",
            file_name=eu.nome_arquivo_ics_mensal(
                ano_gerado, mes_gerado, capela_gerada
            ),
            mime="text/calendar",
            width="stretch",
            key="btn_baixar_ics_mensal",
            disabled=ics_mensal_bytes is None,
            help="Importa todas as missas do mês no Google Agenda / Apple "
                 "Calendário com lembretes automáticos.",
        )

    st.text_area(
        "Mensagem do mês pronta para o WhatsApp (copie e cole)",
        value=texto_mensal_whatsapp,
        height=300,
        help="Resumo de todas as celebrações do mês com horários e observações.",
    )
    _botao_copiar_texto(texto_mensal_whatsapp, "escala_mensal")

    if clicou_salvar:
        registros_para_salvar = [
            registro
            for registro in registros
            if any(registro["funcoes"].values())
        ]
        if not registros_para_salvar:
            st.error("Não há nenhuma função preenchida para salvar.")
        else:
            nomes_validos = {
                str(c.get("nome") or "").strip().casefold()
                for c in todos_coroinhas
                if str(c.get("nome") or "").strip()
            }
            nomes_invalidos = sorted(
                {
                    nome
                    for registro in registros_para_salvar
                    for valor in registro["funcoes"].values()
                    for nome in em.dividir_nomes_celula(valor)
                    if nome and nome.casefold() not in nomes_validos
                },
                key=str.casefold,
            )
            if nomes_invalidos:
                st.error(
                    "Coroinha(s) não encontrado(s) no cadastro: "
                    + ", ".join(nomes_invalidos)
                    + ". Corrija a tabela antes de salvar."
                )
            else:
                primeiro_dia = date(ano_gerado, mes_gerado, 1)
                ultimo_dia = em.ultimo_dia_do_mes(ano_gerado, mes_gerado)
                try:
                    existentes = db.listar_escalas(
                        capela=capela_gerada,
                        data_inicio=primeiro_dia,
                        data_fim=ultimo_dia,
                    )
                except db.ErroBanco as exc:
                    st.error(
                        f"Não foi possível verificar as escalas já salvas: {exc}"
                    )
                else:
                    chaves_existentes = {
                        (
                            str(item.get("data_missa") or "")[:10],
                            str(item.get("capela") or "").strip().casefold(),
                        )
                        for item in existentes
                    }
                    salvas: list[str] = []
                    ignoradas: list[str] = []
                    falhas: list[str] = []
                    for registro in registros_para_salvar:
                        data_missa = registro["data"]
                        if not isinstance(data_missa, date):
                            data_convertida = em.parse_data(data_missa)
                            if data_convertida is None:
                                falhas.append(f"{data_missa}: data inválida")
                                continue
                            data_missa = data_convertida
                        chave = (
                            data_missa.isoformat(),
                            capela_gerada.casefold(),
                        )
                        if chave in chaves_existentes:
                            ignoradas.append(f"{data_missa:%d/%m}")
                            continue
                        funcoes_validas: dict[str, Any] = {}
                        for funcao, valor_celula in registro["funcoes"].items():
                            nomes_funcao = em.dividir_nomes_celula(valor_celula)
                            if not nomes_funcao:
                                continue
                            funcoes_validas[funcao] = (
                                nomes_funcao
                                if len(nomes_funcao) > 1
                                else nomes_funcao[0]
                            )
                        try:
                            db.salvar_escala(
                                data_missa=data_missa,
                                dia_semana=registro["dia_semana"],
                                capela=capela_gerada,
                                responsaveis="",
                                funcoes=funcoes_validas,
                                horario=registro.get("horario") or "",
                                observacoes=registro.get("observacoes") or "",
                                tipo_celebracao=registro.get("tipo_celebracao")
                                or None,
                            )
                        except (ValueError, db.ErroBanco) as exc:
                            falhas.append(f"{data_missa:%d/%m}: {exc}")
                        else:
                            salvas.append(f"{data_missa:%d/%m}")
                            chaves_existentes.add(chave)
                    if salvas:
                        st.success(
                            f"{len(salvas)} escala(s) salva(s) com sucesso no banco "
                            f"({', '.join(salvas)}). Elas já aparecem na aba "
                            "'Chamada & Reuniões' e entram no ranking após a chamada."
                        )
                    if ignoradas:
                        st.info(
                            "Já existiam escalas salvas para esta capela nestas datas "
                            "(ignoradas para evitar duplicidade): "
                            + ", ".join(ignoradas) + "."
                        )
                    if falhas:
                        st.error(
                            "Não foi possível salvar: " + "; ".join(falhas)
                        )

    _titulo_secao("whatsapp", "Aviso Mensal por Coroinha (WhatsApp)", 4)
    grupos_mensais = [
        grupo
        for grupo in eu.agrupar_ocorrencias_por_coroinha(
            registros, todos_coroinhas, capela=capela_gerada
        )
        if grupo.get("ocorrencias")
    ]
    if not grupos_mensais:
        st.info(
            "Preencha as funções na tabela para gerar os avisos consolidados "
            "por coroinha."
        )
    else:
        st.caption(
            "Cada pessoa recebe uma única mensagem com todas as datas e funções "
            "do mês. Use o botão do WhatsApp para abrir a conversa com os pais."
        )
        col_m_opt1, col_m_opt2 = st.columns(2)
        with col_m_opt1:
            incluir_portal_mensal = st.checkbox(
                "📖 Incluir link do Portal Público / Álbum na mensagem",
                value=True,
                key="mensal_incluir_portal_aviso",
            )
        with col_m_opt2:
            gerar_cards_mensal = st.checkbox(
                "🖼️ Preparar cards individuais (PNG) do mês",
                value=False,
                key="mensal_cards_aviso",
                help="Gera um card para cada data em que o coroinha serve no mês.",
            )
        tokens_mensais: dict[int, str] = {}
        if incluir_portal_mensal:
            try:
                for grupo in grupos_mensais:
                    cid_token = int(grupo["coroinha"].get("id") or 0)
                    if cid_token and cid_token not in tokens_mensais:
                        tokens_mensais[cid_token] = (
                            _garantir_token_portal_cache(cid_token)
                        )
            except (ValueError, db.ErroBanco) as exc:
                st.caption(
                    "⚠️ Não foi possível gerar os links do Portal Público "
                    f"agora: {exc}"
                )
                tokens_mensais = {}
        for indice, grupo in enumerate(grupos_mensais):
            coroinha = grupo["coroinha"]
            cid = int(coroinha.get("id") or 0)
            nome = str(coroinha.get("nome") or "—")
            ocorrencias = list(grupo.get("ocorrencias") or [])
            responsavel = wu.nome_responsavel(coroinha)
            link_portal = None
            if incluir_portal_mensal and cid in tokens_mensais:
                link_portal = _url_portal_publico_album(tokens_mensais[cid])
            mensagem_mensal = wu.mensagem_escala_mensal_coroinha(
                responsavel,
                nome,
                capela_gerada,
                ocorrencias,
                link_portal=link_portal,
            )
            url_mensal = wu.url_whatsapp(
                coroinha.get("telefone_pais"), mensagem_mensal
            )
            with st.container(border=True):
                col_nome, col_datas, col_acao = st.columns(
                    [1.7, 3.0, 1.6],
                    vertical_alignment="center",
                    gap="medium",
                )
                with col_nome:
                    st.markdown(
                        f"**{html.escape(nome)}**<br>"
                        f"<span style='font-size:.9rem;opacity:.85'>"
                        f"{html.escape(wu.descricao_pais(coroinha))}</span>",
                        unsafe_allow_html=True,
                    )
                with col_datas:
                    linhas_resumo: list[str] = []
                    for ocorrencia in ocorrencias:
                        data_oc = ocorrencia.get("data")
                        data_txt_oc = (
                            f"{data_oc:%d/%m}"
                            if isinstance(data_oc, date)
                            else _data_br_curta(data_oc)
                        )
                        hora_oc = str(ocorrencia.get("horario") or "").strip()
                        if hora_oc:
                            data_txt_oc += f" • {hora_oc}"
                        funcoes_oc = " / ".join(
                            str(f).strip()
                            for f in (ocorrencia.get("funcoes") or [])
                            if str(f).strip()
                        )
                        obs_oc = str(
                            ocorrencia.get("observacoes") or ""
                        ).strip()
                        linha_oc = f"• {data_txt_oc} — {funcoes_oc}"
                        if obs_oc:
                            linha_oc += f" ({obs_oc})"
                        linhas_resumo.append(linha_oc)
                    st.markdown(
                        "<br>".join(html.escape(l) for l in linhas_resumo),
                        unsafe_allow_html=True,
                    )
                with col_acao:
                    if url_mensal:
                        st.link_button(
                            "📲 Avisar no WhatsApp",
                            url_mensal,
                            width="stretch",
                            key=f"link_aviso_mensal_{cid}_{indice}",
                        )
                    else:
                        st.caption(
                            "📵 Sem telefone cadastrado para o WhatsApp."
                        )
                if gerar_cards_mensal:
                    with st.expander(
                        f"🖼️ Cards individuais de {nome}", expanded=False
                    ):
                        for pos_oc, ocorrencia in enumerate(ocorrencias):
                            try:
                                funcao_card = " / ".join(
                                    str(f).strip()
                                    for f in (ocorrencia.get("funcoes") or [])
                                    if str(f).strip()
                                )
                                bytes_card = _card_individual_cache(
                                    coroinha,
                                    nome,
                                    funcao_card,
                                    ocorrencia.get("data"),
                                    ocorrencia.get("dia_semana"),
                                    capela_gerada,
                                    ocorrencia.get("horario"),
                                    ocorrencia.get("observacoes"),
                                )
                            except Exception as exc:
                                st.caption(
                                    f"⚠️ Não foi possível gerar o card: {exc}"
                                )
                                continue
                            data_arq = ocorrencia.get("data")
                            sufixo_data = (
                                data_arq.strftime("%Y-%m-%d")
                                if isinstance(data_arq, date)
                                else str(data_arq)[:10]
                            )
                            st.download_button(
                                f"⬇️ Card {sufixo_data} — {nome}",
                                data=bytes_card,
                                file_name=(
                                    f"card_{_slug(nome) or 'coroinha'}_"
                                    f"{sufixo_data}.png"
                                ),
                                mime="image/png",
                                key=(
                                    f"download_card_mensal_{cid}_"
                                    f"{indice}_{pos_oc}"
                                ),
                                width="stretch",
                            )


def _render_aba_escala() -> None:
    """Aba 1 com as sub-abas Missa Única e Escala do Mês Inteiro."""
    sub_unica, sub_mes = st.tabs(
        ["Missa Única", "Escala do Mês Inteiro"],
        key="pc_sub_abas_escala",
    )
    with sub_unica:
        _render_escala_missa_unica()
    with sub_mes:
        _render_escala_mes_inteiro()


# ---------------------------------------------------------------------------
# Aba 2 — Chamada / Presença
# ---------------------------------------------------------------------------

OPCOES_CHAMADA = ("Presente", "Faltou", "Substituição")


def _badge_status(status: str) -> str:
    if status == "Presente":
        return '<span class="pc-badge pc-badge-presente">✅ Presente</span>'
    if status == "Faltou":
        return '<span class="pc-badge pc-badge-faltou">❌ Faltou</span>'
    return '<span class="pc-badge pc-badge-substituido">🔄 Serviu como substituto</span>'


def _badge_chamada(escala: dict[str, Any]) -> str:
    if cu.chamada_realizada(escala):
        return '<span class="pc-badge pc-badge-realizada">✅ Chamada realizada</span>'
    return '<span class="pc-badge pc-badge-pendente">⏳ Chamada pendente</span>'


def _rotulo_escala(escala: dict[str, Any]) -> str:
    partes = [_data_br(escala.get("data_missa"))]
    dia = str(escala.get("dia_semana") or "").strip()
    if dia:
        partes.append(dia)
    capela = str(escala.get("capela") or "").strip()
    if capela:
        partes.append(capela)
    resumo = cu.resumo_escala(escala)
    if resumo["total"]:
        partes.append(
            f"{resumo['presentes']} presentes, {resumo['faltas']} faltas, "
            f"{resumo['substituicoes']} substituições"
        )
    else:
        total = escala.get("total_participacoes")
        if total is not None:
            total_int = int(total)
            partes.append(
                f"{total_int} coroinha" + ("" if total_int == 1 else "s")
            )
    partes.append(
        "✅ Chamada realizada"
        if resumo["chamada_realizada"]
        else "⏳ Chamada pendente"
    )
    return " • ".join(partes)


def _ao_marcar_chamada(participacao_id: int, chave: str) -> None:
    """Callback do seletor rápido de presença (Presente / Faltou / Substituição)."""
    escolha = st.session_state.get(chave)
    try:
        if escolha == "Presente":
            db.atualizar_presenca(participacao_id, "Presente")
            _definir_flash("success", "Presença marcada como Presente.")
        elif escolha == "Faltou":
            db.atualizar_presenca(participacao_id, "Faltou")
            _definir_flash("warning", "Falta registrada para o coroinha.")
    except (ValueError, db.ErroBanco) as exc:
        _definir_flash("error", f"Não foi possível salvar a presença: {exc}")


def _agendar_limpeza_widgets(chaves: list[str]) -> None:
    """Agenda a remoção de chaves de widgets para o início do próximo rerun."""
    atuais = list(st.session_state.get("_pc_widgets_limpar") or [])
    for chave in chaves:
        if chave not in atuais:
            atuais.append(chave)
    st.session_state["_pc_widgets_limpar"] = atuais


def _aplicar_limpeza_widgets() -> None:
    for chave in st.session_state.pop("_pc_widgets_limpar", []) or []:
        st.session_state.pop(chave, None)


def _chaves_dinamicas_escala(escala_id: int) -> list[str]:
    prefixos = (f"chamada_{escala_id}_", f"substituto_{escala_id}_")
    return [
        chave
        for chave in list(st.session_state.keys())
        if isinstance(chave, str) and chave.startswith(prefixos)
    ]


def _render_chamada_missas() -> None:
    _aplicar_limpeza_widgets()
    try:
        escalas = db.listar_escalas()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar as escalas: {exc}")
        return
    if not escalas:
        st.info(
            "Nenhuma escala salva ainda. Monte e salve uma escala na aba "
            "'Escala & WhatsApp' para fazer a chamada."
        )
        return

    capelas = cu.listar_capelas_escalas(escalas)
    col_capela, col_periodo, col_pendentes = st.columns(
        [1.5, 1.4, 1.2], vertical_alignment="bottom"
    )
    with col_capela:
        capela_filtro = st.selectbox(
            "Filtrar por capela",
            options=["Todas as capelas", *capelas],
            index=0,
            key="chamada_filtro_capela",
        )
    with col_periodo:
        periodo = st.selectbox(
            "Período das missas",
            options=list(ru.PERIODOS),
            index=0,
            key="chamada_periodo",
        )
    with col_pendentes:
        somente_pendentes = st.toggle(
            "Somente chamadas pendentes",
            value=False,
            key="chamada_somente_pendentes",
            help="Mostra apenas escalas cuja chamada ainda não foi realizada.",
        )

    hoje = date.today()
    if periodo == "Personalizado":
        col_ini, col_fim = st.columns(2)
        with col_ini:
            data_inicio = st.date_input(
                "Data inicial",
                value=hoje.replace(day=1),
                format="DD/MM/YYYY",
                key="chamada_data_inicio",
            )
        with col_fim:
            data_fim = st.date_input(
                "Data final",
                value=hoje,
                format="DD/MM/YYYY",
                key="chamada_data_fim",
            )
        try:
            dados_periodo = ru.resolver_periodo(
                periodo, data_inicio, data_fim, hoje=hoje
            )
        except ValueError as exc:
            st.warning(f"{exc} Usando todo o período para as missas.")
            dados_periodo = ru.resolver_periodo(ru.PERIODO_PADRAO, hoje=hoje)
    else:
        dados_periodo = ru.resolver_periodo(periodo, hoje=hoje)

    try:
        escalas_filtradas = cu.filtrar_escalas(
            escalas,
            capela=None
            if capela_filtro == "Todas as capelas"
            else capela_filtro,
            data_inicio=dados_periodo.get("data_inicio"),
            data_fim=dados_periodo.get("data_fim"),
            somente_pendentes=somente_pendentes,
        )
    except ValueError as exc:
        st.warning(str(exc))
        escalas_filtradas = list(escalas)
    if not escalas_filtradas:
        st.info("Nenhuma escala encontrada com os filtros selecionados.")
        return

    mapa_escalas = {int(e["id"]): e for e in escalas_filtradas}
    ids_validos = list(mapa_escalas.keys())
    if st.session_state.get("chamada_escala") not in ids_validos:
        st.session_state.pop("chamada_escala", None)
    escala_id = st.selectbox(
        "Selecione a escala da missa",
        options=ids_validos,
        format_func=lambda i: _rotulo_escala(mapa_escalas[i]),
        key="chamada_escala",
    )
    escala = mapa_escalas[escala_id]

    dia = str(escala.get("dia_semana") or "").strip()
    capela = str(escala.get("capela") or "").strip()
    titulo_html = (
        '<div class="pc-chamada-titulo">'
        '<i class="bi bi-calendar-event pc-info-icone" aria-hidden="true"></i>'
        f"{html.escape(_data_br(escala.get('data_missa')))}"
    )
    if dia:
        titulo_html += f" — {html.escape(dia)}"
    if capela:
        titulo_html += (
            ' • <i class="bi bi-house-door pc-info-icone" aria-hidden="true"></i> '
            f"{html.escape(capela)}"
        )
    titulo_html += f" {_badge_chamada(escala)}</div>"
    st.markdown(titulo_html, unsafe_allow_html=True)
    responsaveis = str(escala.get("responsaveis") or "").strip()
    if responsaveis:
        st.caption(f"Responsáveis da Equipe: {responsaveis}")

    try:
        participacoes = db.obter_participacoes_escala(escala_id)
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar a chamada: {exc}")
        return
    if not participacoes:
        st.warning("Esta escala não tem coroinhas escalados.")
        return

    try:
        todos = db.listar_coroinhas()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar os coroinhas: {exc}")
        return
    mapa_coroinhas = {int(c["id"]): c for c in todos}

    _render_vestes_necessarias_escala(
        [
            {
                "coroinha_id": int(p.get("coroinha_id") or 0),
                "nome": str(
                    p.get("nome")
                    or (mapa_coroinhas.get(int(p.get("coroinha_id") or 0)) or {}).get(
                        "nome"
                    )
                    or "—"
                ),
                "funcao": cg.nome_funcao_exibicao(p.get("funcao")),
            }
            for p in participacoes
        ],
        mapa_coroinhas,
        escala,
        contexto=f"chamada_{escala_id}",
    )

    contagem = cu.resumo_chamada(participacoes)
    m_escalados, m_presentes, m_faltas, m_subs = st.columns(4)
    m_escalados.metric("Escalados", contagem["total"])
    m_presentes.metric("✅ Presentes", contagem["presentes"])
    m_faltas.metric("❌ Faltas", contagem["faltas"])
    m_subs.metric("🔄 Substituições", contagem["substituicoes"])

    st.markdown("**Ações da chamada**")
    col_todos, col_limpar, col_status = st.columns(3)
    with col_todos:
        if st.button(
            "✅ Marcar todos como Presentes",
            key=f"btn_marcar_todos_{escala_id}",
            width="stretch",
            help="Marca como Presente quem ainda está pendente ou faltou; "
                 "substituições já registradas são preservadas.",
        ):
            try:
                ok = db.marcar_todos_presentes(escala_id)
            except (ValueError, db.ErroBanco) as exc:
                st.error(f"Não foi possível marcar todos: {exc}")
            else:
                if ok:
                    _agendar_limpeza_widgets(_chaves_dinamicas_escala(escala_id))
                    _definir_flash(
                        "success",
                        "Todos os coroinhas não substituídos foram marcados "
                        "como Presentes.",
                    )
                    st.rerun()
                else:
                    st.error("Escala não encontrada.")
    with col_limpar:
        if st.button(
            "🧹 Limpar marcações",
            key=f"btn_limpar_chamada_{escala_id}",
            width="stretch",
            help="Reabre a chamada: desfaz substituições registradas, volta "
                 "todos para Presente e deixa a chamada como pendente.",
        ):
            st.session_state["_chamada_limpar_pendente"] = escala_id
            st.rerun()
    with col_status:
        realizada = cu.chamada_realizada(escala)
        rotulo_status = (
            "↩️ Reabrir chamada (pendente)"
            if realizada
            else "✅ Marcar chamada realizada"
        )
        if st.button(
            rotulo_status,
            key=f"btn_toggle_chamada_{escala_id}",
            width="stretch",
            help="Carimba a escala como chamada realizada ou reabre a chamada "
                 "sem apagar as presenças já marcadas.",
        ):
            try:
                ok = db.definir_chamada_realizada(escala_id, not realizada)
            except (ValueError, db.ErroBanco) as exc:
                st.error(f"Não foi possível atualizar a chamada: {exc}")
            else:
                if ok:
                    _definir_flash(
                        "success",
                        "Chamada reaberta (pendente)."
                        if realizada
                        else "Chamada marcada como realizada.",
                    )
                    st.rerun()
                else:
                    st.error("Escala não encontrada.")

    pendente_limpeza = st.session_state.get("_chamada_limpar_pendente")
    if pendente_limpeza is not None:
        if int(pendente_limpeza) != escala_id:
            st.session_state.pop("_chamada_limpar_pendente", None)
        else:
            st.warning(
                "Confirmar a limpeza desta chamada? Todas as marcações voltam "
                "para Presente, as substituições registradas são desfeitas e "
                "a chamada volta a ficar pendente."
            )
            col_conf_limpeza, col_canc_limpeza = st.columns(2)
            with col_conf_limpeza:
                confirmar_limpeza = st.button(
                    "✅ Confirmar limpeza",
                    type="primary",
                    key=f"btn_confirmar_limpeza_{escala_id}",
                    width="stretch",
                )
            with col_canc_limpeza:
                cancelar_limpeza = st.button(
                    "Cancelar",
                    key=f"btn_cancelar_limpeza_{escala_id}",
                    width="stretch",
                )
            if confirmar_limpeza:
                try:
                    ok = db.limpar_chamada(escala_id)
                except (ValueError, db.ErroBanco) as exc:
                    st.error(f"Não foi possível limpar a chamada: {exc}")
                else:
                    st.session_state.pop("_chamada_limpar_pendente", None)
                    if ok:
                        _agendar_limpeza_widgets(
                            _chaves_dinamicas_escala(escala_id)
                        )
                        _definir_flash(
                            "warning",
                            "Chamada reaberta: marcações limpas e substituições "
                            "desfeitas.",
                        )
                        st.rerun()
                    else:
                        st.error("Escala não encontrada.")
            if cancelar_limpeza:
                st.session_state.pop("_chamada_limpar_pendente", None)
                st.rerun()

    st.markdown("**Folha de chamada para imprimir**")
    if rc.folha_chamada_em_branco(escala, participacoes):
        st.caption(
            "A chamada está pendente e sem marcações: o PDF sai como folha em "
            "branco para preencher à mão."
        )
    slug_escala = _slug(f"{escala.get('data_missa')}_{capela or 'missa'}") or "missa"
    col_pdf, col_csv = st.columns(2)
    with col_pdf:
        try:
            pdf_bytes = rc.gerar_pdf_chamada(
                escala, participacoes, capela=capela or CAPELA_PADRAO
            )
        except Exception as exc:  # pragma: no cover - falha de geração de PDF
            st.warning(f"Não foi possível gerar o PDF da chamada: {exc}")
        else:
            st.download_button(
                "📄 Baixar folha de chamada (PDF)",
                data=pdf_bytes,
                file_name=f"chamada_{slug_escala}.pdf",
                mime="application/pdf",
                width="stretch",
                key=f"btn_chamada_pdf_{escala_id}",
                help="Folha A4 pronta para imprimir e preencher à mão ou "
                     "conferir com a chamada registrada.",
            )
    with col_csv:
        try:
            csv_bytes = rc.gerar_csv_chamada(escala, participacoes)
        except ValueError as exc:
            st.warning(str(exc))
        else:
            st.download_button(
                "📥 Exportar chamada (CSV)",
                data=csv_bytes,
                file_name=f"chamada_{slug_escala}.csv",
                mime="text/csv",
                width="stretch",
                key=f"btn_chamada_csv_{escala_id}",
                help="Arquivo CSV (separador ;) pronto para abrir no Excel.",
            )

    st.caption(
        "Marque no seletor ao lado de cada coroinha: **Presente**, **Faltou** ou "
        "**Substituição** (escolha quem cobriu a falta e confirme). As alterações "
        "são salvas automaticamente, marcam a chamada como realizada e entram no "
        "ranking na hora."
    )

    itens_aviso_chamada: list[dict[str, Any]] = []
    for p in participacoes:
        cid = int(p.get("coroinha_id") or 0)
        dados_coroinha = mapa_coroinhas.get(cid)
        if dados_coroinha is None:
            dados_coroinha = {
                "id": cid,
                "nome": p.get("nome") or "—",
                "telefone_pais": "",
                "nome_pai": "",
                "nome_mae": "",
            }
        itens_aviso_chamada.append(
            {
                "coroinha": dados_coroinha,
                "funcao": cg.nome_funcao_exibicao(p.get("funcao")),
            }
        )
    _render_aviso_pais_individual(
        itens_aviso_chamada,
        capela=capela,
        data_missa=escala.get("data_missa"),
        dia_semana=dia,
        contexto="chamada",
        horario=escala.get("horario") or "",
        observacoes=escala.get("observacoes") or "",
    )
    st.divider()

    for p in participacoes:
        pid = int(p["id"])
        chave_radio = f"chamada_{escala_id}_{pid}"
        status_db = str(p.get("status") or "Presente")
        substituido = status_db == "Substituido"
        status_radio = status_db if status_db in ("Presente", "Faltou") else "Presente"
        nome_coroinha = str(p.get("nome") or "—")
        funcao = cg.nome_funcao_exibicao(p.get("funcao"))
        with st.container(border=True):
            col_foto, col_info, col_acao = st.columns(
                [1, 3.2, 4.2], vertical_alignment="center", gap="medium"
            )
            with col_foto:
                _mostrar_foto(p.get("foto_path"), nome_coroinha, width=72)
            with col_info:
                if substituido:
                    texto_sub = cu.texto_substituicao(p)
                    st.markdown(
                        f"**{html.escape(nome_coroinha)}**<br>"
                        f"<span style='opacity:.8'>{html.escape(funcao)}</span><br>"
                        f"{_badge_status('Substituido')}<br>"
                        f"<span style='font-size:.9rem'>"
                        f"{html.escape(texto_sub)}</span>",
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f"**{html.escape(nome_coroinha)}**<br>"
                        f"<span style='opacity:.8'>{html.escape(funcao)}</span><br>"
                        f"{_badge_status(status_db)}",
                        unsafe_allow_html=True,
                    )
            with col_acao:
                if substituido:
                    if st.button(
                        "↩️ Desfazer substituição",
                        key=f"btn_desfazer_sub_{escala_id}_{pid}",
                        width="stretch",
                        help="Devolve a vaga ao coroinha original e atualiza a "
                             "escala.",
                    ):
                        try:
                            ok = db.desfazer_substituicao(pid)
                        except (ValueError, db.ErroBanco) as exc:
                            st.error(str(exc))
                        else:
                            if ok:
                                _agendar_limpeza_widgets(
                                    _chaves_dinamicas_escala(escala_id)
                                )
                                original = str(
                                    p.get("substituto_de_nome")
                                    or "o coroinha original"
                                )
                                _definir_flash(
                                    "success",
                                    f"Substituição desfeita: {original} volta "
                                    f"para {funcao}.",
                                )
                                st.rerun()
                            else:
                                st.error("Participação não encontrada.")
                else:
                    escolha = st.radio(
                        f"Presença de {nome_coroinha}",
                        options=list(OPCOES_CHAMADA),
                        index=OPCOES_CHAMADA.index(status_radio),
                        horizontal=True,
                        key=chave_radio,
                        on_change=_ao_marcar_chamada,
                        args=(pid, chave_radio),
                        label_visibility="collapsed",
                    )
                    if escolha == "Substituição":
                        candidatos = cu.coroinhas_disponiveis_substituicao(
                            todos, participacoes, p.get("coroinha_id")
                        )
                        if not candidatos:
                            st.caption(
                                "Nenhum coroinha ativo disponível para "
                                "substituir (todos já estão escalados nesta "
                                "missa)."
                            )
                        else:
                            mapa_sub = {int(c["id"]): c for c in candidatos}
                            sub_id = st.selectbox(
                                "Quem substituiu?",
                                options=list(mapa_sub.keys()),
                                index=None,
                                format_func=lambda i: mapa_sub[i]["nome"],
                                placeholder="Escolha o coroinha substituto...",
                                key=f"substituto_{escala_id}_{pid}",
                                label_visibility="collapsed",
                            )
                            if st.button(
                                "Confirmar substituição",
                                type="primary",
                                key=f"confirmar_sub_{escala_id}_{pid}",
                                width="stretch",
                            ):
                                if sub_id is None:
                                    st.warning(
                                        "Escolha o coroinha substituto antes "
                                        "de confirmar."
                                    )
                                else:
                                    try:
                                        ok = db.registrar_substituicao(
                                            pid, sub_id
                                        )
                                    except (ValueError, db.ErroBanco) as exc:
                                        st.error(str(exc))
                                    else:
                                        if ok:
                                            _agendar_limpeza_widgets(
                                                [
                                                    chave_radio,
                                                    f"substituto_{escala_id}_{pid}",
                                                ]
                                            )
                                            _definir_flash(
                                                "success",
                                                "Substituição registrada: "
                                                f"{mapa_sub[sub_id]['nome']} "
                                                "substituiu "
                                                f"{nome_coroinha} em {funcao}.",
                                            )
                                            st.rerun()
                                        else:
                                            st.error(
                                                "Não foi possível registrar a "
                                                "substituição."
                                            )


def _ao_marcar_presenca_reuniao(cid: int, chave: str) -> None:
    selecionados = set(st.session_state.get("_reuniao_selecionados") or set())
    if st.session_state.get(chave):
        selecionados.add(int(cid))
    else:
        selecionados.discard(int(cid))
    st.session_state["_reuniao_selecionados"] = selecionados


def _render_chamada_reunioes() -> None:
    """Sub-aba de registro de reuniões de formação/ensaios e presenças."""
    _aplicar_limpeza_widgets()
    _titulo_secao("journal-text", "Reuniões de Formação e Ensaios", 4)
    st.caption(
        "Registre os encontros de formação e ensaios da pastoral e marque nas "
        "caixinhas os coroinhas que compareceram. Quem participar de **3 ou mais "
        "reuniões/ensaios** conquista a medalha **📚 Coroinha Aplicado** no perfil, "
        "no ranking e no certificado."
    )
    try:
        coroinhas = db.listar_coroinhas()
        reunioes = db.listar_reunioes()
        presencas = db.listar_presencas_reunioes()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar as reuniões: {exc}")
        return

    st.session_state.setdefault("_reuniao_editando_id", None)
    st.session_state.setdefault("_reuniao_selecionados", set())
    st.session_state.setdefault("reuniao_data", date.today())
    st.session_state.setdefault("reuniao_tema", "")
    st.session_state.setdefault("reuniao_observacoes", "")
    st.session_state.setdefault("reuniao_busca_form", "")

    if st.session_state.pop("_reuniao_reset_pendente", False):
        st.session_state["_reuniao_editando_id"] = None
        st.session_state["_reuniao_selecionados"] = set()
        st.session_state["reuniao_data"] = date.today()
        st.session_state["reuniao_tema"] = ""
        st.session_state["reuniao_observacoes"] = ""
        st.session_state["reuniao_busca_form"] = ""
        for chave in list(st.session_state.keys()):
            if isinstance(chave, str) and chave.startswith("reuniao_presenca_"):
                st.session_state.pop(chave, None)

    carregar_id = st.session_state.pop("_reuniao_carregar_id", None)
    if carregar_id is not None:
        rid_carregar = int(carregar_id)
        reuniao_carregar = next(
            (r for r in reunioes if int(r["id"]) == rid_carregar), None
        )
        if reuniao_carregar is None:
            _definir_flash(
                "error",
                "Reunião não encontrada (ela já pode ter sido excluída).",
            )
            st.rerun()
        data_carregar = (
            _data_ingresso_para_date(reuniao_carregar.get("data_reuniao"))
            or date.today()
        )
        st.session_state["_reuniao_editando_id"] = rid_carregar
        st.session_state["reuniao_data"] = data_carregar
        st.session_state["reuniao_tema"] = str(
            reuniao_carregar.get("tema") or ""
        )
        st.session_state["reuniao_observacoes"] = str(
            reuniao_carregar.get("observacoes") or ""
        )
        st.session_state["reuniao_busca_form"] = ""
        ids_selecionados = set(cu.ids_presentes_reuniao(presencas, rid_carregar))
        st.session_state["_reuniao_selecionados"] = ids_selecionados
        for coroinha in coroinhas:
            cid = int(coroinha["id"])
            st.session_state[f"reuniao_presenca_{cid}"] = (
                cid in ids_selecionados
            )

    if coroinhas:
        editando_id = st.session_state.get("_reuniao_editando_id")
        editando = None
        if editando_id is not None:
            editando = next(
                (r for r in reunioes if int(r["id"]) == int(editando_id)), None
            )
            if editando is None:
                st.session_state["_reuniao_editando_id"] = None
                editando_id = None

        with st.container(border=True):
            if editando is not None:
                _titulo_secao(
                    "pencil-square",
                    f"Editar Reunião / Ensaio (ID {int(editando['id'])})",
                    5,
                )
                st.caption(
                    "Altere a data, o tema, as observações ou quem compareceu "
                    "e clique em **Salvar alterações**."
                )
            else:
                _titulo_secao("plus-circle", "Nova Reunião / Ensaio", 5)
            col_data, col_tema = st.columns([1, 2])
            with col_data:
                data_reuniao = st.date_input(
                    "Data da reunião",
                    format="DD/MM/YYYY",
                    key="reuniao_data",
                )
            with col_tema:
                tema_reuniao = st.text_input(
                    "Tema",
                    placeholder="Ex.: Ensaio Festa de São Sebastião, Formação Mensal",
                    key="reuniao_tema",
                )
            observacoes = st.text_area(
                "Observações (opcional)",
                placeholder="Ex.: Ensaio das funções, combinados para a festa...",
                key="reuniao_observacoes",
                height=80,
            )
            busca_form = st.text_input(
                "🔍 Buscar coroinha pelo nome",
                placeholder="Digite parte do nome...",
                key="reuniao_busca_form",
            )
            filtrados = cu.filtrar_coroinhas_busca(coroinhas, busca_form)
            ativos_form, inativos_form = cu.dividir_ativos_inativos(filtrados)
            visiveis_form = [*ativos_form, *inativos_form]
            selecionados = set(
                st.session_state.get("_reuniao_selecionados") or set()
            )
            if str(busca_form or "").strip():
                st.caption(
                    f"Busca “{str(busca_form).strip()}”: "
                    f"{len(visiveis_form)} coroinha(s) encontrado(s)."
                )
            col_marcar, col_desmarcar = st.columns(2)
            with col_marcar:
                if st.button(
                    "✅ Marcar todos presentes",
                    key="btn_reuniao_marcar_todos",
                    width="stretch",
                    help="Marca os coroinhas exibidos na lista abaixo "
                         "(respeita a busca pelo nome).",
                ):
                    for coroinha in visiveis_form:
                        cid = int(coroinha["id"])
                        selecionados.add(cid)
                        st.session_state[f"reuniao_presenca_{cid}"] = True
                    st.session_state["_reuniao_selecionados"] = selecionados
                    st.rerun()
            with col_desmarcar:
                if st.button(
                    "⬜ Desmarcar todos",
                    key="btn_reuniao_desmarcar_todos",
                    width="stretch",
                    help="Desmarca os coroinhas exibidos na lista abaixo "
                         "(respeita a busca pelo nome).",
                ):
                    for coroinha in visiveis_form:
                        cid = int(coroinha["id"])
                        selecionados.discard(cid)
                        st.session_state[f"reuniao_presenca_{cid}"] = False
                    st.session_state["_reuniao_selecionados"] = selecionados
                    st.rerun()

            st.markdown("**Quem compareceu?**")
            if not filtrados:
                st.caption("Nenhum coroinha encontrado com esse nome.")
            if ativos_form:
                st.markdown(f"**Ativos ({len(ativos_form)})**")
                colunas_presenca = st.columns(2)
                for indice, coroinha in enumerate(ativos_form):
                    cid = int(coroinha["id"])
                    nome = str(coroinha.get("nome") or f"ID {cid}")
                    key_cb = f"reuniao_presenca_{cid}"
                    if key_cb not in st.session_state:
                        st.session_state[key_cb] = cid in selecionados
                    with colunas_presenca[indice % 2]:
                        st.checkbox(
                            nome,
                            key=key_cb,
                            on_change=_ao_marcar_presenca_reuniao,
                            args=(cid, key_cb),
                        )
            if inativos_form:
                st.markdown(f"**Inativos ({len(inativos_form)})**")
                st.caption(
                    "Coroinhas inativos aparecem separados; marque se "
                    "compareceram a este encontro."
                )
                colunas_inativos = st.columns(2)
                for indice, coroinha in enumerate(inativos_form):
                    cid = int(coroinha["id"])
                    nome = str(coroinha.get("nome") or f"ID {cid}")
                    key_cb = f"reuniao_presenca_{cid}"
                    if key_cb not in st.session_state:
                        st.session_state[key_cb] = cid in selecionados
                    with colunas_inativos[indice % 2]:
                        st.checkbox(
                            nome,
                            key=key_cb,
                            on_change=_ao_marcar_presenca_reuniao,
                            args=(cid, key_cb),
                        )

            col_salvar, col_cancelar = st.columns([2, 1])
            with col_salvar:
                rotulo_salvar = (
                    "💾 Salvar alterações"
                    if editando is not None
                    else "💾 Salvar Reunião / Ensaio"
                )
                salvar = st.button(
                    rotulo_salvar,
                    type="primary",
                    key="btn_reuniao_salvar",
                    width="stretch",
                )
            with col_cancelar:
                cancelar_edicao = False
                if editando is not None:
                    cancelar_edicao = st.button(
                        "Cancelar edição",
                        key="btn_reuniao_cancelar_edicao",
                        width="stretch",
                    )
            if cancelar_edicao:
                st.session_state["_reuniao_reset_pendente"] = True
                st.rerun()
            if salvar:
                ids_validos = {int(c["id"]) for c in coroinhas}
                presentes_ids = sorted(
                    cid for cid in selecionados if cid in ids_validos
                )
                texto_tema = str(tema_reuniao).strip()
                try:
                    if editando is not None:
                        ok = db.atualizar_reuniao(
                            int(editando["id"]),
                            data_reuniao,
                            tema_reuniao,
                            observacoes,
                            presentes_ids,
                        )
                        if ok:
                            _definir_flash(
                                "success",
                                f"Reunião atualizada: {texto_tema} — "
                                f"{len(presentes_ids)} presente(s).",
                            )
                        else:
                            _definir_flash(
                                "error",
                                "Reunião não encontrada (ela já pode ter "
                                "sido excluída).",
                            )
                    else:
                        reuniao_id = db.salvar_reuniao(
                            data_reuniao,
                            tema_reuniao,
                            observacoes,
                            presentes_ids,
                        )
                        _definir_flash(
                            "success",
                            f"Reunião registrada (ID {reuniao_id}): "
                            f"{texto_tema} — {len(presentes_ids)} presente(s).",
                        )
                except (ValueError, db.ErroBanco) as exc:
                    st.error(f"Não foi possível salvar a reunião: {exc}")
                else:
                    st.session_state["_reuniao_reset_pendente"] = True
                    st.rerun()
    else:
        st.warning(
            "Nenhum coroinha cadastrado ainda. Cadastre os coroinhas na aba "
            "'Coroinhas' para registrar as presenças nas reuniões."
        )

    st.divider()
    _titulo_secao("journal-text", "Reuniões e Ensaios Registrados", 4)
    if not reunioes:
        st.info(
            "Nenhuma reunião ou ensaio registrado ainda. Use o formulário acima "
            "para registrar o primeiro encontro."
        )
    else:
        hoje_lista = date.today()
        col_periodo_r, col_busca_r = st.columns(
            [1.3, 1.7], vertical_alignment="bottom"
        )
        with col_periodo_r:
            periodo_reunioes = st.selectbox(
                "Filtrar reuniões por período",
                options=list(ru.PERIODOS),
                index=0,
                key="reunioes_periodo",
            )
        with col_busca_r:
            busca_reunioes = st.text_input(
                "🔍 Buscar nas reuniões (tema, observação ou data)",
                placeholder="Ex.: ensaio, formação, 15/03",
                key="reunioes_busca",
            )
        if periodo_reunioes == "Personalizado":
            col_ini_r, col_fim_r = st.columns(2)
            with col_ini_r:
                inicio_r = st.date_input(
                    "Data inicial das reuniões",
                    value=hoje_lista.replace(day=1),
                    format="DD/MM/YYYY",
                    key="reunioes_data_inicio",
                )
            with col_fim_r:
                fim_r = st.date_input(
                    "Data final das reuniões",
                    value=hoje_lista,
                    format="DD/MM/YYYY",
                    key="reunioes_data_fim",
                )
            try:
                dados_periodo_r = ru.resolver_periodo(
                    periodo_reunioes, inicio_r, fim_r, hoje=hoje_lista
                )
            except ValueError as exc:
                st.warning(f"{exc} Usando todo o período.")
                dados_periodo_r = ru.resolver_periodo(
                    ru.PERIODO_PADRAO, hoje=hoje_lista
                )
        else:
            dados_periodo_r = ru.resolver_periodo(
                periodo_reunioes, hoje=hoje_lista
            )
        try:
            reunioes_filtradas = cu.filtrar_reunioes(
                reunioes,
                busca=busca_reunioes,
                data_inicio=dados_periodo_r.get("data_inicio"),
                data_fim=dados_periodo_r.get("data_fim"),
            )
        except ValueError as exc:
            st.warning(str(exc))
            reunioes_filtradas = list(reunioes)
        if not reunioes_filtradas:
            st.info("Nenhuma reunião encontrada com os filtros selecionados.")
        else:
            st.caption(
                f"Exibindo {len(reunioes_filtradas)} de {len(reunioes)} "
                "reunião(ões)/ensaio(s)."
            )

        for reuniao in reunioes_filtradas:
            rid = int(reuniao["id"])
            resumo = cu.resumo_reuniao(rid, presencas, coroinhas)
            data_txt = _data_br(reuniao.get("data_reuniao"))
            tema_txt = str(reuniao.get("tema") or "—")
            pct_txt = f"{resumo['percentual']:.1f}%".replace(".", ",")
            titulo = (
                f"📅 {data_txt} — {tema_txt} "
                f"({resumo['total_presentes']} de {resumo['total']} • {pct_txt})"
            )
            with st.expander(titulo):
                observacoes_txt = str(reuniao.get("observacoes") or "").strip()
                if observacoes_txt:
                    st.write(f"**Observações:** {observacoes_txt}")
                col_m1, col_m2, col_m3 = st.columns(3)
                col_m1.metric("Presentes", resumo["total_presentes"])
                col_m2.metric("Ausentes", resumo["total_ausentes"])
                col_m3.metric("Presença", pct_txt)
                nomes_presentes = [
                    item["nome"] for item in resumo["presentes"]
                ]
                nomes_ausentes = [item["nome"] for item in resumo["ausentes"]]
                if nomes_presentes:
                    st.write("**Presentes:** " + ", ".join(nomes_presentes))
                else:
                    st.caption("Nenhum coroinha marcado como presente.")
                if nomes_ausentes:
                    st.write("**Ausentes:** " + ", ".join(nomes_ausentes))
                else:
                    st.caption("Nenhum coroinha ativo ausente.")

                col_edit, col_excl = st.columns(2)
                with col_edit:
                    if st.button(
                        "✏️ Editar reunião",
                        key=f"btn_editar_reuniao_{rid}",
                        width="stretch",
                        help="Carrega esta reunião e as presenças no formulário "
                             "acima para editar.",
                    ):
                        st.session_state["_reuniao_carregar_id"] = rid
                        st.session_state.pop(
                            "_reuniao_excluir_pendente", None
                        )
                        st.rerun()
                with col_excl:
                    if st.button(
                        "🗑️ Excluir reunião",
                        key=f"btn_excluir_reuniao_{rid}",
                        width="stretch",
                    ):
                        st.session_state["_reuniao_excluir_pendente"] = rid
                        st.rerun()

                if st.toggle(
                    "📤 Exportar lista ou enviar convite aos pais",
                    key=f"reuniao_exportar_{rid}",
                ):
                    col_csv_r, col_pdf_r = st.columns(2)
                    slug_reuniao = (
                        _slug(f"{reuniao.get('data_reuniao')}_{tema_txt}")
                        or f"reuniao_{rid}"
                    )
                    with col_csv_r:
                        csv_bytes = rc.gerar_csv_lista_reuniao(
                            reuniao, resumo["presentes"], resumo["ausentes"]
                        )
                        st.download_button(
                            "📥 Lista em CSV",
                            data=csv_bytes,
                            file_name=f"reuniao_{slug_reuniao}.csv",
                            mime="text/csv",
                            width="stretch",
                            key=f"btn_reuniao_csv_{rid}",
                            help="Presentes e ausentes em CSV (separador ;).",
                        )
                    with col_pdf_r:
                        try:
                            pdf_bytes = rc.gerar_pdf_lista_reuniao(
                                reuniao,
                                resumo["presentes"],
                                resumo["ausentes"],
                                capela=CAPELA_PADRAO,
                            )
                        except Exception as exc:  # pragma: no cover - PDF
                            st.warning(
                                f"Não foi possível gerar o PDF da lista: {exc}"
                            )
                        else:
                            st.download_button(
                                "📄 Lista em PDF",
                                data=pdf_bytes,
                                file_name=f"reuniao_{slug_reuniao}.pdf",
                                mime="application/pdf",
                                width="stretch",
                                key=f"btn_reuniao_pdf_{rid}",
                                help="Lista A4 com presentes, ausentes e "
                                     "espaço para assinatura.",
                            )

                    _titulo_secao("whatsapp", "Convite / lembrete aos pais", 5)
                    mensagem_grupo = wu.mensagem_reuniao_grupo(
                        reuniao.get("data_reuniao"),
                        tema_txt,
                        observacoes_txt,
                        CAPELA_PADRAO,
                    )
                    st.code(mensagem_grupo, language=None)
                    st.link_button(
                        "📲 Compartilhar convite no WhatsApp",
                        wu.url_whatsapp_compartilhar(mensagem_grupo),
                        width="stretch",
                        key=f"link_reuniao_grupo_{rid}",
                        help="Abre o WhatsApp com a mensagem pronta para "
                             "enviar ao grupo dos pais.",
                    )
                    coroinhas_com_telefone = [
                        c
                        for c in coroinhas
                        if c.get("ativo")
                        and str(c.get("telefone_pais") or "").strip()
                    ]
                    if coroinhas_com_telefone:
                        avisar_ind = st.toggle(
                            "Mostrar links individuais dos pais "
                            f"({len(coroinhas_com_telefone)})",
                            key=f"reuniao_avisar_ind_{rid}",
                        )
                        if avisar_ind:
                            for indice_c, coroinha in enumerate(
                                coroinhas_com_telefone
                            ):
                                cid = int(coroinha["id"])
                                nome_c = str(coroinha.get("nome") or "—")
                                responsavel = wu.nome_responsavel(coroinha)
                                msg_ind = wu.mensagem_convite_reuniao(
                                    responsavel,
                                    nome_c,
                                    reuniao.get("data_reuniao"),
                                    tema_txt,
                                    observacoes_txt,
                                )
                                url_ind = wu.url_whatsapp(
                                    coroinha.get("telefone_pais"), msg_ind
                                )
                                col_n, col_l = st.columns(
                                    [2.2, 1.6], vertical_alignment="center"
                                )
                                with col_n:
                                    st.markdown(
                                        f"**{html.escape(nome_c)}**<br>"
                                        "<span style='opacity:.8;"
                                        "font-size:.88rem'>"
                                        f"{html.escape(wu.descricao_pais(coroinha))}"
                                        "</span>",
                                        unsafe_allow_html=True,
                                    )
                                with col_l:
                                    if url_ind:
                                        st.link_button(
                                            "📲 Avisar pais",
                                            url_ind,
                                            width="stretch",
                                            key=(
                                                f"link_reuniao_pais_{rid}_"
                                                f"{cid}_{indice_c}"
                                            ),
                                        )

        pendente = st.session_state.get("_reuniao_excluir_pendente")
        if pendente is not None:
            pendente_int = int(pendente)
            if any(int(r["id"]) == pendente_int for r in reunioes):
                st.warning(
                    "Confirmar a exclusão desta reunião/ensaio e de todas as "
                    "presenças registradas?"
                )
                col_conf, col_canc = st.columns(2)
                with col_conf:
                    confirmar = st.button(
                        "✅ Confirmar exclusão",
                        type="primary",
                        key="btn_reuniao_confirmar_exclusao",
                        width="stretch",
                    )
                with col_canc:
                    cancelar = st.button(
                        "Cancelar",
                        key="btn_reuniao_cancelar_exclusao",
                        width="stretch",
                    )
                if confirmar:
                    try:
                        excluiu = db.excluir_reuniao(pendente_int)
                    except (ValueError, db.ErroBanco) as exc:
                        st.error(f"Não foi possível excluir a reunião: {exc}")
                    else:
                        st.session_state.pop(
                            "_reuniao_excluir_pendente", None
                        )
                        if excluiu:
                            if (
                                st.session_state.get("_reuniao_editando_id")
                                == pendente_int
                            ):
                                st.session_state[
                                    "_reuniao_reset_pendente"
                                ] = True
                            _definir_flash(
                                "success",
                                "Reunião/ensaio excluído com sucesso.",
                            )
                        else:
                            _definir_flash(
                                "error",
                                "Reunião não encontrada (ela já pode ter sido "
                                "excluída).",
                            )
                        st.rerun()
                if cancelar:
                    st.session_state.pop("_reuniao_excluir_pendente", None)
                    st.rerun()
            else:
                st.session_state.pop("_reuniao_excluir_pendente", None)

    st.divider()
    _titulo_secao("bar-chart", "Frequência por Pessoa", 4)
    if not coroinhas:
        st.info(
            "Cadastre os coroinhas na aba 'Coroinhas' para acompanhar a "
            "frequência nas reuniões e ensaios."
        )
        return
    painel = cu.painel_frequencia_reunioes(coroinhas, reunioes, presencas)
    nome_medalha = conquistas.MEDALHAS_POR_ID["coroinha_aplicado"]["nome"]
    st.caption(
        "Histórico completo de reuniões e ensaios registrados. A medalha "
        f"📚 {nome_medalha} é conquistada com {cu.META_REUNIOES_MEDALHA} "
        "participações; veja quanto falta para cada pessoa."
    )
    linhas_painel: list[dict[str, Any]] = []
    for item in painel:
        if item["medalha_conquistada"]:
            falta_txt = "🏅 Medalha conquistada"
        else:
            qtd_falta = int(item["falta_para_medalha"])
            if qtd_falta == 1:
                falta_txt = "Falta 1 reunião/ensaio"
            else:
                falta_txt = f"Faltam {qtd_falta} reuniões/ensaios"
        linhas_painel.append(
            {
                "Coroinha": item["nome"]
                + ("" if item["ativo"] else " (inativo)"),
                "Reuniões/Ensaios": item["frequentou"],
                "Total registrado": item["total_reunioes"],
                "Presença": f"{item['percentual']:.1f}%".replace(".", ","),
                "Medalha 📚 Coroinha Aplicado": falta_txt,
            }
        )
    st.dataframe(
        pd.DataFrame(linhas_painel), width="stretch", hide_index=True
    )


def _render_aba_chamada() -> None:
    _titulo_secao("check2-square", "Chamada / Presença", 3)
    sub_missas, sub_reunioes = st.tabs(
        ["Chamada das Missas", "Chamada de Reuniões / Ensaios"],
        key="pc_sub_abas_chamada",
    )
    with sub_missas:
        _render_chamada_missas()
    with sub_reunioes:
        _render_chamada_reunioes()


# ---------------------------------------------------------------------------
# Aba 3 — Ranking & Performance
# ---------------------------------------------------------------------------

def _nome_medalha_principal(item: dict[str, Any]) -> str:
    """Nome da medalha principal (primeira conquistada) ou da próxima."""
    for medalha in item.get("medalhas") or []:
        if isinstance(medalha, dict):
            nome = str(medalha.get("nome") or "").strip()
        else:
            nome = str(medalha or "").strip()
        if nome:
            return nome
    progresso = item.get("proxima_medalha")
    if isinstance(progresso, dict) and str(progresso.get("nome") or "").strip():
        return f"Próxima: {str(progresso.get('nome')).strip()}"
    return ""


def _html_podio(top: list[dict[str, Any]]) -> str:
    """Monta o pódio (2º à esquerda, 1º no centro maior, 3º à direita)."""
    classes = ("pc-ouro", "pc-prata", "pc-bronze")
    medalhas = ("🥇", "🥈", "🥉")
    posicoes = ("1º lugar", "2º lugar", "3º lugar")
    cards: list[str] = []
    for indice in (1, 0, 2):
        if indice >= len(top):
            continue
        item = top[indice]
        nome = str(item["nome"])
        total = int(item["serviu"])
        sufixo = "" if total == 1 else "s"
        foto = _data_uri(item.get("foto_path"), nome)
        total_registros = int(item.get("total_registros") or 0)
        taxa = float(item.get("taxa_presenca") or 0)
        taxa_texto = _formatar_taxa(taxa) if total_registros else "—"
        principal = _nome_medalha_principal(item)
        principal_html = (
            f'<div class="pc-podio-principal">🏅 {html.escape(principal)}</div>'
            if principal
            else '<div class="pc-podio-principal" style="opacity:.7">Sem medalha ainda</div>'
        )
        medalhas_html = _html_medalhas(
            item.get("medalhas") or [], "pc-medalhas pc-podio-medalhas"
        )
        cards.append(
            f'<div class="pc-podio-card {classes[indice]}">'
            f'<div class="pc-podio-medalha">{medalhas[indice]}</div>'
            f'<img class="pc-podio-foto" src="{foto}" alt="{html.escape(nome, quote=True)}">'
            f'<div class="pc-podio-nome">{html.escape(nome)}</div>'
            f'<div class="pc-podio-total">{total} missa{sufixo} servida{sufixo}</div>'
            f'<div class="pc-podio-taxa">{taxa_texto} de assiduidade</div>'
            f"{principal_html}"
            f"{medalhas_html}"
            f'<div class="pc-podio-bloco">{posicoes[indice]}</div>'
            f"</div>"
        )
    return f'<div class="pc-podio">{"".join(cards)}</div>'


def _grafico_ranking(
    ranking: list[dict[str, Any]], mostrar_todos: bool = False
) -> go.Figure:
    estatisticas = ru.estatisticas_ranking(ranking, mostrar_todos=mostrar_todos)
    itens = estatisticas["itens"]
    media = float(estatisticas["media"])
    cores = [ru.cor_barra_ranking(i) for i in range(len(itens))]
    rotulos = [
        f"{i + 1}º {r['nome']}" if i < 3 else str(r["nome"])
        for i, r in enumerate(itens)
    ]
    dados = list(reversed(itens))
    nomes = list(reversed(rotulos))
    valores = [int(r["serviu"]) for r in dados]
    cores = list(reversed(cores))
    texto_barras = [str(v) for v in valores]
    figura = go.Figure(
        go.Bar(
            x=valores,
            y=nomes,
            orientation="h",
            marker=dict(color=cores, line=dict(width=0)),
            text=texto_barras,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x} vez(es) que serviu<extra></extra>",
        )
    )
    eixo_x: dict[str, Any] = {
        "rangemode": "tozero",
        "gridcolor": "rgba(128,128,128,.18)",
        "zeroline": False,
        "title": "Vezes que serviu",
    }
    if max(valores, default=0) <= 12:
        eixo_x["dtick"] = 1
    shapes: list[dict[str, Any]] = []
    annots: list[dict[str, Any]] = []
    if dados and media > 0:
        shapes.append(
            {
                "type": "line",
                "x0": media,
                "x1": media,
                "y0": -0.5,
                "y1": len(dados) - 0.5,
                "line": {"color": "rgba(107,114,128,.7)", "width": 2, "dash": "dash"},
            }
        )
        annots.append(
            {
                "x": media,
                "y": 1.02,
                "xref": "x",
                "yref": "paper",
                "text": f"Média: {media:.1f}".replace(".", ","),
                "showarrow": False,
                "font": {"size": 11, "color": "#6b7280"},
                "xanchor": "center",
                "yanchor": "bottom",
            }
        )
    figura.update_layout(
        height=max(320, 34 * len(dados) + 140),
        margin=dict(l=10, r=48, t=34, b=12),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(size=13, color="#9aa0a6"),
        showlegend=False,
        xaxis=eixo_x,
        yaxis=dict(title=None, automargin=True),
        bargap=0.28,
        shapes=shapes,
        annotations=annots,
    )
    return figura


def _formatar_taxa(taxa: float) -> str:
    return f"{taxa:.1f}%".replace(".", ",")


def _unidade_progresso_medalha(medalha_id: str) -> tuple[str, str]:
    if medalha_id in ("dez_missas", "vinte_cinco_missas"):
        return "missa", "missas"
    if medalha_id == "anjo_da_guarda":
        return "substituição", "substituições"
    if medalha_id == "coroinha_aplicado":
        return "reunião/ensaio", "reuniões/ensaios"
    return "participação", "participações"


def _texto_progresso_medalha(progresso: dict[str, Any]) -> str:
    restante = int(progresso.get("restante") or 0)
    singular, plural = _unidade_progresso_medalha(str(progresso.get("id") or ""))
    unidade = singular if restante == 1 else plural
    icone = str(progresso.get("icone") or "🏅")
    nome = str(progresso.get("nome") or "Medalha")
    return f"Faltam {restante} {unidade} para {icone} {nome}"


def _html_progresso_medalha(item: dict[str, Any], classe: str = "pc-progresso-medalha") -> str:
    progresso = item.get("proxima_medalha")
    if not isinstance(progresso, dict):
        return ""
    if int(progresso.get("restante") or 0) <= 0:
        return ""
    percentual = max(0, min(100, int(progresso.get("percentual") or 0)))
    texto = html.escape(_texto_progresso_medalha(progresso))
    return (
        f'<div class="{classe}">{texto}'
        f'<div class="pc-progresso-barra"><span style="width:{percentual}%"></span></div>'
        f"</div>"
    )


def _linha_tabela_ranking(posicao: int, item: dict[str, Any]) -> str:
    nome = str(item["nome"])
    total_registros = int(item["total_registros"])
    taxa = float(item["taxa_presenca"])
    if total_registros == 0:
        classe, texto_taxa = "pc-taxa-neutra", "—"
    elif taxa >= 85.0:
        classe, texto_taxa = "pc-taxa-otima", _formatar_taxa(taxa)
    elif taxa >= 60.0:
        classe, texto_taxa = "pc-taxa-media", _formatar_taxa(taxa)
    else:
        classe, texto_taxa = "pc-taxa-baixa", _formatar_taxa(taxa)
    foto = _data_uri(item.get("foto_path"), nome)
    selo = "" if int(item["ativo"]) else ' <span class="pc-inativo">inativo</span>'
    medalhas_html = _html_medalhas(item.get("medalhas") or [])
    if not medalhas_html:
        medalhas_html = '<span style="opacity:.55">—</span>'
    progresso_html = _html_progresso_medalha(item)
    reunioes = int(item.get("reunioes_presentes") or 0)
    pontos_quiz = int(item.get("pontos_quiz") or 0)
    if pontos_quiz > 0:
        bonus_html = f'<span class="pc-bonus">🎯 +{pontos_quiz}</span>'
    else:
        bonus_html = '<span style="opacity:.55">0</span>'
    return (
        f'<tr><td class="pc-num">{posicao}º</td>'
        f'<td><img class="pc-tabela-foto" src="{foto}" alt=""></td>'
        f'<td>{html.escape(nome)}{selo}</td>'
        f"<td>{medalhas_html}{progresso_html}</td>"
        f'<td class="pc-num"><strong>{int(item["serviu"])}</strong></td>'
        f'<td class="pc-num">{int(item["substituicoes"])}</td>'
        f'<td class="pc-num">{int(item["faltas"])}</td>'
        f'<td class="pc-num"><span class="pc-taxa {classe}">{texto_taxa}</span></td>'
        f'<td class="pc-num">{reunioes}</td>'
        f'<td class="pc-num">{bonus_html}</td></tr>'
    )


def _render_secao_backup() -> None:
    """Seção de backup completo em Excel (.xlsx), dentro da aba de ranking."""
    st.divider()
    _titulo_secao("shield-check", "Backup de Dados", 4)
    st.caption(
        "Baixe um arquivo Excel (.xlsx) com 3 abas: **Coroinhas**, **Escalas** e "
        "**Participações**. Guarde uma cópia fora do app de vez em quando."
    )
    try:
        conteudo = backup.gerar_backup_xlsx()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível gerar o backup: {exc}")
        return
    st.download_button(
        "📥 Baixar Backup Completo (.xlsx)",
        data=conteudo,
        file_name=backup.nome_arquivo_backup(),
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
        key="btn_baixar_backup_xlsx",
        help="Arquivo Excel com os dados de Coroinhas, Escalas e Participações.",
    )


def _salvar_logo_paroquia(arquivo: Any) -> Path:
    """Salva a logo/brasão enviada em ``config/logo_paroquia.png``.

    A imagem é normalizada para PNG (mantendo transparência quando houver) e
    limitada a 1200 px no maior lado, para ficar memorizada entre recarregamentos.
    """
    try:
        dados = arquivo.getvalue()
    except AttributeError as exc:
        raise ValueError("Envie um arquivo de imagem PNG ou JPG para a logo.") from exc
    if not dados:
        raise ValueError("O arquivo da logo está vazio.")
    try:
        with Image.open(io.BytesIO(dados)) as aberta:
            imagem = ImageOps.exif_transpose(aberta)
            imagem.load()
            imagem = imagem.copy()
    except Exception as exc:
        raise ValueError(
            "Não foi possível ler a logo. Envie uma imagem PNG ou JPG."
        ) from exc
    if imagem.mode == "P" and "transparency" in imagem.info:
        imagem = imagem.convert("RGBA")
    elif imagem.mode not in ("RGB", "RGBA"):
        tem_alpha = "A" in imagem.getbands() or "transparency" in imagem.info
        imagem = imagem.convert("RGBA" if tem_alpha else "RGB")
    if max(imagem.size) > 1200:
        imagem.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
    PASTA_CONFIG.mkdir(parents=True, exist_ok=True)
    imagem.save(CAMINHO_LOGO_PAROQUIA, format="PNG", optimize=True)
    return CAMINHO_LOGO_PAROQUIA


@st.cache_data(show_spinner=False, max_entries=8, ttl=900)
def _gerar_zip_certificados_coroinhas(
    itens: tuple[tuple[str, int, tuple[str, ...], str | None, str | None, str], ...],
    capela: str,
    data_emissao_iso: str,
    modelo: str,
    nome_paroco: str,
    nome_coordenador: str,
    logo_bytes: bytes | None = None,
    logo_posicao: str = certificado.POSICAO_LOGO_PADRAO,
    logo_tamanho: float = certificado.LOGO_TAMANHO_PADRAO,
    logo_ajuste_vertical: float = certificado.LOGO_AJUSTE_PADRAO,
) -> bytes:
    """Gera (com cache) o ZIP com os certificados de todos os cadastros ativos."""
    itens_pdf: list[dict[str, Any]] = []
    for nome, total, medalhas, data_ingresso, foto_path, cargo in itens:
        try:
            foto_bytes, _ = _foto_do_coroinha(foto_path, nome)
        except Exception:
            foto_bytes = None
        itens_pdf.append(
            {
                "nome": nome,
                "total_servidas": total,
                "medalhas": list(medalhas),
                "foto": foto_bytes,
                "data_ingresso": data_ingresso,
                "cargo": cargo,
            }
        )
    return certificado.gerar_zip_certificados(
        itens_pdf,
        capela=capela,
        data_emissao=data_emissao_iso,
        modelo=modelo,
        nome_paroco=nome_paroco,
        nome_coordenador=nome_coordenador,
        logo=logo_bytes,
        logo_posicao=logo_posicao,
        tamanho_logo=logo_tamanho,
        ajuste_vertical_logo=logo_ajuste_vertical,
    )


def _itens_zip_certificados_ativos(
    ranking: list[dict[str, Any]],
) -> tuple[tuple[str, int, tuple[str, ...], str | None, str | None, str], ...]:
    """Monta a lista dos cadastros ativos (nome, total, medalhas, ingresso, foto, cargo)."""
    try:
        coroinhas = db.listar_coroinhas()
    except db.ErroBanco:
        return ()
    mapa_ranking = {int(item["coroinha_id"]): item for item in ranking}
    ativos = [c for c in coroinhas if c.get("ativo")]
    ativos.sort(key=lambda c: str(c.get("nome") or "").casefold())
    itens: list[tuple[str, int, tuple[str, ...], str | None, str | None, str]] = []
    for coroinha in ativos:
        cid = int(coroinha["id"])
        item = mapa_ranking.get(cid, {})
        nome = str(coroinha.get("nome") or item.get("nome") or "Coroinha")
        medalhas = tuple(conquistas.nomes_medalhas(item.get("medalhas") or []))
        foto_path = coroinha.get("foto_path") or item.get("foto_path")
        if foto_path is not None:
            foto_path = str(foto_path)
        itens.append(
            (
                nome,
                int(item.get("serviu") or 0),
                medalhas,
                coroinha.get("data_ingresso"),
                foto_path,
                db._cargo_seguro(coroinha.get("cargo")),
            )
        )
    return tuple(itens)


def _render_secao_certificados(ranking: list[dict[str, Any]]) -> None:
    """Seletor, prévia A4, assinaturas personalizadas e download de certificados."""
    if not ranking:
        return
    st.divider()
    _titulo_secao("file-earmark-text", "Gerar Certificado", 4)
    st.caption(
        "Escolha o modelo e um coroinha, cerimoniário(a) ou coordenador(a) para ver "
        "a **prévia visual da folha A4** ao lado, antes de baixar. O **Certificado "
        "de Participação e Dedicação** inclui foto/avatar, total de missas/serviços, "
        "medalhas, tempo de pastoral, assinaturas do Pároco, do **Coordenador Geral "
        "da Pastoral** e do(a) **Coordenador(a) da Pastoral** (ou nome personalizado) "
        "e, opcionalmente, a logo/brasão da paróquia. Para cerimoniários e "
        "coordenadores, o texto é adaptado ao cargo."
    )
    mapa = {int(item["coroinha_id"]): item for item in ranking}
    try:
        coroinhas_certificado = {
            int(c["id"]): c for c in db.listar_coroinhas()
        }
    except db.ErroBanco:
        coroinhas_certificado = {}
    col_config, col_preview = st.columns(
        [1.0, 1.35], gap="large", vertical_alignment="top"
    )
    pdf: bytes | None = None
    nome = ""

    with col_config:
        modelo = st.selectbox(
            "Modelo do certificado",
            options=list(certificado.MODELOS_CERTIFICADO.keys()),
            format_func=lambda chave: certificado.MODELOS_CERTIFICADO[chave],
            key="certificado_modelo",
            help="O modelo altera as cores e a moldura do certificado.",
        )
        logo_enviada = st.file_uploader(
            "Logo / Brasão da Paróquia (Opcional - PNG ou JPG)",
            type=["png", "jpg", "jpeg"],
            key="certificado_logo_upload",
            help="Envie a logo/brasão da paróquia. A imagem fica salva em "
                 "config/logo_paroquia.png e é desenhada centralizada no topo do "
                 "certificado, acima do título.",
        )
        if logo_enviada is not None:
            assinatura_logo = hashlib.md5(logo_enviada.getvalue()).hexdigest()
            if st.session_state.get("_certificado_logo_hash") != assinatura_logo:
                try:
                    _salvar_logo_paroquia(logo_enviada)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.session_state["_certificado_logo_hash"] = assinatura_logo
                    st.success(
                        "Logo/brasão da paróquia salvo em config/logo_paroquia.png!"
                    )
        logo_salva = CAMINHO_LOGO_PAROQUIA.is_file()
        exibir_logo = False
        logo_posicao = certificado.POSICAO_LOGO_PADRAO
        logo_tamanho = certificado.LOGO_TAMANHO_PADRAO
        logo_ajuste_vertical = certificado.LOGO_AJUSTE_PADRAO
        if logo_salva:
            exibir_logo = st.checkbox(
                "Exibir logo da paróquia no certificado",
                value=True,
                key="certificado_exibir_logo",
                help="Desmarque para gerar o certificado sem a logo/brasão.",
            )
            if exibir_logo:
                st.image(
                    str(CAMINHO_LOGO_PAROQUIA),
                    caption="Logo/brasão salvo",
                    width=72,
                )
                logo_posicao = st.selectbox(
                    "Posição da Logo",
                    options=list(certificado.POSICOES_LOGO_CERTIFICADO),
                    index=0,
                    key="certificado_logo_posicao",
                    help="Onde a logo/brasão aparece na folha do certificado. "
                    "No topo centralizado, o título desce conforme o tamanho "
                    "da logo para nunca encavalar.",
                )
                logo_tamanho = st.slider(
                    "Tamanho da Logo (pt)",
                    min_value=int(certificado.LOGO_TAMANHO_MIN),
                    max_value=int(certificado.LOGO_TAMANHO_MAX),
                    value=int(certificado.LOGO_TAMANHO_PADRAO),
                    step=1,
                    key="certificado_logo_tamanho",
                    help="Largura da logo em pontos, mantendo a proporção "
                    "original da imagem (35 a 140 pt).",
                )
                logo_ajuste_vertical = st.slider(
                    "Ajuste Fino Vertical (pt)",
                    min_value=int(certificado.LOGO_AJUSTE_MIN),
                    max_value=int(certificado.LOGO_AJUSTE_MAX),
                    value=int(certificado.LOGO_AJUSTE_PADRAO),
                    step=1,
                    key="certificado_logo_ajuste_vertical",
                    help="Desloca a logo para cima (positivo) ou para baixo "
                    "(negativo) em até 30 pt.",
                )
        logo_bytes: bytes | None = None
        if logo_salva and exibir_logo:
            try:
                logo_bytes = CAMINHO_LOGO_PAROQUIA.read_bytes()
            except OSError:
                logo_bytes = None
        def _rotulo_certificado(coroinha_id: int) -> str:
            nome_opcao = str(mapa[coroinha_id].get("nome") or f"ID {coroinha_id}")
            cargo_opcao = db._cargo_seguro(
                (coroinhas_certificado.get(int(coroinha_id)) or {}).get("cargo")
            )
            if cargo_opcao == "Coordenador(a) Geral":
                return f"{nome_opcao} — 👑 Coordenador(a) Geral"
            if cargo_opcao == "Coordenador(a)":
                return f"{nome_opcao} — 👔 Coordenador(a)"
            if cargo_opcao == "Cerimoniário(a)":
                return f"{nome_opcao} — 🕯️ Cerimoniário(a)"
            return nome_opcao

        cid = st.selectbox(
            "Coroinha, Cerimoniário(a) ou Coordenador(a) do certificado",
            options=list(mapa.keys()),
            format_func=_rotulo_certificado,
            key="certificado_coroinha",
        )
        nome_paroco = st.text_input(
            "Nome do Pároco",
            value="",
            placeholder="Ex.: Pe. João Paulo",
            key="certificado_paroco",
            help="Opcional. Substitui o texto 'Pároco' abaixo da linha de assinatura "
                 "à esquerda.",
        )
        nome_coordenador = st.text_input(
            "Nome do(a) Coordenador(a)",
            value="",
            placeholder="Ex.: Maria de Fátima ou Vice-Coordenador(a)",
            key="certificado_coordenador",
            help="Opcional. Sai abaixo da linha de assinatura à direita, no lugar de "
                 "'Coordenador(a) da Pastoral'; pode digitar 'Vice-Coordenador(a)' ou "
                 "outro nome personalizado. O centro traz 'Coordenador Geral da Pastoral'.",
        )
        data_certificado = st.date_input(
            "Data do Certificado",
            value=date.today(),
            min_value=date(1950, 1, 1),
            max_value=date(2100, 12, 31),
            format="DD/MM/YYYY",
            key="certificado_data",
            help="Padrão: data de hoje. Você pode escolher a data da festa do "
                 "padroeiro ou outra data de emissão.",
        )
        if cid is None:
            st.info("Selecione um coroinha para visualizar a prévia.")
        else:
            item = mapa[int(cid)]
            nome = str(item.get("nome") or "Coroinha")
            medalhas = item.get("medalhas") or []
            medalhas_txt = (
                ", ".join(conquistas.nomes_medalhas(medalhas))
                or "nenhuma medalha ainda"
            )
            try:
                coroinha_certificado = next(
                    (c for c in db.listar_coroinhas() if int(c["id"]) == int(cid)),
                    {},
                )
            except db.ErroBanco:
                coroinha_certificado = {}
            data_ingresso = coroinha_certificado.get("data_ingresso")
            cargo_certificado = db._cargo_seguro(
                coroinha_certificado.get("cargo")
            )
            tempo_pastoral = (
                calcular_tempo_pastoral(data_ingresso) if data_ingresso else None
            )
            total_servicos = int(item.get("serviu") or 0)
            if db.eh_coordenador(cargo_certificado):
                resumo_certificado = (
                    f"**{nome}** • {cargo_certificado} • "
                    f"{total_servicos} serviço(s) de coordenação • {medalhas_txt}"
                )
            elif db.eh_cerimoniario(cargo_certificado):
                resumo_certificado = (
                    f"**{nome}** • {cargo_certificado} • "
                    f"{total_servicos} missa(s) servida(s) • {medalhas_txt}"
                )
            else:
                resumo_certificado = (
                    f"**{nome}** • {total_servicos} missa(s) servida(s) • "
                    f"{medalhas_txt}"
                )
            if tempo_pastoral:
                resumo_certificado += f" • {tempo_pastoral} na pastoral"
            st.caption(resumo_certificado)
            try:
                foto_bytes, _ = _foto_do_coroinha(item.get("foto_path"), nome)
                pdf = certificado.gerar_certificado_pdf(
                    nome=nome,
                    total_servidas=total_servicos,
                    medalhas=medalhas,
                    foto=foto_bytes,
                    capela=CAPELA_PADRAO,
                    data_emissao=data_certificado,
                    data_ingresso=data_ingresso,
                    modelo=modelo,
                    nome_paroco=nome_paroco,
                    nome_coordenador=nome_coordenador,
                    logo=logo_bytes,
                    cargo=cargo_certificado,
                    logo_posicao=logo_posicao,
                    tamanho_logo=logo_tamanho,
                    ajuste_vertical_logo=logo_ajuste_vertical,
                )
            except Exception as exc:
                st.error(f"Não foi possível gerar o certificado: {exc}")
            if pdf is not None:
                st.download_button(
                    "📜 Baixar Certificado PDF",
                    data=pdf,
                    file_name=certificado.nome_arquivo_certificado(nome),
                    mime="application/pdf",
                    width="stretch",
                    key="btn_baixar_certificado_pdf",
                    help="Baixa o certificado individual em PDF (A4 paisagem) no "
                         "modelo selecionado, pronto para imprimir.",
                )

        itens_zip = _itens_zip_certificados_ativos(ranking)
        if itens_zip:
            data_iso = data_certificado.isoformat()
            paroco_limpo = (nome_paroco or "").strip()
            coordenador_limpo = (nome_coordenador or "").strip()
            st.caption(
                f"📦 O ZIP inclui os **{len(itens_zip)} cadastro(s) ativo(s)** "
                "(coroinhas, cerimoniários e coordenadores) no modelo, data, "
                "assinaturas e logo selecionados."
            )

            def _gerar_zip() -> bytes:
                return _gerar_zip_certificados_coroinhas(
                    itens_zip,
                    CAPELA_PADRAO,
                    data_iso,
                    modelo,
                    paroco_limpo,
                    coordenador_limpo,
                    logo_bytes,
                    logo_posicao,
                    float(logo_tamanho),
                    float(logo_ajuste_vertical),
                )

            st.download_button(
                "📦 Baixar Todos os Certificados (ZIP)",
                data=_gerar_zip,
                file_name=certificado.nome_arquivo_zip_certificados(
                    modelo, data_certificado
                ),
                mime="application/zip",
                width="stretch",
                key="btn_baixar_certificados_zip",
                help="Gera um arquivo .zip com os PDFs individuais de todos os "
                     "coroinhas ativos no modelo selecionado.",
            )
        else:
            st.info("Nenhum coroinha ativo cadastrado para gerar o ZIP.")

    with col_preview:
        st.markdown("**Pré-visualização da folha A4**")
        if pdf is not None:
            try:
                preview_png = certificado.renderizar_certificado_png(pdf)
            except Exception as exc:
                st.warning(f"Não foi possível gerar a pré-visualização: {exc}")
            else:
                st.image(
                    preview_png,
                    caption=(
                        f"Prévia A4 em paisagem — {nome} • "
                        f"{certificado.MODELOS_CERTIFICADO.get(modelo, modelo)}"
                    ),
                    width="stretch",
                )
        else:
            st.info(
                "A pré-visualização aparece aqui assim que um coroinha for selecionado."
            )


CATEGORIAS_DESTAQUE_MES: tuple[str, ...] = (
    "Assiduidade",
    "Anjo da Guarda",
    "Formação & Quiz",
    "Zelo Litúrgico",
    "Exemplo de Fé",
    "Alegria no Altar",
)
OPCAO_CATEGORIA_DESTAQUE_LIVRE = "✏️ Outro (personalizado)"


def _pontuacao_destaque_mes(item: dict[str, Any]) -> int:
    """Pontuação combinada para sugerir os destaques do mês.

    Combina missas servidas, substituições feitas, presença nas reuniões/ensaios
    e pontos do Quiz dos Coroinhas.
    """
    return (
        int(item.get("serviu") or 0) * 3
        + int(item.get("substituicoes") or 0) * 4
        + int(item.get("reunioes_presentes") or 0) * 2
        + int(item.get("pontos_quiz") or 0)
    )


def _categoria_sugerida_destaque(item: dict[str, Any]) -> str:
    """Escolhe a categoria de destaque conforme o ponto mais forte do coroinha."""
    dimensoes = (
        ("Assiduidade", int(item.get("serviu") or 0) * 3),
        ("Anjo da Guarda", int(item.get("substituicoes") or 0) * 4),
        ("Formação & Quiz", int(item.get("pontos_quiz") or 0)),
        ("Zelo Litúrgico", int(item.get("reunioes_presentes") or 0) * 2),
    )
    melhor_categoria, melhor_valor = max(dimensoes, key=lambda par: par[1])
    if melhor_valor <= 0:
        return "Assiduidade"
    return melhor_categoria


def _sugerir_top_destaques(
    ranking: list[dict[str, Any]], limite: int = 5
) -> list[int]:
    """Retorna até ``limite`` ids com melhor pontuação no mês (somente ativos)."""
    candidatos = [
        item for item in ranking if int(item.get("ativo", 1) or 0)
    ]
    candidatos.sort(
        key=lambda item: (
            -_pontuacao_destaque_mes(item),
            -int(item.get("serviu") or 0),
            int(item.get("faltas") or 0),
            str(item.get("nome") or "").casefold(),
            int(item.get("coroinha_id") or 0),
        )
    )
    return [
        int(item["coroinha_id"])
        for item in candidatos[: max(1, int(limite))]
        if _pontuacao_destaque_mes(item) > 0
    ]


@st.cache_data(show_spinner=False, max_entries=8, ttl=900)
def _gerar_poster_destaques_cached(
    itens: tuple[tuple[str, str, bytes], ...],
    mes: str,
    ano: int,
    fundo: str,
) -> bytes:
    """Gera (com cache) o PNG do pôster de destaques do mês."""
    destaques = [
        {"nome": nome, "categoria": categoria, "foto": foto}
        for nome, categoria, foto in itens
    ]
    _, png = cg.gerar_card_destaques_mes(
        destaques, mes=mes, ano=ano, fundo=fundo, capela=CAPELA_PADRAO
    )
    return png


@st.cache_data(show_spinner=False, max_entries=8, ttl=900)
def _gerar_poster_podio_cached(
    itens: tuple[tuple[str, bytes, int, float, str], ...],
    titulo: str,
    subtitulo: str,
    capela: str,
    fundo: str,
) -> bytes:
    """Gera (com cache) o PNG do pôster do pódio do ranking."""
    ranking_poster: list[dict[str, Any]] = []
    for nome, foto, serviu, taxa, medalha in itens:
        item: dict[str, Any] = {
            "nome": nome,
            "foto": foto,
            "serviu": serviu,
            "taxa_presenca": taxa,
            "medalhas": [],
        }
        if medalha:
            item["medalhas"] = [{"nome": medalha}]
        ranking_poster.append(item)
    _, png = cg.gerar_poster_podio(
        ranking_poster,
        titulo=titulo,
        subtitulo=subtitulo,
        capela=capela,
        fundo=fundo,
    )
    return png


def _render_secao_destaques_mes(ranking: list[dict[str, Any]]) -> None:
    """Seção "Gerar Pôster: Destaques do Mês" (múltiplos coroinhas no pôster)."""
    st.divider()
    _titulo_secao("stars", "Gerar Pôster: Destaques do Mês", 4)
    st.caption(
        "Monte um **pôster 1080×1080** com **1 a 6 coroinhas/cerimoniários** em "
        "destaque, fotos circulares com borda dupla dourada, nome curto, faixa "
        "com a categoria/motivo e uma mensagem inspiradora. Escolha entre os "
        "fundos **Bordô & Ouro**, **Azul Mariano & Ouro** e **Dourado & Marfim**. "
        "As métricas do pôster e da sugestão automática são as do **mês/ano "
        "selecionados** (missas servidas, substituições e reuniões do período)."
    )
    try:
        coroinhas_lista = db.listar_coroinhas()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar os coroinhas: {exc}")
        return

    mapa_coroinhas = {int(c["id"]): c for c in coroinhas_lista}
    hoje = date.today()
    mes_salvo = st.session_state.get("destaques_mes_mes")
    if mes_salvo not in cg.MESES_DESTAQUE:
        mes_salvo = cg.MESES_DESTAQUE[hoje.month - 1]
    try:
        ano_salvo = int(st.session_state.get("destaques_mes_ano") or hoje.year)
    except (TypeError, ValueError):
        ano_salvo = hoje.year
    numero_mes_salvo = cg.MESES_DESTAQUE.index(mes_salvo) + 1
    aviso_metricas = ""
    try:
        ultimo_dia_mes = calendar.monthrange(ano_salvo, numero_mes_salvo)[1]
        ranking_mes = db.obter_ranking_performance(
            somente_ativos=True,
            data_inicio=date(ano_salvo, numero_mes_salvo, 1).isoformat(),
            data_fim=date(ano_salvo, numero_mes_salvo, ultimo_dia_mes).isoformat(),
        )
    except (db.ErroBanco, ValueError) as exc:
        ranking_mes = ranking
        aviso_metricas = (
            "Não foi possível filtrar as métricas do mês selecionado "
            f"({exc}); usando o ranking acumulado."
        )
    mapa_ranking = {int(r["coroinha_id"]): r for r in ranking_mes}
    itens_por_id: dict[int, dict[str, Any]] = {}
    for cid, coroinha in mapa_coroinhas.items():
        if not coroinha.get("ativo"):
            continue
        if db.eh_coordenador(coroinha):
            continue
        base_rank = mapa_ranking.get(cid, {})
        item = dict(base_rank)
        item["coroinha_id"] = cid
        item["nome"] = coroinha.get("nome") or base_rank.get("nome") or f"ID {cid}"
        item["ativo"] = int(coroinha.get("ativo") or 0)
        item["serviu"] = int(base_rank.get("serviu") or 0)
        item["substituicoes"] = int(base_rank.get("substituicoes") or 0)
        item["faltas"] = int(base_rank.get("faltas") or 0)
        item["reunioes_presentes"] = int(base_rank.get("reunioes_presentes") or 0)
        item["pontos_quiz"] = int(
            base_rank.get("pontos_quiz")
            if base_rank.get("pontos_quiz") is not None
            else (coroinha.get("pontos_quiz") or 0)
        )
        itens_por_id[cid] = item

    if not itens_por_id:
        st.info(
            "Nenhum coroinha ou cerimoniário ativo disponível para o pôster. "
            "Cadastre-os na aba 'Coroinhas'."
        )
        return

    opcoes_ids = sorted(
        itens_por_id,
        key=lambda cid: (
            str(itens_por_id[cid].get("nome") or "").casefold(),
            cid,
        ),
    )

    def _rotulo_destaque(cid: int) -> str:
        coroinha = mapa_coroinhas.get(cid) or {}
        nome_opcao = str(
            coroinha.get("nome") or itens_por_id.get(cid, {}).get("nome") or f"ID {cid}"
        )
        cargo_opcao = db._cargo_seguro(coroinha.get("cargo"))
        if cargo_opcao == "Cerimoniário(a)":
            return f"{nome_opcao} — 🕯️ Cerimoniário(a)"
        return nome_opcao

    col_config, col_preview = st.columns(
        [1.0, 1.35], gap="large", vertical_alignment="top"
    )
    with col_config:
        mes_nome = st.selectbox(
            "Mês dos destaques",
            options=list(cg.MESES_DESTAQUE),
            index=hoje.month - 1,
            key="destaques_mes_mes",
        )
        ano_destaque = st.number_input(
            "Ano dos destaques",
            min_value=2000,
            max_value=2100,
            value=hoje.year,
            step=1,
            key="destaques_mes_ano",
        )
        fundo_poster = st.selectbox(
            "Fundo do pôster",
            options=list(cg.FUNDOS_DESTAQUE),
            key="destaques_mes_fundo",
            help="Escolha entre os 3 fundos elegantes do pôster.",
        )
        st.caption(
            f"Métricas consideradas: {mes_nome}/{int(ano_destaque)} "
            "(missas, substituições e reuniões/ensaios do mês)."
        )
        if aviso_metricas:
            st.warning(aviso_metricas)
        if st.button(
            "🪄 Sugerir Top 5 do Mês",
            key="btn_sugerir_top5_destaques",
            width="stretch",
            help="Pré-seleciona até 5 coroinhas/cerimoniários com melhor "
                 "desempenho no mês selecionado, combinando missas servidas, "
                 "substituições, presença em reuniões e pontos no quiz.",
        ):
            sugestoes = _sugerir_top_destaques(list(itens_por_id.values()))
            st.session_state["destaques_mes_pessoas"] = sugestoes
            for cid in sugestoes:
                st.session_state[f"destaque_categoria_{cid}"] = (
                    _categoria_sugerida_destaque(itens_por_id.get(cid, {}))
                )
            if not sugestoes:
                st.info(
                    "Ainda não há missas, substituições, reuniões ou pontos de "
                    "quiz registrados para sugerir destaques."
                )

        if isinstance(st.session_state.get("destaques_mes_pessoas"), list):
            st.session_state["destaques_mes_pessoas"] = [
                cid
                for cid in st.session_state["destaques_mes_pessoas"]
                if cid in itens_por_id
            ][: cg.MAX_DESTAQUES]
        selecionados = st.multiselect(
            "Coroinhas e cerimoniários em destaque (1 a 6)",
            options=opcoes_ids,
            format_func=_rotulo_destaque,
            key="destaques_mes_pessoas",
            max_selections=6,
            placeholder="Escolha de 1 a 6 pessoas (ou use o botão acima)",
            help="Você pode adicionar ou remover quem desejar. O pôster aceita "
                 "de 1 a 6 pessoas.",
        )
        categorias_escolhidas: dict[int, str] = {}
        if selecionados:
            st.markdown("**Título / categoria de cada destaque:**")
            opcoes_categoria = list(CATEGORIAS_DESTAQUE_MES) + [
                OPCAO_CATEGORIA_DESTAQUE_LIVRE
            ]
            for cid in selecionados:
                nome_pessoa = str(
                    (mapa_coroinhas.get(cid) or {}).get("nome")
                    or itens_por_id.get(cid, {}).get("nome")
                    or f"ID {cid}"
                )
                chave_categoria = f"destaque_categoria_{cid}"
                if st.session_state.get(chave_categoria) not in opcoes_categoria:
                    st.session_state[chave_categoria] = _categoria_sugerida_destaque(
                        itens_por_id.get(cid, {})
                    )
                escolha = st.selectbox(
                    nome_pessoa,
                    options=opcoes_categoria,
                    key=chave_categoria,
                    help="Categoria/motivo que aparece na faixa dourada abaixo da foto.",
                )
                if escolha == OPCAO_CATEGORIA_DESTAQUE_LIVRE:
                    texto_livre = st.text_input(
                        f"Título personalizado — {nome_pessoa}",
                        value="",
                        key=f"destaque_categoria_livre_{cid}",
                        placeholder="Ex.: Servidor Fiel",
                    ).strip()
                    categoria = texto_livre or cg.CATEGORIA_DESTAQUE_PADRAO
                else:
                    categoria = escolha
                categorias_escolhidas[cid] = categoria

    png_poster: bytes | None = None
    destaques_para_poster: list[dict[str, Any]] = []
    erro_poster: str | None = None
    if selecionados:
        for cid in selecionados[: cg.MAX_DESTAQUES]:
            coroinha = mapa_coroinhas.get(cid) or {}
            nome_pessoa = str(
                coroinha.get("nome")
                or itens_por_id.get(cid, {}).get("nome")
                or "Coroinha"
            )
            foto_bytes, _ = _foto_do_coroinha(coroinha.get("foto_path"), nome_pessoa)
            destaques_para_poster.append(
                {
                    "nome": nome_pessoa,
                    "foto": foto_bytes,
                    "categoria": categorias_escolhidas.get(
                        cid, cg.CATEGORIA_DESTAQUE_PADRAO
                    ),
                }
            )
        try:
            itens_cache = tuple(
                (item["nome"], item["categoria"], item["foto"])
                for item in destaques_para_poster
            )
            png_poster = _gerar_poster_destaques_cached(
                itens_cache,
                mes_nome,
                int(ano_destaque),
                fundo_poster,
            )
        except Exception as exc:
            erro_poster = str(exc)

    with col_preview:
        st.markdown("**Pré-visualização do pôster**")
        if erro_poster:
            st.error(f"Não foi possível gerar o pôster: {erro_poster}")
        elif png_poster is not None:
            st.image(
                png_poster,
                caption=(
                    f"Pôster {mes_nome}/{int(ano_destaque)} — {fundo_poster}"
                ),
                width="stretch",
            )
            numero_mes = cg.MESES_DESTAQUE.index(mes_nome) + 1
            st.download_button(
                "📥 Baixar Pôster PNG (WhatsApp / Mural)",
                data=png_poster,
                file_name=(
                    f"poster_destaques_{int(ano_destaque)}_{numero_mes:02d}.png"
                ),
                mime="image/png",
                width="stretch",
                key="btn_baixar_poster_destaques",
                help="Baixa o pôster 1080×1080 em PNG, pronto para o WhatsApp "
                     "ou para imprimir no mural.",
            )
            mensagem = cg.montar_mensagem_destaques_mes(
                destaques_para_poster, mes_nome, int(ano_destaque)
            )
            st.markdown("**Mensagem pronta para o grupo dos pais**")
            st.code(mensagem, language=None)
        else:
            st.info(
                "Selecione de 1 a 6 coroinhas/cerimoniários (ou clique em "
                "**🪄 Sugerir Top 5 do Mês**) para ver a prévia do pôster, "
                "baixar o PNG e copiar a mensagem."
            )


def _html_lideres_categoria(lideres: list[dict[str, Any]]) -> str:
    """Cards dos líderes de cada categoria (missas, substituições, etc.)."""
    cards: list[str] = []
    for lider in lideres:
        item = lider["item"]
        nome = str(item.get("nome") or "—")
        foto = _data_uri(item.get("foto_path"), nome)
        cards.append(
            '<div class="pc-lider-card">'
            '<div class="pc-lider-topo">'
            f'<span class="pc-lider-icone" aria-hidden="true">{lider.get("icone") or "🏅"}</span>'
            f'<span>{html.escape(str(lider.get("titulo") or ""))}</span></div>'
            '<div class="pc-lider-corpo">'
            f'<img class="pc-lider-foto" src="{foto}" alt="">'
            '<div class="pc-lider-textos">'
            f'<div class="pc-lider-nome">{html.escape(nome)}</div>'
            f'<div class="pc-lider-valor">{html.escape(str(lider.get("texto") or ""))}</div>'
            "</div></div>"
            f'<div class="pc-lider-detalhe">{html.escape(str(lider.get("detalhe") or ""))}</div>'
            "</div>"
        )
    return f'<div class="pc-lideres-grid">{"".join(cards)}</div>'


def _html_quase_la(itens: list[dict[str, Any]]) -> str:
    """Cards de quem está mais perto de conquistar a próxima medalha."""
    cards: list[str] = []
    for par in itens:
        item = par["item"]
        progresso = par["progresso"]
        nome = str(item.get("nome") or "—")
        foto = _data_uri(item.get("foto_path"), nome)
        percentual = max(0, min(100, int(progresso.get("percentual") or 0)))
        texto = _texto_progresso_medalha(progresso)
        cards.append(
            '<div class="pc-lider-card pc-quase-card">'
            '<div class="pc-lider-corpo">'
            f'<img class="pc-lider-foto" src="{foto}" alt="">'
            '<div class="pc-lider-textos">'
            f'<div class="pc-lider-nome">{html.escape(nome)}</div>'
            f'<div class="pc-lider-detalhe">{html.escape(texto)}</div>'
            "</div></div>"
            f'<div class="pc-progresso-barra"><span style="width:{percentual}%"></span></div>'
            "</div>"
        )
    return f'<div class="pc-quase-grid">{"".join(cards)}</div>'


def _grafico_evolucao_mensal(serie: list[dict[str, Any]]) -> go.Figure:
    rotulos = [str(m.get("rotulo") or "") for m in serie]
    serviu = [int(m.get("serviu") or 0) for m in serie]
    faltas = [int(m.get("faltas") or 0) for m in serie]
    figura = go.Figure()
    figura.add_trace(
        go.Scatter(
            x=rotulos,
            y=serviu,
            mode="lines+markers+text",
            text=[str(v) for v in serviu],
            textposition="top center",
            line=dict(color="#c9a227", width=3),
            marker=dict(size=9, color="#c9a227"),
            fill="tozeroy",
            fillcolor="rgba(201,162,39,.14)",
            name="Missas servidas",
            hovertemplate="%{x}: %{y} missa(s) servida(s)<extra></extra>",
        )
    )
    figura.add_trace(
        go.Scatter(
            x=rotulos,
            y=faltas,
            mode="lines+markers",
            line=dict(color="#e5534b", width=2, dash="dot"),
            marker=dict(size=6, color="#e5534b"),
            name="Faltas",
            hovertemplate="%{x}: %{y} falta(s)<extra></extra>",
        )
    )
    eixo_y: dict[str, Any] = {
        "rangemode": "tozero",
        "gridcolor": "rgba(128,128,128,.18)",
        "zeroline": False,
        "title": "Missas",
    }
    if max(serviu + faltas, default=0) <= 12:
        eixo_y["dtick"] = 1
    figura.update_layout(
        height=290,
        margin=dict(l=10, r=20, t=36, b=12),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(size=13, color="#9aa0a6"),
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        xaxis=dict(title=None),
        yaxis=eixo_y,
        hovermode="x unified",
    )
    return figura


def _render_secao_evolucao_mensal(ranking: list[dict[str, Any]]) -> None:
    """Seção "Evolução mensal": linha dos meses, sequência e comparação."""
    st.divider()
    _titulo_secao("graph-up-arrow", "Evolução mensal", 4)
    st.caption(
        "Acompanhe a linha de **missas servidas mês a mês**, a sequência de "
        "**meses seguidos** servindo e a **comparação com o mês anterior** "
        f"(qualquer pessoa do ranking ou todos juntos)."
    )
    try:
        participacoes = db.listar_participacoes()
    except db.ErroBanco as exc:
        st.warning(f"Não foi possível carregar a evolução mensal: {exc}")
        return
    nomes_por_id = {
        int(r["coroinha_id"]): str(r["nome"]) for r in ranking
    }
    if not nomes_por_id:
        return
    participacoes_ranking = [
        p for p in participacoes if int(p.get("coroinha_id") or 0) in nomes_por_id
    ]
    col_pessoa, col_meses = st.columns([2.0, 1.0], vertical_alignment="bottom")
    with col_pessoa:
        cid_sel = st.selectbox(
            "Pessoa",
            options=[0] + list(nomes_por_id),
            format_func=lambda cid: (
                "Todos os coroinhas e cerimoniários"
                if int(cid) == 0
                else nomes_por_id.get(int(cid), f"ID {cid}")
            ),
            key="ranking_evolucao_pessoa",
        )
    with col_meses:
        meses = st.selectbox(
            "Meses exibidos",
            options=(6, 12),
            index=0,
            key="ranking_evolucao_meses",
        )
    cid_filtro = int(cid_sel) if int(cid_sel) != 0 else None
    serie = ru.evolucao_mensal(
        participacoes_ranking, coroinha_id=cid_filtro, meses=int(meses)
    )
    resumo = ru.resumo_evolucao(serie)
    mes_atual = resumo["mes_atual"]
    mes_anterior = resumo["mes_anterior"]
    variacao = int(resumo["variacao_absoluta"])
    percentual = resumo["variacao_percentual"]
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "Meses seguidos servindo",
            f"{int(resumo['sequencia_meses'])} mês(es)",
            help="Quantidade de meses consecutivos com pelo menos uma missa servida, "
                 "contando a partir do último mês com registro.",
        )
    with col2:
        rotulo_atual = str(mes_atual.get("rotulo") or "mês atual")
        st.metric(
            f"Missas em {rotulo_atual}",
            int(mes_atual.get("serviu") or 0),
            delta=f"{variacao:+d} vs. {mes_anterior.get('rotulo') or 'mês anterior'}",
        )
    with col3:
        if percentual is None:
            comparativo_txt = "—"
        else:
            comparativo_txt = f"{float(percentual):+.1f}%".replace(".", ",")
        st.metric(
            "Comparação com mês anterior",
            comparativo_txt,
            help="Variação percentual das missas servidas em relação ao mês anterior.",
        )
    if resumo["tendencia"] == "subiu":
        frase_tendencia = (
            f"Subiu {abs(variacao)} missa(s) em relação a "
            f"{mes_anterior.get('rotulo') or 'mês anterior'}."
        )
    elif resumo["tendencia"] == "caiu":
        frase_tendencia = (
            f"Caiu {abs(variacao)} missa(s) em relação a "
            f"{mes_anterior.get('rotulo') or 'mês anterior'}."
        )
    else:
        frase_tendencia = (
            f"Manteve o mesmo total de {mes_anterior.get('rotulo') or 'mês anterior'}."
        )
    st.caption(
        f"{frase_tendencia} Mês anterior: {int(mes_anterior.get('serviu') or 0)} "
        f"missa(s) servida(s)."
    )
    st.plotly_chart(
        _grafico_evolucao_mensal(serie),
        theme="streamlit",
        key="grafico_evolucao_mensal",
        config={
            "displayModeBar": False,
            "displaylogo": False,
            "scrollZoom": False,
        },
    )


def _render_secao_exportacao_ranking(
    ranking: list[dict[str, Any]],
    dados_periodo: dict[str, Any],
    mapa_cargos: dict[int, str],
    ranking_tabela: list[dict[str, Any]] | None = None,
) -> None:
    """Exportação CSV/PDF, pôster do pódio e mensagem para WhatsApp.

    ``ranking`` é a ordem canônica do ranking (usada no pôster e na mensagem);
    ``ranking_tabela`` é a visão filtrada/ordenada exibida na tabela (usada no
    CSV e no PDF), preservando a posição original de cada pessoa quando
    presente em ``posicao_ranking``.
    """
    tabela = ranking if ranking_tabela is None else ranking_tabela
    st.divider()
    _titulo_secao("box-arrow-up", "Exportar e compartilhar o ranking", 4)
    st.caption(
        "Baixe a tabela filtrada/ordenada em **CSV** ou **PDF**, gere o "
        "**pôster do pódio** (imagem 1080×1350 para mural/WhatsApp) e copie a "
        "**mensagem pronta** para o grupo dos pais."
    )
    titulo = "Ranking & Performance"
    subtitulo = str(dados_periodo.get("rotulo") or "Todo o período")
    slug = _slug(subtitulo) or "periodo"

    col_csv, col_pdf = st.columns(2)
    with col_csv:
        try:
            csv_bytes = rr.gerar_csv_ranking(tabela, mapa_cargos)
        except ValueError as exc:
            st.warning(str(exc))
        else:
            st.download_button(
                "📥 Exportar tabela em CSV",
                data=csv_bytes,
                file_name=f"ranking_{slug}.csv",
                mime="text/csv",
                width="stretch",
                key="btn_exportar_ranking_csv",
                help="Arquivo CSV (separador ;) pronto para abrir no Excel.",
            )
    with col_pdf:
        try:
            pdf_bytes = rr.gerar_pdf_ranking(
                tabela,
                titulo=titulo,
                subtitulo=subtitulo,
                capela=CAPELA_PADRAO,
                mapa_cargos=mapa_cargos,
            )
        except Exception as exc:  # pragma: no cover - falha de geração de PDF
            st.warning(f"Não foi possível gerar o PDF do ranking: {exc}")
        else:
            st.download_button(
                "📄 Exportar tabela em PDF",
                data=pdf_bytes,
                file_name=f"ranking_{slug}.pdf",
                mime="application/pdf",
                width="stretch",
                key="btn_exportar_ranking_pdf",
                help="Relatório A4 paisagem com a tabela filtrada/ordenada "
                     "exibida na tela.",
            )

    _titulo_secao("image", "Pôster do pódio (1080×1350)", 5)
    top_podio = [r for r in ranking if int(r.get("serviu") or 0) > 0][:10]
    if not top_podio:
        st.info(
            "Ainda não há missas servidas para montar o pôster do pódio."
        )
    else:
        col_fundo, col_btn = st.columns([2.0, 1.0], vertical_alignment="bottom")
        with col_fundo:
            fundo_podio = st.selectbox(
                "Fundo do pôster do pódio",
                options=list(cg.FUNDOS_DESTAQUE),
                key="ranking_poster_fundo",
            )
        with col_btn:
            gerar_poster = st.button(
                "🖼️ Gerar pôster do pódio",
                key="btn_gerar_poster_podio",
                width="stretch",
                help="Gera a imagem do pódio (1º, 2º e 3º lugares + demais colocados) "
                     "para compartilhar no WhatsApp ou imprimir no mural.",
            )
        if gerar_poster:
            try:
                itens_poster = []
                for item in top_podio:
                    nome_item = str(item.get("nome") or "Coroinha")
                    foto_bytes, _ = _foto_do_coroinha(
                        item.get("foto_path"), nome_item
                    )
                    itens_poster.append(
                        (
                            nome_item,
                            foto_bytes,
                            int(item.get("serviu") or 0),
                            float(item.get("taxa_presenca") or 0),
                            _nome_medalha_principal(item),
                        )
                    )
                png_podio = _gerar_poster_podio_cached(
                    tuple(itens_poster),
                    titulo,
                    subtitulo,
                    CAPELA_PADRAO,
                    fundo_podio,
                )
            except Exception as exc:
                st.error(f"Não foi possível gerar o pôster do pódio: {exc}")
            else:
                st.session_state["ranking_poster_podio_png"] = png_podio
                st.session_state["ranking_poster_podio_meta"] = (
                    subtitulo,
                    fundo_podio,
                )
        png_salvo = st.session_state.get("ranking_poster_podio_png")
        meta_salva = st.session_state.get("ranking_poster_podio_meta")
        if png_salvo and meta_salva == (subtitulo, fundo_podio):
            meta = meta_salva
            st.image(
                png_salvo,
                caption=f"Pôster do pódio — {meta[0]} — {meta[1]}",
                width="stretch",
            )
            st.download_button(
                "📥 Baixar pôster do pódio (PNG)",
                data=png_salvo,
                file_name=f"poster_podio_{_slug(str(meta[0])) or 'periodo'}.png",
                mime="image/png",
                width="stretch",
                key="btn_baixar_poster_podio",
                help="Imagem 1080×1350 pronta para o WhatsApp ou para o mural.",
            )

    try:
        mensagem = rr.montar_mensagem_ranking(
            ranking, titulo=titulo, subtitulo=subtitulo, limite=5
        )
    except ValueError:
        mensagem = ""
    if mensagem:
        st.markdown("**Mensagem pronta para o grupo dos pais**")
        st.code(mensagem, language=None)


def _render_aba_ranking() -> None:
    _titulo_secao("trophy", "Ranking & Performance", 3)
    hoje = date.today()
    col_periodo, col_ativos = st.columns(
        [1.6, 1.4], vertical_alignment="bottom"
    )
    with col_periodo:
        periodo = st.selectbox(
            "Período do ranking",
            options=list(ru.PERIODOS),
            index=0,
            key="ranking_periodo",
            help="Filtra as missas e reuniões/ensaios considerados no pódio, "
                 "gráfico, tabela, líderes por categoria e evolução mensal. "
                 "As medalhas e a próxima medalha continuam sendo calculadas "
                 "sobre o histórico completo.",
        )
    with col_ativos:
        apenas_ativos = st.toggle(
            "Mostrar apenas coroinhas e cerimoniários ativos",
            value=False,
            key="ranking_apenas_ativos",
        )
    if periodo == "Personalizado":
        col_ini, col_fim = st.columns(2)
        with col_ini:
            data_inicio = st.date_input(
                "Data inicial",
                value=hoje.replace(day=1),
                format="DD/MM/YYYY",
                key="ranking_data_inicio",
            )
        with col_fim:
            data_fim = st.date_input(
                "Data final",
                value=hoje,
                format="DD/MM/YYYY",
                key="ranking_data_fim",
            )
        try:
            dados_periodo = ru.resolver_periodo(
                periodo, data_inicio, data_fim, hoje=hoje
            )
        except ValueError as exc:
            st.warning(f"{exc} Usando todo o período.")
            dados_periodo = ru.resolver_periodo(ru.PERIODO_PADRAO, hoje=hoje)
    else:
        dados_periodo = ru.resolver_periodo(periodo, hoje=hoje)

    ranking_completo = db.obter_ranking_performance(
        somente_ativos=apenas_ativos,
        data_inicio=dados_periodo["data_inicio"],
        data_fim=dados_periodo["data_fim"],
    )
    if dados_periodo["periodo"] != ru.PERIODO_PADRAO:
        # Certificados e fallback dos destaques precisam sempre do histórico
        # completo, independentemente do período filtrado no ranking.
        try:
            ranking_historico = db.obter_ranking_performance(
                somente_ativos=apenas_ativos
            )
        except db.ErroBanco:
            ranking_historico = ranking_completo
    else:
        ranking_historico = ranking_completo
    try:
        mapa_cargos = {
            int(c["id"]): db._cargo_seguro(c.get("cargo"))
            for c in db.listar_coroinhas()
        }
    except db.ErroBanco:
        mapa_cargos = {}
    ranking = [
        r
        for r in ranking_completo
        if not db.eh_coordenador(
            mapa_cargos.get(int(r["coroinha_id"]), db.CARGO_PADRAO)
        )
    ]
    if dados_periodo["periodo"] != ru.PERIODO_PADRAO:
        st.caption(
            f"📅 Período selecionado: **{dados_periodo['rotulo']}** — "
            "pódio, gráfico, tabela e líderes refletem apenas as participações "
            "desse período; as medalhas e a próxima medalha seguem sendo "
            "calculadas sobre o histórico completo."
        )
    if not ranking_completo:
        st.info(
            "Nenhum coroinha cadastrado ainda. Cadastre os coroinhas na aba "
            "'Coroinhas' para acompanhar o ranking."
        )
    else:
        if ranking:
            top = [r for r in ranking if int(r["serviu"]) > 0][:3]
            if top:
                _titulo_secao("trophy", "Pódio — quem mais serviu", 4)
                st.markdown(_html_podio(top), unsafe_allow_html=True)
                st.caption(
                    "Total de missas = presenças + substituições. Em caso de empate, fica à frente "
                    "quem tem menos faltas e, depois, a ordem alfabética."
                )
            else:
                st.info(
                    "Ainda não há participações registradas no período selecionado. "
                    "Faça a chamada na aba 'Chamada & Reuniões' para alimentar o ranking."
                )

            lideres = ru.lideres_por_categoria(ranking)
            if lideres:
                _titulo_secao("award", "Líderes por categoria", 4)
                st.markdown(
                    _html_lideres_categoria(lideres), unsafe_allow_html=True
                )

            quase = ru.quase_la(ranking, limite=5)
            if quase:
                _titulo_secao(
                    "hourglass-split", "Quase lá — próximas medalhas", 4
                )
                st.markdown(_html_quase_la(quase), unsafe_allow_html=True)

            _titulo_secao("bar-chart", "Ranking geral de participação", 4)
            col_espaco, col_grafico_toggle = st.columns(
                [3.0, 1.2], vertical_alignment="bottom"
            )
            with col_grafico_toggle:
                mostrar_todos = st.toggle(
                    "Mostrar todos no gráfico",
                    value=False,
                    key="ranking_grafico_todos",
                    help="Desligado exibe o Top 10; ligado exibe todos os "
                         "coroinhas/cerimoniários do ranking.",
                )
            estatisticas = ru.estatisticas_ranking(
                ranking, mostrar_todos=mostrar_todos
            )
            if mostrar_todos:
                st.caption(
                    f"Exibindo todos os {int(estatisticas['total'])} participantes • "
                    f"Média geral de {float(estatisticas['media']):.1f} missa(s) por integrante."
                )
            else:
                st.caption(
                    f"Top {len(estatisticas['itens'])} de {int(estatisticas['total'])} "
                    f"participantes • Média geral de "
                    f"{float(estatisticas['media']):.1f} missa(s) por integrante."
                )
            st.plotly_chart(
                _grafico_ranking(ranking, mostrar_todos=mostrar_todos),
                theme="streamlit",
                key="grafico_ranking",
                config={
                    "displayModeBar": False,
                    "displaylogo": False,
                    "scrollZoom": False,
                },
            )

            _titulo_secao("clipboard-data", "Tabela completa de assiduidade", 4)
            col_busca, col_cargo, col_ordem, col_dir = st.columns(
                [2.2, 1.2, 1.5, 1.0], vertical_alignment="bottom"
            )
            mapa_ordem = {
                "Missas servidas": "serviu",
                "Nome": "nome",
                "Substituições": "substituicoes",
                "Assiduidade": "taxa_presenca",
                "Faltas": "faltas",
                "Pontos Quiz": "pontos_quiz",
                "Reuniões/Ensaios": "reunioes_presentes",
            }
            with col_busca:
                busca = st.text_input(
                    "🔎 Buscar por nome",
                    key="ranking_busca",
                    placeholder="Digite parte do nome...",
                )
            with col_cargo:
                filtro_cargo = st.selectbox(
                    "Filtrar por cargo",
                    options=list(ru.FILTROS_CARGO),
                    key="ranking_filtro_cargo",
                )
            with col_ordem:
                ordem_rotulo = st.selectbox(
                    "Ordenar por",
                    options=list(mapa_ordem),
                    key="ranking_ordenar_por",
                )
            with col_dir:
                ordem_decrescente = st.toggle(
                    "Decrescente",
                    value=True,
                    key="ranking_ordem_decrescente",
                )
            ranking_exibido = ru.ordenar_ranking(
                ru.filtrar_ranking(
                    ranking,
                    busca=busca,
                    cargo=filtro_cargo,
                    mapa_cargos=mapa_cargos,
                ),
                mapa_ordem[ordem_rotulo],
                descendente=ordem_decrescente,
            )
            if not ranking_exibido:
                st.info(
                    "Nenhum coroinha ou cerimoniário encontrado com a busca/filtro "
                    "de cargo atual."
                )
            else:
                st.caption(
                    f"Exibindo {len(ranking_exibido)} de {len(ranking)} participante(s)."
                )
                linhas = "".join(
                    _linha_tabela_ranking(posicao, item)
                    for posicao, item in enumerate(ranking_exibido, start=1)
                )
                st.markdown(
                    '<div class="pc-tabela-wrap"><table class="pc-tabela">'
                    "<thead><tr>"
                    '<th class="pc-num">#</th><th>Foto</th><th>Nome</th>'
                    "<th>Medalhas / Conquistas e Próxima Medalha</th>"
                    '<th class="pc-num">Total de Vezes que Serviu</th>'
                    '<th class="pc-num">Substituições Feitas</th>'
                    '<th class="pc-num">Faltas</th>'
                    '<th class="pc-num">Taxa de Assiduidade (%)</th>'
                    '<th class="pc-num">Reuniões/Ensaios</th>'
                    '<th class="pc-num">🎯 Pontos Quiz (bônus)</th>'
                    f"</tr></thead><tbody>{linhas}</tbody></table></div>",
                    unsafe_allow_html=True,
                )
            st.caption(
                "Taxa de assiduidade = vezes que serviu ÷ (vezes que serviu + faltas). "
                "“—” indica coroinha sem nenhuma participação registrada. "
                "Os **Pontos Quiz** são um bônus separado conquistado na aba "
                "'Formação & Quiz' e **não alteram** o total oficial de missas servidas "
                "nem a ordem do ranking. Cerimoniários participam normalmente do "
                "ranking e das medalhas junto com os coroinhas. Coordenadores não "
                "participam da competição de assiduidade, mas podem emitir certificado "
                "abaixo."
            )
            with st.expander("🏅 Como conquistar as medalhas"):
                for medalha in conquistas.MEDALHAS:
                    st.markdown(
                        f"{medalha['icone']} **{medalha['nome']}** — {medalha['descricao']}"
                    )
            _render_secao_evolucao_mensal(ranking)
            posicoes_ranking = {
                int(item["coroinha_id"]): posicao
                for posicao, item in enumerate(ranking, start=1)
            }
            ranking_tabela = [
                dict(
                    item,
                    posicao_ranking=posicoes_ranking.get(
                        int(item["coroinha_id"]), 0
                    ),
                )
                for item in ranking_exibido
            ]
            _render_secao_exportacao_ranking(
                ranking, dados_periodo, mapa_cargos, ranking_tabela
            )
        else:
            st.info(
                "Nenhum coroinha disponível para o ranking (apenas coordenadores "
                "cadastrados). Os certificados dos coordenadores continuam "
                "disponíveis abaixo."
            )
        _render_secao_certificados(ranking_historico)

    _render_secao_destaques_mes(ranking_historico)
    _render_secao_backup()


# ---------------------------------------------------------------------------
# Aba 4 — Cadastro de Coroinhas
# ---------------------------------------------------------------------------

FILTRO_TODOS = "Todos"
FILTRO_NOVATOS = "🆕 Novatos (< 6 meses)"
FILTRO_VETERANOS = "🎖️ Veteranos (3+ anos)"
FILTRO_CERIMONIARIOS = "🕯️ Cerimoniários"
FILTRO_COORDENADORES = "👔 Coordenadores"
FILTROS_TEMPO_PASTORAL: tuple[str, ...] = (
    FILTRO_TODOS,
    FILTRO_NOVATOS,
    FILTRO_VETERANOS,
    FILTRO_CERIMONIARIOS,
    FILTRO_COORDENADORES,
)


def _filtrar_por_tempo_pastoral(
    coroinhas: list[dict[str, Any]], filtro: str
) -> list[dict[str, Any]]:
    """Filtro rápido por tempo de pastoral e por cargo."""
    if filtro == FILTRO_NOVATOS:
        return [
            c
            for c in coroinhas
            if (m := _meses_totais_pastoral(c.get("data_ingresso"))) is not None
            and m < 6
        ]
    if filtro == FILTRO_VETERANOS:
        return [
            c
            for c in coroinhas
            if (m := _meses_totais_pastoral(c.get("data_ingresso"))) is not None
            and m >= 36
        ]
    if filtro == FILTRO_CERIMONIARIOS:
        return [c for c in coroinhas if db.eh_cerimoniario(c)]
    if filtro == FILTRO_COORDENADORES:
        return [c for c in coroinhas if db.eh_coordenador(c)]
    return list(coroinhas)


def _texto_idade(data_nascimento: Any) -> str | None:
    """Devolve 'X anos e Y meses' (ou a data) para exibir no card."""
    if not data_nascimento:
        return None
    idade = _meses_desde(_data_nascimento_de_texto(data_nascimento))
    if idade is None:
        return _data_br(data_nascimento)
    anos, meses = idade
    if anos == 0 and meses == 0:
        return "menos de 1 mês"
    texto = f"{anos} ano" + ("" if anos == 1 else "s")
    if meses:
        texto += f" e {meses} " + ("mês" if meses == 1 else "meses")
    return texto


def _html_texto_idade(data_nascimento: Any) -> str:
    """Versão com ícone vetorial da idade para cards e listas."""
    texto = _texto_idade(data_nascimento)
    if not texto:
        return ""
    return (
        '<i class="bi bi-cake pc-info-icone" aria-hidden="true"></i> '
        f"{html.escape(texto)}"
    )


def _abrir_edicao_coroinha(cid: int) -> None:
    """Abre o formulário de edição do coroinha (usado nos modos Cards e Lista)."""
    st.session_state["_editar_coroinha_id"] = cid
    st.session_state["_editar_versao"] = int(
        st.session_state.get("_editar_versao", 0)
    ) + 1
    st.rerun()


def _alternar_status_coroinha(cid: int, nome: str, ativo: bool) -> None:
    """Inativa ou reativa o coroinha (usado nos modos Cards e Lista)."""
    try:
        atualizado = db.atualizar_status_coroinha(cid, not ativo)
    except db.ErroBanco as exc:
        _definir_flash("error", f"Não foi possível atualizar o status: {exc}")
    else:
        if atualizado:
            acao = "inativado(a)" if ativo else "ativado(a)"
            _definir_flash("info", f"{nome} foi {acao} com sucesso.")
        else:
            _definir_flash("error", "Não foi possível atualizar o status do coroinha.")
    st.rerun()


def _coroinha_para_busca(coroinha: dict[str, Any]) -> str:
    """Texto normalizado (sem acentos e minúsculo) para a busca de coroinhas."""
    partes = [
        coroinha.get("nome"),
        coroinha.get("nome_pai"),
        coroinha.get("nome_mae"),
        coroinha.get("telefone_pais"),
    ]
    texto = " ".join(str(p or "") for p in partes)
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return " ".join(sem_acento.casefold().split())


def _filtrar_coroinhas(
    coroinhas: list[dict[str, Any]], busca: str
) -> list[dict[str, Any]]:
    """Filtra coroinhas por nome ou dados do responsável, sem diferenciar acentos."""
    termo = _coroinha_para_busca({"nome": busca})
    if not termo:
        return list(coroinhas)
    partes = termo.split()
    return [
        coroinha
        for coroinha in coroinhas
        if all(parte in _coroinha_para_busca(coroinha) for parte in partes)
    ]


OPCOES_TAMANHO_TUNICA: tuple[str, ...] = (*db.TAMANHOS_TUNICA, db.TAMANHO_TUNICA_PADRAO)


def _tamanho_tunica_coroinha(coroinha: dict[str, Any]) -> str:
    """Tamanho da túnica informado (vazio quando ainda não informado)."""
    tamanho = str(coroinha.get("tamanho_tunica") or "").strip()
    if not tamanho or tamanho == db.TAMANHO_TUNICA_PADRAO:
        return ""
    return tamanho


def _html_tag_tunica(coroinha: dict[str, Any]) -> str:
    """Tag com o tamanho da túnica quando informado."""
    tamanho = _tamanho_tunica_coroinha(coroinha)
    if not tamanho:
        return ""
    return (
        '<span class="pc-tag pc-tag-tunica">'
        '<i class="bi bi-bag-check" aria-hidden="true"></i> '
        f"Túnica: {html.escape(tamanho)}</span>"
    )


def _html_pendencias_coroinha(coroinha: dict[str, Any]) -> str:
    """Tag de aviso quando o cadastro está incompleto."""
    pendencias = cau.pendencias_coroinha(coroinha)
    if not pendencias:
        return ""
    detalhe = html.escape(
        "Cadastro incompleto: " + "; ".join(pendencias), quote=True
    )
    return (
        f'<span class="pc-tag pc-tag-pendencia" title="{detalhe}">'
        '<i class="bi bi-exclamation-triangle" aria-hidden="true"></i> '
        f"Incompleto ({len(pendencias)})</span>"
    )


def _abrir_ficha_coroinha(cid: int) -> None:
    st.session_state["_ficha_coroinha_id"] = int(cid)
    st.rerun()


def _fechar_ficha_coroinha() -> None:
    st.session_state.pop("_ficha_coroinha_id", None)
    st.rerun()


def _render_ficha_coroinha(
    coroinha: dict[str, Any],
    ranking_item: dict[str, Any] | None,
    posicao_ranking: int | None,
    total_ranking: int,
    participacoes: list[dict[str, Any]],
    reunioes: list[dict[str, Any]],
    presencas_reunioes: list[dict[str, Any]],
) -> None:
    """Ficha completa do coroinha: contatos, frequência, medalhas e ranking."""
    cid = int(coroinha["id"])
    nome = str(coroinha.get("nome") or "—")
    resumo = cau.resumo_ficha(
        coroinha, ranking_item, participacoes, reunioes, presencas_reunioes
    )
    with st.container(border=True):
        col_foto, col_dados = st.columns(
            [1, 3.4], vertical_alignment="top", gap="medium"
        )
        with col_foto:
            _mostrar_foto(coroinha.get("foto_path"), nome, width=150)
            if not coroinha.get("ativo"):
                st.caption("🚫 Cadastro inativo")
        with col_dados:
            st.markdown(f"### 👦👧 {html.escape(nome)}")
            st.markdown(_html_tags_coroinha(coroinha), unsafe_allow_html=True)
            pendencias = cau.pendencias_coroinha(coroinha)
            if pendencias:
                st.warning(
                    "⚠️ Cadastro incompleto: " + ", ".join(pendencias) + "."
                )
            contatos: list[str] = []
            if coroinha.get("nome_pai"):
                contatos.append(f"**Pai:** {html.escape(str(coroinha['nome_pai']))}")
            if coroinha.get("nome_mae"):
                contatos.append(f"**Mãe:** {html.escape(str(coroinha['nome_mae']))}")
            if coroinha.get("telefone_pais"):
                contatos.append(
                    "**Telefone/WhatsApp:** "
                    f"{html.escape(str(coroinha['telefone_pais']))}"
                )
            if not contatos:
                contatos.append("Sem contatos cadastrados.")
            st.markdown("  \n".join(contatos))

            detalhes: list[str] = [
                f"**Função na pastoral:** {db._cargo_seguro(coroinha.get('cargo'))}"
            ]
            tempo = calcular_tempo_pastoral(coroinha.get("data_ingresso"))
            if tempo:
                detalhes.append(f"**Tempo de pastoral:** {tempo}")
            if coroinha.get("data_ingresso"):
                detalhes.append(
                    f"**Ingresso/Investidura:** {_data_br(coroinha.get('data_ingresso'))}"
                )
            if coroinha.get("data_nascimento"):
                texto_idade = _texto_idade(coroinha.get("data_nascimento"))
                detalhes.append(
                    f"**Nascimento:** {_data_br(coroinha.get('data_nascimento'))}"
                    + (f" ({texto_idade})" if texto_idade else "")
                )
            aniversario = resumo.get("proximo_aniversario") or {}
            if aniversario.get("data"):
                dias = int(aniversario.get("dias") or 0)
                if dias == 0:
                    quando = "é hoje! 🎉"
                elif dias == 1:
                    quando = "falta 1 dia"
                else:
                    quando = f"faltam {dias} dias"
                detalhes.append(
                    "**Próximo aniversário:** "
                    f"{_data_br(aniversario.get('data'))} ({quando})"
                )
            tamanho = _tamanho_tunica_coroinha(coroinha)
            if tamanho:
                detalhes.append(f"**Tamanho da túnica:** {tamanho}")
            st.markdown("  \n".join(detalhes))

            col_whats, col_editar, col_fechar = st.columns(3)
            with col_whats:
                url_whatsapp = _whatsapp_url(coroinha.get("telefone_pais"), nome)
                if url_whatsapp:
                    st.link_button(
                        "💬 WhatsApp do responsável",
                        url_whatsapp,
                        width="stretch",
                        key=f"link_whatsapp_ficha_{cid}",
                    )
                else:
                    st.button(
                        "💬 WhatsApp",
                        disabled=True,
                        width="stretch",
                        key=f"btn_whatsapp_ficha_{cid}",
                        help="Sem telefone cadastrado para o WhatsApp.",
                    )
            with col_editar:
                if st.button(
                    "✏️ Editar cadastro",
                    key=f"btn_editar_ficha_{cid}",
                    width="stretch",
                ):
                    st.session_state.pop("_ficha_coroinha_id", None)
                    _abrir_edicao_coroinha(cid)
            with col_fechar:
                if st.button(
                    "✖️ Fechar ficha",
                    key=f"btn_fechar_ficha_{cid}",
                    width="stretch",
                ):
                    _fechar_ficha_coroinha()

        st.divider()
        _titulo_secao("bar-chart", "Frequência em Missas", 5)
        col_serviu, col_presentes, col_faltas, col_taxa = st.columns(4)
        col_serviu.metric("Missas servidas", resumo["serviu"])
        col_presentes.metric("Presenças", resumo["presentes"])
        col_faltas.metric("Faltas", resumo["faltas"])
        col_taxa.metric("Taxa de presença", _formatar_taxa(resumo["taxa_presenca"]))
        infos_missas: list[str] = []
        ultima_missa = resumo.get("ultima_missa")
        if ultima_missa:
            complemento = ""
            if ultima_missa.get("funcao"):
                complemento += f" • {html.escape(ultima_missa['funcao'])}"
            if ultima_missa.get("capela"):
                complemento += f" • {html.escape(ultima_missa['capela'])}"
            infos_missas.append(
                f"**Última missa:** {_data_br(ultima_missa['data'])} — "
                f"{html.escape(ultima_missa['status'])}{complemento}"
            )
        proxima_missa = resumo.get("proxima_missa")
        if proxima_missa:
            complemento = ""
            if proxima_missa.get("funcao"):
                complemento += f" • {html.escape(proxima_missa['funcao'])}"
            if proxima_missa.get("capela"):
                complemento += f" • {html.escape(proxima_missa['capela'])}"
            infos_missas.append(
                f"**Próxima missa escalada:** {_data_br(proxima_missa['data'])}"
                f"{complemento}"
            )
        if not infos_missas:
            infos_missas.append("Sem participações em missas registradas.")
        st.markdown("  \n".join(infos_missas))

        _titulo_secao("people", "Frequência em Reuniões / Ensaios", 5)
        col_r1, col_r2, col_r3 = st.columns(3)
        col_r1.metric("Presenças", resumo["reunioes_presentes"])
        col_r2.metric("Reuniões registradas", resumo["total_reunioes"])
        col_r3.metric(
            "Taxa de presença", _formatar_taxa(resumo["taxa_reunioes"])
        )
        ultima_reuniao = resumo.get("ultima_reuniao")
        if ultima_reuniao:
            tema = (
                f" — {html.escape(ultima_reuniao['tema'])}"
                if ultima_reuniao.get("tema")
                else ""
            )
            st.caption(
                "Última reunião/ensaio presente: "
                f"{_data_br(ultima_reuniao['data'])}{tema}"
            )
        else:
            st.caption("Sem presenças em reuniões/ensaios registradas.")

        _titulo_secao("trophy", "Medalhas, Quiz e Ranking", 5)
        col_quiz, col_posicao, col_medalhas = st.columns(3)
        col_quiz.metric("Pontos no Quiz", resumo["pontos_quiz"])
        if db.eh_coordenador(coroinha):
            col_posicao.metric("Posição no ranking", "—")
            col_posicao.caption("Coordenadores não participam do ranking.")
        elif posicao_ranking is not None and total_ranking:
            col_posicao.metric(
                "Posição no ranking", f"{posicao_ranking}º de {total_ranking}"
            )
        else:
            col_posicao.metric("Posição no ranking", "—")
        col_medalhas.metric(
            "Medalhas conquistadas", len(resumo.get("medalhas") or [])
        )
        medalhas_html = _html_medalhas(resumo.get("medalhas"))
        if medalhas_html:
            st.markdown(medalhas_html, unsafe_allow_html=True)
        else:
            st.caption("Nenhuma medalha conquistada ainda.")
        progresso_html = _html_progresso_medalha(
            {"proxima_medalha": resumo.get("proxima_medalha")}
        )
        if progresso_html:
            st.markdown(progresso_html, unsafe_allow_html=True)


def _card_coroinha(
    coroinha: dict[str, Any], desempenho: dict[str, Any] | None = None
) -> None:
    cid = int(coroinha["id"])
    nome = str(coroinha["nome"] or "—")
    ativo = bool(coroinha["ativo"])
    with st.container(border=True):
        col_foto, col_dados = st.columns([1, 2.1], vertical_alignment="top", gap="small")
        with col_foto:
            _mostrar_foto(coroinha.get("foto_path"), nome, width=112)
        with col_dados:
            selo = "" if ativo else ' <span class="pc-inativo">inativo</span>'
            st.markdown(
                "<div style='font-size:1.08rem;font-weight:700;line-height:1.25'>"
                f"{html.escape(nome)}{selo}</div>",
                unsafe_allow_html=True,
            )
            st.markdown(_html_tags_coroinha(coroinha), unsafe_allow_html=True)
            medalhas_html = _html_medalhas(
                (desempenho or {}).get("medalhas") or []
            )
            if medalhas_html:
                st.markdown(medalhas_html, unsafe_allow_html=True)
            informacoes: list[str] = []
            idade_html = _html_texto_idade(coroinha.get("data_nascimento"))
            tempo_pastoral_html = _html_texto_tempo_pastoral(
                coroinha.get("data_ingresso")
            )
            linha_idade = " &nbsp;•&nbsp; ".join(
                item for item in (idade_html, tempo_pastoral_html) if item
            )
            if linha_idade:
                informacoes.append(linha_idade)
            if coroinha.get("nome_pai"):
                informacoes.append(
                    '<i class="bi bi-person pc-info-icone" aria-hidden="true"></i> '
                    f"Pai: {html.escape(str(coroinha['nome_pai']))}"
                )
            if coroinha.get("nome_mae"):
                informacoes.append(
                    '<i class="bi bi-person pc-info-icone" aria-hidden="true"></i> '
                    f"Mãe: {html.escape(str(coroinha['nome_mae']))}"
                )
            if coroinha.get("telefone_pais"):
                informacoes.append(
                    '<i class="bi bi-whatsapp pc-info-icone" aria-hidden="true"></i> '
                    f"{html.escape(str(coroinha['telefone_pais']))}"
                )
            if not informacoes:
                informacoes.append("Sem informações complementares.")
            st.markdown(
                '<div class="pc-card-info">' + "<br>".join(informacoes) + "</div>",
                unsafe_allow_html=True,
            )

        url_whatsapp = _whatsapp_url(coroinha.get("telefone_pais"), nome)
        if url_whatsapp:
            st.link_button(
                "💬 WhatsApp do responsável", url_whatsapp, width="stretch",
                key=f"link_whatsapp_{cid}",
            )
        else:
            st.caption("📵 Sem telefone cadastrado para o WhatsApp.")

        col_ficha, col_editar, col_status = st.columns(3)
        with col_ficha:
            if st.button(
                "📋 Ver ficha", key=f"btn_ficha_coroinha_{cid}", width="stretch",
                help="Frequência em missas e reuniões, última participação, "
                     "medalhas, ranking, Quiz, tempo de pastoral e contatos.",
            ):
                _abrir_ficha_coroinha(cid)
        with col_editar:
            if st.button(
                "✏️ Editar", key=f"btn_editar_coroinha_{cid}", width="stretch",
                help="Alterar telefone, nome, data de nascimento, pais, experiência, "
                     "disponibilidade, túnica, foto ou avatar.",
            ):
                _abrir_edicao_coroinha(cid)
        with col_status:
            rotulo = "🚫 Inativar" if ativo else "✅ Ativar"
            if st.button(
                rotulo, key=f"btn_status_coroinha_{cid}", width="stretch",
                help="Coroinhas inativos não aparecem nas opções da montagem de escala, "
                     "mas continuam no histórico e no ranking.",
            ):
                _alternar_status_coroinha(cid, nome, ativo)


def _linha_coroinha_lista(coroinha: dict[str, Any]) -> None:
    """Exibe um coroinha no modo compacto de lista com ações rápidas."""
    cid = int(coroinha["id"])
    nome = str(coroinha["nome"] or "—")
    ativo = bool(coroinha["ativo"])
    with st.container(border=True):
        col_foto, col_info, col_acoes = st.columns(
            [0.5, 3.9, 3.8], vertical_alignment="center", gap="small"
        )
        with col_foto:
            _mostrar_foto(coroinha.get("foto_path"), nome, width=40)
        with col_info:
            nivel = db._nivel_experiencia_seguro(coroinha.get("nivel_experiencia"))
            icone_nivel = '<i class="bi bi-award" aria-hidden="true"></i>'
            _, classe_nivel = {
                "Experiente": (icone_nivel, "pc-tag-experiente"),
                "Intermediário": (icone_nivel, "pc-tag-intermediario"),
                "Iniciante": (icone_nivel, "pc-tag-iniciante"),
            }.get(nivel, (icone_nivel, "pc-tag-intermediario"))
            selo = "" if ativo else ' <span class="pc-inativo">inativo</span>'
            idade_html = _html_texto_idade(coroinha.get("data_nascimento"))
            idade_html = (
                f'<span class="pc-lista-idade">{idade_html}</span>'
                if idade_html
                else ""
            )
            tempo_html = _html_texto_tempo_pastoral(coroinha.get("data_ingresso"))
            tempo_html = (
                f'<span class="pc-lista-idade">{tempo_html}</span>'
                if tempo_html
                else ""
            )
            selo_tempo_html = _html_selo_tempo_pastoral(coroinha.get("data_ingresso"))
            selo_cargo_html = _html_selo_cargo(coroinha)
            tag_tunica_html = _html_tag_tunica(coroinha)
            tag_pendencia_html = _html_pendencias_coroinha(coroinha)
            pai = str(coroinha.get("nome_pai") or "").strip() or "—"
            mae = str(coroinha.get("nome_mae") or "").strip() or "—"
            telefone = str(coroinha.get("telefone_pais") or "").strip() or "—"
            st.markdown(
                '<div class="pc-lista-topo">'
                f'<span class="pc-lista-nome">{html.escape(nome)}</span>{selo}'
                f"{selo_cargo_html}"
                f'<span class="pc-tag {classe_nivel}">{icone_nivel} {html.escape(nivel)}</span>'
                f"{selo_tempo_html}{tag_tunica_html}{tag_pendencia_html}"
                f"{idade_html}{tempo_html}</div>"
                '<div class="pc-lista-info">'
                '<i class="bi bi-person pc-info-icone" aria-hidden="true"></i> '
                f"Pai: {html.escape(pai)} &nbsp;•&nbsp; "
                '<i class="bi bi-person pc-info-icone" aria-hidden="true"></i> '
                f"Mãe: {html.escape(mae)} &nbsp;•&nbsp; "
                '<i class="bi bi-whatsapp pc-info-icone" aria-hidden="true"></i> '
                f"{html.escape(telefone)}</div>",
                unsafe_allow_html=True,
            )
        with col_acoes:
            col_whats, col_ficha, col_editar, col_status = st.columns(
                [1.0, 0.95, 0.9, 1.0], vertical_alignment="center", gap="small"
            )
            with col_whats:
                url_whatsapp = _whatsapp_url(coroinha.get("telefone_pais"), nome)
                if url_whatsapp:
                    st.link_button(
                        "💬 WhatsApp", url_whatsapp, width="stretch",
                        key=f"link_whatsapp_lista_{cid}",
                    )
                else:
                    st.button(
                        "💬 WhatsApp", disabled=True, width="stretch",
                        key=f"btn_whatsapp_lista_{cid}",
                        help="Sem telefone cadastrado para o WhatsApp.",
                    )
            with col_ficha:
                if st.button(
                    "📋 Ficha", key=f"btn_ficha_lista_{cid}", width="stretch",
                    help="Frequência em missas e reuniões, última participação, "
                         "medalhas, ranking, Quiz, tempo de pastoral e contatos.",
                ):
                    _abrir_ficha_coroinha(cid)
            with col_editar:
                if st.button(
                    "✏️ Editar", key=f"btn_editar_lista_{cid}", width="stretch",
                    help="Alterar telefone, nome, data de nascimento, pais, experiência, "
                         "disponibilidade, túnica, foto ou avatar.",
                ):
                    _abrir_edicao_coroinha(cid)
            with col_status:
                rotulo = "🚫 Inativar" if ativo else "✅ Ativar"
                if st.button(
                    rotulo, key=f"btn_status_lista_{cid}", width="stretch",
                    help="Coroinhas inativos não aparecem nas opções da montagem de escala, "
                         "mas continuam no histórico e no ranking.",
                ):
                    _alternar_status_coroinha(cid, nome, ativo)


def _render_edicao_coroinha(coroinha: dict[str, Any]) -> None:
    """Formulário para editar os dados cadastrais, experiência, disponibilidade e foto."""
    cid = int(coroinha["id"])
    nome_atual = str(coroinha["nome"] or "")
    nascimento_atual = _data_nascimento_de_texto(coroinha.get("data_nascimento"))
    if nascimento_atual is not None and not (
        date(1950, 1, 1) <= nascimento_atual <= date.today()
    ):
        nascimento_atual = None
    ingresso_atual = _data_ingresso_para_date(coroinha.get("data_ingresso"))
    if ingresso_atual is not None and not (
        date(1950, 1, 1) <= ingresso_atual <= date.today()
    ):
        ingresso_atual = None
    foto_atual = coroinha.get("foto_path")
    cargo_atual = db._cargo_seguro(coroinha.get("cargo"))
    versao_edicao = int(st.session_state.get("_editar_versao", 0))
    sufixo = f"{cid}_{versao_edicao}"

    st.markdown(f"**✏️ Editar coroinha: {nome_atual}**")
    col_foto, col_modo = st.columns([1, 3.0], gap="medium", vertical_alignment="top")
    with col_foto:
        _mostrar_foto(foto_atual, nome_atual, width=120)
        st.caption("Foto atual")
    with col_modo:
        e_modo_foto = st.radio(
            "Foto do coroinha",
            options=list(MODOS_FOTO),
            horizontal=True,
            key=f"edit_foto_modo_{sufixo}",
            help="Mantenha a foto real ou crie um avatar personalizado "
                 "(Ilustração Rápida offline ou Estilo 3D Animação Disney/Pixar).",
        )
        e_foto = None
        e_remover_foto = False
        e_ajustar_foto_atual = False
        if e_modo_foto == MODO_FOTO_REAL:
            e_foto = st.file_uploader(
                "Trocar foto (opcional)",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"edit_foto_{sufixo}",
                help="Envie uma nova foto para substituir a atual e ajuste o "
                     "enquadramento/zoom do rosto antes de salvar.",
            )
            e_ajustar_foto_atual = st.checkbox(
                "✂️ Ajustar / dar zoom na foto atual",
                value=False,
                disabled=not foto_atual or e_foto is not None,
                key=f"edit_ajustar_foto_atual_{sufixo}",
                help="Carrega a foto já salva (do Supabase ou da pasta local) "
                     "para recortar e aproximar o rosto.",
            )
            e_remover_foto = st.checkbox(
                "Remover foto atual (usar avatar com as iniciais)",
                value=False,
                disabled=not foto_atual,
                key=f"edit_remover_foto_{sufixo}",
            )
    avatar_edit: dict[str, Any] | None = None
    if e_modo_foto == MODO_AVATAR:
        avatar_edit = _render_avatar_builder(f"edit_avatar_{sufixo}")

    foto_edit_enquadrada: Image.Image | None = None
    if e_modo_foto == MODO_FOTO_REAL:
        if e_foto is not None:
            try:
                imagem_foto_edit = _imagem_pil_de_foto(e_foto)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.markdown("**✂️ Enquadramento da nova foto**")
                assinatura_foto = hashlib.md5(e_foto.getvalue()).hexdigest()[:8]
                foto_edit_enquadrada = ajustar_enquadramento_foto(
                    imagem_foto_edit,
                    f"edit_crop_{sufixo}_{assinatura_foto}",
                )
        elif e_ajustar_foto_atual and foto_atual:
            imagem_foto_atual = _carregar_foto_para_recorte(
                foto_atual, nome_atual
            )
            if imagem_foto_atual is None:
                st.warning(
                    "Não foi possível carregar a foto atual para ajuste. "
                    "Tente novamente ou envie uma nova foto."
                )
            else:
                st.markdown("**✂️ Ajuste da foto atual**")
                foto_edit_enquadrada = ajustar_enquadramento_foto(
                    imagem_foto_atual, f"edit_crop_atual_{sufixo}"
                )

    with st.form(f"form_editar_coroinha_{sufixo}", border=True):
        with st.container():
            e_nome = st.text_input(
                "Nome completo", value=nome_atual, key=f"edit_nome_{sufixo}"
            )
            col_nasc, col_tel = st.columns(2)
            with col_nasc:
                e_nascimento = st.date_input(
                    "Data de Nascimento",
                    value=nascimento_atual,
                    min_value=date(1950, 1, 1),
                    max_value=date.today(),
                    format="DD/MM/YYYY",
                    key=f"edit_nascimento_{sufixo}",
                )
            with col_tel:
                e_telefone = st.text_input(
                    "Telefone/WhatsApp dos Pais",
                    value=str(coroinha.get("telefone_pais") or ""),
                    placeholder="(11) 99999-9999",
                    key=f"edit_telefone_{sufixo}",
                )
            col_ingresso, col_limpar_ingresso = st.columns(
                [2.1, 1.1], vertical_alignment="bottom"
            )
            with col_ingresso:
                e_data_ingresso = st.text_input(
                    "📅 Data de Ingresso / Investidura na Pastoral",
                    value=(
                        ingresso_atual.strftime("%d/%m/%Y")
                        if ingresso_atual is not None
                        else ""
                    ),
                    placeholder="DD/MM/AAAA ou apenas AAAA",
                    key=f"edit_data_ingresso_{sufixo}",
                    help="Opcional. Aceita a data completa (DD/MM/AAAA) ou apenas o "
                         "ano (AAAA) se não souber o dia exato.",
                )
            with col_limpar_ingresso:
                e_limpar_ingresso = st.checkbox(
                    "Limpar data de ingresso",
                    value=False,
                    disabled=ingresso_atual is None,
                    key=f"edit_limpar_ingresso_{sufixo}",
                )
            col_cargo, col_tunica = st.columns([1.4, 1.0])
            with col_cargo:
                e_cargo = st.selectbox(
                    "🎖️ Função na Pastoral / Cargo",
                    options=list(db.CARGOS),
                    index=list(db.CARGOS).index(cargo_atual),
                    key=f"edit_cargo_{sufixo}",
                    help="Coroinha e Cerimoniário(a) participam das funções litúrgicas; "
                         "Cerimoniário(a) tem prioridade máxima nas funções de liderança "
                         "e atua como mentor(a) nas Missas Solenes. Coordenador(a) e "
                         "Coordenador(a) Geral ficam responsáveis pela equipe e não entram "
                         "no sorteio automático das funções.",
                )
            with col_tunica:
                tamanho_atual = str(
                    coroinha.get("tamanho_tunica") or db.TAMANHO_TUNICA_PADRAO
                )
                if tamanho_atual not in OPCOES_TAMANHO_TUNICA:
                    tamanho_atual = db.TAMANHO_TUNICA_PADRAO
                e_tamanho_tunica = st.selectbox(
                    "👕 Tamanho da Túnica",
                    options=list(OPCOES_TAMANHO_TUNICA),
                    index=list(OPCOES_TAMANHO_TUNICA).index(tamanho_atual),
                    key=f"edit_tamanho_tunica_{sufixo}",
                    help="Tamanho da túnica/veste usada pelo coroinha (também "
                         "aparece em Sacristia & Caixa).",
                )
            col_pai, col_mae = st.columns(2)
            with col_pai:
                e_pai = st.text_input(
                    "Nome do Pai",
                    value=str(coroinha.get("nome_pai") or ""),
                    key=f"edit_pai_{sufixo}",
                )
            with col_mae:
                e_mae = st.text_input(
                    "Nome da Mãe",
                    value=str(coroinha.get("nome_mae") or ""),
                    key=f"edit_mae_{sufixo}",
                )
            col_nivel, col_restricao, col_indisponivel = st.columns([1.05, 1.15, 1.15])
            with col_nivel:
                nivel_atual = db._nivel_experiencia_seguro(
                    coroinha.get("nivel_experiencia")
                )
                e_nivel = st.selectbox(
                    "Nível de Experiência",
                    options=list(db.NIVEIS_EXPERIENCIA),
                    index=list(db.NIVEIS_EXPERIENCIA).index(nivel_atual),
                    key=f"edit_nivel_{sufixo}",
                )
            with col_restricao:
                disponibilidade_atual = ei.classificar_disponibilidade(
                    coroinha.get("restricoes_dias")
                )
                e_restricoes = st.selectbox(
                    "Disponibilidade de Dias",
                    options=list(ei.OPCOES_DISPONIBILIDADE),
                    index=list(ei.OPCOES_DISPONIBILIDADE).index(disponibilidade_atual),
                    key=f"edit_restricoes_{sufixo}",
                    help="Todos os dias, Apenas Domingos ou Apenas Sábados.",
                )
            with col_indisponivel:
                indisponivel_atual = _data_nascimento_de_texto(
                    coroinha.get("indisponivel_ate")
                )
                if indisponivel_atual is not None and not (
                    date(1950, 1, 1) <= indisponivel_atual <= date(2100, 12, 31)
                ):
                    indisponivel_atual = None
                e_indisponivel = st.date_input(
                    "Em viagem / Indisponível até",
                    value=indisponivel_atual,
                    min_value=date(1950, 1, 1),
                    max_value=date(2100, 12, 31),
                    format="DD/MM/YYYY",
                    key=f"edit_indisponivel_{sufixo}",
                    help="Data opcional de férias/viagem. Deixe vazio ou marque a opção abaixo para limpar.",
                )
                e_limpar_indisponivel = st.checkbox(
                    "Limpar data (estou disponível)",
                    value=False,
                    key=f"edit_limpar_indisponivel_{sufixo}",
                )
        col_salvar, col_cancelar = st.columns(2)
        with col_salvar:
            salvar_edicao = st.form_submit_button(
                "💾 Salvar alterações", type="primary", width="stretch"
            )
        with col_cancelar:
            cancelar_edicao = st.form_submit_button("Cancelar", width="stretch")

    if cancelar_edicao:
        st.session_state.pop("_editar_coroinha_id", None)
        st.rerun()

    if salvar_edicao:
        nome_limpo = (e_nome or "").strip()
        if not nome_limpo:
            st.error("Informe o nome completo do coroinha.")
            return
        try:
            if e_modo_foto == MODO_AVATAR and avatar_edit is not None:
                if not avatar_edit.get("png"):
                    raise ValueError(
                        "Clique em 🪄 Gerar Avatar 3D antes de salvar (ou escolha "
                        f"'{avatar_gen.AVATAR_RAPIDO}')."
                    )
                novo_foto_path = _salvar_avatar_coroinha(
                    avatar_edit["png"], nome_limpo
                )
            elif e_foto is not None:
                novo_foto_path = _salvar_foto_coroinha(
                    (
                        foto_edit_enquadrada
                        if foto_edit_enquadrada is not None
                        else e_foto
                    ),
                    nome_limpo,
                )
            elif e_remover_foto:
                novo_foto_path = None
            elif e_ajustar_foto_atual and foto_atual:
                if foto_edit_enquadrada is None:
                    raise ValueError(
                        "Não foi possível carregar a foto atual para ajuste. "
                        "Tente novamente ou envie uma nova foto."
                    )
                novo_foto_path = _salvar_foto_coroinha(
                    foto_edit_enquadrada, nome_limpo
                )
            else:
                novo_foto_path = foto_atual
            atualizado = db.atualizar_coroinha(
                cid,
                nome=nome_limpo,
                data_nascimento=e_nascimento,
                nome_pai=e_pai,
                nome_mae=e_mae,
                telefone_pais=e_telefone,
                foto_path=novo_foto_path,
                nivel_experiencia=e_nivel,
                restricoes_dias=(
                    None
                    if e_restricoes == ei.DISPONIBILIDADE_PADRAO
                    else e_restricoes
                ),
                indisponivel_ate=None if e_limpar_indisponivel else e_indisponivel,
                data_ingresso=None if e_limpar_ingresso else e_data_ingresso,
                cargo=e_cargo,
                tamanho_tunica=e_tamanho_tunica,
            )
        except (ValueError, db.ErroBanco) as exc:
            st.error(str(exc))
        else:
            if atualizado:
                st.session_state.pop("_editar_coroinha_id", None)
                st.session_state.pop(f"edit_avatar_{sufixo}_avatar_3d_gerado", None)
                st.session_state["_cad_foto_versao"] = int(
                    st.session_state.get("_cad_foto_versao", 0)
                ) + 1
                _definir_flash("success", f"Coroinha {nome_limpo} atualizado(a) com sucesso!")
                st.rerun()
            else:
                st.error("Não foi possível atualizar o coroinha.")

    st.divider()
    st.markdown("**🗑️ Excluir cadastro**")
    excluir_pendente = st.session_state.get("_excluir_coroinha_pendente")
    if (
        excluir_pendente is not None
        and str(excluir_pendente) == str(cid)
    ):
        st.warning(
            f"Tem certeza que deseja excluir **{nome_atual}**? Esta ação é "
            "definitiva e não pode ser desfeita. Se houver histórico em "
            "missas, chamadas ou reuniões, use **Inativar** para preservá-lo."
        )
        col_conf, col_cancel = st.columns(2)
        with col_conf:
            confirmar_exclusao = st.button(
                "✅ Confirmar exclusão",
                key=f"btn_confirmar_exclusao_{cid}",
                type="primary",
                width="stretch",
            )
        with col_cancel:
            cancelar_exclusao = st.button(
                "Cancelar",
                key=f"btn_cancelar_exclusao_{cid}",
                width="stretch",
            )
        if cancelar_exclusao:
            st.session_state.pop("_excluir_coroinha_pendente", None)
            st.rerun()
        if confirmar_exclusao:
            try:
                removido = db.excluir_coroinha(cid)
            except (ValueError, db.ErroBanco) as exc:
                st.session_state.pop("_excluir_coroinha_pendente", None)
                st.error(str(exc))
            else:
                st.session_state.pop("_excluir_coroinha_pendente", None)
                if removido:
                    st.session_state.pop("_editar_coroinha_id", None)
                    st.session_state.pop("_ficha_coroinha_id", None)
                    _invalidar_token_portal_cache(int(cid))
                    _definir_flash(
                        "success",
                        f"Coroinha {nome_atual} excluído(a) com sucesso.",
                    )
                    st.rerun()
                else:
                    st.error("Não foi possível excluir o coroinha.")
    else:
        st.caption(
            "A exclusão definitiva só é permitida para cadastros sem histórico "
            "de escalas, chamadas ou reuniões. Com histórico, use Inativar."
        )
        if st.button(
            "🗑️ Excluir coroinha",
            key=f"btn_solicitar_exclusao_{cid}",
            width="stretch",
        ):
            st.session_state["_excluir_coroinha_pendente"] = cid
            st.rerun()


def _gerar_png_cartao_aniversario(
    coroinha: dict[str, Any], nome: str, modelo: Any, mensagem: Any
) -> bytes:
    """Gera o PNG do cartão de aniversário de um coroinha."""
    dados_foto, _ = _foto_do_coroinha(coroinha.get("foto_path"), nome)
    _, png = bc.gerar_cartao_aniversario(
        nome,
        coroinha.get("data_nascimento"),
        foto=dados_foto,
        modelo=modelo,
        mensagem=mensagem,
    )
    return png


def _render_cartao_aniversario_gerado(
    cartao: dict[str, Any], coroinhas: list[dict[str, Any]]
) -> None:
    """Mostra a pré-visualização do cartão com download do PNG e envio no WhatsApp."""
    cid = int(cartao.get("cid") or 0)
    nome = str(cartao.get("nome") or "Coroinha")
    coroinha = next(
        (c for c in coroinhas if int(c["id"]) == cid),
        {"id": cid, "nome": nome},
    )
    _titulo_secao("cake2", f"Cartão de parabéns: {nome}", 5)
    st.image(
        cartao.get("png"),
        caption="Pré-visualização do cartão (1080 × 1080)",
        width="stretch",
    )
    if cartao.get("modelo"):
        st.caption(f"🎨 {cartao['modelo']}")
    st.download_button(
        "📥 Baixar Cartão PNG",
        data=cartao.get("png") or b"",
        file_name=f"aniversario_{_slug(nome) or 'coroinha'}.png",
        mime="image/png",
        width="stretch",
        key=f"btn_baixar_cartao_aniversario_{cid}",
    )
    frase = str(cartao.get("frase") or bc.FRASE_ANIVERSARIO)
    mensagem = wu.mensagem_aniversario(nome, frase)
    url_pais = wu.url_whatsapp(coroinha.get("telefone_pais"), mensagem)
    if url_pais:
        st.link_button(
            "💬 Enviar Parabéns no WhatsApp",
            url_pais,
            width="stretch",
            key=f"link_enviar_cartao_aniversario_{cid}",
        )
        st.caption(
            "Abre a conversa do WhatsApp com os pais/responsáveis e a mensagem "
            "de parabéns pronta. Baixe o PNG e anexe a imagem na conversa."
        )
    else:
        st.link_button(
            "💬 Enviar Parabéns no WhatsApp",
            wu.url_whatsapp_compartilhar(mensagem),
            width="stretch",
            key=f"link_enviar_cartao_aniversario_{cid}",
        )
        st.caption(
            "Sem telefone cadastrado: o link abre o WhatsApp para escolher o "
            "contato. Baixe o PNG e anexe a imagem na conversa."
        )


def _render_banner_aniversariantes() -> None:
    """Banner no topo da tela com os aniversariantes do mês e geração do cartão."""
    try:
        coroinhas = db.listar_coroinhas()
    except db.ErroBanco as exc:
        st.warning(f"Não foi possível carregar os aniversariantes do mês: {exc}")
        return
    hoje = date.today()
    itens = bc.aniversariantes_do_mes(coroinhas, hoje)
    if not itens:
        return

    mes = bc.MESES[hoje.month - 1]
    st.markdown(
        '<div class="pc-aniversario-banner">'
        '<h4><i class="bi bi-cake2 pc-aniversario-icone" aria-hidden="true"></i>'
        f"Aniversariantes de {html.escape(mes)}</h4>"
        f"<p>{len(itens)} coroinha(s) fazem aniversário neste mês. "
        "Quem faz aniversário nesta semana aparece destacado com estrelas.</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    ids_aniversariantes = {int(item["coroinha"]["id"]) for item in itens}
    cartao = st.session_state.get("_cartao_aniversario")
    if not isinstance(cartao, dict) or int(cartao.get("cid", -1)) not in ids_aniversariantes:
        cartao = None

    with st.container(border=True):
        col_seletores, col_preview = st.columns(
            [1.05, 1.0], gap="large", vertical_alignment="top"
        )
        with col_seletores:
            modelo_escolhido = st.selectbox(
                "🎨 Escolha o Modelo do Cartão",
                list(bc.MODELOS_CARTAO),
                key="select_modelo_cartao_aniversario",
            )
            opcao_mensagem = st.selectbox(
                "🙏 Mensagem de Bênção (opcional)",
                list(bc.OPCOES_MENSAGEM),
                key="select_mensagem_cartao_aniversario",
            )
            if opcao_mensagem == bc.OPCAO_MENSAGEM_LIVRE:
                texto_livre = st.text_area(
                    "✍️ Escreva a mensagem personalizada",
                    key="texto_mensagem_cartao_aniversario",
                    max_chars=220,
                    height=100,
                    placeholder=(
                        "Ex.: Feliz Aniversário! Que Deus abençoe sempre a sua vida!"
                    ),
                )
                frase_escolhida = (
                    " ".join(str(texto_livre or "").split())
                    or bc.FRASE_ANIVERSARIO
                )
            else:
                frase_escolhida = bc.resolver_mensagem(opcao_mensagem)
            st.caption(
                "Escolha o modelo e a bênção; depois clique em Gerar Cartão de "
                "Parabéns no coroinha desejado."
            )

        if cartao is not None and (
            cartao.get("modelo") != modelo_escolhido
            or cartao.get("frase") != frase_escolhida
        ):
            # Atualiza a pré-visualização quando o modelo ou a bênção mudam.
            cid_atual = int(cartao.get("cid") or 0)
            coroinha_atual = next(
                (c for c in coroinhas if int(c["id"]) == cid_atual), None
            )
            if coroinha_atual is not None:
                nome_atual = str(coroinha_atual.get("nome") or "Coroinha")
                try:
                    png_atualizado = _gerar_png_cartao_aniversario(
                        coroinha_atual, nome_atual, modelo_escolhido, frase_escolhida
                    )
                except Exception as exc:
                    st.error(
                        f"Não foi possível atualizar o cartão de {nome_atual}: {exc}"
                    )
                else:
                    cartao = {
                        "cid": cid_atual,
                        "nome": nome_atual,
                        "png": png_atualizado,
                        "modelo": modelo_escolhido,
                        "frase": frase_escolhida,
                    }
                    st.session_state["_cartao_aniversario"] = cartao

        with col_preview:
            if cartao is None:
                st.info(
                    "A pré-visualização do cartão aparecerá aqui assim que você "
                    "gerar o cartão de um aniversariante."
                )
            else:
                _render_cartao_aniversario_gerado(cartao, coroinhas)

        st.markdown("---")
        for item in itens:
            coroinha = item["coroinha"]
            cid = int(coroinha["id"])
            nome = str(coroinha.get("nome") or "—")
            selo_semana = (
                ' <i class="bi bi-stars" aria-hidden="true"></i>'
                if item["na_semana"]
                else ""
            )
            selo_tag = (
                ' <span class="pc-tag pc-tag-dia">esta semana</span>'
                if item["na_semana"]
                else ""
            )
            with st.container(border=False):
                col_info, col_btn = st.columns(
                    [4.2, 1.6], vertical_alignment="center", gap="medium"
                )
                with col_info:
                    st.markdown(
                        f"**{html.escape(nome)}**{selo_semana} — "
                        '<i class="bi bi-cake pc-info-icone" aria-hidden="true"></i> '
                        f"{html.escape(item['data_formatada'])}{selo_tag}",
                        unsafe_allow_html=True,
                    )
                with col_btn:
                    if st.button(
                        "Gerar Cartão de Parabéns",
                        key=f"btn_gerar_cartao_aniversario_{cid}",
                        width="stretch",
                    ):
                        try:
                            png_aniversario = _gerar_png_cartao_aniversario(
                                coroinha, nome, modelo_escolhido, frase_escolhida
                            )
                        except Exception as exc:
                            st.error(
                                f"Não foi possível gerar o cartão de {nome}: {exc}"
                            )
                        else:
                            st.session_state["_cartao_aniversario"] = {
                                "cid": cid,
                                "nome": nome,
                                "png": png_aniversario,
                                "modelo": modelo_escolhido,
                                "frase": frase_escolhida,
                            }
                            st.rerun()


def _render_importacao_coroinhas() -> None:
    """Conteúdo do expansor de importação em massa por planilha Excel/CSV."""
    st.caption(
        "Cadastre vários coroinhas de uma vez usando uma planilha **.xlsx** ou "
        "**.csv** com as colunas do modelo. Linhas com nome vazio, nomes já "
        "cadastrados ou repetidos na planilha são ignoradas automaticamente — "
        "ou, se você marcar a opção abaixo, atualizam os cadastros existentes. "
        "Cada novo coroinha recebe um avatar padrão com as iniciais."
    )
    try:
        modelo = importacao.gerar_modelo_xlsx()
    except Exception as exc:
        st.error(f"Não foi possível gerar a planilha modelo: {exc}")
        modelo = b""
    st.download_button(
        "📄 Baixar Planilha Modelo (.xlsx)",
        data=modelo,
        file_name="modelo_importacao_coroinhas.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
        key="btn_baixar_modelo_importacao",
        disabled=not modelo,
        help=(
            "Planilha com as colunas exatas: nome, data_nascimento, nome_pai, "
            "nome_mae, telefone_pais, nivel_experiencia, restricoes_dias, "
            "tamanho_tunica, data_ingresso e cargo (Coroinha, Cerimoniário(a), "
            "Coordenador(a) ou Coordenador(a) Geral)."
        ),
    )

    versao_importacao = int(st.session_state.get("_cad_importacao_versao", 0))
    arquivo = st.file_uploader(
        "Envie a planilha preenchida (.xlsx ou .csv)",
        type=["xlsx", "csv"],
        key=f"upload_importacao_coroinhas_{versao_importacao}",
        help="A primeira linha deve ter os cabeçalhos (use a planilha modelo).",
    )
    atualizar_existentes = st.checkbox(
        "🔄 Atualizar cadastros existentes pelo nome",
        value=False,
        key=f"chk_importacao_atualizar_{versao_importacao}",
        help="Os nomes já cadastrados recebem apenas os campos preenchidos na "
             "planilha (células vazias mantêm o valor atual; o nome não é "
             "alterado e o histórico/ranking é preservado).",
    )
    if arquivo is None:
        return

    try:
        dados_arquivo = arquivo.getvalue()
        linhas_lidas = importacao.ler_planilha(
            dados_arquivo, str(getattr(arquivo, "name", "") or "")
        )
    except ValueError as exc:
        st.error(str(exc))
        return
    except Exception as exc:
        st.error(f"Não foi possível ler a planilha: {exc}")
        return

    try:
        existentes = db.listar_coroinhas()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível verificar os coroinhas cadastrados: {exc}")
        return

    preparo = importacao.preparar_importacao(
        linhas_lidas,
        [
            {"id": c.get("id"), "nome": c.get("nome")}
            for c in existentes
        ],
        permitir_atualizar=atualizar_existentes,
    )
    linhas = preparo["linhas"]
    prontos = preparo["prontos"]
    atualizacoes = preparo.get("atualizacoes") or []
    ignorados = preparo["ignorados"]
    if not linhas:
        st.info(
            "A planilha não tem linhas de dados abaixo do cabeçalho. Preencha "
            "os dados e envie novamente."
        )
        return

    st.markdown(
        f"**{len(linhas)} linha(s) lida(s):** {len(prontos)} nova(s) para "
        f"importar, {len(atualizacoes)} para atualizar e "
        f"{len(ignorados)} ignorada(s)."
    )
    st.markdown("**Prévia dos dados lidos**")
    registros_previa: list[dict[str, Any]] = []
    for linha in linhas:
        data_valor = linha.get("data_nascimento")
        if data_valor:
            data_exibicao = str(data_valor)
            if len(data_exibicao) == 10 and data_exibicao[4] == "-":
                data_exibicao = _data_br(data_exibicao)
        else:
            data_exibicao = ""
        ingresso_valor = linha.get("data_ingresso")
        if ingresso_valor:
            ingresso_exibicao = str(ingresso_valor)
            if len(ingresso_exibicao) == 10 and ingresso_exibicao[4] == "-":
                ingresso_exibicao = _data_br(ingresso_exibicao)
        else:
            ingresso_exibicao = ""
        if linha["pronto"] and linha.get("atualizar"):
            situacao = "🔄 Atualizar cadastro existente"
        elif linha["pronto"]:
            situacao = "✅ Pronto para importar"
        else:
            situacao = f"⚠️ Ignorado: {linha['motivo']}"
        registros_previa.append(
            {
                "Linha": linha["linha"],
                "Nome": linha["nome"],
                "Data de Nascimento": data_exibicao,
                "Data de Ingresso": ingresso_exibicao,
                "Nome do Pai": linha["nome_pai"],
                "Nome da Mãe": linha["nome_mae"],
                "Telefone/WhatsApp": linha["telefone_pais"],
                "Nível": linha["nivel_experiencia"],
                "Disponibilidade": linha["restricoes_dias"]
                or ei.DISPONIBILIDADE_PADRAO,
                "Tamanho da Túnica": linha["tamanho_tunica"],
                "Cargo": linha.get("cargo") or db.CARGO_PADRAO,
                "Situação": situacao,
            }
        )
    st.dataframe(
        pd.DataFrame(registros_previa),
        width="stretch",
        hide_index=True,
    )

    if ignorados:
        st.warning(
            f"{len(ignorados)} linha(s) serão ignoradas (veja o motivo na coluna "
            "**Situação** da prévia). Baixe o relatório para corrigir a planilha:"
        )
        try:
            csv_ignorados = importacao.gerar_csv_ignorados(ignorados)
        except ValueError as exc:
            st.caption(str(exc))
        else:
            st.download_button(
                "📥 Baixar relatório das linhas ignoradas (CSV)",
                data=csv_ignorados,
                file_name="linhas_ignoradas_importacao.csv",
                mime="text/csv",
                width="stretch",
                key="btn_baixar_ignorados_importacao",
                help="Arquivo CSV (separador ;) com o número da linha, o nome "
                     "e o motivo de cada linha ignorada.",
            )
    if not prontos and not atualizacoes:
        st.info(
            "Nenhum coroinha novo para importar nem cadastro para atualizar. "
            "Corrija a planilha ou cadastre manualmente os casos indicados."
        )
        return

    partes_confirmacao: list[str] = []
    if prontos:
        partes_confirmacao.append(
            f"{len(prontos)} coroinha(s) novo(s) para cadastrar com avatar "
            "padrão de iniciais"
        )
    if atualizacoes:
        partes_confirmacao.append(
            f"{len(atualizacoes)} cadastro(s) existente(s) para atualizar "
            "(apenas os campos preenchidos)"
        )
    st.success(" e ".join(partes_confirmacao) + ".")
    if not st.button(
        "✅ Confirmar Importação",
        type="primary",
        width="stretch",
        key="btn_confirmar_importacao_coroinhas",
    ):
        return

    resultado = importacao.importar_coroinhas(
        prontos,
        db.adicionar_coroinha,
        criar_avatar=lambda nome: _salvar_avatar_coroinha(
            _avatar_inicial_png(nome), nome
        ),
        atualizacoes=atualizacoes,
        atualizar_coroinha=db.atualizar_coroinha,
    )
    criados = resultado["criados"]
    atualizados = resultado.get("atualizados") or []
    erros = resultado["erros"]
    if criados or atualizados:
        st.session_state["_cad_importacao_versao"] = versao_importacao + 1
        trechos: list[str] = []
        if criados:
            trechos.append(
                f"{len(criados)} coroinha(s) importado(s) com sucesso (avatar "
                "padrão com iniciais atribuído)"
            )
        if atualizados:
            trechos.append(f"{len(atualizados)} cadastro(s) atualizado(s)")
        mensagem = "; ".join(trechos) + "."
        if erros:
            mensagem += (
                f" {len(erros)} não puderam ser processados: "
                + "; ".join(erros[:3])
            )
            if len(erros) > 3:
                mensagem += "..."
        _definir_flash("success", mensagem)
        st.rerun()
    else:
        detalhes = "; ".join(erros) if erros else "Verifique os dados e tente novamente."
        st.error(f"Nenhum coroinha foi importado ou atualizado. {detalhes}")


_CAMPOS_EXPORTACAO_CADASTRO: tuple[str, ...] = (
    "nome",
    "cargo",
    "nivel_experiencia",
    "data_nascimento",
    "data_ingresso",
    "nome_pai",
    "nome_mae",
    "telefone_pais",
    "restricoes_dias",
    "tamanho_tunica",
    "ativo",
    "foto_path",
)


def _chave_exportacao_cadastro(
    coroinhas: list[dict[str, Any]],
) -> tuple[tuple[str, ...], ...]:
    """Serializa os campos usados no PDF para servir de chave de cache."""
    return tuple(
        tuple(
            "" if c.get(campo) is None else str(c.get(campo))
            for campo in _CAMPOS_EXPORTACAO_CADASTRO
        )
        for c in coroinhas
    )


@st.cache_data(show_spinner=False, max_entries=16, ttl=600)
def _pdf_cadastro_cache(
    chave_dados: tuple[tuple[str, ...], ...],
    titulo: str,
    subtitulo: str,
    capela: str,
) -> bytes:
    coroinhas = [
        dict(zip(_CAMPOS_EXPORTACAO_CADASTRO, linha)) for linha in chave_dados
    ]
    return rcad.gerar_pdf_coroinhas(
        coroinhas, titulo=titulo, subtitulo=subtitulo, capela=capela
    )


def _render_aba_cadastro() -> None:
    _titulo_secao("person-badge", "Cadastro de Coroinhas", 3)
    versao_foto = int(st.session_state.get("_cad_foto_versao", 0))

    with st.expander("📥 Importar Vários Coroinhas por Planilha", expanded=False):
        _render_importacao_coroinhas()

    _titulo_secao("person-plus", "Novo coroinha", 4)
    modo_foto = st.radio(
        "Foto do coroinha",
        options=list(MODOS_FOTO),
        horizontal=True,
        key=f"cad_foto_modo_{versao_foto}",
        help="Envie uma foto real ou monte um avatar personalizado (Ilustração "
             "Rápida offline ou Estilo 3D Animação Disney/Pixar).",
    )
    foto = None
    foto_enquadrada: Image.Image | None = None
    avatar_cad: dict[str, Any] | None = None
    if modo_foto == MODO_FOTO_REAL:
        foto = st.file_uploader(
            "Upload de Foto",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"cad_foto_{versao_foto}",
            help="Envie a foto e ajuste o quadrado de corte/zoom no rosto antes "
                 "de salvar. A foto final é salva em formato quadrado no bucket "
                 "público 'fotos' do Supabase (ou na pasta fotos_coroinhas/ no "
                 "modo local). Sem foto, um avatar com as iniciais é exibido.",
        )
        if foto is not None:
            try:
                imagem_foto_cad = _imagem_pil_de_foto(foto)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.markdown("**✂️ Enquadramento da foto**")
                assinatura_foto = hashlib.md5(foto.getvalue()).hexdigest()[:8]
                foto_enquadrada = ajustar_enquadramento_foto(
                    imagem_foto_cad,
                    f"cad_crop_{versao_foto}_{assinatura_foto}",
                )
    else:
        avatar_cad = _render_avatar_builder("cad_avatar")

    with st.form("form_cadastro_coroinha", clear_on_submit=True, border=True):
        nome = st.text_input(
            "Nome completo", placeholder="Ex.: Maria Clara de Souza", key="cad_nome"
        )
        col_nasc, col_tel = st.columns(2)
        with col_nasc:
            nascimento = st.date_input(
                "Data de Nascimento",
                value=None,
                min_value=date(1950, 1, 1),
                max_value=date.today(),
                format="DD/MM/YYYY",
                key="cad_nascimento",
            )
        with col_tel:
            telefone = st.text_input(
                "Telefone/WhatsApp dos Pais",
                placeholder="(11) 99999-9999",
                key="cad_telefone",
                help="Informe DDD + número (10 ou 11 dígitos). O número é "
                     "padronizado automaticamente para (DD) XXXXX-XXXX.",
            )
        data_ingresso = st.text_input(
            "📅 Data de Ingresso / Investidura na Pastoral",
            value="",
            placeholder="DD/MM/AAAA ou apenas AAAA",
            key="cad_data_ingresso",
            help="Opcional. Aceita a data completa (DD/MM/AAAA) ou apenas o ano "
                 "(AAAA) se não souber o dia exato. Usada para mostrar o tempo de "
                 "pastoral e os selos 🆕 Novato, 🎖️ Veterano (3+ anos) e "
                 "👑 Veterano Ouro (5+ anos).",
        )
        col_cargo, col_tunica = st.columns([1.4, 1.0])
        with col_cargo:
            cargo = st.selectbox(
                "🎖️ Função na Pastoral / Cargo",
                options=list(db.CARGOS),
                index=list(db.CARGOS).index(db.CARGO_PADRAO),
                key="cad_cargo",
                help="Coroinha e Cerimoniário(a) participam das funções litúrgicas; "
                     "Cerimoniário(a) tem prioridade máxima nas funções de liderança "
                     "(Cerimoniário, Missal, Turíbulo e Portador da comunhão) e atua "
                     "como mentor(a) nas Missas Solenes. Coordenador(a) e Coordenador(a) "
                     "Geral ficam responsáveis pela equipe e não entram no sorteio "
                     "automático das funções.",
            )
        with col_tunica:
            tamanho_tunica = st.selectbox(
                "👕 Tamanho da Túnica",
                options=list(OPCOES_TAMANHO_TUNICA),
                index=list(OPCOES_TAMANHO_TUNICA).index(db.TAMANHO_TUNICA_PADRAO),
                key="cad_tamanho_tunica",
                help="Tamanho da túnica/veste usada pelo coroinha (também "
                     "aparece em Sacristia & Caixa).",
            )
        col_pai, col_mae = st.columns(2)
        with col_pai:
            nome_pai = st.text_input("Nome do Pai", key="cad_pai")
        with col_mae:
            nome_mae = st.text_input("Nome da Mãe", key="cad_mae")
        col_nivel, col_restricao, col_indisponivel = st.columns([1.05, 1.15, 1.15])
        with col_nivel:
            nivel_experiencia = st.selectbox(
                "Nível de Experiência",
                options=list(db.NIVEIS_EXPERIENCIA),
                index=list(db.NIVEIS_EXPERIENCIA).index(db.NIVEL_EXPERIENCIA_PADRAO),
                key="cad_nivel_experiencia",
            )
        with col_restricao:
            restricoes_dias = st.selectbox(
                "Disponibilidade de Dias",
                options=list(ei.OPCOES_DISPONIBILIDADE),
                index=0,
                key="cad_disponibilidade_dias",
                help="Todos os dias, Apenas Domingos ou Apenas Sábados.",
            )
        with col_indisponivel:
            indisponivel_ate = st.date_input(
                "Em viagem / Indisponível até",
                value=None,
                min_value=date(1950, 1, 1),
                max_value=date(2100, 12, 31),
                format="DD/MM/YYYY",
                key="cad_indisponivel_ate",
                help="Opcional. Deixe vazio se estiver disponível.",
            )
            limpar_indisponivel_cad = st.checkbox(
                "Limpar data (estou disponível)",
                value=False,
                key="cad_limpar_indisponivel",
            )
        enviado = st.form_submit_button(
            "Cadastrar Coroinha", type="primary", width="stretch"
        )

    if enviado:
        nome_limpo = (nome or "").strip()
        if not nome_limpo:
            st.error("Informe o nome completo do coroinha.")
        else:
            try:
                if modo_foto == MODO_AVATAR and avatar_cad is not None:
                    if not avatar_cad.get("png"):
                        raise ValueError(
                            "Clique em 🪄 Gerar Avatar 3D antes de cadastrar (ou "
                            f"escolha '{avatar_gen.AVATAR_RAPIDO}')."
                        )
                    foto_path = _salvar_avatar_coroinha(
                        avatar_cad["png"], nome_limpo
                    )
                elif foto is not None:
                    foto_path = _salvar_foto_coroinha(
                        (
                            foto_enquadrada
                            if foto_enquadrada is not None
                            else foto
                        ),
                        nome_limpo,
                    )
                else:
                    foto_path = None
                coroinha_id = db.adicionar_coroinha(
                    nome=nome_limpo,
                    data_nascimento=nascimento,
                    nome_pai=nome_pai,
                    nome_mae=nome_mae,
                    telefone_pais=telefone,
                    foto_path=foto_path,
                    nivel_experiencia=nivel_experiencia,
                    restricoes_dias=(
                        None
                        if restricoes_dias == ei.DISPONIBILIDADE_PADRAO
                        else restricoes_dias
                    ),
                    indisponivel_ate=(
                        None if limpar_indisponivel_cad else indisponivel_ate
                    ),
                    data_ingresso=data_ingresso,
                    cargo=cargo,
                    tamanho_tunica=tamanho_tunica,
                )
            except (ValueError, db.ErroBanco) as exc:
                st.error(str(exc))
            else:
                st.session_state["_cad_foto_versao"] = versao_foto + 1
                st.session_state.pop("cad_avatar_avatar_3d_gerado", None)
                _definir_flash(
                    "success",
                    f"Coroinha {nome_limpo} cadastrado(a) com sucesso! (ID {coroinha_id})",
                )
                st.rerun()

    coroinhas = db.listar_coroinhas()
    ranking_lista = (
        db.obter_ranking_performance() if coroinhas else []
    )
    ranking_cadastro = {
        int(r["coroinha_id"]): r for r in ranking_lista
    }
    mapa_cargos_cadastro = {
        int(c["id"]): db._cargo_seguro(c.get("cargo")) for c in coroinhas
    }
    ranking_competicao = [
        r
        for r in ranking_lista
        if not db.eh_coordenador(
            mapa_cargos_cadastro.get(int(r["coroinha_id"]), db.CARGO_PADRAO)
        )
    ]
    posicao_ranking = {
        int(r["coroinha_id"]): indice
        for indice, r in enumerate(ranking_competicao, start=1)
    }
    total_ranking = len(ranking_competicao)

    editando_id = st.session_state.get("_editar_coroinha_id")
    coroinha_edicao = None
    if editando_id is not None:
        try:
            editando_int: int | None = int(editando_id)
        except (TypeError, ValueError):
            editando_int = None
        coroinha_edicao = next(
            (c for c in coroinhas if editando_int is not None and int(c["id"]) == editando_int),
            None,
        )
        if coroinha_edicao is None:
            st.session_state.pop("_editar_coroinha_id", None)
    if coroinha_edicao is not None:
        _render_edicao_coroinha(coroinha_edicao)
        st.divider()

    ficha_id = st.session_state.get("_ficha_coroinha_id")
    coroinha_ficha = None
    if ficha_id is not None:
        try:
            ficha_int: int | None = int(ficha_id)
        except (TypeError, ValueError):
            ficha_int = None
        coroinha_ficha = next(
            (
                c
                for c in coroinhas
                if ficha_int is not None and int(c["id"]) == ficha_int
            ),
            None,
        )
        if coroinha_ficha is None:
            st.session_state.pop("_ficha_coroinha_id", None)
    if coroinha_ficha is not None:
        try:
            participacoes_ficha = db.listar_participacoes()
            reunioes_ficha = db.listar_reunioes()
            presencas_ficha = db.listar_presencas_reunioes()
        except db.ErroBanco as exc:
            st.warning(
                f"Não foi possível carregar o histórico do coroinha: {exc}"
            )
        else:
            _render_ficha_coroinha(
                coroinha_ficha,
                ranking_cadastro.get(int(coroinha_ficha["id"])),
                posicao_ranking.get(int(coroinha_ficha["id"])),
                total_ranking,
                participacoes_ficha,
                reunioes_ficha,
                presencas_ficha,
            )
            st.divider()

    _titulo_secao("person-badge", "Coroinhas cadastrados", 4)
    if not coroinhas:
        st.info(
            "Nenhum coroinha cadastrado ainda. Use o formulário acima para cadastrar o primeiro."
        )
        return

    total_ativos = sum(1 for c in coroinhas if c["ativo"])
    total_inativos = len(coroinhas) - total_ativos
    total_cerimoniarios = sum(1 for c in coroinhas if db.eh_cerimoniario(c))
    total_coordenadores = sum(1 for c in coroinhas if db.eh_coordenador(c))
    total_coroinhas = len(coroinhas) - total_cerimoniarios - total_coordenadores
    st.caption(
        f"{len(coroinhas)} cadastrado(s) • {total_ativos} ativo(s) • "
        f"{total_inativos} inativo(s) • {total_coroinhas} coroinha(s) • "
        f"{total_cerimoniarios} cerimoniário(s) • "
        f"{total_coordenadores} coordenador(es)"
    )

    pendencias_resumo = cau.resumo_pendencias(coroinhas)
    total_com_pendencias = sum(
        1 for c in coroinhas if cau.pendencias_coroinha(c)
    )
    if total_com_pendencias:
        detalhes_pendencias = ", ".join(
            f"{rotulo}: {qtd}"
            for rotulo, qtd in pendencias_resumo.items()
            if qtd
        )
        st.warning(
            f"⚠️ {total_com_pendencias} cadastro(s) com pendências — "
            f"{detalhes_pendencias}. Use o filtro “⚠️ Com pendências” para revisar."
        )

    col_busca, col_modo = st.columns(
        [2.6, 1.2], vertical_alignment="bottom", gap="medium"
    )
    with col_busca:
        busca = st.text_input(
            "🔍 Buscar coroinha ou responsável...",
            placeholder="Digite o nome...",
            key="cad_busca_coroinha",
        )
    with col_modo:
        modo_visualizacao = st.radio(
            "Modo de visualização",
            options=["🗂️ Cards", "📋 Lista"],
            horizontal=True,
            label_visibility="collapsed",
            key="cad_modo_visualizacao",
        )

    filtro_tempo = st.radio(
        "Filtro rápido por tempo de pastoral e situação",
        options=list(cau.FILTROS_TEMPO_PASTORAL),
        horizontal=True,
        label_visibility="collapsed",
        key="cad_filtro_tempo_pastoral",
    )

    col_status, col_nivel, col_disponibilidade, col_ordenacao = st.columns(4)
    with col_status:
        filtro_status = st.selectbox(
            "Status",
            options=list(cau.OPCOES_STATUS),
            key="cad_filtro_status",
        )
    with col_nivel:
        filtro_nivel = st.selectbox(
            "Nível de experiência",
            options=list(cau.OPCOES_NIVEL),
            key="cad_filtro_nivel",
        )
    with col_disponibilidade:
        filtro_disponibilidade = st.selectbox(
            "Disponibilidade",
            options=list(cau.OPCOES_DISPONIBILIDADE),
            key="cad_filtro_disponibilidade",
        )
    with col_ordenacao:
        ordenacao = st.selectbox(
            "Ordenar por",
            options=list(cau.OPCOES_ORDENACAO),
            key="cad_ordenacao",
        )

    filtrados = cau.filtrar_coroinhas(
        coroinhas,
        busca=busca,
        filtro_rapido=filtro_tempo,
        status=filtro_status,
        nivel=filtro_nivel,
        disponibilidade=filtro_disponibilidade,
    )
    filtrados = cau.ordenar_coroinhas(filtrados, ordenacao)
    if not filtrados:
        termos: list[str] = []
        if (busca or "").strip():
            termos.append(f"para “{busca.strip()}”")
        if filtro_tempo != cau.FILTRO_TODOS:
            termos.append(f"com o filtro “{filtro_tempo}”")
        if filtro_status != cau.STATUS_TODOS:
            termos.append(f"status “{filtro_status}”")
        if filtro_nivel != cau.NIVEL_TODOS:
            termos.append(f"nível “{filtro_nivel}”")
        if filtro_disponibilidade != cau.DISPONIBILIDADE_TODOS:
            termos.append(f"disponibilidade “{filtro_disponibilidade}”")
        sufixo = " " + " e ".join(termos) if termos else ""
        st.info(f"Nenhum coroinha encontrado{sufixo}.")
        return

    st.caption(
        f"{len(filtrados)} de {len(coroinhas)} cadastro(s) exibido(s) • "
        f"ordenação: {ordenacao}"
    )
    descricao_filtros: list[str] = []
    if (busca or "").strip():
        descricao_filtros.append(f"Busca: {busca.strip()}")
    if filtro_tempo != cau.FILTRO_TODOS:
        descricao_filtros.append(filtro_tempo)
    if filtro_status != cau.STATUS_TODOS:
        descricao_filtros.append(f"Status: {filtro_status}")
    if filtro_nivel != cau.NIVEL_TODOS:
        descricao_filtros.append(f"Nível: {filtro_nivel}")
    if filtro_disponibilidade != cau.DISPONIBILIDADE_TODOS:
        descricao_filtros.append(f"Disponibilidade: {filtro_disponibilidade}")
    descricao_filtros.append(f"Ordenação: {ordenacao}")
    subtitulo_filtros = " • ".join(descricao_filtros)

    col_csv, col_pdf = st.columns(2)
    with col_csv:
        try:
            csv_cadastro = rcad.gerar_csv_coroinhas(filtrados)
        except ValueError as exc:
            st.caption(str(exc))
        else:
            st.download_button(
                "📥 Exportar lista filtrada em CSV",
                data=csv_cadastro,
                file_name="coroinhas_filtrados.csv",
                mime="text/csv",
                width="stretch",
                key="btn_exportar_cadastro_csv",
                help="Arquivo CSV (separador ;) com os cadastros exibidos "
                     "atualmente na tela (busca, filtros e ordenação).",
            )
    with col_pdf:
        try:
            pdf_cadastro = _pdf_cadastro_cache(
                _chave_exportacao_cadastro(filtrados),
                "Cadastro de Coroinhas",
                subtitulo_filtros,
                CAPELA_PADRAO,
            )
        except Exception as exc:  # pragma: no cover - falha de geração de PDF
            st.warning(f"Não foi possível gerar o PDF da lista: {exc}")
        else:
            st.download_button(
                "📄 Exportar lista filtrada em PDF",
                data=pdf_cadastro,
                file_name="coroinhas_filtrados.pdf",
                mime="application/pdf",
                width="stretch",
                key="btn_exportar_cadastro_pdf",
                help="Relatório A4 paisagem com os cadastros exibidos na tela.",
            )

    if modo_visualizacao == "📋 Lista":
        for coroinha in filtrados:
            _linha_coroinha_lista(coroinha)
    else:
        colunas = st.columns(3, gap="medium")
        for indice, coroinha in enumerate(filtrados):
            with colunas[indice % 3]:
                _card_coroinha(
                    coroinha,
                    ranking_cadastro.get(int(coroinha["id"])),
                )


# ---------------------------------------------------------------------------
# Aba 5 — Formação & Quiz
# ---------------------------------------------------------------------------

@lru_cache(maxsize=64)
def _guia_imagem_data_uri(nome_arquivo: str) -> str:
    """Lê uma foto de ``guia_imagens/`` e devolve um data URI JPEG (ou vazio)."""
    try:
        caminho = formacao.IMAGENS_GUIA_DIR / str(nome_arquivo)
        dados = caminho.read_bytes()
    except OSError:
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(dados).decode("ascii")


@st.cache_data(show_spinner=False, max_entries=4)
def _guia_pdf_resumido_cache() -> bytes:
    return rform.gerar_pdf_guia_resumido(capela=CAPELA_PADRAO)


@st.cache_data(show_spinner=False, max_entries=4)
def _modo_estudo_pdf_cache() -> bytes:
    return rform.gerar_pdf_modo_estudo(capela=CAPELA_PADRAO)


def _salvar_marcacao_guia(coroinha_id: int, item_id: str, status: str | None) -> None:
    """Salva a marcação de estudo do guia e avisa em caso de erro."""
    try:
        db.definir_progresso_guia(coroinha_id, item_id, status)
    except (ValueError, db.ErroBanco) as exc:
        # O botão faz st.rerun() logo depois: usa o flash para o aviso não sumir.
        _definir_flash(
            "error", f"Não foi possível salvar a marcação do guia: {exc}"
        )


def _ir_para_guia(item_id: str) -> None:
    """Callback de botão: abre o Guia já com o item destacado.

    É usado como ``on_click`` para rodar antes de a widget das sub-abas ser
    instanciada no próximo rerun (mudar o estado dela depois gera erro).
    """
    st.session_state["_guia_destaque_item"] = item_id
    st.session_state["pc_sub_abas_formacao"] = _ROTULOS_SUB_ABAS_FORMACAO[2]


def _render_mini_quiz_guia(
    categoria_id: str, mini: dict[str, Any], cid_guia: int
) -> None:
    """Mini-quiz rápido com até 3 perguntas da categoria do guia."""
    perguntas = list(mini.get("perguntas") or [])
    letras = "ABCD"
    mini_id = int(mini.get("id") or 0)
    with st.container(border=True):
        st.markdown(f"#### 🎯 Mini-quiz — {len(perguntas)} pergunta(s) rápida(s)")
        st.caption("Responda e clique em corrigir para ver as explicações.")
        with st.form(f"form_mini_quiz_{categoria_id}_{mini_id}"):
            respostas: list[Any] = []
            for posicao, pergunta in enumerate(perguntas, start=1):
                st.markdown(f"**{posicao}. {pergunta['pergunta']}**")
                escolha = st.radio(
                    f"Alternativa da pergunta {posicao}",
                    options=list(range(len(pergunta["alternativas"]))),
                    format_func=lambda i, p=pergunta: (
                        f"{letras[i]}) {p['alternativas'][i]}"
                    ),
                    index=None,
                    key=f"mini_quiz_resp_{mini_id}_{posicao}",
                    label_visibility="collapsed",
                )
                respostas.append(escolha)
            col_ok, col_fechar = st.columns([1.4, 1.4])
            with col_ok:
                corrigir = st.form_submit_button(
                    "✅ Corrigir mini-quiz", type="primary", width="stretch"
                )
            with col_fechar:
                fechar = st.form_submit_button(
                    "Fechar mini-quiz", width="stretch"
                )
        if fechar:
            st.session_state.pop("_mini_quiz", None)
            st.rerun()
        if corrigir:
            if any(resposta is None for resposta in respostas):
                st.warning(
                    "Responda todas as perguntas do mini-quiz antes de corrigir."
                )
            else:
                resultados = [
                    quiz.corrigir_resposta(pergunta, resposta)
                    for pergunta, resposta in zip(perguntas, respostas)
                ]
                mini["resultado"] = {
                    "acertos": quiz.calcular_acertos(resultados),
                    "total": len(perguntas),
                    "respostas": [int(r) for r in respostas],
                    "resultados": resultados,
                }
                st.session_state["_mini_quiz"] = mini
                st.rerun()
        resultado = mini.get("resultado")
        if isinstance(resultado, dict):
            acertos = int(resultado.get("acertos") or 0)
            total = int(resultado.get("total") or 0)
            if acertos == total:
                st.success(f"🌟 {acertos} de {total} acerto(s) — mandou bem!")
            else:
                st.info(
                    f"🎯 {acertos} de {total} acerto(s). Confira as explicações:"
                )
            resultados_salvos = list(resultado.get("resultados") or [])
            for posicao, pergunta in enumerate(perguntas, start=1):
                certa = int(pergunta["correta"])
                ok = (
                    bool(resultados_salvos[posicao - 1])
                    if posicao - 1 < len(resultados_salvos)
                    else False
                )
                icone = "✅" if ok else "❌"
                st.markdown(
                    f"{icone} **{posicao}. {pergunta['pergunta']}**  \n"
                    f"Resposta certa: **{letras[certa]}) "
                    f"{pergunta['alternativas'][certa]}**  \n"
                    f"💡 {pergunta['explicacao']}"
                )


def _render_guia_formacao(coroinha_fixo_id: int | None = None) -> None:
    """Guia de Formação Litúrgica: busca, filtro, progresso e mini-quiz.

    No Portal Público (``coroinha_fixo_id``), o progresso fica restrito ao
    coroinha do link, sem listar os demais nomes.
    """
    _titulo_secao("book", "Guia de Formação Litúrgica", 3)
    st.caption(
        "Consulte antes da Missa e mande bem no Quiz: o guia reúne **6 "
        "categorias** com os utensílios da Eucaristia, os objetos de "
        "incensação, purificação e ritos, as vestes litúrgicas, o mobiliário, "
        "os livros e os espaços da igreja, as partes da Santa Missa com os "
        "gestos do coroinha e o significado das cores litúrgicas."
    )

    st.markdown("**📥 Materiais de estudo para imprimir ou compartilhar**")
    col_pdf1, col_pdf2 = st.columns(2)
    with col_pdf1:
        try:
            st.download_button(
                "📄 Baixar Guia Resumido (PDF)",
                data=_guia_pdf_resumido_cache(),
                file_name="guia_formacao_resumido.pdf",
                mime="application/pdf",
                key="btn_baixar_guia_resumido_pdf",
                width="stretch",
                help="PDF A4 com as 6 categorias e os 45 itens do guia.",
            )
        except Exception as exc:
            st.error(f"Não foi possível gerar o Guia Resumido em PDF: {exc}")
    with col_pdf2:
        try:
            st.download_button(
                "📝 Baixar Modo Estudo — 82 perguntas e respostas (PDF)",
                data=_modo_estudo_pdf_cache(),
                file_name="modo_estudo_quiz.pdf",
                mime="application/pdf",
                key="btn_baixar_modo_estudo_pdf",
                width="stretch",
                help="PDF A4 com as 82 perguntas do quiz, respostas corretas "
                     "e explicações para estudar em casa.",
            )
        except Exception as exc:
            st.error(f"Não foi possível gerar o Modo Estudo em PDF: {exc}")

    destaque_id = str(st.session_state.get("_guia_destaque_item") or "").strip()
    if destaque_id:
        item_dest = fu.item_guia_por_id(destaque_id)
        if item_dest:
            st.info(
                f"📌 **Do Quiz para o Guia — {item_dest['categoria_titulo']}:** "
                f"{item_dest['nome']}\n\n{item_dest['descricao']}"
            )
            col_fechar, _ = st.columns([1.2, 3.8])
            with col_fechar:
                if st.button(
                    "Fechar destaque",
                    key="btn_guia_fechar_destaque",
                    width="stretch",
                ):
                    st.session_state.pop("_guia_destaque_item", None)
                    st.rerun()

    cid_guia = 0
    fixo = (
        coroinha_fixo_id
        if coroinha_fixo_id is not None
        else st.session_state.get("_guia_coroinha_fixo")
    )
    if fixo is not None:
        try:
            cid_guia = int(fixo or 0)
        except (TypeError, ValueError):
            cid_guia = 0
    else:
        try:
            coroinhas_guia = db.listar_coroinhas(somente_ativos=True)
        except db.ErroBanco as exc:
            coroinhas_guia = []
            st.warning(f"Não foi possível carregar os coroinhas: {exc}")
        opcoes_guia = [0] + [
            int(c["id"])
            for c in coroinhas_guia
            if not db.eh_coordenador(c)
        ]
        mapa_nomes_guia = {
            0: "Coordenação / progresso geral",
            **{
                int(c["id"]): str(c.get("nome") or f"ID {c['id']}")
                for c in coroinhas_guia
            },
        }
        cid_selecionado = st.selectbox(
            "Progresso de estudo de:",
            options=opcoes_guia,
            format_func=lambda cid: mapa_nomes_guia.get(cid, f"ID {cid}"),
            key="guia_coroinha_progresso",
            help="Escolha um coroinha para acompanhar o progresso individual "
                 "ou use o progresso geral da coordenação.",
        )
        cid_guia = int(cid_selecionado)

    try:
        marcacoes = db.obter_progresso_guia(cid_guia)
    except db.ErroBanco as exc:
        marcacoes = {}
        st.warning(f"Não foi possível carregar o progresso de estudo: {exc}")
    progresso = fu.progresso_guia(marcacoes)
    st.progress(
        progresso["percentual"] / 100 if progresso["total"] else 0.0,
        text=(
            f"{progresso['estudados']} de {progresso['total']} itens já "
            f"estudados • {progresso['revisar']} para revisar • "
            f"{progresso['percentual']:.0f}%"
        ),
    )

    col_busca, col_cat = st.columns([2.0, 1.4])
    with col_busca:
        termo_busca = st.text_input(
            "🔍 Buscar no guia (ignora acentos)",
            placeholder="Ex.: calice, credencia, roxo...",
            key="guia_busca",
        )
    with col_cat:
        opcoes_categoria = ["Todas as categorias"] + [
            str(categoria["titulo"]) for categoria in formacao.CATEGORIAS_GUIA
        ]
        mapa_titulo_id = {
            str(categoria["titulo"]): str(categoria["id"])
            for categoria in formacao.CATEGORIAS_GUIA
        }
        titulo_categoria = st.selectbox(
            "Filtrar por categoria",
            options=opcoes_categoria,
            key="guia_categoria_filtro",
        )
        categoria_filtro = (
            None
            if titulo_categoria == opcoes_categoria[0]
            else mapa_titulo_id[titulo_categoria]
        )

    itens_filtrados = fu.buscar_itens_guia(termo_busca, categoria_filtro)
    if not itens_filtrados:
        st.warning(
            "Nenhum item do guia encontrado para essa busca. Tente outro "
            "termo ou categoria."
        )
    else:
        if str(termo_busca or "").strip() or categoria_filtro:
            st.caption(
                f"Mostrando {len(itens_filtrados)} de "
                f"{fu.TOTAL_ITENS_GUIA} itens do guia."
            )
        por_categoria: dict[str, list[dict[str, Any]]] = {}
        for item in itens_filtrados:
            por_categoria.setdefault(item["categoria_id"], []).append(item)

        for numero_categoria, categoria in enumerate(
            formacao.CATEGORIAS_GUIA, start=1
        ):
            cat_id = str(categoria["id"])
            itens_cat = por_categoria.get(cat_id)
            if not itens_cat:
                continue
            _titulo_secao(
                str(categoria.get("icone_secao") or "gem"),
                f'{numero_categoria}. {categoria["titulo"]}',
                4,
            )
            cards: list[str] = []
            for item in itens_cat:
                swatch = ""
                cor_hex = item.get("cor_hex")
                if cor_hex:
                    cor_hex_seguro = html.escape(str(cor_hex), quote=True)
                    swatch = (
                        f'<span class="pc-cor-swatch" '
                        f'style="background:{cor_hex_seguro}"></span>'
                    )
                quando_html = ""
                if item.get("quando"):
                    quando_html = (
                        f'<div class="pc-formacao-quando">'
                        f'{html.escape(str(item["quando"]))}</div>'
                    )
                foto_uri = (
                    _guia_imagem_data_uri(item["imagem"])
                    if item.get("imagem")
                    else ""
                )
                if foto_uri:
                    topo = (
                        f'<img class="pc-formacao-foto" src="{foto_uri}" '
                        f'alt="{html.escape(str(item["nome"]), quote=True)}" '
                        'loading="lazy">'
                    )
                else:
                    topo = (
                        '<div class="pc-formacao-icone" aria-hidden="true">'
                        f'{html.escape(item["icone"])}</div>'
                    )
                status_item = marcacoes.get(item["id"])
                badge_html = ""
                classe_status = ""
                if status_item == "estudei":
                    classe_status = " pc-formacao-card--estudei"
                    badge_html = (
                        '<div class="pc-formacao-status">✅ Já estudei</div>'
                    )
                elif status_item == "revisar":
                    classe_status = " pc-formacao-card--revisar"
                    badge_html = (
                        '<div class="pc-formacao-status">🔁 Quero revisar</div>'
                    )
                cards.append(
                    f'<div class="pc-formacao-card{classe_status}">'
                    f'{topo}'
                    f'<div class="pc-formacao-nome">{swatch}'
                    f'{html.escape(item["nome"])}</div>'
                    f'{quando_html}'
                    f'<div class="pc-formacao-desc">'
                    f'{html.escape(item["descricao"])}</div>'
                    f'{badge_html}'
                    "</div>"
                )
            st.markdown(
                f'<div class="pc-formacao-grid">{"".join(cards)}</div>',
                unsafe_allow_html=True,
            )

            col_mini, _ = st.columns([1.6, 2.4])
            with col_mini:
                if st.button(
                    "🎯 Testar esta categoria",
                    key=f"btn_mini_quiz_{cat_id}_{cid_guia}",
                    help=(
                        f"Mini-quiz rápido com até 3 perguntas de "
                        f"{categoria['titulo']}."
                    ),
                ):
                    mini_seq = int(st.session_state.get("_mini_quiz_seq", 0)) + 1
                    st.session_state["_mini_quiz_seq"] = mini_seq
                    st.session_state["_mini_quiz"] = {
                        "id": mini_seq,
                        "categoria_id": cat_id,
                        "perguntas": fu.sortear_mini_quiz(cat_id, 3),
                    }
                    st.rerun()
            mini = st.session_state.get("_mini_quiz")
            if isinstance(mini, dict) and mini.get("categoria_id") == cat_id:
                _render_mini_quiz_guia(cat_id, mini, cid_guia)

            st.caption(
                "Marque o que você já estudou ou quer revisar em cada item:"
            )
            for item in itens_cat:
                atual = marcacoes.get(item["id"])
                rotulo_status = (
                    "✅ já estudei"
                    if atual == "estudei"
                    else (
                        "🔁 quero revisar"
                        if atual == "revisar"
                        else "⬜ ainda não marcado"
                    )
                )
                col_nome, col_estudei, col_revisar = st.columns(
                    [3.4, 1.3, 1.3], vertical_alignment="center"
                )
                with col_nome:
                    st.markdown(
                        f"{item['icone']} **{item['nome']}** — {rotulo_status}"
                    )
                with col_estudei:
                    if st.button(
                        "✅ Já estudei",
                        key=f"guia_btn_estudei_{cid_guia}_{item['id']}",
                        width="stretch",
                    ):
                        _salvar_marcacao_guia(
                            cid_guia,
                            item["id"],
                            None if atual == "estudei" else "estudei",
                        )
                        st.rerun()
                with col_revisar:
                    if st.button(
                        "🔁 Quero revisar",
                        key=f"guia_btn_revisar_{cid_guia}_{item['id']}",
                        width="stretch",
                    ):
                        _salvar_marcacao_guia(
                            cid_guia,
                            item["id"],
                            None if atual == "revisar" else "revisar",
                        )
                        st.rerun()

    st.info(
        "Dica: o selo do **Tempo Litúrgico** na aba 'Escala & WhatsApp' "
        "também mostra a cor indicada para cada data de missa."
    )


def _render_estatisticas_quiz(
    tentativas: list[dict[str, Any]],
    *,
    chave_prefixo: str,
    titulo: str = "📊 Histórico e evolução do Quiz",
    mostrar_mais_erradas: bool = True,
) -> None:
    """Mostra evolução, melhor resultado, taxa por nível e perguntas erradas."""
    stats = fu.estatisticas_quiz(tentativas)
    if not stats["total_tentativas"]:
        st.caption(
            "Ainda não há tentativas registradas. Jogue uma rodada para começar "
            "a acompanhar a evolução!"
        )
        return

    st.markdown(f"**{titulo}**")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Tentativas", int(stats["total_tentativas"]))
    col2.metric("Média de acertos", f"{stats['percentual_medio']:.1f}%")
    melhor = stats.get("melhor_resultado")
    if isinstance(melhor, dict):
        col3.metric(
            "Melhor resultado",
            f"{int(melhor['acertos'])}/{int(melhor['total'])}",
            f"{float(melhor['percentual']):.0f}%",
        )
        col4.metric(
            "Total de acertos",
            int(stats["total_acertos"]),
            f"de {int(stats['total_perguntas'])} perguntas",
        )
    else:
        col3.metric("Melhor resultado", "—")
        col4.metric("Total de acertos", int(stats["total_acertos"]))

    evolucao = list(stats.get("evolucao") or [])
    if evolucao:
        df_evolucao = pd.DataFrame(
            [
                {
                    "Tentativa": posicao,
                    "Acertos (%)": float(item["percentual"]),
                    "Nível": str(item["nivel"]),
                }
                for posicao, item in enumerate(evolucao, start=1)
            ]
        )
        st.line_chart(df_evolucao, x="Tentativa", y="Acertos (%)", height=220)

    por_nivel = stats.get("por_nivel") or {}
    if por_nivel:
        st.markdown("**Taxa de acerto por nível**")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Nível": nivel,
                        "Tentativas": int(dados["tentativas"]),
                        "Acertos": int(dados["acertos"]),
                        "Perguntas": int(dados["total_perguntas"]),
                        "Taxa (%)": float(dados["percentual"]),
                    }
                    for nivel, dados in por_nivel.items()
                ]
            ),
            hide_index=True,
            width="stretch",
        )

    with st.expander(
        f"🕘 Histórico de tentativas ({int(stats['total_tentativas'])})",
        expanded=False,
    ):
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Data/hora": str(item.get("data_hora") or ""),
                        "Nível": str(item.get("nivel") or ""),
                        "Acertos": int(item.get("acertos") or 0),
                        "Total": int(item.get("total") or 0),
                        "Pontos": int(item.get("pontos_creditados") or 0),
                        "Valeu pontos": "Sim" if item.get("vale_pontos") else "Não (prática)",
                        "Erros": len(item.get("erros") or []),
                    }
                    for item in reversed(
                        [fu.normalizar_tentativa(t) for t in tentativas]
                    )
                ]
            ),
            hide_index=True,
            width="stretch",
        )

    mais_erradas = list(stats.get("perguntas_mais_erradas") or [])
    if mostrar_mais_erradas and mais_erradas:
        st.markdown("**Perguntas que mais geram erros**")
        for posicao, item in enumerate(mais_erradas[:10], start=1):
            info = fu.mapa_pergunta_guia(item["pergunta_id"])
            col_texto, col_guia = st.columns([4.0, 1.4], vertical_alignment="center")
            with col_texto:
                st.markdown(
                    f"{posicao}. {item['pergunta']} — "
                    f"**{int(item['erros'])} erro(s)** ({item['nivel']})"
                )
            with col_guia:
                if info and info.get("item_id"):
                    st.button(
                        "📖 Estudar no Guia",
                        key=(
                            f"btn_guia_erro_{chave_prefixo}_"
                            f"{int(item['pergunta_id'])}"
                        ),
                        width="stretch",
                        on_click=_ir_para_guia,
                        args=(info["item_id"],),
                    )
                else:
                    st.caption("No Guia: —")


def _render_quiz_coroinhas(coroinha_fixo_id: int | None = None) -> None:
    """Jogo de 5 perguntas sorteadas com placar salvo em ``pontos_quiz``.

    Guarda o histórico de tentativas, aplica o limite diário de pontos
    (allow "praticar sem valer pontos"), mostra evolução/estatísticas e liga
    cada erro ao item correspondente do Guia de Formação.

    No Portal Público do Coroinha (sem senha), ``coroinha_fixo_id`` restringe
    o placar ao coroinha do link, sem listar os demais nomes.
    """
    _titulo_secao("patch-question", "Quiz dos Coroinhas", 3)
    st.caption(
        "São **82 perguntas** litúrgicas divididas em **três níveis** — "
        "🌱 Primeiros Passos, 📖 Formação Litúrgica e 🔥 Desafio dos Veteranos / "
        "Cerimoniários — e o app sorteia **5 por rodada**. Escolha o seu nome, "
        "responda com atenção e acompanhe sua evolução; cada acerto vale "
        "**+1 ponto** até o limite de "
        f"**{fu.LIMITE_PONTOS_DIA} pontos por dia**, com a opção de "
        "**praticar sem valer pontos**."
    )
    try:
        coroinhas = db.listar_coroinhas(somente_ativos=True)
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar os coroinhas: {exc}")
        return
    if not coroinhas:
        st.warning(
            "Nenhum coroinha ativo cadastrado. Cadastre ou ative coroinhas na aba "
            "'Coroinhas' para jogar o quiz."
        )
        return

    mapa = {int(c["id"]): c for c in coroinhas}
    ids = sorted(
        mapa, key=lambda i: (str(mapa[i].get("nome") or "").casefold(), i)
    )

    def _rotulo_jogador(cid_item: int) -> str:
        nome_j = str(mapa[cid_item].get("nome") or f"ID {cid_item}")
        pontos_j = int(mapa[cid_item].get("pontos_quiz") or 0)
        return f"{nome_j} — 🎯 {pontos_j} ponto(s)"

    if coroinha_fixo_id is not None:
        cid = int(coroinha_fixo_id)
        if cid not in mapa:
            st.warning(
                "Coroinha não encontrado ou inativo para jogar o quiz."
            )
            return
        ids = [cid]
    else:
        cid_escolhido = st.selectbox(
            "Quem vai jogar?",
            options=ids,
            index=None,
            format_func=_rotulo_jogador,
            placeholder="Selecione o seu nome...",
            key="quiz_coroinha_id",
        )
        if cid_escolhido is None:
            st.info("Selecione o seu nome no campo acima para começar o quiz.")
            try:
                tentativas_gerais = db.listar_tentativas_quiz()
            except (ValueError, db.ErroBanco) as exc:
                st.warning(f"Não foi possível carregar o histórico do quiz: {exc}")
                tentativas_gerais = []
            _render_estatisticas_quiz(
                tentativas_gerais,
                chave_prefixo="geral",
                titulo="📊 Estatísticas gerais da turma no Quiz",
            )
            return
        cid = int(cid_escolhido)
    coroinha = mapa[cid]
    nome = str(coroinha.get("nome") or "Coroinha")
    pontos_atuais = int(coroinha.get("pontos_quiz") or 0)
    try:
        pontos_hoje = db.pontos_quiz_hoje(cid)
    except (ValueError, db.ErroBanco):
        pontos_hoje = 0
    restante_hoje = max(0, fu.LIMITE_PONTOS_DIA - pontos_hoje)
    st.markdown(
        f'<div class="pc-quiz-pontos">🎯 {html.escape(nome)} — {pontos_atuais} '
        f'ponto(s) no Quiz</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        f"Hoje: {pontos_hoje} de {fu.LIMITE_PONTOS_DIA} ponto(s) creditados — "
        f"restam **{restante_hoje}** ponto(s) com valor para o placar. "
        "Rodadas sem pontos continuam valendo prática e entram no histórico."
    )

    rodada = st.session_state.get("_quiz_rodada")
    if isinstance(rodada, dict) and int(rodada.get("coroinha_id") or 0) != cid:
        rodada = None
        st.session_state.pop("_quiz_rodada", None)

    def _iniciar_rodada(
        nivel_escolhido: str | None = None,
        *,
        perguntas_escolhidas: list[dict[str, Any]] | None = None,
        vale_pontos: bool = True,
    ) -> None:
        sequencia = int(st.session_state.get("_quiz_seq", 0)) + 1
        st.session_state["_quiz_seq"] = sequencia
        lista_perguntas = (
            list(perguntas_escolhidas)
            if perguntas_escolhidas
            else quiz.sortear_perguntas(
                quiz.QUANTIDADE_POR_RODADA, nivel=nivel_escolhido
            )
        )
        st.session_state["_quiz_rodada"] = {
            "id": sequencia,
            "coroinha_id": cid,
            "coroinha_nome": nome,
            "nivel": nivel_escolhido,
            "perguntas": lista_perguntas,
            "indice": 0,
            "respostas": [],
            "respondida": False,
            "escolha": None,
            "finalizada": False,
            "salva": False,
            "vale_pontos": bool(vale_pontos),
            "acertos": 0,
            "erros": [],
            "total_pontos": pontos_atuais,
            "resultado_salvo": None,
            "erro_salvar": None,
        }

    def _salvar_pontuacao() -> None:
        acertos_rodada = int(rodada.get("acertos") or 0)
        total_rodada = len(list(rodada.get("perguntas") or []))
        try:
            resultado = db.registrar_tentativa_quiz(
                cid,
                rodada.get("nivel"),
                acertos_rodada,
                total_rodada,
                vale_pontos=bool(rodada.get("vale_pontos", True)),
                erros=list(rodada.get("erros") or []),
            )
        except (ValueError, db.ErroBanco) as exc:
            rodada["erro_salvar"] = str(exc)
        else:
            rodada["salva"] = True
            rodada["erro_salvar"] = None
            rodada["resultado_salvo"] = resultado
            rodada["total_pontos"] = int(resultado.get("total_pontos") or 0)
        st.session_state["_quiz_rodada"] = rodada

    def _abrir_estudo_no_guia(pergunta_id: int) -> None:
        info = fu.mapa_pergunta_guia(pergunta_id)
        if info and info.get("item_id"):
            _ir_para_guia(info["item_id"])

    if not isinstance(rodada, dict):
        opcoes_nivel = ["🎲 Todos os níveis", *quiz.NIVEIS_QUIZ]
        cfg_nivel, cfg_pratica = st.columns([1.6, 1.4], vertical_alignment="bottom")
        with cfg_nivel:
            nivel_escolhido = st.selectbox(
                "Nível das perguntas",
                options=opcoes_nivel,
                index=0,
                key="quiz_nivel_escolhido",
            )
        with cfg_pratica:
            praticar = st.checkbox(
                "🧪 Praticar sem valer pontos",
                key="quiz_praticar_sem_pontos",
                help=(
                    "A tentativa entra no histórico e nas estatísticas, mas não "
                    f"soma pontos (limite de {fu.LIMITE_PONTOS_DIA} por dia)."
                ),
            )
        nivel_rodada = None if nivel_escolhido == opcoes_nivel[0] else nivel_escolhido
        if st.button(
            "🎯 Começar Quiz (5 perguntas sorteadas)",
            type="primary",
            key="btn_quiz_comecar",
        ):
            _iniciar_rodada(nivel_rodada, vale_pontos=not praticar)
            st.rerun()
        st.info(
            "Escolha o nível (ou deixe em 'Todos os níveis'), decida se quer "
            "praticar sem valer pontos e clique no botão acima para sortear as "
            "5 perguntas da rodada!"
        )
        try:
            tentativas_jogador = db.listar_tentativas_quiz(cid)
        except (ValueError, db.ErroBanco) as exc:
            st.warning(f"Não foi possível carregar o histórico do quiz: {exc}")
            tentativas_jogador = []
        with st.expander("📈 Meu histórico e evolução neste Quiz", expanded=False):
            _render_estatisticas_quiz(
                tentativas_jogador,
                chave_prefixo=f"jogador_{cid}",
                titulo=f"📊 Evolução de {nome}",
                mostrar_mais_erradas=False,
            )
        return

    perguntas = rodada["perguntas"]
    total = len(perguntas)
    letras = "ABCD"

    if rodada.get("finalizada"):
        acertos = int(rodada.get("acertos") or 0)
        percentual = round(acertos / total * 100) if total else 0
        nome_rodada = str(rodada.get("coroinha_nome") or nome)
        _titulo_secao("trophy", f"Resultado de {nome_rodada}", 4)
        st.markdown(f"### {acertos} de {total} acertos ({percentual}%)")
        if acertos == total:
            st.success("🌟 Perfeito! Você acertou todas as perguntas. Parabéns!")
        elif acertos >= 3:
            st.success(
                "👏 Muito bem! Você conhece bem os objetos e as cores litúrgicas."
            )
        elif acertos >= 1:
            st.info(
                "💪 Bom começo! Revise o guia e jogue de novo para aprender mais."
            )
        else:
            st.info(
                "📖 Não desanime! Leia o Guia de Formação Litúrgica e tente "
                "outra vez."
            )

        if rodada.get("salva"):
            resultado = rodada.get("resultado_salvo") or {}
            total_pontos = int(rodada.get("total_pontos") or 0)
            creditados = int(resultado.get("pontos_creditados") or 0)
            vale_pontos = bool(rodada.get("vale_pontos", True))
            if not vale_pontos:
                st.info(
                    "🧪 Rodada de prática registrada no histórico sem valer "
                    f"pontos. Seu placar continua com {total_pontos} ponto(s)."
                )
            elif creditados > 0:
                st.success(
                    f"🎯 +{creditados} ponto(s) somado(s) ao seu placar! "
                    f"Total: {total_pontos} ponto(s) no Quiz."
                )
                if acertos > creditados:
                    st.info(
                        f"ℹ️ O limite diário de {fu.LIMITE_PONTOS_DIA} ponto(s) "
                        f"foi atingido: {acertos - creditados} acerto(s) desta "
                        "rodada não somaram pontos, mas a tentativa ficou no "
                        "histórico."
                    )
            elif acertos > 0 and vale_pontos:
                st.info(
                    f"ℹ️ Você já atingiu o limite diário de "
                    f"{fu.LIMITE_PONTOS_DIA} ponto(s) hoje. A tentativa ficou "
                    f"salva no histórico e o placar continua com {total_pontos} "
                    "ponto(s). Volte amanhã ou pratique sem valer pontos."
                )
            else:
                st.info(
                    "Nenhum ponto somado nesta rodada. "
                    f"Seu placar continua com {total_pontos} ponto(s)."
                )
        elif rodada.get("erro_salvar"):
            st.error(
                "Não foi possível salvar os pontos no banco: "
                f"{rodada.get('erro_salvar')}"
            )
            if st.button(
                "💾 Tentar salvar pontos novamente",
                key="btn_quiz_salvar_retry",
            ):
                _salvar_pontuacao()
                st.rerun()

        erros_rodada = [int(e) for e in (rodada.get("erros") or [])]
        with st.expander(
            "📋 Revisão das perguntas desta rodada", expanded=acertos < total
        ):
            respostas = list(rodada.get("respostas") or [])
            for posicao, pergunta in enumerate(perguntas, start=1):
                certa = pergunta["correta"]
                acertou_revisao = (
                    bool(respostas[posicao - 1])
                    if posicao - 1 < len(respostas)
                    else False
                )
                icone = "✅" if acertou_revisao else "❌"
                st.markdown(
                    f"{icone} **{posicao}. {pergunta['pergunta']}**  \n"
                    f"Resposta certa: **{letras[certa]}) "
                    f"{pergunta['alternativas'][certa]}**  \n"
                    f"💡 {pergunta['explicacao']}"
                )
                if not acertou_revisao:
                    info_guia = fu.mapa_pergunta_guia(pergunta.get("id"))
                    if info_guia and info_guia.get("item_id"):
                        st.caption(
                            f"📖 No Guia: **{info_guia['categoria_titulo']}** — "
                            f"{info_guia['item_nome']}"
                        )
                        st.button(
                            "📖 Estudar no Guia",
                            key=(
                                f"btn_quiz_revisao_guia_{rodada['id']}_"
                                f"{posicao}"
                            ),
                            on_click=_abrir_estudo_no_guia,
                            args=(int(pergunta.get("id")),),
                        )

        col_refazer, col_jogar = st.columns([1.4, 1.0])
        with col_refazer:
            if erros_rodada:
                if st.button(
                    f"🔁 Refazer só as erradas ({len(erros_rodada)})",
                    type="primary",
                    key="btn_quiz_refazer_erradas",
                    width="stretch",
                ):
                    _iniciar_rodada(
                        rodada.get("nivel"),
                        perguntas_escolhidas=quiz.montar_perguntas_por_ids(
                            erros_rodada
                        ),
                        vale_pontos=bool(rodada.get("vale_pontos", True)),
                    )
                    st.rerun()
        with col_jogar:
            if st.button(
                "🔁 Jogar Novamente",
                type="primary" if not erros_rodada else "secondary",
                key="btn_quiz_jogar_novamente",
                width="stretch",
            ):
                _iniciar_rodada(
                    rodada.get("nivel"),
                    vale_pontos=bool(rodada.get("vale_pontos", True)),
                )
                st.rerun()
        return

    indice = max(0, min(int(rodada.get("indice") or 0), total - 1))
    pergunta = perguntas[indice]
    nivel_atual = rodada.get("nivel")
    sufixo_nivel = (
        f" • {html.escape(str(nivel_atual))}" if nivel_atual else ""
    )
    marca_pratica = (
        " • 🧪 prática sem pontos"
        if not bool(rodada.get("vale_pontos", True))
        else ""
    )
    st.markdown(
        f'<div class="pc-quiz-progresso">Pergunta {indice + 1} de {total} '
        f'• {int(rodada.get("acertos") or 0)} acerto(s) até agora'
        f'{sufixo_nivel}{marca_pratica}</div>',
        unsafe_allow_html=True,
    )
    st.markdown(f"#### {pergunta['pergunta']}")

    if not rodada.get("respondida"):
        escolha = st.radio(
            "Escolha a alternativa correta:",
            options=list(range(len(pergunta["alternativas"]))),
            format_func=lambda i: f"{letras[i]}) {pergunta['alternativas'][i]}",
            index=None,
            key=f"quiz_opcao_{rodada['id']}_{indice}",
        )
        if st.button(
            "✅ Confirmar resposta",
            type="primary",
            key=f"btn_quiz_confirmar_{rodada['id']}_{indice}",
        ):
            if escolha is None:
                st.warning("Escolha uma alternativa antes de confirmar.")
            else:
                acertou = quiz.corrigir_resposta(pergunta, escolha)
                respostas = list(rodada.get("respostas") or [])
                respostas.append(bool(acertou))
                rodada["respostas"] = respostas
                rodada["acertos"] = quiz.calcular_acertos(respostas)
                erros = list(rodada.get("erros") or [])
                if not acertou:
                    pid = pergunta.get("id")
                    if pid is not None and int(pid) not in erros:
                        erros.append(int(pid))
                rodada["erros"] = erros
                rodada["escolha"] = int(escolha)
                rodada["respondida"] = True
                st.session_state["_quiz_rodada"] = rodada
                st.rerun()
        return

    acertou = quiz.corrigir_resposta(pergunta, rodada.get("escolha"))
    certa = pergunta["correta"]
    if acertou:
        st.success(
            f"✅ Acertou! Resposta certa: {letras[certa]}) "
            f"{pergunta['alternativas'][certa]}"
        )
    else:
        st.error(
            f"❌ Não foi dessa vez. A resposta certa é {letras[certa]}) "
            f"{pergunta['alternativas'][certa]}."
        )
    st.info(f"💡 {pergunta['explicacao']}")

    if not acertou:
        info_guia = fu.mapa_pergunta_guia(pergunta.get("id"))
        if info_guia and info_guia.get("item_id"):
            st.caption(
                f"📖 No Guia: **{info_guia['categoria_titulo']}** — "
                f"{info_guia['item_nome']}"
            )
            st.button(
                "📖 Estudar no Guia",
                key=f"btn_quiz_estudar_{rodada['id']}_{indice}",
                on_click=_abrir_estudo_no_guia,
                args=(int(pergunta.get("id")),),
            )

    ultima = indice >= total - 1
    if st.button(
        "🏁 Ver resultado" if ultima else "➡️ Próxima pergunta",
        type="primary",
        key=f"btn_quiz_avancar_{rodada['id']}_{indice}",
    ):
        if ultima:
            rodada["finalizada"] = True
            _salvar_pontuacao()
        else:
            rodada["indice"] = indice + 1
            rodada["respondida"] = False
            rodada["escolha"] = None
            st.session_state["_quiz_rodada"] = rodada
        st.rerun()


_ROTULOS_SUB_ABAS_FORMACAO = (
    "Álbum de 20 Figurinhas & Passaporte",
    "Quiz dos Coroinhas",
    "Guia de Formação Litúrgica",
)


def _render_formacao_quiz_conteudo(
    *,
    modo_publico: bool = False,
    coroinha_publico: dict[str, Any] | None = None,
    metricas_publicas: dict[str, int] | None = None,
) -> None:
    """Renderiza as 3 sub-abas de Formação & Quiz (app e Portal Público).

    1. Álbum de 20 Figurinhas & Passaporte;
    2. Quiz dos Coroinhas;
    3. Guia de Formação Litúrgica.
    """
    sub_album, sub_quiz, sub_guia = st.tabs(
        list(_ROTULOS_SUB_ABAS_FORMACAO),
        key="pc_sub_abas_formacao",
        on_change="rerun",
    )
    with sub_album:
        if (
            modo_publico
            and coroinha_publico is not None
            and metricas_publicas is not None
        ):
            _render_album_corpo(
                coroinha_publico,
                metricas_publicas,
                chave_prefixo=f"portal_{int(coroinha_publico.get('id') or 0)}",
                publico=True,
            )
        else:
            _render_aba_album()
    with sub_quiz:
        if modo_publico and coroinha_publico is not None:
            _render_quiz_coroinhas(
                coroinha_fixo_id=int(coroinha_publico.get("id") or 0)
            )
        else:
            _render_quiz_coroinhas()
    with sub_guia:
        if modo_publico and coroinha_publico is not None:
            _render_guia_formacao(
                coroinha_fixo_id=int(coroinha_publico.get("id") or 0)
            )
        else:
            _render_guia_formacao()


def _render_aba_formacao() -> None:
    """Aba 5: Álbum de Figurinhas, Quiz dos Coroinhas e Guia de Formação."""
    _titulo_secao("book", "Formação & Quiz", 3)
    st.caption(
        "Acompanhe o Álbum de 20 Figurinhas & Passaporte, teste seus "
        "conhecimentos no Quiz dos Coroinhas e estude o Guia de Formação "
        "Litúrgica com os objetos, as vestes, os livros, as partes da Santa "
        "Missa e as cores litúrgicas."
    )
    _render_formacao_quiz_conteudo()


# ---------------------------------------------------------------------------
# Sub-aba de Formação & Quiz — Álbum de Figurinhas & Passaporte das Missas
# ---------------------------------------------------------------------------

_CSS_ALBUM = """
<style>
.pc-album-wrap { overflow-x: visible; padding: 2px 0 8px; }
.pc-album-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 10px;
    min-width: 0;
}
.pc-album-card {
    background: #fffaf0;
    border: 1px solid #e3d2ad;
    border-radius: 12px;
    padding: 6px;
    text-align: center;
    box-shadow: 0 2px 8px rgba(74, 20, 40, 0.08);
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
}
.pc-album-card img {
    width: 100%;
    height: auto;
    display: block;
    border-radius: 8px;
}
.pc-album-card--locked {
    background: #f1ebe1;
    border-color: #cbbba3;
    box-shadow: none;
}
.pc-album-titulo {
    font-size: 0.73rem;
    font-weight: 700;
    color: #4a1428;
    line-height: 1.18;
    overflow-wrap: anywhere;
}
.pc-album-status {
    font-size: 0.64rem;
    font-weight: 700;
    color: #2f7a3e;
    line-height: 1.15;
    min-height: 1.15em;
}
.pc-album-card--locked .pc-album-status { color: #7b6c5e; font-weight: 600; }
.pc-album-progresso {
    font-size: 0.95rem;
    font-weight: 700;
    color: #6b1f3a;
    margin: 0.25rem 0 0.1rem;
}
.pc-album-portal-header {
    text-align: center;
    padding: 1.2rem 1rem 1rem;
    margin-bottom: 0.9rem;
    border-radius: 18px;
    background: linear-gradient(135deg, #6b1f3a, #4a1428);
    color: #fff5df;
    box-shadow: 0 6px 20px rgba(74, 20, 40, 0.22);
}
.pc-album-portal-header .pc-album-portal-emblem {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 52px;
    height: 52px;
    margin-bottom: 0.35rem;
    border-radius: 50%;
    background: rgba(255, 222, 140, 0.18);
    border: 1px solid rgba(255, 222, 140, 0.55);
    color: #ffdf94;
    font-size: 1.55rem;
}
.pc-album-portal-header .pc-album-portal-title {
    font-family: Georgia, "Times New Roman", serif;
    font-size: clamp(1.35rem, 3vw, 2rem);
    font-weight: 700;
    letter-spacing: 0.04em;
}
.pc-album-portal-header .pc-album-portal-subtitle {
    margin-top: 0.15rem;
    font-size: 0.78rem;
    letter-spacing: 0.04em;
    color: #f8e7c2;
    opacity: 0.9;
}
@media (max-width: 760px) {
    .pc-album-wrap { overflow-x: visible; }
    .pc-album-grid {
        grid-template-columns: repeat(3, minmax(0, 1fr));
        min-width: 0;
        gap: 8px;
    }
    .pc-album-titulo { font-size: 0.68rem; }
    .pc-album-status { font-size: 0.6rem; }
}
</style>
"""


def _metricas_album_de_coroinha(
    coroinha: dict[str, Any], ranking_map: dict[int, dict[str, Any]]
) -> dict[str, int]:
    """Combina o cadastro e o ranking nas 4 métricas do álbum."""
    cid = int(coroinha.get("id") or 0)
    base = ranking_map.get(cid, {})
    return album.normalizar_metricas(
        {
            "serviu": base.get("serviu", 0),
            "substituicoes": base.get("substituicoes", 0),
            "reunioes_presentes": base.get("reunioes_presentes", 0),
            "pontos_quiz": base.get("pontos_quiz", coroinha.get("pontos_quiz", 0)),
        }
    )


@st.cache_data(show_spinner=False, max_entries=512)
def _figurinha_album_data_uri(
    numero: int, desbloqueada: bool, texto_falta: str, largura: int = 250
) -> str:
    """Data URI (PNG) da estampa da figurinha para a grade HTML 5×4."""
    dados = cg.gerar_figurinha_album_png(
        numero, desbloqueada=desbloqueada, texto_falta=texto_falta, largura=largura
    )
    return "data:image/png;base64," + base64.b64encode(dados).decode("ascii")


def _html_grid_album(avaliadas: list[dict[str, Any]]) -> str:
    """Monta a grade 5 colunas × 4 linhas com as 20 estampas do álbum."""
    cartoes: list[str] = []
    for item in avaliadas[: album.TOTAL_FIGURINHAS]:
        desbloqueada = bool(item.get("desbloqueada"))
        numero = int(item["numero"])
        titulo = html.escape(str(item.get("titulo") or f"Figurinha {numero}"))
        descricao = html.escape(str(item.get("descricao") or ""))
        status = "Conquistada!"
        if not desbloqueada:
            status = html.escape(str(item.get("texto_falta") or "Bloqueada"))
        uri = _figurinha_album_data_uri(
            numero,
            desbloqueada,
            "" if desbloqueada else str(item.get("texto_falta") or ""),
            250,
        )
        classe = "pc-album-card pc-album-card--unlocked" if desbloqueada else "pc-album-card pc-album-card--locked"
        cartoes.append(
            f'<div class="{classe}">'
            f'<img src="{uri}" alt="Figurinha {numero}: {titulo} — {status}" loading="lazy">'
            f'<div class="pc-album-titulo">{titulo}</div>'
            f'<div class="pc-album-status" title="{descricao}">{status}</div>'
            f"</div>"
        )
    return (
        '<div class="pc-album-wrap"><div class="pc-album-grid" '
        'role="list" aria-label="Álbum de figurinhas (5 colunas por 4 linhas)">'
        + "".join(cartoes)
        + "</div></div>"
    )


@st.cache_data(show_spinner=False, max_entries=64, ttl=1800)
def _album_whatsapp_png_cache(
    nome: str, metricas_tupla: tuple[int, int, int, int]
) -> bytes:
    metricas = {
        "serviu": metricas_tupla[0],
        "substituicoes": metricas_tupla[1],
        "reunioes_presentes": metricas_tupla[2],
        "pontos_quiz": metricas_tupla[3],
    }
    _, png = cg.gerar_imagem_album(nome, metricas, capela=CAPELA_PADRAO)
    return png


@st.cache_data(show_spinner=False, max_entries=32, ttl=1800)
def _passaporte_pdf_cache(nomes_tupla: tuple[str, ...]) -> bytes:
    return passaporte.gerar_passaporte_pdf(list(nomes_tupla), capela=CAPELA_PADRAO)


def _tupla_metricas_album(metricas: dict[str, int]) -> tuple[int, int, int, int]:
    return (
        int(metricas.get("serviu", 0)),
        int(metricas.get("substituicoes", 0)),
        int(metricas.get("reunioes_presentes", 0)),
        int(metricas.get("pontos_quiz", 0)),
    )


def _slug_album(valor: str) -> str:
    return _slug(valor) or "coroinha"


def _garantir_token_portal_cache(coroinha_id: int) -> str:
    """Gera/obtém o token do Portal Público reutilizando o cache da sessão."""
    cid = int(coroinha_id)
    cache = st.session_state.setdefault("_portal_tokens_cache", {})
    if cid not in cache:
        cache[cid] = db.garantir_token_portal(cid)
    return cache[cid]


def _invalidar_token_portal_cache(coroinha_id: int) -> None:
    """Descarta o token em cache depois de renovar o link ou excluir alguém."""
    cache = st.session_state.get("_portal_tokens_cache")
    if isinstance(cache, dict):
        cache.pop(int(coroinha_id), None)


def _card_individual_cache(
    coroinha: dict[str, Any],
    nome: str,
    funcao: str,
    data_item: Any,
    dia_item: Any,
    capela: Any,
    horario: Any,
    observacoes: Any,
) -> bytes:
    """Gera o card individual reaproveitando o mesmo conteúdo em reruns."""
    cache = st.session_state.setdefault("_cards_individuais_cache", {})
    chave = (
        int(coroinha.get("id") or 0),
        str(funcao or ""),
        str(data_item or "")[:10],
        str(dia_item or ""),
        str(capela or ""),
        str(horario or ""),
        str(observacoes or ""),
        str(coroinha.get("foto_path") or ""),
        str(coroinha.get("nome") or ""),
    )
    if chave not in cache:
        foto_bytes, _ = _foto_do_coroinha(coroinha.get("foto_path"), nome)
        _imagem_card, card_bytes = cg.gerar_card_individual(
            nome,
            funcao,
            data_item,
            dia_item,
            capela,
            horario=horario,
            observacoes=observacoes,
            foto=foto_bytes,
        )
        if len(cache) > 120:
            cache.clear()
        cache[chave] = card_bytes
    return cache[chave]


def _url_portal_publico_album(token: str) -> str:
    """Monta o link do Portal Público do Coroinha a partir do token opaco."""
    token_limpo = str(token or "").strip()
    caminho = f"?portal=album&token={quote(token_limpo, safe='')}"
    try:
        headers = st.context.headers
        host = str(headers.get("Host") or headers.get("host") or "").strip()
        if host:
            proto = str(
                headers.get("X-Forwarded-Proto")
                or headers.get("x-forwarded-proto")
                or ""
            ).strip()
            if not proto:
                proto = "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
            return f"{proto}://{host}/{caminho}"
    except Exception:
        pass
    return caminho


def _render_album_corpo(
    coroinha: dict[str, Any],
    metricas: dict[str, int],
    *,
    chave_prefixo: str,
    publico: bool = False,
) -> None:
    """Barra de progresso + grade 5×4 + downloads (coordenação e portal)."""
    status = album.avaliar_figurinhas(metricas)
    resumo = album.resumo_album(metricas)
    desbloqueadas = int(resumo["desbloqueadas"])
    total = int(resumo["total"])
    nome = str(coroinha.get("nome") or "Coroinha")
    cid = int(coroinha.get("id") or 0)

    st.progress(
        desbloqueadas / total if total else 0.0,
        text=f"{desbloqueadas} de {total} figurinhas conquistadas",
    )
    st.markdown(_CSS_ALBUM, unsafe_allow_html=True)
    st.markdown(_html_grid_album(status), unsafe_allow_html=True)

    if not publico:
        cols_metricas = st.columns(4)
        with cols_metricas[0]:
            st.metric("Missas servidas", int(metricas.get("serviu", 0)))
        with cols_metricas[1]:
            st.metric("Substituições", int(metricas.get("substituicoes", 0)))
        with cols_metricas[2]:
            st.metric("Reuniões / ensaios", int(metricas.get("reunioes_presentes", 0)))
        with cols_metricas[3]:
            st.metric("Pontos no quiz", int(metricas.get("pontos_quiz", 0)))
    else:
        st.caption(
            f"Missas servidas: {metricas.get('serviu', 0)} • "
            f"Substituições: {metricas.get('substituicoes', 0)} • "
            f"Reuniões/ensaios: {metricas.get('reunioes_presentes', 0)} • "
            f"Quiz: {metricas.get('pontos_quiz', 0)} pontos"
        )

    proxima = album.proxima_figurinha(status)
    if proxima is None:
        st.success("🎉 Álbum completo! Todas as 20 figurinhas foram conquistadas.")
    else:
        st.info(
            f"Próxima figurinha: **{proxima['numero']}. {proxima['titulo']}** — "
            f"{proxima['criterio']} ({proxima['texto_falta']})."
        )

    try:
        png = _album_whatsapp_png_cache(nome, _tupla_metricas_album(metricas))
        ano_slug = f"album_{_slug_album(nome)}.png"
        st.download_button(
            "📲 Baixar Imagem do Álbum (WhatsApp) — 1080×1350",
            data=png,
            file_name=ano_slug,
            mime="image/png",
            key=f"btn_baixar_album_png_{chave_prefixo}_{cid}",
            width="stretch",
            help="Imagem em retrato (1080×1350 px) com a grade 5×4 das 20 "
                 "figurinhas, pronta para enviar no WhatsApp dos pais.",
        )
    except Exception as exc:
        st.error(f"Não foi possível gerar a imagem do álbum: {exc}")

    mensagem = album.montar_mensagem_album(nome, metricas, capela=CAPELA_PADRAO)
    col_pdf, col_whats = st.columns([1.0, 1.0], gap="medium")
    with col_pdf:
        try:
            pdf = _passaporte_pdf_cache((nome,))
            st.download_button(
                "🖨️ Imprimir Passaporte PDF (A4 — 4 cartões por folha)",
                data=pdf,
                file_name=passaporte.nome_arquivo_passaporte(nome),
                mime="application/pdf",
                key=f"btn_baixar_passaporte_{chave_prefixo}_{cid}",
                width="stretch",
                help="Cartão imprimível com 20 quadrinhos numerados e o nome "
                     "abreviado de cada santo; a folha A4 traz 4 cartões.",
            )
        except Exception as exc:
            st.error(f"Não foi possível gerar o passaporte: {exc}")
    with col_whats:
        telefone_pais = None if publico else coroinha.get("telefone_pais")
        url_whatsapp_album = (
            wu.url_whatsapp(telefone_pais, mensagem) if not publico else None
        )
        if url_whatsapp_album:
            st.link_button(
                "💬 Enviar no WhatsApp dos Pais",
                url_whatsapp_album,
                width="stretch",
                key=f"btn_enviar_album_whatsapp_{chave_prefixo}_{cid}",
                help="Abre a conversa do WhatsApp com os pais/responsáveis e a "
                     "mensagem do álbum pronta. Baixe o PNG e anexe a imagem.",
            )
        else:
            st.link_button(
                "💬 Compartilhar no WhatsApp" if publico else "💬 Enviar no WhatsApp dos Pais",
                wu.url_whatsapp_compartilhar(mensagem),
                width="stretch",
                key=f"btn_enviar_album_whatsapp_{chave_prefixo}_{cid}",
                help="Abre o WhatsApp com a mensagem do álbum pronta para "
                     "escolher o contato. Baixe o PNG e anexe a imagem.",
            )
            if not publico:
                st.caption(
                    "Sem telefone cadastrado: o link abre o WhatsApp para "
                    "escolher o contato."
                )
    with st.expander("💬 Mensagem pronta para os pais"):
        st.code(mensagem, language=None)


def _render_album_coordenacao(
    coroinhas: list[dict[str, Any]],
    ranking_map: dict[int, dict[str, Any]],
    *,
    chave_ui: str = "coord",
) -> None:
    """Visão da coordenação: escolhe o coroinha e mostra o álbum completo."""
    mapa = {int(c["id"]): c for c in coroinhas}
    opcoes = sorted(
        mapa,
        key=lambda cid: (str(mapa[cid].get("nome") or "").casefold(), cid),
    )

    def _rotulo(cid: int) -> str:
        c = mapa.get(cid, {})
        nome = str(c.get("nome") or f"ID {cid}")
        cargo = db._cargo_seguro(c.get("cargo"))
        if cargo == "Cerimoniário(a)":
            return f"{nome} — 🕯️ Cerimoniário(a)"
        return nome

    coroinha_id = st.selectbox(
        "Coroinha ou cerimoniário",
        options=opcoes,
        format_func=_rotulo,
        key=f"album_coroinha_selecionado_{chave_ui}",
        help="Escolha quem você quer acompanhar. O progresso é calculado "
             "automaticamente pelas missas servidas, substituições, reuniões "
             "e pontos no quiz.",
    )
    coroinha = mapa.get(int(coroinha_id))
    if not coroinha:
        return
    metricas = _metricas_album_de_coroinha(coroinha, ranking_map)
    _render_album_corpo(
        coroinha, metricas, chave_prefixo=chave_ui, publico=False
    )

    st.divider()
    _titulo_secao("link-45deg", "Portal Público do Coroinha", 5)
    st.caption(
        "Compartilhe este link com os pais para eles acompanharem o álbum "
        "do coroinha sem precisar da senha da coordenação. O endereço usa um "
        "**código aleatório e opaco** (sem o ID sequencial do cadastro) e "
        "pode ser renovado a qualquer momento."
    )
    token_publico = ""
    try:
        token_publico = db.garantir_token_portal(int(coroinha_id))
    except (ValueError, db.ErroBanco) as exc:
        st.warning(f"Não foi possível gerar o link público: {exc}")
    if token_publico:
        url_publica = _url_portal_publico_album(token_publico)
        col_link, col_abrir, col_novo = st.columns(
            [2.2, 1.0, 1.0], vertical_alignment="bottom"
        )
        with col_link:
            st.code(url_publica, language=None)
        with col_abrir:
            st.link_button(
                "🔗 Abrir Portal Público",
                url=url_publica,
                width="stretch",
                key=f"btn_abrir_portal_{chave_ui}_{int(coroinha_id)}",
                help="Abre a página pública do álbum deste coroinha.",
            )
        with col_novo:
            if st.button(
                "🔄 Gerar novo link",
                key=f"btn_renovar_portal_{chave_ui}_{int(coroinha_id)}",
                width="stretch",
                help="Invalida o link atual e cria outro código aleatório.",
            ):
                try:
                    db.gerar_novo_token_portal(int(coroinha_id))
                except (ValueError, db.ErroBanco) as exc:
                    st.error(f"Não foi possível gerar um novo link: {exc}")
                else:
                    _invalidar_token_portal_cache(int(coroinha_id))
                    _definir_flash(
                        "success",
                        "Novo link do Portal Público gerado. "
                        "O link anterior foi invalidado.",
                    )
                    st.rerun()
        st.caption(
            "🔐 Quem tiver o link acessa apenas o álbum deste coroinha, sem "
            "dados privados."
        )

    with st.expander("🖨️ Imprimir passaportes de todos os coroinhas ativos"):
        st.caption(
            "Gera um PDF A4 com 4 cartões por folha (cada cartão tem 20 "
            "quadrinhos numerados com o nome abreviado de cada santo)."
        )
        nomes_todos = tuple(
            str(mapa[cid].get("nome") or "Coroinha")
            for cid in opcoes
        )
        try:
            pdf_todos = _passaporte_pdf_cache(nomes_todos)
            st.download_button(
                "🖨️ Baixar Passaporte de Todos (PDF A4)",
                data=pdf_todos,
                file_name="passaportes_missoes_todos.pdf",
                mime="application/pdf",
                key=f"btn_baixar_passaportes_todos_{chave_ui}",
                width="stretch",
            )
        except Exception as exc:
            st.error(f"Não foi possível gerar os passaportes: {exc}")


def _render_painel_album_coordenacao(
    coroinhas: list[dict[str, Any]],
    ranking_map: dict[int, dict[str, Any]],
    *,
    chave_ui: str = "coord",
) -> None:
    """Painel coletivo do álbum para a coordenação, com exportação CSV/PDF."""
    try:
        painel = ralb.montar_painel_album(coroinhas, ranking_map)
    except Exception as exc:
        st.warning(f"Não foi possível montar o painel do álbum: {exc}")
        return
    linhas = list(painel.get("linhas") or [])
    if not linhas:
        return
    with st.expander(
        "📊 Painel de progresso do Álbum — todos os coroinhas ativos",
        expanded=True,
    ):
        cols = st.columns(3)
        cols[0].metric(
            "Figurinhas conquistadas (coletivo)",
            f"{int(painel['total_figurinhas'])}/{int(painel['total_possivel'])}",
            f"{float(painel['percentual_coletivo']):.1f}%",
        )
        cols[1].metric(
            "Coroinhas / cerimoniários ativos", int(painel["total_coroinhas"])
        )
        cols[2].metric("Álbuns completos", int(painel["completos"]))
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Nome": linha["nome"],
                        "Cargo": linha["cargo"],
                        "Figurinhas": (
                            f"{int(linha['conquistadas'])}/{int(linha['total'])} "
                            f"({float(linha['percentual']):.1f}%)"
                        ),
                        "Próxima figurinha": (
                            "Álbum completo 🎉"
                            if linha["completo"]
                            else (
                                f"{linha['proxima_numero']}. "
                                f"{linha['proxima_titulo']}"
                            )
                        ),
                        "Critério": (
                            "—" if linha["completo"] else linha["proxima_criterio"]
                        ),
                        "Falta": (
                            "—" if linha["completo"] else linha["proxima_falta"]
                        ),
                    }
                    for linha in linhas
                ]
            ),
            hide_index=True,
            width="stretch",
        )
        col_csv, col_pdf = st.columns(2)
        with col_csv:
            try:
                csv_painel = ralb.gerar_csv_painel_album(painel)
                st.download_button(
                    "📥 Exportar Painel em CSV",
                    data=csv_painel,
                    file_name="painel_album_coroinhas.csv",
                    mime="text/csv",
                    key=f"btn_album_painel_csv_{chave_ui}",
                    width="stretch",
                )
            except Exception as exc:
                st.error(f"Não foi possível gerar o CSV do painel: {exc}")
        with col_pdf:
            try:
                pdf_painel = ralb.gerar_pdf_painel_album(
                    painel, capela=CAPELA_PADRAO
                )
                st.download_button(
                    "🖨️ Exportar Painel em PDF",
                    data=pdf_painel,
                    file_name="painel_album_coroinhas.pdf",
                    mime="application/pdf",
                    key=f"btn_album_painel_pdf_{chave_ui}",
                    width="stretch",
                )
            except Exception as exc:
                st.error(f"Não foi possível gerar o PDF do painel: {exc}")


def _render_aba_album() -> None:
    """Sub-aba 1 de Formação & Quiz: Álbum de 20 Figurinhas & Passaporte."""
    _titulo_secao("journal-album", "Álbum de Figurinhas & Passaporte das Missas", 3)
    st.caption(
        "Coleção completa de **20 figurinhas de Jesus, Nossa Senhora e Santos** "
        "em grade **5×4**, com progresso automático pelas missas servidas, "
        "substituições, reuniões/ensaios e pontos no quiz."
    )
    try:
        coroinhas_todos = db.listar_coroinhas(somente_ativos=True)
        ranking = db.obter_ranking_performance(somente_ativos=False)
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar os dados do álbum: {exc}")
        return
    ranking_map = {
        int(item["coroinha_id"]): item
        for item in ranking
        if item.get("coroinha_id") is not None
    }
    coroinhas = [
        c for c in coroinhas_todos
        if c.get("ativo") and not db.eh_coordenador(c)
    ]
    if not coroinhas:
        st.info(
            "Nenhum coroinha ou cerimoniário ativo cadastrado. Cadastre-os na "
            "aba 'Coroinhas' para começar a colecionar as figurinhas."
        )
        return

    sub_coord, sub_portal = st.tabs(
        ["Coordenação", "Portal Público do Coroinha"],
        key="pc_sub_abas_album",
    )
    with sub_coord:
        _render_painel_album_coordenacao(coroinhas, ranking_map)
        st.divider()
        _render_album_coordenacao(coroinhas, ranking_map)
    with sub_portal:
        st.caption(
            "O Portal Público é a página que os pais abrem pelo link "
            "compartilhado pela coordenação. Ele mostra apenas o nome, o "
            "progresso e a grade 5×4 do álbum do coroinha, sem dados privados "
            "e sem exigir a senha da pastoral."
        )
        _render_album_coordenacao(
            coroinhas, ranking_map, chave_ui="portal_preview"
        )


def _render_portal_publico_album(token_param: Any) -> None:
    """Página pública do álbum do coroinha (acessada por ?portal=album&token=...)."""
    st.markdown(_CSS_ALBUM, unsafe_allow_html=True)
    try:
        db.init_db()
        ranking = db.obter_ranking_performance(somente_ativos=False)
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar o álbum: {exc}")
        return
    token = str(token_param or "").strip()
    coroinha = None
    if token:
        try:
            coroinha = db.coroinha_por_token_portal(token)
        except db.ErroBanco as exc:
            st.error(f"Não foi possível validar o link do álbum: {exc}")
            return
    if coroinha is not None and (
        not coroinha.get("ativo") or db.eh_coordenador(coroinha)
    ):
        coroinha = None
    with st.container(key="pc_album_portal"):
        st.markdown(
            '<div class="pc-album-portal-header">'
            '<div class="pc-album-portal-emblem" aria-hidden="true">'
            '<i class="bi bi-journal-album"></i></div>'
            '<div class="pc-album-portal-title">Álbum de Figurinhas</div>'
            '<div class="pc-album-portal-subtitle">Pastoral dos Coroinhas • '
            f'{html.escape(CAPELA_PADRAO)}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        if coroinha is None:
            st.warning(
                "Link não encontrado, expirado ou coroinha inativo. Peça à "
                "coordenação um novo link do Portal Público do Coroinha."
            )
            return
        ranking_map = {
            int(item["coroinha_id"]): item
            for item in ranking
            if item.get("coroinha_id") is not None
        }
        metricas = _metricas_album_de_coroinha(coroinha, ranking_map)
        st.markdown(
            f"### {html.escape(str(coroinha.get('nome') or 'Coroinha'))}"
        )
        _titulo_secao("book", "Formação & Quiz", 3)
        st.caption(
            "Álbum de 20 Figurinhas & Passaporte, Quiz dos Coroinhas e Guia "
            "dos Objetos e Cores Litúrgicas."
        )
        _render_formacao_quiz_conteudo(
            modo_publico=True,
            coroinha_publico=coroinha,
            metricas_publicas=metricas,
        )


# ---------------------------------------------------------------------------
# Aba 6 — Sacristia & Caixa
# ---------------------------------------------------------------------------

def _data_iso_para_date(valor: Any, padrao: date | None = None) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor or "").strip()
    if texto:
        try:
            return datetime.strptime(texto[:10], "%Y-%m-%d").date()
        except ValueError:
            pass
    return padrao or date.today()


def _salvar_comprovante_caixa(arquivo: Any) -> str:
    """Salva o comprovante enviado na pasta local e devolve o nome do arquivo."""
    if arquivo is None:
        return ""
    nome_original = str(getattr(arquivo, "name", "comprovante") or "comprovante")
    extensao = Path(nome_original).suffix.lower()
    if extensao not in {".png", ".jpg", ".jpeg", ".pdf", ".webp"}:
        raise ValueError(
            "Formato de comprovante não suportado. Use PNG, JPG, WEBP ou PDF."
        )
    dados = arquivo.getvalue()
    if not dados:
        raise ValueError("O arquivo de comprovante está vazio.")
    if len(dados) > 8 * 1024 * 1024:
        raise ValueError("O comprovante deve ter no máximo 8 MB.")
    PASTA_COMPROVANTES.mkdir(parents=True, exist_ok=True)
    base = _slug(Path(nome_original).stem) or "comprovante"
    nome_arquivo = f"{datetime.now():%Y%m%d_%H%M%S}_{base[:40]}{extensao}"
    (PASTA_COMPROVANTES / nome_arquivo).write_bytes(dados)
    return nome_arquivo


def _remover_comprovante_caixa(nome_arquivo: str) -> None:
    """Remove um anexo recém-salvo quando o lançamento não foi gravado."""
    nome = str(nome_arquivo or "").strip()
    if not nome:
        return
    try:
        caminho = PASTA_COMPROVANTES / Path(nome).name
        if caminho.is_file():
            caminho.unlink()
    except OSError:
        pass


def _caminho_comprovante_local(valor: Any) -> Path | None:
    nome = str(valor or "").strip()
    if not nome:
        return None
    base = Path(nome).name
    caminho = PASTA_COMPROVANTES / base
    return caminho if caminho.is_file() else None


def _callback_atualizar_veste(
    coroinha_id: int,
    nome: str,
    chave: str,
    valor_anterior: str,
    tipo_veste: str = "Túnica",
) -> None:
    """Salva automaticamente o tamanho da veste escolhido no selectbox."""
    novo = st.session_state.get(chave)
    try:
        if tipo_veste == "Sobrepeliz":
            atualizado = db.atualizar_tamanho_sobrepeliz(coroinha_id, novo)
        else:
            atualizado = db.atualizar_tamanho_tunica(coroinha_id, novo)
    except (ValueError, db.ErroBanco) as exc:
        st.session_state[chave] = valor_anterior
        _definir_flash(
            "error",
            f"Não foi possível salvar o tamanho da {tipo_veste.lower()} de "
            f"{nome}: {exc}",
        )
    else:
        if atualizado:
            _definir_flash(
                "success",
                f"{tipo_veste} de {nome} atualizada para {novo}.",
            )
        else:
            st.session_state[chave] = valor_anterior
            _definir_flash("error", f"Coroinha {nome} não encontrado.")


def _render_vestes_necessarias_escala(
    participacoes: list[dict[str, Any]],
    coroinhas_por_id: dict[Any, dict[str, Any]],
    escala: dict[str, Any],
    *,
    contexto: str,
) -> None:
    """Mostra os tamanhos de vestes necessários e o checklist imprimível."""
    if not participacoes:
        return
    necess = su.tamanhos_necessarios_escala(participacoes, coroinhas_por_id)
    _titulo_secao("bag-check", "Vestes para Separar nesta Celebração", 4)
    resumo_partes: list[str] = []
    for tipo in su.TIPOS_VESTE:
        contagem = necess["contagem"].get(tipo) or {}
        if contagem:
            itens = ", ".join(
                f"{tam}: {contagem[tam]}"
                for tam in su.TAMANHOS_ESTOQUE
                if contagem.get(tam)
            )
            resumo_partes.append(f"**{tipo}** — {itens}")
        if necess["proprias"].get(tipo):
            resumo_partes.append(
                f"**{tipo}** — {necess['proprias'][tipo]} própria(s)"
            )
    if resumo_partes:
        st.markdown(" • ".join(resumo_partes))
    if necess["sem_informacao"]:
        st.caption(
            "⚠️ Sem tamanho cadastrado: " + ", ".join(necess["sem_informacao"])
        )

    linhas_html: list[str] = []
    for item in necess["itens"]:
        linhas_html.append(
            "<tr>"
            f"<td>{html.escape(item['nome'])}</td>"
            f"<td>{html.escape(item['funcao'])}</td>"
            f"<td>{html.escape(item['tamanho_tunica'])}</td>"
            f"<td>{html.escape(item['tamanho_sobrepeliz'])}</td>"
            "</tr>"
        )
    st.markdown(
        '<div class="pc-tabela-wrap"><table class="pc-tabela">'
        "<thead><tr><th>Coroinha</th><th>Função</th>"
        "<th>Túnica</th><th>Sobrepeliz</th></tr></thead>"
        f"<tbody>{''.join(linhas_html)}</tbody></table></div>",
        unsafe_allow_html=True,
    )
    try:
        pdf_checklist = rsac.gerar_pdf_checklist_vestes(
            escala, participacoes, coroinhas_por_id
        )
    except Exception as exc:
        st.caption(f"⚠️ Não foi possível gerar o checklist de vestes: {exc}")
    else:
        st.download_button(
            "🖨️ Baixar Checklist de Vestes (PDF)",
            data=pdf_checklist,
            file_name=rsac.nome_arquivo_checklist_vestes_pdf(escala),
            mime="application/pdf",
            key=f"btn_checklist_vestes_{contexto}",
        )


def _render_controle_vestes() -> None:
    """Sub-aba 1: tamanhos, estoque por tamanho e retiradas/devoluções."""
    _titulo_secao("bag-check", "Controle de Vestes (Túnicas e Sobrepelizes)", 3)
    st.caption(
        "Cadastre separadamente o tamanho da túnica e da sobrepeliz de cada "
        "coroinha, o estoque físico disponível e o histórico de retiradas e "
        "devoluções."
    )
    try:
        coroinhas = db.listar_coroinhas(somente_ativos=True)
        todos_coroinhas = db.listar_coroinhas()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar os coroinhas: {exc}")
        return
    if not coroinhas:
        st.warning(
            "Nenhum coroinha ativo cadastrado. Cadastre ou ative coroinhas na aba "
            "'Coroinhas' para controlar as vestes."
        )
        return

    sub_tam, sub_estoque, sub_mov = st.tabs(
        [
            "👕 Tamanhos por Coroinha",
            "📦 Estoque por Tamanho",
            "🔄 Retiradas & Devoluções",
        ],
        key="pc_sub_abas_vestes",
    )

    with sub_tam:
        opcoes = [*db.TAMANHOS_TUNICA, db.TAMANHO_TUNICA_PADRAO]
        for tipo_veste, campo in (
            ("Túnica", "tamanho_tunica"),
            ("Sobrepeliz", "tamanho_sobrepeliz"),
        ):
            contagem = {tamanho: 0 for tamanho in opcoes}
            for coroinha in coroinhas:
                tamanho = str(coroinha.get(campo) or db.TAMANHO_TUNICA_PADRAO)
                if tamanho not in contagem:
                    tamanho = db.TAMANHO_TUNICA_PADRAO
                contagem[tamanho] += 1
            chips: list[str] = []
            for tamanho, quantidade in contagem.items():
                rotulo = (
                    "sem tamanho"
                    if tamanho == db.TAMANHO_TUNICA_PADRAO
                    else "em uso"
                )
                chips.append(
                    '<div class="pc-veste-chip">'
                    f'<span class="pc-veste-chip-tam">{html.escape(tamanho)}</span>'
                    f'<span class="pc-veste-chip-qtd">{quantidade}</span>'
                    f'<span class="pc-veste-chip-rotulo">{rotulo}</span>'
                    "</div>"
                )
            _titulo_secao("bar-chart", f"Resumo — {tipo_veste}", 4)
            st.markdown(
                f'<div class="pc-veste-resumo">{"".join(chips)}</div>',
                unsafe_allow_html=True,
            )

        _titulo_secao("people", "Coroinhas ativos", 4)
        colunas = st.columns(2)
        for indice, coroinha in enumerate(coroinhas):
            cid = int(coroinha["id"])
            nome = str(coroinha.get("nome") or f"ID {cid}")
            nivel = str(coroinha.get("nivel_experiencia") or "")
            with colunas[indice % 2]:
                with st.container(border=True):
                    st.markdown(f"**{html.escape(nome)}**")
                    if nivel:
                        st.markdown(
                            '<div class="pc-caption-secao">'
                            '<i class="bi bi-award pc-info-icone" aria-hidden="true"></i>'
                            f"Nível: {html.escape(nivel)}</div>",
                            unsafe_allow_html=True,
                        )
                    col_tunica, col_sobre = st.columns(2)
                    for coluna, tipo_veste, campo, prefixo in (
                        (col_tunica, "Túnica", "tamanho_tunica", "veste_tamanho"),
                        (
                            col_sobre,
                            "Sobrepeliz",
                            "tamanho_sobrepeliz",
                            "veste_sobrepeliz",
                        ),
                    ):
                        tamanho_atual = str(
                            coroinha.get(campo) or db.TAMANHO_TUNICA_PADRAO
                        )
                        if tamanho_atual not in opcoes:
                            tamanho_atual = db.TAMANHO_TUNICA_PADRAO
                        chave = f"{prefixo}_{cid}"
                        with coluna:
                            st.selectbox(
                                f"Tamanho da {tipo_veste.lower()}",
                                options=opcoes,
                                index=opcoes.index(tamanho_atual),
                                key=chave,
                                on_change=_callback_atualizar_veste,
                                args=(
                                    cid,
                                    nome,
                                    chave,
                                    tamanho_atual,
                                    tipo_veste,
                                ),
                                help=(
                                    f"Escolha o tamanho da {tipo_veste.lower()} de "
                                    f"{nome}. A alteração é salva automaticamente."
                                ),
                            )

    with sub_estoque:
        _titulo_secao("box-seam", "Estoque físico das vestes", 4)
        st.caption(
            "Informe quantas unidades de cada tamanho existem e quantas estão "
            "em lavagem. O sistema calcula quantas estão em uso pelos coroinhas "
            "ativos e quantas estão disponíveis. Tamanhos 'Própria' e 'Não "
            "informada' não entram na contagem do estoque."
        )
        try:
            estoque = db.listar_estoque_vestes()
        except db.ErroBanco as exc:
            st.error(f"Não foi possível carregar o estoque de vestes: {exc}")
            estoque = []
        calculo = su.calcular_estoque_vestes(todos_coroinhas, estoque)
        for alerta in calculo["alertas"]:
            if "faltam" in alerta:
                st.error(f"⚠️ Estoque insuficiente — {alerta}")
            else:
                st.warning(f"⚠️ {alerta}")

        linhas_estoque = [
            "<thead><tr><th>Tipo</th><th>Tamanho</th>"
            '<th class="pc-num">Estoque</th><th class="pc-num">Em uso</th>'
            '<th class="pc-num">Lavagem</th><th class="pc-num">Disponível</th>'
            '<th class="pc-num">Faltando</th></tr></thead>'
        ]
        corpo: list[str] = []
        for linha in calculo["linhas"]:
            classe_falta = (
                ' style="color:#cf222e;font-weight:700;"'
                if linha["faltando"] > 0
                else ""
            )
            corpo.append(
                "<tr>"
                f"<td>{html.escape(linha['tipo_veste'])}</td>"
                f"<td>{html.escape(linha['tamanho'])}</td>"
                f'<td class="pc-num">{linha["total"]}</td>'
                f'<td class="pc-num">{linha["em_uso"]}</td>'
                f'<td class="pc-num">{linha["em_lavagem"]}</td>'
                f'<td class="pc-num"{classe_falta}>{linha["disponivel"]}</td>'
                f'<td class="pc-num"{classe_falta}>{linha["faltando"]}</td>'
                "</tr>"
            )
        linhas_estoque.append(f"<tbody>{''.join(corpo)}</tbody>")
        st.markdown(
            '<div class="pc-tabela-wrap"><table class="pc-tabela">'
            + "".join(linhas_estoque)
            + "</table></div>",
            unsafe_allow_html=True,
        )

        mapa_estoque = {
            (str(item.get("tipo_veste")), str(item.get("tamanho"))): item
            for item in estoque
        }
        with st.form("form_estoque_vestes", border=True):
            _titulo_secao("pencil-square", "Atualizar Estoque", 4)
            for tipo in db.TIPOS_VESTE:
                st.markdown(f"**{tipo}**")
                cab = st.columns([1, 1, 1, 1.2, 1.2])
                cab[0].caption("Tamanho")
                cab[1].caption("Estoque")
                cab[2].caption("Lavagem")
                for tamanho in db.TAMANHOS_ESTOQUE:
                    registro = mapa_estoque.get((tipo, tamanho)) or {}
                    col_tam, col_qtd, col_lav, col_uso, col_disp = st.columns(
                        [1, 1, 1, 1.2, 1.2]
                    )
                    col_tam.markdown(f"**{tamanho}**")
                    col_qtd.number_input(
                        f"Estoque {tipo} {tamanho}",
                        min_value=0,
                        step=1,
                        value=int(registro.get("quantidade") or 0),
                        key=f"est_{_slug(tipo)}_{tamanho}_qtd",
                        label_visibility="collapsed",
                    )
                    col_lav.number_input(
                        f"Lavagem {tipo} {tamanho}",
                        min_value=0,
                        step=1,
                        value=int(registro.get("em_lavagem") or 0),
                        key=f"est_{_slug(tipo)}_{tamanho}_lav",
                        label_visibility="collapsed",
                    )
                    linha_calc = next(
                        (
                            l
                            for l in calculo["linhas"]
                            if l["tipo_veste"] == tipo and l["tamanho"] == tamanho
                        ),
                        None,
                    )
                    col_uso.caption(
                        f"Em uso: {linha_calc['em_uso'] if linha_calc else 0}"
                    )
                    col_disp.caption(
                        f"Disp.: {linha_calc['disponivel'] if linha_calc else 0}"
                    )
            salvar_estoque = st.form_submit_button(
                "💾 Salvar Estoque", type="primary", width="stretch"
            )
        if salvar_estoque:
            erros: list[str] = []
            for tipo in db.TIPOS_VESTE:
                for tamanho in db.TAMANHOS_ESTOQUE:
                    chave_qtd = f"est_{_slug(tipo)}_{tamanho}_qtd"
                    chave_lav = f"est_{_slug(tipo)}_{tamanho}_lav"
                    try:
                        db.definir_estoque_veste(
                            tipo,
                            tamanho,
                            int(st.session_state.get(chave_qtd) or 0),
                            int(st.session_state.get(chave_lav) or 0),
                        )
                    except (ValueError, db.ErroBanco) as exc:
                        erros.append(f"{tipo} {tamanho}: {exc}")
            if erros:
                st.error("Não foi possível salvar todo o estoque: " + "; ".join(erros))
            else:
                _definir_flash("success", "Estoque de vestes atualizado.")
                st.rerun()

    with sub_mov:
        _titulo_secao("arrow-left-right", "Registrar Retirada ou Devolução", 4)
        mapa_coroinhas = {int(c["id"]): c for c in todos_coroinhas}
        with st.form("form_movimentacao_veste", clear_on_submit=True, border=True):
            col1, col2, col3 = st.columns(3)
            with col1:
                cid_mov = st.selectbox(
                    "Coroinha",
                    options=list(mapa_coroinhas),
                    format_func=lambda cid: str(
                        mapa_coroinhas.get(cid, {}).get("nome") or f"ID {cid}"
                    ),
                    key="veste_mov_coroinha",
                )
            with col2:
                tipo_mov = st.selectbox(
                    "Veste", options=list(db.TIPOS_VESTE), key="veste_mov_tipo"
                )
            with col3:
                acao_mov = st.selectbox(
                    "Ação", options=list(db.ACOES_VESTE), key="veste_mov_acao"
                )
            col4, col5, col6 = st.columns(3)
            with col4:
                data_mov = st.date_input(
                    "Data",
                    value=date.today(),
                    format="DD/MM/YYYY",
                    key="veste_mov_data",
                )
            with col5:
                opcoes_tam_mov = [*db.TAMANHOS_TUNICA, db.TAMANHO_TUNICA_PADRAO]
                dados_coroinha = mapa_coroinhas.get(cid_mov) or {}
                padrao_tam = (
                    dados_coroinha.get("tamanho_tunica")
                    if tipo_mov == "Túnica"
                    else dados_coroinha.get("tamanho_sobrepeliz")
                )
                padrao_tam = (
                    padrao_tam if padrao_tam in opcoes_tam_mov else "M"
                )
                tamanho_mov = st.selectbox(
                    "Tamanho",
                    options=opcoes_tam_mov,
                    index=opcoes_tam_mov.index(padrao_tam),
                    key="veste_mov_tamanho",
                )
            with col6:
                estado_mov = st.selectbox(
                    "Estado de conservação",
                    options=["", *db.ESTADOS_CONSERVACAO],
                    format_func=lambda v: v or "Não informado",
                    key="veste_mov_estado",
                )
            obs_mov = st.text_input(
                "Observações (opcional)",
                placeholder="Ex.: mancha na barra, devolvida lavada",
                key="veste_mov_obs",
            )
            registrar = st.form_submit_button(
                "➕ Registrar Movimentação", type="primary", width="stretch"
            )
        if registrar:
            try:
                db.registrar_movimentacao_veste(
                    cid_mov,
                    tipo_mov,
                    tamanho_mov,
                    acao_mov,
                    data_mov,
                    estado_mov,
                    obs_mov,
                )
            except (ValueError, db.ErroBanco) as exc:
                st.error(f"Não foi possível registrar a movimentação: {exc}")
            else:
                nome_mov = str(
                    (mapa_coroinhas.get(cid_mov) or {}).get("nome") or "Coroinha"
                )
                _definir_flash(
                    "success",
                    f"{acao_mov} de {tipo_mov} ({tamanho_mov}) registrada para "
                    f"{nome_mov}.",
                )
                st.rerun()

        _titulo_secao("clock-history", "Histórico de Retiradas e Devoluções", 4)
        try:
            historico_vestes = db.listar_movimentacoes_vestes()
        except db.ErroBanco as exc:
            st.error(f"Não foi possível carregar o histórico de vestes: {exc}")
            historico_vestes = []
        if not historico_vestes:
            st.info("Nenhuma retirada ou devolução registrada ainda.")
        else:
            linhas_html: list[str] = []
            for item in historico_vestes[:100]:
                acao_txt = str(item.get("acao") or "")
                classe = (
                    "pc-caixa-tag-entrada"
                    if acao_txt == "Devolução"
                    else "pc-caixa-tag-saida"
                )
                linhas_html.append(
                    "<tr>"
                    f"<td>{html.escape(_data_br(item.get('data_movimento')))}</td>"
                    f"<td>{html.escape(str(item.get('nome') or '—'))}</td>"
                    f"<td>{html.escape(str(item.get('tipo_veste') or ''))}</td>"
                    f"<td>{html.escape(str(item.get('tamanho') or ''))}</td>"
                    f'<td><span class="pc-caixa-tag {classe}">'
                    f"{html.escape(acao_txt)}</span></td>"
                    f"<td>{html.escape(str(item.get('estado_conservacao') or '—'))}</td>"
                    f"<td>{html.escape(str(item.get('observacoes') or ''))}</td>"
                    "</tr>"
                )
            st.markdown(
                '<div class="pc-tabela-wrap"><table class="pc-tabela">'
                "<thead><tr><th>Data</th><th>Coroinha</th><th>Veste</th>"
                "<th>Tamanho</th><th>Ação</th><th>Estado</th>"
                "<th>Observações</th></tr></thead>"
                f"<tbody>{''.join(linhas_html)}</tbody></table></div>",
                unsafe_allow_html=True,
            )


def _opcoes_campanha_rotulo(campanhas: list[dict[str, Any]]) -> dict[Any, str]:
    mapa: dict[Any, str] = {None: "Sem campanha"}
    for campanha in campanhas:
        status = "" if int(campanha.get("ativo") or 0) else " (encerrada)"
        mapa[int(campanha["id"])] = f"{campanha.get('nome')}{status}"
    return mapa


def _render_tabela_movimentos_caixa(movimentos: list[dict[str, Any]], mapa_camp: dict[Any, str]) -> None:
    linhas_html: list[str] = []
    for movimento in movimentos:
        tipo = str(movimento.get("tipo") or "")
        entrada = tipo == "Entrada"
        classe_tag = "pc-caixa-tag-entrada" if entrada else "pc-caixa-tag-saida"
        classe_valor = (
            "pc-caixa-valor-entrada" if entrada else "pc-caixa-valor-saida"
        )
        sinal = "+" if entrada else "−"
        responsavel = str(movimento.get("responsavel") or "—")
        categoria = str(movimento.get("categoria") or "Geral")
        forma = str(movimento.get("forma_pagamento") or "—")
        comprovante = str(movimento.get("comprovante") or "")
        campanha = mapa_camp.get(movimento.get("campanha_id"), "")
        descricao = str(movimento.get("descricao") or "")
        if campanha and campanha != "Sem campanha":
            descricao += f" · 🎯 {campanha}"
        linhas_html.append(
            "<tr>"
            f"<td>{html.escape(_data_br(movimento.get('data_movimento')))}</td>"
            f'<td><span class="pc-caixa-tag {classe_tag}">{html.escape(tipo)}</span></td>'
            f"<td>{html.escape(descricao)}</td>"
            f"<td>{html.escape(categoria)}</td>"
            f"<td>{html.escape(forma)}</td>"
            f"<td>{html.escape(responsavel)}</td>"
            f"<td>{'📎' if comprovante else '—'}</td>"
            f'<td class="pc-num"><span class="{classe_valor}">'
            f"{sinal} {html.escape(_formatar_reais(movimento.get('valor')))}"
            "</span></td>"
            "</tr>"
        )
    st.markdown(
        '<div class="pc-tabela-wrap"><table class="pc-tabela">'
        "<thead><tr>"
        "<th>Data</th><th>Tipo</th><th>Descrição</th><th>Categoria</th>"
        "<th>Pagamento</th><th>Responsável</th><th>Comp.</th>"
        '<th class="pc-num">Valor</th>'
        "</tr></thead>"
        f"<tbody>{''.join(linhas_html)}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def _resumo_historico_caixa(item: dict[str, Any]) -> str:
    dados = item.get("dados_novos") or item.get("dados_anteriores") or {}
    if not isinstance(dados, dict):
        return ""
    tipo = dados.get("tipo") or ""
    descricao = dados.get("descricao") or ""
    valor = dados.get("valor")
    try:
        valor_txt = _formatar_reais(float(valor)) if valor is not None else ""
    except (TypeError, ValueError):
        valor_txt = ""
    return f"{tipo} • {descricao} • {valor_txt}".strip(" •")


def _render_livro_caixa() -> None:
    """Sub-aba 2: movimentos com filtros/edição, campanhas e relatórios."""
    _titulo_secao("cash-coin", "Livro-Caixa da Pastoral", 3)
    st.caption(
        "Registre entradas (rifas, pasteladas, doações) e saídas (compra de "
        "cordões, lanches, materiais), com categoria, forma de pagamento, "
        "comprovante e campanha. É possível editar lançamentos mantendo o "
        "histórico das alterações."
    )
    try:
        movimentos = db.listar_movimentos_caixa()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível carregar o caixa: {exc}")
        return
    try:
        campanhas = db.listar_campanhas()
    except db.ErroBanco as exc:
        st.caption(f"⚠️ Não foi possível carregar as campanhas: {exc}")
        campanhas = []
    mapa_camp = _opcoes_campanha_rotulo(campanhas)

    resumo_geral = db.resumo_caixa(movimentos)
    saldo_geral = resumo_geral["saldo"]
    classe_saldo = (
        "pc-caixa-saldo pc-caixa-negativo" if saldo_geral < 0 else "pc-caixa-saldo"
    )
    st.markdown(
        '<div class="pc-caixa-cards">'
        '<div class="pc-caixa-card pc-caixa-entrada">'
        '<div class="pc-caixa-rotulo">⬆️ Entradas Totais</div>'
        f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_geral["total_entradas"]))}</div>'
        "</div>"
        '<div class="pc-caixa-card pc-caixa-saida">'
        '<div class="pc-caixa-rotulo">⬇️ Saídas Totais</div>'
        f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_geral["total_saidas"]))}</div>'
        "</div>"
        f'<div class="pc-caixa-card {classe_saldo}">'
        '<div class="pc-caixa-rotulo">💼 Saldo Atual</div>'
        f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(saldo_geral))}</div>'
        "</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    tab_mov, tab_camp, tab_rel = st.tabs(
        ["📒 Movimentos", "🎯 Campanhas & Metas", "🧾 Relatórios"],
        key="pc_sub_abas_caixa",
    )

    with tab_mov:
        hoje = date.today()
        with st.expander("🔎 Filtros do Livro-Caixa", expanded=True):
            col_i, col_f, col_tipo, col_cat = st.columns([1.1, 1.1, 1.0, 1.1])
            with col_i:
                data_ini = st.date_input(
                    "De",
                    value=date(hoje.year, hoje.month, 1),
                    format="DD/MM/YYYY",
                    key="caixa_filtro_inicio",
                )
            with col_f:
                data_fim = st.date_input(
                    "Até",
                    value=hoje,
                    format="DD/MM/YYYY",
                    key="caixa_filtro_fim",
                )
            with col_tipo:
                tipo_filtro = st.selectbox(
                    "Tipo",
                    options=["Todos", *db.TIPOS_MOVIMENTO_CAIXA],
                    key="caixa_filtro_tipo",
                )
            with col_cat:
                categoria_filtro = st.selectbox(
                    "Categoria",
                    options=["Todas", *db.CATEGORIAS_CAIXA],
                    key="caixa_filtro_categoria",
                )
            col_busca, col_tudo = st.columns([2.2, 1.0])
            with col_busca:
                busca_filtro = st.text_input(
                    "Buscar (descrição, responsável, categoria, pagamento...)",
                    key="caixa_filtro_busca",
                )
            with col_tudo:
                st.write("")
                ver_tudo = st.checkbox(
                    "Ver todo o período",
                    value=False,
                    key="caixa_filtro_tudo",
                )
        filtrados = su.filtrar_movimentos(
            movimentos,
            data_inicio=None if ver_tudo else data_ini,
            data_fim=None if ver_tudo else data_fim,
            tipo=tipo_filtro,
            categoria=categoria_filtro,
            busca=busca_filtro,
        )
        resumo_filtrado = su.resumo_periodo(filtrados)
        classe_filtro = (
            "pc-caixa-saldo pc-caixa-negativo"
            if resumo_filtrado["saldo"] < 0
            else "pc-caixa-saldo"
        )
        st.markdown(
            '<div class="pc-caixa-cards">'
            '<div class="pc-caixa-card pc-caixa-entrada">'
            '<div class="pc-caixa-rotulo">⬆️ Entradas (filtro)</div>'
            f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_filtrado["total_entradas"]))}</div>'
            "</div>"
            '<div class="pc-caixa-card pc-caixa-saida">'
            '<div class="pc-caixa-rotulo">⬇️ Saídas (filtro)</div>'
            f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_filtrado["total_saidas"]))}</div>'
            "</div>"
            f'<div class="pc-caixa-card {classe_filtro}">'
            '<div class="pc-caixa-rotulo">🧾 Saldo do Filtro</div>'
            f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_filtrado["saldo"]))}</div>'
            "</div>"
            "</div>",
            unsafe_allow_html=True,
        )
        st.caption(
            f"{len(filtrados)} lançamento(s) no filtro • "
            f"{len(movimentos)} no total."
        )

        with st.expander("➕ Lançar Movimento", expanded=not movimentos):
            with st.form("form_caixa_movimento", clear_on_submit=True, border=True):
                col_data, col_tipo, col_valor = st.columns([1, 1, 1])
                with col_data:
                    data_mov = st.date_input(
                        "Data do movimento",
                        value=date.today(),
                        format="DD/MM/YYYY",
                        key="caixa_data",
                    )
                with col_tipo:
                    tipo_mov = st.selectbox(
                        "Tipo",
                        options=db.TIPOS_MOVIMENTO_CAIXA,
                        key="caixa_tipo",
                    )
                with col_valor:
                    valor_mov = st.number_input(
                        "Valor (R$)",
                        min_value=0.0,
                        step=1.0,
                        format="%.2f",
                        key="caixa_valor",
                        placeholder="0,00",
                    )
                descricao_mov = st.text_input(
                    "Descrição",
                    placeholder="Ex.: Rifa, pastelada, compra de cordões, lanche",
                    key="caixa_descricao",
                )
                col_cat2, col_pag, col_camp = st.columns([1, 1, 1.3])
                with col_cat2:
                    categoria_mov = st.selectbox(
                        "Categoria",
                        options=list(db.CATEGORIAS_CAIXA),
                        key="caixa_categoria",
                    )
                with col_pag:
                    forma_mov = st.selectbox(
                        "Forma de pagamento",
                        options=list(db.FORMAS_PAGAMENTO),
                        format_func=lambda v: v or "Não informada",
                        key="caixa_forma_pagamento",
                    )
                with col_camp:
                    campanha_mov = st.selectbox(
                        "Campanha / Meta (opcional)",
                        options=[None, *[int(c["id"]) for c in campanhas]],
                        format_func=lambda cid: mapa_camp.get(cid, str(cid)),
                        key="caixa_campanha",
                    )
                col_resp, col_comp = st.columns([1, 1.4])
                with col_resp:
                    responsavel_mov = st.text_input(
                        "Responsável (opcional)",
                        placeholder="Ex.: Maria",
                        key="caixa_responsavel",
                    )
                with col_comp:
                    comprovante_mov = st.text_input(
                        "Comprovante (opcional: link ou referência)",
                        placeholder="Ex.: comprovante_pix.pdf",
                        key="caixa_comprovante",
                    )
                arquivo_comprovante = st.file_uploader(
                    "Anexar comprovante (PNG, JPG, WEBP ou PDF — até 8 MB)",
                    type=["png", "jpg", "jpeg", "webp", "pdf"],
                    key="caixa_comprovante_upload",
                )
                lancar = st.form_submit_button(
                    "➕ Lançar Movimento", type="primary", width="stretch"
                )
        if lancar:
            arquivo_salvo = ""
            try:
                comprovante_valor = comprovante_mov
                if arquivo_comprovante is not None:
                    arquivo_salvo = _salvar_comprovante_caixa(
                        arquivo_comprovante
                    )
                    comprovante_valor = arquivo_salvo
                db.adicionar_movimento_caixa(
                    data_mov,
                    tipo_mov,
                    descricao_mov,
                    valor_mov,
                    responsavel_mov,
                    categoria_mov,
                    forma_mov,
                    comprovante_valor,
                    campanha_mov,
                )
            except (ValueError, db.ErroBanco) as exc:
                _remover_comprovante_caixa(arquivo_salvo)
                st.error(f"Não foi possível lançar o movimento: {exc}")
            else:
                _definir_flash(
                    "success",
                    f"Movimento lançado: {tipo_mov} de "
                    f"{_formatar_reais(valor_mov)} — {str(descricao_mov).strip()}.",
                )
                st.rerun()

        _titulo_secao("journal-text", "Histórico de Movimentos", 4)
        if not filtrados:
            if movimentos:
                st.info("Nenhum movimento encontrado com os filtros selecionados.")
            else:
                st.info(
                    "Nenhuma movimentação lançada ainda. Use o formulário acima "
                    "para registrar a primeira entrada ou saída."
                )
        else:
            _render_tabela_movimentos_caixa(filtrados, mapa_camp)

        _titulo_secao("pencil-square", "Editar / Excluir Lançamento", 4)
        if not movimentos:
            st.caption("Nenhum lançamento para editar ou excluir.")
        else:
            opcoes_mov: dict[int, str] = {}
            for movimento in movimentos:
                mid = int(movimento["id"])
                opcoes_mov[mid] = (
                    f"{_data_br(movimento.get('data_movimento'))} • "
                    f"{movimento.get('tipo')} • {movimento.get('descricao')} • "
                    f"{_formatar_reais(movimento.get('valor'))}"
                )
            chave_selecao = f"caixa_mov_editar_{len(movimentos)}_{movimentos[0]['id']}"
            mov_selecionado = st.selectbox(
                "Selecione o lançamento",
                options=list(opcoes_mov),
                index=None,
                format_func=opcoes_mov.get,
                placeholder="Escolha um lançamento...",
                key=chave_selecao,
            )
            if mov_selecionado is not None:
                mid_sel = int(mov_selecionado)
                movimento = next(
                    (m for m in movimentos if int(m["id"]) == mid_sel), None
                )
                if movimento is not None:
                    with st.expander(
                        "✏️ Editar lançamento selecionado", expanded=True
                    ):
                        opcoes_cat = list(db.CATEGORIAS_CAIXA)
                        cat_atual = str(
                            movimento.get("categoria") or "Geral"
                        )
                        if cat_atual not in opcoes_cat:
                            opcoes_cat.append(cat_atual)
                        opcoes_pag = list(db.FORMAS_PAGAMENTO)
                        pag_atual = str(
                            movimento.get("forma_pagamento") or ""
                        )
                        if pag_atual not in opcoes_pag:
                            opcoes_pag.append(pag_atual)
                        opcoes_camp_edit = list(mapa_camp.keys())
                        camp_atual = movimento.get("campanha_id")
                        if camp_atual is not None:
                            try:
                                camp_atual = int(camp_atual)
                            except (TypeError, ValueError):
                                camp_atual = None
                        if camp_atual not in opcoes_camp_edit:
                            opcoes_camp_edit.append(camp_atual)
                        with st.form(
                            f"form_caixa_editar_{mid_sel}",
                            clear_on_submit=True,
                            border=True,
                        ):
                            e_data, e_tipo, e_valor = st.columns([1, 1, 1])
                            with e_data:
                                e_data_mov = st.date_input(
                                    "Data do movimento",
                                    value=_data_iso_para_date(
                                        movimento.get("data_movimento")
                                    ),
                                    format="DD/MM/YYYY",
                                    key=f"edit_caixa_data_{mid_sel}",
                                )
                            with e_tipo:
                                tipo_atual = str(
                                    movimento.get("tipo") or "Entrada"
                                )
                                if tipo_atual not in db.TIPOS_MOVIMENTO_CAIXA:
                                    tipo_atual = "Entrada"
                                e_tipo_mov = st.selectbox(
                                    "Tipo",
                                    options=db.TIPOS_MOVIMENTO_CAIXA,
                                    index=db.TIPOS_MOVIMENTO_CAIXA.index(
                                        tipo_atual
                                    ),
                                    key=f"edit_caixa_tipo_{mid_sel}",
                                )
                            with e_valor:
                                e_valor_mov = st.number_input(
                                    "Valor (R$)",
                                    min_value=0.0,
                                    step=1.0,
                                    format="%.2f",
                                    value=float(
                                        movimento.get("valor") or 0.0
                                    ),
                                    key=f"edit_caixa_valor_{mid_sel}",
                                )
                            e_desc = st.text_input(
                                "Descrição",
                                value=str(movimento.get("descricao") or ""),
                                key=f"edit_caixa_descricao_{mid_sel}",
                            )
                            ec1, ec2, ec3 = st.columns([1, 1, 1.3])
                            with ec1:
                                e_categoria = st.selectbox(
                                    "Categoria",
                                    options=opcoes_cat,
                                    index=opcoes_cat.index(cat_atual),
                                    key=f"edit_caixa_categoria_{mid_sel}",
                                )
                            with ec2:
                                e_forma = st.selectbox(
                                    "Forma de pagamento",
                                    options=opcoes_pag,
                                    index=opcoes_pag.index(pag_atual),
                                    format_func=lambda v: v or "Não informada",
                                    key=f"edit_caixa_forma_{mid_sel}",
                                )
                            with ec3:
                                e_campanha = st.selectbox(
                                    "Campanha / Meta (opcional)",
                                    options=opcoes_camp_edit,
                                    index=opcoes_camp_edit.index(camp_atual),
                                    format_func=lambda cid: mapa_camp.get(
                                        cid, str(cid)
                                    ),
                                    key=f"edit_caixa_campanha_{mid_sel}",
                                )
                            er1, er2 = st.columns([1, 1.4])
                            with er1:
                                e_responsavel = st.text_input(
                                    "Responsável (opcional)",
                                    value=str(
                                        movimento.get("responsavel") or ""
                                    ),
                                    key=f"edit_caixa_responsavel_{mid_sel}",
                                )
                            with er2:
                                e_comprovante = st.text_input(
                                    "Comprovante (opcional)",
                                    value=str(
                                        movimento.get("comprovante") or ""
                                    ),
                                    key=f"edit_caixa_comprovante_{mid_sel}",
                                )
                            e_arquivo = st.file_uploader(
                                "Substituir anexo do comprovante (opcional)",
                                type=["png", "jpg", "jpeg", "webp", "pdf"],
                                key=f"edit_caixa_upload_{mid_sel}",
                            )
                            salvar_edicao = st.form_submit_button(
                                "💾 Salvar Alterações",
                                type="primary",
                                width="stretch",
                            )
                        if salvar_edicao:
                            arquivo_salvo = ""
                            try:
                                comprovante_edit = e_comprovante
                                if e_arquivo is not None:
                                    arquivo_salvo = _salvar_comprovante_caixa(
                                        e_arquivo
                                    )
                                    comprovante_edit = arquivo_salvo
                                atualizou = db.atualizar_movimento_caixa(
                                    mid_sel,
                                    e_data_mov,
                                    e_tipo_mov,
                                    e_desc,
                                    e_valor_mov,
                                    e_responsavel,
                                    e_categoria,
                                    e_forma,
                                    comprovante_edit,
                                    e_campanha,
                                )
                            except (ValueError, db.ErroBanco) as exc:
                                _remover_comprovante_caixa(arquivo_salvo)
                                st.error(
                                    f"Não foi possível atualizar o lançamento: {exc}"
                                )
                            else:
                                if not atualizou:
                                    _remover_comprovante_caixa(arquivo_salvo)
                                if atualizou:
                                    _definir_flash(
                                        "success",
                                        "Lançamento atualizado (versão anterior "
                                        "guardada no histórico).",
                                    )
                                else:
                                    _definir_flash(
                                        "error",
                                        "Lançamento não encontrado "
                                        "(ele já pode ter sido excluído).",
                                    )
                                st.rerun()

                        caminho_comp = _caminho_comprovante_local(
                            movimento.get("comprovante")
                        )
                        if caminho_comp is not None:
                            try:
                                st.download_button(
                                    "⬇️ Baixar comprovante anexado",
                                    data=caminho_comp.read_bytes(),
                                    file_name=caminho_comp.name,
                                    key=f"btn_baixar_comp_{mid_sel}",
                                )
                            except OSError:
                                pass

                    st.markdown("**Excluir este lançamento**")
                    if st.button(
                        "🗑️ Excluir lançamento selecionado",
                        key="btn_caixa_excluir",
                    ):
                        st.session_state["_caixa_excluir_pendente"] = mid_sel
                        st.rerun()

                    pendente = st.session_state.get("_caixa_excluir_pendente")
                    if pendente is not None and int(pendente) == mid_sel:
                        st.warning(
                            "Confirmar a exclusão deste lançamento? "
                            f"{opcoes_mov.get(mid_sel, mid_sel)}"
                        )
                        col_conf, col_canc = st.columns(2)
                        with col_conf:
                            confirmar = st.button(
                                "✅ Confirmar exclusão",
                                type="primary",
                                key="btn_caixa_confirmar_exclusao",
                                width="stretch",
                            )
                        with col_canc:
                            cancelar = st.button(
                                "Cancelar",
                                key="btn_caixa_cancelar_exclusao",
                                width="stretch",
                            )
                        if confirmar:
                            try:
                                excluiu = db.excluir_movimento_caixa(mid_sel)
                            except (ValueError, db.ErroBanco) as exc:
                                st.error(
                                    f"Não foi possível excluir o lançamento: {exc}"
                                )
                            else:
                                st.session_state.pop(
                                    "_caixa_excluir_pendente", None
                                )
                                if excluiu:
                                    _definir_flash(
                                        "success",
                                        "Lançamento excluído do caixa.",
                                    )
                                else:
                                    _definir_flash(
                                        "error",
                                        "Lançamento não encontrado "
                                        "(ele já pode ter sido excluído).",
                                    )
                                st.rerun()
                        if cancelar:
                            st.session_state.pop("_caixa_excluir_pendente", None)
                            st.rerun()
                    else:
                        st.session_state.pop("_caixa_excluir_pendente", None)

                    with st.expander("🕘 Histórico de alterações deste lançamento"):
                        try:
                            historico_mov = db.listar_historico_caixa(mid_sel)
                        except db.ErroBanco as exc:
                            st.caption(
                                f"⚠️ Não foi possível carregar o histórico: {exc}"
                            )
                            historico_mov = []
                        if not historico_mov:
                            st.caption("Sem registros de histórico para este lançamento.")
                        else:
                            rotulos_acao = {
                                "criado": "🆕 Criado",
                                "editado": "✏️ Editado",
                                "excluido": "🗑️ Excluído",
                            }
                            for item in historico_mov:
                                acao_txt = rotulos_acao.get(
                                    str(item.get("acao") or ""),
                                    str(item.get("acao") or ""),
                                )
                                resumo_item = _resumo_historico_caixa(item)
                                st.caption(
                                    f"{item.get('data_hora') or ''} — {acao_txt}"
                                    + (
                                        f" — {resumo_item}"
                                        if resumo_item
                                        else ""
                                    )
                                )

    with tab_camp:
        _titulo_secao("flag", "Campanhas e Metas", 4)
        st.caption(
            "Crie campanhas (ex.: Rifa da Pastoral) com meta em reais e vincule "
            "as entradas do livro-caixa para acompanhar o arrecadado."
        )
        with st.expander("➕ Nova Campanha", expanded=not campanhas):
            with st.form("form_nova_campanha", clear_on_submit=True, border=True):
                c_nome, c_meta = st.columns([1.6, 1])
                with c_nome:
                    camp_nome = st.text_input(
                        "Nome da campanha",
                        placeholder="Ex.: Rifa da Pastoral 2027",
                        key="camp_nome",
                    )
                with c_meta:
                    camp_meta = st.number_input(
                        "Meta (R$)",
                        min_value=0.0,
                        step=1.0,
                        format="%.2f",
                        key="camp_meta",
                    )
                camp_desc = st.text_input(
                    "Descrição (opcional)",
                    placeholder="Ex.: reforma da capela, materiais litúrgicos",
                    key="camp_descricao",
                )
                col_di, col_df = st.columns(2)
                with col_di:
                    usar_inicio = st.checkbox(
                        "Informar data de início", value=False, key="camp_usar_inicio"
                    )
                    camp_inicio = st.date_input(
                        "Início",
                        value=date.today(),
                        format="DD/MM/YYYY",
                        key="camp_inicio",
                    )
                with col_df:
                    usar_fim = st.checkbox(
                        "Informar data de término", value=False, key="camp_usar_fim"
                    )
                    camp_fim = st.date_input(
                        "Término",
                        value=date.today(),
                        format="DD/MM/YYYY",
                        key="camp_fim",
                    )
                criar_campanha = st.form_submit_button(
                    "➕ Criar Campanha", type="primary", width="stretch"
                )
            if criar_campanha:
                try:
                    db.adicionar_campanha(
                        camp_nome,
                        camp_meta,
                        camp_desc,
                        camp_inicio if usar_inicio else None,
                        camp_fim if usar_fim else None,
                    )
                except (ValueError, db.ErroBanco) as exc:
                    st.error(f"Não foi possível criar a campanha: {exc}")
                else:
                    _definir_flash("success", "Campanha criada com sucesso.")
                    st.rerun()

        if not campanhas:
            st.info("Nenhuma campanha cadastrada ainda.")
        else:
            for campanha in campanhas:
                resumo_c = su.resumo_campanha(campanha, movimentos)
                cid = int(campanha["id"])
                saida = (
                    "✅ Meta atingida!"
                    if resumo_c["atingida"]
                    else f"Faltam {_formatar_reais(resumo_c['restante'])}"
                )
                status = "🟢 Ativa" if resumo_c["ativa"] else "⚪ Encerrada"
                with st.container(border=True):
                    col_tit, col_btn = st.columns([3, 1.3])
                    with col_tit:
                        st.markdown(
                            f"### {html.escape(str(campanha.get('nome') or ''))} "
                            f"<span style='font-size:.85rem'>{status}</span>",
                            unsafe_allow_html=True,
                        )
                        if campanha.get("descricao"):
                            st.caption(str(campanha.get("descricao")))
                        periodo = ""
                        if campanha.get("data_inicio"):
                            periodo += f"Início: {_data_br(campanha.get('data_inicio'))}"
                        if campanha.get("data_fim"):
                            periodo += (
                                " • " if periodo else ""
                            ) + f"Término: {_data_br(campanha.get('data_fim'))}"
                        if periodo:
                            st.caption(periodo)
                    with col_btn:
                        if st.button(
                            "⏸️ Encerrar" if resumo_c["ativa"] else "▶️ Reativar",
                            key=f"btn_camp_toggle_{cid}",
                            width="stretch",
                        ):
                            try:
                                db.atualizar_campanha(
                                    cid, ativo=not resumo_c["ativa"]
                                )
                            except (ValueError, db.ErroBanco) as exc:
                                st.error(str(exc))
                            else:
                                _definir_flash(
                                    "success",
                                    "Situação da campanha atualizada.",
                                )
                                st.rerun()
                        if st.button(
                            "🗑️ Excluir campanha",
                            key=f"btn_camp_excluir_{cid}",
                            width="stretch",
                        ):
                            st.session_state["_campanha_excluir_pendente"] = cid
                            st.rerun()
                    st.markdown(
                        f"**Meta:** {html.escape(_formatar_reais(resumo_c['meta']))} • "
                        f"**Arrecadado:** {html.escape(_formatar_reais(resumo_c['arrecadado']))} "
                        f"({resumo_c['percentual']:.1f}%) • {html.escape(saida)}"
                    )
                    st.progress(
                        max(0.0, min(1.0, float(resumo_c["percentual"]) / 100.0))
                    )
                    if st.session_state.get("_campanha_excluir_pendente") == cid:
                        st.warning(
                            "Confirmar exclusão da campanha? Os lançamentos "
                            "vinculados serão mantidos sem campanha."
                        )
                        cc1, cc2 = st.columns(2)
                        if cc1.button(
                            "✅ Confirmar exclusão da campanha",
                            key=f"btn_camp_confirmar_{cid}",
                            type="primary",
                            width="stretch",
                        ):
                            try:
                                db.excluir_campanha(cid)
                            except db.ErroBanco as exc:
                                st.error(str(exc))
                            else:
                                st.session_state.pop(
                                    "_campanha_excluir_pendente", None
                                )
                                _definir_flash("success", "Campanha excluída.")
                                st.rerun()
                        if cc2.button(
                            "Cancelar",
                            key=f"btn_camp_cancelar_{cid}",
                            width="stretch",
                        ):
                            st.session_state.pop(
                                "_campanha_excluir_pendente", None
                            )
                            st.rerun()

    with tab_rel:
        _titulo_secao("file-earmark-pdf", "Relatório Mensal do Caixa", 4)
        st.caption(
            "Prestação de contas mensal com saldo anterior, entradas, saídas, "
            "saldo final, movimentações, campanhas e campos de assinatura."
        )
        hoje_rel = date.today()
        col_ano, col_mes = st.columns(2)
        with col_ano:
            ano_rel = st.number_input(
                "Ano",
                min_value=2000,
                max_value=2100,
                value=hoje_rel.year,
                step=1,
                key="caixa_rel_ano",
            )
        with col_mes:
            nomes_meses = [
                "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
                "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
            ]
            mes_rel_nome = st.selectbox(
                "Mês",
                options=nomes_meses,
                index=hoje_rel.month - 1,
                key="caixa_rel_mes",
            )
        mes_rel = nomes_meses.index(mes_rel_nome) + 1
        try:
            resumo_mes = su.resumo_mensal(movimentos, int(ano_rel), mes_rel)
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.markdown(
                '<div class="pc-caixa-cards">'
                '<div class="pc-caixa-card">'
                '<div class="pc-caixa-rotulo">Saldo anterior</div>'
                f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_mes["saldo_anterior"]))}</div>'
                "</div>"
                '<div class="pc-caixa-card pc-caixa-entrada">'
                '<div class="pc-caixa-rotulo">Entradas do mês</div>'
                f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_mes["total_entradas"]))}</div>'
                "</div>"
                '<div class="pc-caixa-card pc-caixa-saida">'
                '<div class="pc-caixa-rotulo">Saídas do mês</div>'
                f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_mes["total_saidas"]))}</div>'
                "</div>"
                f'<div class="pc-caixa-card {"pc-caixa-saldo pc-caixa-negativo" if resumo_mes["saldo_final"] < 0 else "pc-caixa-saldo"}">'
                '<div class="pc-caixa-rotulo">Saldo final</div>'
                f'<div class="pc-caixa-valor">{html.escape(_formatar_reais(resumo_mes["saldo_final"]))}</div>'
                "</div>"
                "</div>",
                unsafe_allow_html=True,
            )
            st.caption(
                f"{len(resumo_mes['movimentos'])} movimentação(ões) em "
                f"{mes_rel_nome}/{int(ano_rel)}."
            )
            pdf_caixa: bytes | None = None
            erro_pdf_caixa: str | None = None
            try:
                pdf_caixa = rsac.gerar_pdf_caixa_mensal(
                    movimentos,
                    int(ano_rel),
                    mes_rel,
                    campanhas=campanhas,
                )
            except Exception as exc:
                erro_pdf_caixa = str(exc)
            csv_caixa = rsac.gerar_csv_caixa(resumo_mes["movimentos"])
            col_pdf, col_csv = st.columns(2)
            with col_pdf:
                st.download_button(
                    "📄 Baixar Relatório Mensal (PDF)",
                    data=pdf_caixa or b"",
                    file_name=rsac.nome_arquivo_caixa_mensal_pdf(
                        int(ano_rel), mes_rel
                    ),
                    mime="application/pdf",
                    width="stretch",
                    key="btn_caixa_rel_pdf",
                    disabled=pdf_caixa is None,
                )
                if erro_pdf_caixa:
                    st.error(
                        f"Não foi possível gerar o relatório mensal: {erro_pdf_caixa}"
                    )
            with col_csv:
                st.download_button(
                    "📊 Baixar Movimentações do Mês (CSV)",
                    data=csv_caixa,
                    file_name=rsac.nome_arquivo_caixa_mensal_csv(
                        int(ano_rel), mes_rel
                    ),
                    mime="text/csv",
                    width="stretch",
                    key="btn_caixa_rel_csv",
                )

            _titulo_secao("pie-chart", "Totais por Categoria (mês)", 4)
            por_categoria = su.totais_por_categoria(resumo_mes["movimentos"])
            if not por_categoria:
                st.caption("Nenhuma movimentação no mês selecionado.")
            else:
                linhas_cat: list[str] = []
                for item in por_categoria:
                    linhas_cat.append(
                        "<tr>"
                        f"<td>{html.escape(item['categoria'])}</td>"
                        f'<td class="pc-num">{html.escape(_formatar_reais(item["entradas"]))}</td>'
                        f'<td class="pc-num">{html.escape(_formatar_reais(item["saidas"]))}</td>'
                        f'<td class="pc-num">{html.escape(_formatar_reais(item["total"]))}</td>'
                        "</tr>"
                    )
                st.markdown(
                    '<div class="pc-tabela-wrap"><table class="pc-tabela">'
                    "<thead><tr><th>Categoria</th>"
                    '<th class="pc-num">Entradas</th><th class="pc-num">Saídas</th>'
                    '<th class="pc-num">Movimento</th></tr></thead>'
                    f"<tbody>{''.join(linhas_cat)}</tbody></table></div>",
                    unsafe_allow_html=True,
                )


def _render_aba_sacristia() -> None:
    """Aba 6: controle de vestes e livro-caixa interno da pastoral."""
    _titulo_secao("safe2", "Sacristia & Caixa", 3)
    st.caption(
        "Controle interno dos coordenadores: tamanho das vestes de cada "
        "coroinha e movimentações financeiras da pastoral."
    )
    sub_vestes, sub_caixa = st.tabs(
        [
            "Controle de Vestes (Túnicas e Sobrepelizes)",
            "Livro-Caixa da Pastoral",
        ],
        key="pc_sub_abas_sacristia",
    )
    with sub_vestes:
        _render_controle_vestes()
    with sub_caixa:
        _render_livro_caixa()


# ---------------------------------------------------------------------------
# Entrada principal
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(
        page_title="Pastoral dos Coroinhas",
        page_icon=str(BASE_DIR / "icone.ico"),
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _proteger_contra_traducao()
    _garantir_tema_atual()
    _aplicar_estilos()

    # Portal Público do Coroinha: acesso por link (?portal=album&token=...), sem senha,
    # com as mesmas 3 sub-abas de Formação & Quiz (o quiz fica restrito ao coroinha do link).
    try:
        portal_param = str(st.query_params.get("portal", "") or "").strip().lower()
    except Exception:
        portal_param = ""
    if portal_param in ("album", "figurinhas", "coroinha"):
        try:
            token_param = st.query_params.get("token", "")
        except Exception:
            token_param = ""
        _render_portal_publico_album(token_param)
        return

    # Nenhum dado do banco é carregado antes do login.
    if not st.session_state.get("_autenticado"):
        _render_login()
        return

    try:
        _inicializar()
    except db.ErroBanco as exc:
        st.error(f"Não foi possível conectar ao banco de dados: {exc}")
        st.stop()

    with st.container(key="pc_banner"):
        col_titulo, col_tema, col_sair = st.columns(
            [5.4, 2.4, 1.5], vertical_alignment="bottom"
        )
        with col_titulo:
            st.markdown(
                '<div class="pc-banner-titulo">'
                '<span class="pc-banner-emblem" aria-hidden="true">'
                '<i class="bi bi-brightness-high-fill"></i></span>'
                "<h1>Pastoral dos Coroinhas</h1>"
                "</div>",
                unsafe_allow_html=True,
            )
            st.caption(
                "Organize as escalas das missas, faça a chamada, acompanhe o ranking, "
                "cuide do cadastro dos coroinhas e da sacristia — tudo em um só lugar."
            )
        with col_tema:
            st.selectbox(
                "Tema",
                options=list(TEMAS.keys()),
                key="tema_atual",
                help="Escolha uma paleta para colorir toda a interface em tempo real.",
            )
        with col_sair:
            if st.button("Sair / Bloquear", key="btn_sair", width="stretch"):
                tema_escolhido = _garantir_tema_atual()
                st.session_state.clear()
                st.session_state["tema_atual"] = tema_escolhido
                st.rerun()
    _mostrar_flash()
    _render_banner_aniversariantes()

    (
        aba_escala,
        aba_chamada,
        aba_ranking,
        aba_cadastro,
        aba_formacao,
        aba_sacristia,
    ) = st.tabs(
        [
            "Escala & WhatsApp",
            "Chamada & Reuniões",
            "Ranking & Certificados",
            "Coroinhas",
            "Formação & Quiz",
            "Sacristia & Caixa",
        ],
        key="pc_abas_principais",
    )
    abas = (
        (aba_escala, _render_aba_escala),
        (aba_chamada, _render_aba_chamada),
        (aba_ranking, _render_aba_ranking),
        (aba_cadastro, _render_aba_cadastro),
        (aba_formacao, _render_aba_formacao),
        (aba_sacristia, _render_aba_sacristia),
    )
    for aba, renderizar in abas:
        with aba:
            try:
                renderizar()
            except db.ErroBanco as exc:
                st.error(f"Erro ao acessar o banco de dados: {exc}")

    st.divider()
    st.caption(f"Armazenamento: {db.descricao_backend()}")


if __name__ == "__main__":
    main()
