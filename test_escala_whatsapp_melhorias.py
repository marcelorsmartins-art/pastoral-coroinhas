# -*- coding: utf-8 -*-
"""Testes das 8 melhorias da aba Escala & WhatsApp.

Cobre horário/observações, exceções do mês, rodízio por função/período
recente, calendário .ics, aviso mensal, edição sem duplicidade, cards
individuais e integração com o link do Portal Público.
"""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from PIL import Image

import app
import card_generator as cg
import database
import escala_inteligente as ei
import escala_mensal as em
import escala_utils as eu
import supabase_backend
import whatsapp_utils as wu
from test_supabase_backend import BaseSupabaseTest


def _coroinha(
    cid: int,
    nome: str,
    *,
    nivel: str = "Intermediário",
    cargo: str | None = None,
) -> dict[str, object]:
    dados: dict[str, object] = {
        "id": cid,
        "nome": nome,
        "nivel_experiencia": nivel,
        "restricoes_dias": None,
        "indisponivel_ate": None,
        "ativo": 1,
    }
    if cargo:
        dados["cargo"] = cargo
    return dados


class TestHorarioEObservacoes(unittest.TestCase):
    def test_normalizar_horario_formatos(self) -> None:
        self.assertEqual(eu.normalizar_horario("19h30"), "19:30")
        self.assertEqual(eu.normalizar_horario("9:5"), "09:05")
        self.assertEqual(eu.normalizar_horario("10"), "10:00")
        self.assertEqual(eu.normalizar_horario(" 8h "), "08:00")
        self.assertEqual(eu.normalizar_horario(""), "")
        self.assertEqual(eu.normalizar_horario(None), "")
        self.assertEqual(eu.normalizar_horario("00:00"), "00:00")
        self.assertEqual(eu.horario_para_minutos("19:30"), 1170)
        self.assertIsNone(eu.horario_para_minutos("25:99"))
        self.assertEqual(eu.texto_horario("8h"), " às 08:00")
        self.assertEqual(eu.texto_horario(""), "")

    def test_horario_invalido_levanta_erro_no_modo_estrito(self) -> None:
        for valor in ("25:00", "12:99", "abc", "12:30:45"):
            with self.assertRaises(ValueError):
                eu.normalizar_horario(valor, estrito=True)
        for valor in ("abc", "25:99", "12:99", "12:30:45"):
            self.assertEqual(eu.normalizar_horario(valor, estrito=False), "")
        self.assertEqual(eu.texto_horario("25:99"), "")
        self.assertEqual(eu.texto_horario("19h30"), " às 19:30")

    def test_eh_escala_solene_por_tipo_ou_funcoes_extras(self) -> None:
        self.assertFalse(eu.eh_escala_solene({"tipo_celebracao": "Missa Comum"}))
        self.assertTrue(eu.eh_escala_solene({"tipo_celebracao": "Missa Solene"}))
        self.assertTrue(
            eu.eh_escala_solene({"funcoes": {"Turiferário": "Ana"}})
        )
        self.assertTrue(
            eu.eh_escala_solene({"funcoes_json": '{"Cerimoniário": "Ana"}'})
        )
        # Nomes legados usados em escalas antigas também contam como Solene.
        for antigo in ("Turíbulo", "Naveta", "2º Missal", "Naveteiro", "Báculo"):
            self.assertTrue(
                eu.eh_escala_solene({"funcoes": {antigo: "Ana"}}),
                antigo,
            )


class TestExcecoesDoMes(unittest.TestCase):
    def test_normaliza_lista_e_ignora_linhas_vazias(self) -> None:
        excecoes = eu.normalizar_excecoes_mes(
            [
                {"Data": float("nan"), "Situação": "Missa Comum"},
                {"Data": "", "Situação": "Missa Solene (15 funções)"},
                {
                    "Data": "12/10",
                    "Situação": "Missa Solene (15 funções)",
                    "Horário": "19h30",
                    "Observações": "  Festa   do Padroeiro ",
                },
                {"Data": "20/10", "Situação": "Sem missa (cancelada)"},
                {"Data": "02/10", "Situação": "Celebração extra", "Horário": "08:00"},
            ],
            2026,
            10,
        )
        self.assertEqual(
            list(excecoes.keys()),
            [date(2026, 10, 2), date(2026, 10, 12), date(2026, 10, 20)],
        )
        self.assertEqual(excecoes[date(2026, 10, 12)]["tipo"], eu.TIPO_EXCECAO_SOLENE)
        self.assertEqual(excecoes[date(2026, 10, 12)]["horario"], "19:30")
        self.assertEqual(
            excecoes[date(2026, 10, 12)]["observacoes"], "Festa do Padroeiro"
        )
        self.assertEqual(
            excecoes[date(2026, 10, 20)]["tipo"], eu.TIPO_EXCECAO_SEM_MISSA
        )
        self.assertEqual(
            excecoes[date(2026, 10, 2)]["tipo"], eu.TIPO_EXCECAO_EXTRA
        )

    def test_normaliza_mapping_e_valida_erros(self) -> None:
        normalizado = eu.normalizar_excecoes_mes(
            {date(2026, 10, 12): {"situacao": "solene", "horario": "19:30"}},
            2026,
            10,
        )
        self.assertEqual(normalizado[date(2026, 10, 12)]["tipo"], eu.TIPO_EXCECAO_SOLENE)
        with self.assertRaises(ValueError):
            eu.normalizar_excecoes_mes([{"data": "12/11"}], 2026, 10)
        with self.assertRaises(ValueError):
            eu.normalizar_excecoes_mes(
                [{"data": "12/10", "situacao": "Feriado qualquer"}], 2026, 10
            )
        with self.assertRaises(ValueError):
            eu.normalizar_excecoes_mes(
                [{"data": "12/10", "situacao": "Missa Comum", "horario": "99:99"}],
                2026,
                10,
            )
        with self.assertRaises(ValueError):
            eu.normalizar_excecoes_mes(
                [
                    {"data": "12/10", "situacao": "Missa Comum"},
                    {"data": "12/10", "situacao": "Missa Solene"},
                ],
                2026,
                10,
            )


class TestRodizioJustoEAlertas(unittest.TestCase):
    def test_sugerir_escala_considera_periodo_recente_e_funcao(self) -> None:
        coroinhas = [_coroinha(1, "Ana"), _coroinha(2, "Bruno")]
        sem_recente = ei.sugerir_escala(coroinhas, {}, ["Cruz"], date(2026, 1, 4))
        self.assertEqual(sem_recente["Cruz"], [1])
        com_recente = ei.sugerir_escala(
            coroinhas,
            {},
            ["Cruz"],
            date(2026, 1, 4),
            servidas_recentes={1: 5, 2: 0},
        )
        self.assertEqual(com_recente["Cruz"], [2])
        por_funcao = ei.sugerir_escala(
            coroinhas,
            {2: 3},
            ["Cruz"],
            date(2026, 1, 4),
            funcoes_servidas={1: {"Cruz": 4}, 2: {"Cruz": 0}},
        )
        self.assertEqual(por_funcao["Cruz"], [2])

    def test_gerar_escala_mensal_usa_historico_recente_e_por_funcao(self) -> None:
        coroinhas = [_coroinha(1, "Ana"), _coroinha(2, "Bruno")]
        resultado = em.gerar_escala_mensal(
            coroinhas,
            {},
            2026,
            1,
            "Domingo",
            funcoes=["Cruz"],
            servidas_recentes={1: 8, 2: 0},
        )
        self.assertEqual(resultado["linhas"][0]["funcoes"]["Cruz"], "Bruno")
        resultado_funcao = em.gerar_escala_mensal(
            coroinhas,
            {2: 5},
            2026,
            1,
            "Domingo",
            funcoes=["Cruz"],
            funcoes_servidas={1: {"Cruz": 6}, 2: {"Cruz": 0}},
        )
        self.assertEqual(resultado_funcao["linhas"][0]["funcoes"]["Cruz"], "Bruno")

    def test_resumir_historico_recente_ignora_faltas_e_futuro(self) -> None:
        participacoes = [
            {
                "escala_id": 1,
                "coroinha_id": 1,
                "data_missa": "2026-01-04",
                "funcao": "Cruz",
                "status": "Presente",
            },
            {
                "escala_id": 1,
                "coroinha_id": 1,
                "data_missa": "2026-01-04",
                "funcao": "Missal",
                "status": "Presente",
            },
            {
                "escala_id": 2,
                "coroinha_id": 1,
                "data_missa": "2026-01-11",
                "funcao": "Cruz",
                "status": "Faltou",
            },
            {
                "escala_id": 3,
                "coroinha_id": 1,
                "data_missa": "2026-01-18",
                "funcao": "Cruz",
                "status": "Presente",
            },
            {
                "escala_id": 4,
                "coroinha_id": 1,
                "data_missa": "2026-03-01",
                "funcao": "Cruz",
                "status": "Presente",
            },
        ]
        resumo = eu.resumir_historico_recente(
            participacoes, date(2026, 1, 18), dias=60
        )
        self.assertEqual(resumo[1]["recentes"], 2)
        self.assertEqual(resumo[1]["por_funcao"]["cruz"], 2)
        self.assertEqual(resumo[1]["por_funcao"]["missal"], 1)

    def test_alertas_mesma_data_e_fim_de_semana_consecutivo(self) -> None:
        existentes = [
            {
                "id": 1,
                "data_missa": "2026-01-04",
                "capela": "Matriz",
                "funcoes": {"Cruz": "Ana"},
            },
            {
                "id": 2,
                "data_missa": "2026-01-11",
                "capela": "Matriz",
                "funcoes": {"Missal": "Ana"},
            },
            {
                "id": 3,
                "data_missa": "2026-01-25",
                "capela": "Matriz",
                "funcoes": {"Cruz": "Bruno"},
            },
        ]
        avisos = eu.alertas_conflito_agenda(
            {"Cruz": "Ana"}, date(2026, 1, 4), existentes
        )
        texto = "\n".join(avisos)
        self.assertIn("mesmo dia", texto)
        self.assertIn("fim de semana", texto)
        self.assertNotIn("Bruno", texto)
        ignorado = eu.alertas_conflito_agenda(
            {"Cruz": "Ana"}, date(2026, 1, 4), existentes, ignorar_escala_id=1
        )
        self.assertFalse(any("mesmo dia" in item for item in ignorado))

    def test_validar_escala_mensal_alerta_duas_missas_no_mesmo_dia(self) -> None:
        coroinhas = [_coroinha(1, "Ana")]
        registros = [
            {"data": date(2026, 1, 4), "funcoes": {"Cruz": "Ana"}},
            {
                "data": date(2026, 1, 4),
                "funcoes": {"Missal": "Ana"},
            },
        ]
        avisos = em.validar_escala_mensal(coroinhas, registros)
        self.assertTrue(any("2 missas no mesmo dia" in a for a in avisos), avisos)


class TestIcsECalendario(unittest.TestCase):
    def _escala(self, **extras: object) -> dict[str, object]:
        dados: dict[str, object] = {
            "data_missa": "2026-01-18",
            "dia_semana": "Domingo",
            "capela": "Capela São José",
            "responsaveis": "Maria / João",
            "funcoes": {"Cruz": "Ana", "Missal": "Bruno"},
        }
        dados.update(extras)
        return dados

    def test_ics_com_horario_tem_alarme_e_fuso(self) -> None:
        ics = eu.gerar_ics_escala(
            self._escala(horario="10:00", observacoes="Chegar cedo; trazer, vela")
        ).decode("utf-8")
        self.assertTrue(ics.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertIn("DTSTART;TZID=America/Sao_Paulo:20260118T100000", ics)
        self.assertIn("DTEND;TZID=America/Sao_Paulo:20260118T113000", ics)
        self.assertIn("TRIGGER:-PT1H", ics)
        self.assertIn("LOCATION:Capela São José", ics)
        self.assertIn("Chegar cedo\\; trazer\\, vela", ics)
        self.assertIn("Cruz: Ana", ics)
        self.assertIn("END:VCALENDAR", ics)

    def test_ics_uid_estavel_por_id_e_data_alternativa(self) -> None:
        base = self._escala(horario="10:00")
        com_id = eu.gerar_ics_escala(dict(base, id=42)).decode("utf-8")
        editada = eu.gerar_ics_escala(
            dict(base, id=42, horario="19:30", capela="Outra")
        ).decode("utf-8")
        self.assertIn("UID:escala-42@pastoral-coroinhas", com_id)
        self.assertIn("UID:escala-42@pastoral-coroinhas", editada)
        sem_data_missa = eu.gerar_ics_escala(
            {"data": "2026-01-18", "capela": "Matriz", "status": "ok"}
        ).decode("utf-8")
        self.assertIn("Data: 18/01", sem_data_missa)
        invalido = eu.gerar_ics_escala(
            {"data_missa": "2026-01-18", "capela": "Matriz", "horario": "25:99"}
        ).decode("utf-8")
        self.assertIn("DTSTART;VALUE=DATE:20260118", invalido)

    def test_ics_sem_horario_e_dia_inteiro_e_dobra_linhas(self) -> None:
        longa = "Observação muito longa " * 12
        dados = eu.gerar_ics_escala(
            self._escala(observacoes=longa.strip())
        ).decode("utf-8")
        self.assertIn("DTSTART;VALUE=DATE:20260118", dados)
        self.assertIn("DTEND;VALUE=DATE:20260119", dados)
        self.assertIn("TRIGGER:-PT15H", dados)
        for linha in dados.split("\r\n"):
            if linha:
                self.assertLessEqual(len(linha.encode("utf-8")), 75, linha)

    def test_ics_escaping_e_extras(self) -> None:
        texto = eu._escapar_ics("a\\b;c,d\ne")
        self.assertEqual(texto, "a\\\\b\\;c\\,d\\ne")
        with self.assertRaises(ValueError):
            eu.gerar_ics_escala([])
        with self.assertRaises(ValueError):
            eu.gerar_ics_escala({"data_missa": "inválida"})

    def test_ics_mensal_e_nomes_de_arquivo(self) -> None:
        dados = eu.gerar_ics_mensal(
            [
                self._escala(horario="10:00"),
                self._escala(data_missa="2026-01-25", capela="Matriz"),
            ]
        )
        self.assertEqual(dados.count(b"BEGIN:VEVENT"), 2)
        self.assertTrue(
            eu.nome_arquivo_ics_escala("2026-01-18", "Capela São José").endswith(
                ".ics"
            )
        )
        self.assertEqual(
            eu.nome_arquivo_ics_mensal(2026, 1, "Matriz"),
            "escala_mensal_2026_01_matriz.ics",
        )


class TestMensagensECards(unittest.TestCase):
    def test_mensagem_individual_com_campos_opcionais(self) -> None:
        base = wu.mensagem_escala_individual(
            "Maria", "Ana", "Matriz", date(2026, 1, 18), "Domingo", "Cruz"
        )
        self.assertNotIn("Observações", base)
        self.assertNotIn("Álbum", base)
        completa = wu.mensagem_escala_individual(
            "Maria",
            "Ana",
            "Matriz",
            date(2026, 1, 18),
            "Domingo",
            "Cruz",
            horario="19h30",
            observacoes="Chegar 20 min antes",
            link_portal="https://exemplo/?portal=album&token=abc",
        )
        self.assertIn("às 19:30", completa)
        self.assertIn("Observações: Chegar 20 min antes.", completa)
        self.assertIn("Álbum e portal do coroinha: https://exemplo/", completa)
        invalida = wu.mensagem_escala_individual(
            "Maria",
            "Ana",
            "Matriz",
            date(2026, 1, 18),
            "Domingo",
            "Cruz",
            horario="25:99",
        )
        self.assertNotIn("às 25:99", invalida)
        self.assertNotIn("às abc", wu.mensagem_escala_individual(
            "Maria", "Ana", "Matriz", date(2026, 1, 18), "Domingo", "Cruz",
            horario="abc",
        ))
        self.assertIn(
            "às 10:00",
            wu.mensagem_escala_individual(
                "Maria",
                "Ana",
                "Matriz",
                date(2026, 1, 18),
                "Domingo",
                "Cruz",
                horario="10 horas",
            ),
        )

    def test_json_seguro_do_botao_copiar_evita_fechar_script(self) -> None:
        payload = "</script><script>alert('x')</script> & <b>"
        seguro = app._json_seguro_script(payload)
        self.assertNotIn("<", seguro)
        self.assertNotIn(">", seguro)
        self.assertNotIn("&", seguro)
        import json

        self.assertEqual(json.loads(seguro), payload)

    def test_mensagem_mensal_consolidada(self) -> None:
        mensagem = wu.mensagem_escala_mensal_coroinha(
            "Maria",
            "Ana",
            "Matriz",
            [
                {
                    "data": date(2026, 1, 4),
                    "dia_semana": "Domingo",
                    "funcoes": ["Cruz", "Missal"],
                    "horario": "10:00",
                    "observacoes": "Trazer vela",
                },
                {
                    "data": date(2026, 1, 18),
                    "dia_semana": "Domingo",
                    "funcoes": ["Ofertório"],
                },
            ],
            link_portal="https://exemplo/portal",
        )
        self.assertIn("04/01 (Domingo) às 10:00 — Cruz / Missal", mensagem)
        self.assertIn("(Trazer vela)", mensagem)
        self.assertIn("18/01 (Domingo) — Ofertório", mensagem)
        self.assertIn("portal do coroinha: https://exemplo/portal", mensagem)

    def test_agrupar_ocorrencias_por_coroinha(self) -> None:
        coroinhas = [
            {"id": 1, "nome": "Ana Clara", "telefone_pais": "9999-8888"},
            {"id": 2, "nome": "Bruno Souza"},
        ]
        registros = [
            {
                "data": date(2026, 1, 18),
                "dia_semana": "Domingo",
                "horario": "",
                "observacoes": "",
                "funcoes": {"Cruz": "Ana Clara", "Missal": "Ana Clara"},
            },
            {
                "data": date(2026, 1, 4),
                "dia_semana": "Domingo",
                "horario": "10:00",
                "observacoes": "Festa",
                "funcoes": {"Cruz": "Ana Clara", "Missal": "Desconhecido"},
            },
        ]
        grupos = eu.agrupar_ocorrencias_por_coroinha(
            registros, coroinhas, capela="Matriz"
        )
        self.assertEqual(len(grupos), 1)
        grupo = grupos[0]
        self.assertEqual(grupo["coroinha"]["nome"], "Ana Clara")
        self.assertEqual(len(grupo["ocorrencias"]), 2)
        self.assertEqual(grupo["ocorrencias"][0]["data"], date(2026, 1, 4))
        self.assertEqual(grupo["ocorrencias"][0]["horario"], "10:00")
        self.assertEqual(grupo["ocorrencias"][0]["capela"], "Matriz")
        self.assertEqual(grupo["ocorrencias"][1]["funcoes"], ["Cruz", "Missal"])

    def test_agrupar_separa_horarios_distintos_e_ignora_acentos(self) -> None:
        coroinhas = [{"id": 1, "nome": "Ana Clará"}]
        registros = [
            {
                "data": date(2026, 1, 18),
                "dia_semana": "Domingo",
                "horario": "10:00",
                "funcoes": {"Cruz": "Ana Clara"},
            },
            {
                "data": date(2026, 1, 18),
                "dia_semana": "Domingo",
                "horario": "19:30",
                "funcoes": {"Missal": "Ana Clara"},
            },
        ]
        grupos = eu.agrupar_ocorrencias_por_coroinha(
            registros, coroinhas, capela="Matriz"
        )
        self.assertEqual(len(grupos), 1)
        ocorrencias = grupos[0]["ocorrencias"]
        self.assertEqual([o["horario"] for o in ocorrencias], ["10:00", "19:30"])
        self.assertEqual([o["funcoes"] for o in ocorrencias], [["Cruz"], ["Missal"]])

    def test_card_com_horario_observacoes_e_card_individual(self) -> None:
        dados = {
            "data_missa": "2026-01-18",
            "dia_semana": "Domingo",
            "capela": "Matriz",
            "responsaveis": "Maria",
            "funcoes": {"Cruz": "Ana Clara"},
            "horario": "19:30",
            "observacoes": "Chegar 20 min antes",
        }
        conteudo = cg._preparar_conteudo(dados)
        self.assertEqual(conteudo.cabecalho, "18/01 - Domingo • 19:30 Matriz")
        self.assertEqual(conteudo.observacoes, "Chegar 20 min antes")
        sem_extras = cg._preparar_conteudo(
            {
                "data_missa": "2026-01-18",
                "dia_semana": "Domingo",
                "capela": "Matriz",
                "funcoes": {"Cruz": "Ana Clara"},
            }
        )
        self.assertEqual(sem_extras.cabecalho, "18/01 - Domingo Matriz")
        self.assertEqual(sem_extras.observacoes, "")

        imagem, png = cg.gerar_imagem_escala(dados)
        self.assertEqual(imagem.size, (1080, 1080))
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

        buffer_foto = io.BytesIO()
        Image.new("RGB", (120, 120), (180, 60, 60)).save(buffer_foto, format="PNG")
        card_img, card_png = cg.gerar_card_individual(
            "Ana Clara",
            "Cruz",
            "2026-01-18",
            "Domingo",
            "Matriz",
            horario="19:30",
            observacoes="Chegar 20 min antes",
            foto=buffer_foto.getvalue(),
        )
        self.assertEqual(card_img.size, (1080, 1080))
        self.assertTrue(card_png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(len(card_png), 5000)

    def test_texto_whatsapp_da_escala_e_do_mes(self) -> None:
        dados = {
            "data_missa": "2026-01-18",
            "dia_semana": "Domingo",
            "capela": "Matriz",
            "responsaveis": "Maria",
            "funcoes": {"Cruz": "Ana Clara"},
        }
        texto = app._montar_texto_whatsapp(dados)
        self.assertNotIn("Observações", texto)
        self.assertIn("• *Cruciferário:* Ana Clara", texto)
        dados_com_extras = dict(
            dados, horario="19:30", observacoes="Trazer vela"
        )
        texto_extras = app._montar_texto_whatsapp(dados_com_extras)
        self.assertIn("19:30", texto_extras)
        self.assertIn("📝 *Observações:* Trazer vela", texto_extras)

        mensal = app._montar_texto_whatsapp_mensal(
            [
                {
                    "data": date(2026, 1, 4),
                    "dia_semana": "Domingo",
                    "horario": "10:00",
                    "observacoes": "Festa",
                    "funcoes": {"Cruz": "Ana Clara"},
                }
            ],
            mes=1,
            ano=2026,
            capela="Matriz",
        )
        self.assertIn("Janeiro de 2026", mensal)
        self.assertIn("04/01 - Domingo • 10:00", mensal)
        self.assertIn("• *Cruz:* Ana Clara", mensal)
        self.assertIn("📝 *Observações:* Festa", mensal)


class TestEscalaMensalExcecoesEPdf(unittest.TestCase):
    def _coroinhas(self, total: int = 26) -> list[dict[str, object]]:
        return [_coroinha(i, f"Coroinha {i:02d}") for i in range(1, total + 1)]

    def test_gerar_com_solene_sem_missa_extra_horarios_e_observacoes(self) -> None:
        excecoes = [
            {
                "data": "11/01",
                "situacao": "Missa Solene (15 funções)",
                "horario": "19:30",
                "observacoes": "Festa do Padroeiro",
            },
            {"data": "18/01", "situacao": "Sem missa (cancelada)"},
            {
                "data": "02/01",
                "situacao": "Celebração extra",
                "horario": "08:00",
                "observacoes": "Missa de Ano Novo",
            },
        ]
        resultado = em.gerar_escala_mensal(
            self._coroinhas(),
            {},
            2026,
            1,
            "Domingo",
            excecoes=excecoes,
            horario_padrao="10h",
        )
        self.assertEqual(
            resultado["datas"],
            [date(2026, 1, 2), date(2026, 1, 4), date(2026, 1, 11), date(2026, 1, 25)],
        )
        self.assertEqual(len(resultado["funcoes"]), 15)
        linhas = {linha["data"]: linha for linha in resultado["linhas"]}
        self.assertNotIn(date(2026, 1, 18), linhas)
        self.assertEqual(linhas[date(2026, 1, 4)]["horario"], "10:00")
        self.assertEqual(linhas[date(2026, 1, 4)]["tipo_celebracao"], "Missa Comum")
        self.assertEqual(len(linhas[date(2026, 1, 4)]["funcoes"]), 9)
        solene = linhas[date(2026, 1, 11)]
        self.assertEqual(len(solene["funcoes"]), 15)
        self.assertTrue(all(solene["funcoes"].values()))
        self.assertEqual(solene["horario"], "19:30")
        self.assertEqual(solene["observacoes"], "Festa do Padroeiro")
        self.assertEqual(solene["tipo_celebracao"], "Missa Solene")
        extra = linhas[date(2026, 1, 2)]
        self.assertEqual(extra["tipo_celebracao"], "Celebração extra")
        self.assertEqual(extra["horario"], "08:00")
        self.assertEqual(extra["observacoes"], "Missa de Ano Novo")

    def test_sem_datas_restantes_levanta_erro(self) -> None:
        with self.assertRaises(ValueError):
            em.gerar_escala_mensal(
                self._coroinhas(5),
                {},
                2026,
                1,
                "Domingo",
                excecoes=[
                    {"data": d, "situacao": "Sem missa"}
                    for d in ("04/01", "11/01", "18/01", "25/01")
                ],
            )

    def test_pdf_prepara_horario_e_observacoes_por_linha(self) -> None:
        registros = [
            {
                "data": date(2026, 1, 4),
                "dia_semana": "Domingo",
                "horario": "10:00",
                "observacoes": "Primeira",
                "funcoes": {"Cruz": "Ana Clara"},
            },
            {
                "data": date(2026, 1, 11),
                "dia_semana": "Domingo",
                "horario": "19:30",
                "observacoes": "Segunda",
                "funcoes": {"Cruz": "Bruno Souza"},
            },
        ]
        preparados = em._preparar_registros_pdf(registros, ["Cruz"])
        self.assertEqual(
            [(p["horario"], p["observacoes"]) for p in preparados],
            [("10:00", "Primeira"), ("19:30", "Segunda")],
        )
        pdf = em.gerar_pdf_mensal(
            registros, 2026, 1, "Matriz", funcoes=em.FUNCOES_MENSAIS
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)


class TestBancoNovidades(unittest.TestCase):
    def setUp(self) -> None:
        self._patch_segredo = mock.patch.object(
            database, "_ler_segredo", return_value=None
        )
        self._patch_segredo.start()
        self.addCleanup(self._patch_segredo.stop)
        self._tmp = tempfile.TemporaryDirectory()
        self._env_anterior = os.environ.get("PASTORAL_DB_PATH")
        os.environ["PASTORAL_DB_PATH"] = str(Path(self._tmp.name) / "teste.db")
        database.init_db()
        self.addCleanup(self._restaurar)

    def _restaurar(self) -> None:
        if self._env_anterior is None:
            os.environ.pop("PASTORAL_DB_PATH", None)
        else:
            os.environ["PASTORAL_DB_PATH"] = self._env_anterior
        self._tmp.cleanup()

    def test_salvar_listar_obter_e_atualizar_com_campos_novos(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": cid},
            horario="19h30",
            observacoes="  Chegar 20 min antes  ",
            tipo_celebracao="Missa Comum",
        )
        escala = database.obter_escala(eid)
        self.assertIsNotNone(escala)
        assert escala is not None
        self.assertEqual(escala["horario"], "19:30")
        self.assertEqual(escala["observacoes"], "Chegar 20 min antes")
        self.assertEqual(escala["tipo_celebracao"], "Missa Comum")
        self.assertEqual(escala["funcoes"], {"Cruz": "Ana Clara"})
        listada = database.listar_escalas()[0]
        self.assertEqual(listada["horario"], "19:30")
        self.assertEqual(listada["observacoes"], "Chegar 20 min antes")

        atualizada = database.atualizar_escala(
            eid,
            data_missa=date(2026, 1, 25),
            capela="Capela São José",
            responsaveis=["Maria", "João"],
            funcoes={"Missal": "Ana Clara"},
            horario="10:00",
            observacoes="",
            tipo_celebracao="Missa Solene",
        )
        self.assertTrue(atualizada)
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(str(atual["data_missa"]), "2026-01-25")
        self.assertEqual(atual["dia_semana"], "Domingo")
        self.assertEqual(atual["capela"], "Capela São José")
        self.assertEqual(atual["responsaveis"], "Maria, João")
        self.assertEqual(atual["horario"], "10:00")
        self.assertIsNone(atual["observacoes"])
        self.assertEqual(atual["tipo_celebracao"], "Missa Solene")
        self.assertEqual(atual["funcoes"], {"Missal": "Ana Clara"})
        participacoes = database.obter_participacoes_escala(eid)
        self.assertEqual([p["funcao"] for p in participacoes], ["Missal"])

    def test_atualizar_preserva_campos_nao_informados_e_inexistente(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            responsaveis="Maria",
            funcoes={"Cruz": cid},
            horario="19:30",
            observacoes="Original",
        )
        self.assertTrue(database.atualizar_escala(eid, horario="08:00"))
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(atual["horario"], "08:00")
        self.assertEqual(atual["capela"], "Matriz")
        self.assertEqual(atual["responsaveis"], "Maria")
        self.assertEqual(atual["observacoes"], "Original")
        self.assertEqual(atual["funcoes"], {"Cruz": "Ana Clara"})
        self.assertFalse(database.atualizar_escala(999, capela="X"))
        self.assertIsNone(database.obter_escala(999))

    def test_atualizar_so_horario_preserva_participacoes_e_chamada(self) -> None:
        ana = database.adicionar_coroinha("Ana Clara")
        bruno = database.adicionar_coroinha("Bruno Souza")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": ana, "Missal": bruno},
            horario="19:30",
            tipo_celebracao="Missa Comum",
        )
        participacoes = database.obter_participacoes_escala(eid)
        alvo = next(p for p in participacoes if p["coroinha_id"] == bruno)
        database.atualizar_presenca(alvo["id"], "Faltou")
        self.assertTrue(database.definir_chamada_realizada(eid, True))

        self.assertTrue(
            database.atualizar_escala(
                eid, horario="10:00", observacoes="Nova observação"
            )
        )
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(atual["horario"], "10:00")
        self.assertEqual(atual["observacoes"], "Nova observação")
        self.assertEqual(atual["chamada_realizada"], 1)
        self.assertEqual(atual["funcoes"], {"Cruz": "Ana Clara", "Missal": "Bruno Souza"})
        depois = {p["coroinha_id"]: p for p in database.obter_participacoes_escala(eid)}
        self.assertEqual(depois[bruno]["status"], "Faltou")
        self.assertEqual(depois[ana]["status"], "Presente")

        # Trocar as funções sem informar o tipo infere Missa Comum (deixa de
        # ser Solene) e reinicia a chamada.
        self.assertTrue(
            database.atualizar_escala(eid, funcoes={"Cruz": ana})
        )
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(atual["tipo_celebracao"], "Missa Comum")
        self.assertEqual(atual["chamada_realizada"], 0)
        self.assertEqual([p["funcao"] for p in database.obter_participacoes_escala(eid)], ["Cruz"])

    def test_salvar_horario_invalido_e_inferencia_solene(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara")
        with self.assertRaises(ValueError):
            database.salvar_escala(
                "2026-01-18",
                funcoes={"Cruz": cid},
                horario="25:99",
            )
        eid = database.salvar_escala(
            "2026-01-18",
            funcoes={"Turiferário": cid},
        )
        escala = database.obter_escala(eid)
        assert escala is not None
        self.assertEqual(escala["tipo_celebracao"], "Missa Solene")


class TestSupabaseNovidades(BaseSupabaseTest):
    def test_escala_campos_novos_e_atualizacao(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": cid},
            horario="19:30",
            observacoes="Chegar antes",
            tipo_celebracao="Missa Comum",
        )
        escala = database.obter_escala(eid)
        assert escala is not None
        self.assertEqual(escala["horario"], "19:30")
        self.assertEqual(escala["observacoes"], "Chegar antes")
        self.assertEqual(escala["tipo_celebracao"], "Missa Comum")
        listada = database.listar_escalas()[0]
        self.assertEqual(listada["horario"], "19:30")
        self.assertEqual(listada["observacoes"], "Chegar antes")

        self.assertTrue(
            database.atualizar_escala(
                eid,
                capela="Matriz",
                responsaveis=["Maria"],
                funcoes={"Missal": cid},
                horario="10:00",
                observacoes="",
                tipo_celebracao="Missa Solene",
            )
        )
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(atual["horario"], "10:00")
        self.assertIsNone(atual["observacoes"])
        self.assertEqual(atual["tipo_celebracao"], "Missa Solene")
        self.assertEqual(atual["funcoes"], {"Missal": "Ana Clara"})
        self.assertEqual(atual["chamada_realizada"], 0)
        participacoes = database.obter_participacoes_escala(eid)
        self.assertEqual([p["funcao"] for p in participacoes], ["Missal"])
        self.assertIsNone(database.obter_escala(999))
        self.assertFalse(database.atualizar_escala(999, capela="X"))

    def test_falha_no_post_participacoes_preserva_as_antigas(self) -> None:
        ana = database.adicionar_coroinha("Ana Clara")
        bruno = database.adicionar_coroinha("Bruno Souza")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": ana, "Missal": bruno},
            horario="19:30",
            observacoes="Original",
            tipo_celebracao="Missa Comum",
        )
        database.definir_chamada_realizada(eid, True)
        originais = database.obter_participacoes_escala(eid)
        self.fake.forcar_erro_em = (
            "POST",
            "participacoes",
            500,
            '{"message": "falha simulada"}',
        )
        with self.assertRaises(database.ErroBanco):
            database.atualizar_escala(
                eid,
                capela="Outra",
                funcoes={"Missal": ana, "Leitura": bruno, "Credência": ana},
                horario="10:00",
                observacoes="Nova",
                tipo_celebracao="Missa Solene",
            )
        self.fake.forcar_erro_em = None
        restantes = database.obter_participacoes_escala(eid)
        self.assertEqual(restantes, originais)
        # A linha da escala também volta ao estado original (compensação).
        escala = database.obter_escala(eid)
        assert escala is not None
        self.assertEqual(escala["capela"], "Matriz")
        self.assertEqual(escala["horario"], "19:30")
        self.assertEqual(escala["observacoes"], "Original")
        self.assertEqual(escala["tipo_celebracao"], "Missa Comum")
        self.assertEqual(escala["funcoes"], {"Cruz": "Ana Clara", "Missal": "Bruno Souza"})
        self.assertEqual(escala["chamada_realizada"], 1)

    def test_falha_persistente_no_delete_restaura_tudo_sem_duplicar(self) -> None:
        ana = database.adicionar_coroinha("Ana Clara")
        bruno = database.adicionar_coroinha("Bruno Souza")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": ana, "Missal": bruno},
            horario="19:30",
            observacoes="Original",
            tipo_celebracao="Missa Comum",
        )
        p_bruno = next(
            p for p in database.obter_participacoes_escala(eid)
            if p["coroinha_id"] == bruno
        )
        database.atualizar_presenca(p_bruno["id"], "Faltou")
        database.definir_chamada_realizada(eid, True)
        originais = database.obter_participacoes_escala(eid)
        self.fake.forcar_erro_em = (
            "DELETE",
            "participacoes",
            500,
            '{"message": "falha persistente no delete"}',
        )
        with self.assertRaises(database.ErroBanco):
            database.atualizar_escala(
                eid,
                capela="Outra",
                funcoes={"Missal": ana},
                horario="10:00",
                observacoes="Nova",
                tipo_celebracao="Missa Solene",
            )
        self.fake.forcar_erro_em = None
        restantes = database.obter_participacoes_escala(eid)
        self.assertEqual(restantes, originais)
        escala = database.obter_escala(eid)
        assert escala is not None
        self.assertEqual(escala["capela"], "Matriz")
        self.assertEqual(escala["horario"], "19:30")
        self.assertEqual(escala["observacoes"], "Original")
        self.assertEqual(escala["tipo_celebracao"], "Missa Comum")
        self.assertEqual(escala["funcoes"], {"Cruz": "Ana Clara", "Missal": "Bruno Souza"})
        self.assertEqual(escala["chamada_realizada"], 1)

    def test_atualizar_funcoes_reconcilia_linhas_e_status(self) -> None:
        ana = database.adicionar_coroinha("Ana Clara")
        bruno = database.adicionar_coroinha("Bruno Souza")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": ana, "Missal": bruno},
            horario="19:30",
        )
        p_bruno = next(
            p for p in database.obter_participacoes_escala(eid)
            if p["coroinha_id"] == bruno
        )
        database.atualizar_presenca(p_bruno["id"], "Faltou")
        self.assertTrue(
            database.atualizar_escala(
                eid,
                funcoes={"Cruz": ana, "Missal": bruno, "Leitura": ana},
            )
        )
        depois = database.obter_participacoes_escala(eid)
        self.assertEqual(len(depois), 3)
        self.assertEqual(
            sorted((p["coroinha_id"], p["funcao"], p["status"]) for p in depois),
            sorted(
                [
                    (ana, "Cruz", "Presente"),
                    (bruno, "Missal", "Presente"),
                    (ana, "Leitura", "Presente"),
                ]
            ),
        )
        self.assertTrue(
            database.atualizar_escala(eid, funcoes={"Missal": bruno})
        )
        depois = database.obter_participacoes_escala(eid)
        self.assertEqual(
            [(p["coroinha_id"], p["funcao"], p["status"]) for p in depois],
            [(bruno, "Missal", "Presente")],
        )

    def test_fallback_patch_remove_apenas_coluna_citada(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": cid},
            horario="19:30",
            observacoes="Antes",
            tipo_celebracao="Missa Comum",
        )
        original = self.fake.urlopen
        corpos_enviados: list[dict] = []

        def urlopen_schema_parcial(requisicao, timeout=None):
            if (
                requisicao.get_method() == "PATCH"
                and "/rest/v1/escalas" in requisicao.full_url
            ):
                corpo = json.loads(requisicao.data.decode("utf-8"))
                corpos_enviados.append(corpo)
                if "chamada_realizada" in corpo:
                    raise self.fake._erro(
                        requisicao,
                        400,
                        '{"code":"PGRST204","message":"Could not find the '
                        '\'chamada_realizada\' column of \'escalas\'"}',
                    )
            return original(requisicao, timeout=timeout)

        with mock.patch.object(
            supabase_backend.urlrequest,
            "urlopen",
            side_effect=urlopen_schema_parcial,
        ):
            self.assertTrue(
                database.atualizar_escala(
                    eid,
                    funcoes={"Missal": cid},
                    horario="10:00",
                    observacoes="Depois",
                    tipo_celebracao="Missa Solene",
                )
            )
        self.assertGreaterEqual(len(corpos_enviados), 2)
        self.assertIn("chamada_realizada", corpos_enviados[0])
        self.assertNotIn("chamada_realizada", corpos_enviados[-1])
        self.assertEqual(corpos_enviados[-1]["horario"], "10:00")
        self.assertEqual(corpos_enviados[-1]["observacoes"], "Depois")
        self.assertEqual(corpos_enviados[-1]["tipo_celebracao"], "Missa Solene")
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(atual["horario"], "10:00")
        self.assertEqual(atual["observacoes"], "Depois")
        self.assertEqual(atual["tipo_celebracao"], "Missa Solene")
        self.assertEqual(atual["funcoes"], {"Missal": "Ana Clara"})

    def test_salvar_com_schema_parcial_preserva_outras_colunas_v10(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara")
        original = self.fake.urlopen
        corpos_enviados: list[dict] = []

        def urlopen_schema_parcial(requisicao, timeout=None):
            if (
                requisicao.get_method() == "POST"
                and "/rest/v1/escalas" in requisicao.full_url
            ):
                corpo = json.loads(requisicao.data.decode("utf-8"))
                corpos_enviados.append(corpo)
                if "observacoes" in corpo:
                    raise self.fake._erro(
                        requisicao,
                        400,
                        '{"code":"PGRST204","message":"Could not find the '
                        '\'observacoes\' column of \'escalas\'"}',
                    )
            return original(requisicao, timeout=timeout)

        with mock.patch.object(
            supabase_backend.urlrequest,
            "urlopen",
            side_effect=urlopen_schema_parcial,
        ):
            eid = database.salvar_escala(
                "2026-01-18",
                capela="Matriz",
                funcoes={"Cruz": cid},
                horario="19:30",
                observacoes="Não deve falhar",
                tipo_celebracao="Missa Comum",
            )
        self.assertGreaterEqual(len(corpos_enviados), 2)
        self.assertNotIn("observacoes", corpos_enviados[-1])
        self.assertEqual(corpos_enviados[-1]["horario"], "19:30")
        self.assertEqual(corpos_enviados[-1]["tipo_celebracao"], "Missa Comum")
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(atual["horario"], "19:30")
        self.assertIsNone(atual["observacoes"])
        self.assertEqual(atual["tipo_celebracao"], "Missa Comum")

    def test_cache_token_portal_e_invalidado_ao_renovar(self) -> None:
        estado = {"_portal_tokens_cache": {7: "antigo"}}
        with mock.patch.object(app.st, "session_state", estado):
            self.assertEqual(app._garantir_token_portal_cache(7), "antigo")
            app._invalidar_token_portal_cache(7)
            self.assertNotIn(7, estado["_portal_tokens_cache"])
            with mock.patch.object(
                app.db, "garantir_token_portal", return_value="novo"
            ) as mock_token:
                self.assertEqual(app._garantir_token_portal_cache(7), "novo")
                mock_token.assert_called_once_with(7)

    def test_checkbox_duplicidade_e_resetado_ao_mudar_data_ou_capela(self) -> None:
        estado = {
            "escala_criar_duplicada": True,
            "escala_data": date(2026, 1, 18),
        }
        with mock.patch.object(app.st, "session_state", estado):
            app._ao_mudar_data_missa()
            self.assertNotIn("escala_criar_duplicada", estado)
        estado = {"escala_criar_duplicada": True}
        with mock.patch.object(app.st, "session_state", estado):
            app._ao_mudar_capela_missa()
            self.assertNotIn("escala_criar_duplicada", estado)
        estado = {"escala_criar_duplicada": True}
        with mock.patch.object(app.st, "session_state", estado):
            app._nova_escala_formulario()
            self.assertNotIn("escala_criar_duplicada", estado)

    def test_atualizar_so_horario_preserva_participacoes_no_supabase(self) -> None:
        ana = database.adicionar_coroinha("Ana Clara")
        bruno = database.adicionar_coroinha("Bruno Souza")
        eid = database.salvar_escala(
            "2026-01-18",
            capela="Matriz",
            funcoes={"Cruz": ana, "Missal": bruno},
            horario="19:30",
        )
        p = next(
            p for p in database.obter_participacoes_escala(eid)
            if p["coroinha_id"] == bruno
        )
        database.atualizar_presenca(p["id"], "Faltou")
        database.definir_chamada_realizada(eid, True)
        self.assertTrue(database.atualizar_escala(eid, horario="10:00"))
        atual = database.obter_escala(eid)
        assert atual is not None
        self.assertEqual(atual["horario"], "10:00")
        self.assertEqual(atual["chamada_realizada"], 1)
        depois = {
            x["coroinha_id"]: x for x in database.obter_participacoes_escala(eid)
        }
        self.assertEqual(depois[bruno]["status"], "Faltou")


if __name__ == "__main__":
    unittest.main()
