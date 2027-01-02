# -*- coding: utf-8 -*-
"""Testes da Sacristia & Caixa (utilitários, relatórios e banco SQLite).

Executar: python -m unittest -v test_sacristia
"""

from __future__ import annotations

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import database
import relatorio_sacristia as rsac
import sacristia_utils as su


def _movimento(
    mid: int,
    data_txt: str,
    tipo: str,
    valor,
    descricao: str = "Movimento",
    **extras,
) -> dict:
    base = {
        "id": mid,
        "data_movimento": data_txt,
        "tipo": tipo,
        "descricao": descricao,
        "valor": valor,
        "responsavel": None,
        "categoria": "Geral",
        "forma_pagamento": "",
        "comprovante": "",
        "campanha_id": None,
    }
    base.update(extras)
    return base


class TestSacristiaUtils(unittest.TestCase):
    def test_filtrar_movimentos_por_periodo_tipo_categoria_busca(self) -> None:
        movimentos = [
            _movimento(
                1,
                "2026-01-31",
                "Entrada",
                100,
                "Rifa de janeiro",
                responsavel="Maria",
                categoria="Rifa",
                forma_pagamento="Pix",
            ),
            _movimento(
                2,
                "2026-02-01",
                "Saída",
                "25,50",
                "Compra de cordões",
                responsavel="João",
                categoria="Material",
            ),
            _movimento(
                3,
                "2026-02-28",
                "Entrada",
                "R$ 1.200,00",
                "Doação especial",
                categoria="Doação",
                campanha_id=7,
            ),
            _movimento(4, "2026-03-01", "Entrada", 10, "Rifa de março", categoria="Rifa"),
            _movimento(5, "data inválida", "Entrada", 5, "Sem data"),
        ]
        periodo = su.filtrar_movimentos(
            movimentos,
            data_inicio=date(2026, 2, 1),
            data_fim="2026-02-28",
        )
        self.assertEqual([m["id"] for m in periodo], [2, 3])

        entradas = su.filtrar_movimentos(movimentos, tipo="Entrada")
        self.assertEqual([m["id"] for m in entradas], [1, 3, 4, 5])
        self.assertEqual(
            len(su.filtrar_movimentos(movimentos, tipo="Todos")),
            len(movimentos),
        )

        categoria = su.filtrar_movimentos(movimentos, categoria="rifa")
        self.assertEqual([m["id"] for m in categoria], [1, 4])

        busca_acento = su.filtrar_movimentos(movimentos, busca="cordoes")
        self.assertEqual([m["id"] for m in busca_acento], [2])

        busca_resp = su.filtrar_movimentos(movimentos, busca="maria")
        self.assertEqual([m["id"] for m in busca_resp], [1])

        campanha = su.filtrar_movimentos(movimentos, campanha_id=7)
        self.assertEqual([m["id"] for m in campanha], [3])
        self.assertEqual(su.filtrar_movimentos(movimentos, campanha_id=99), [])

        # Datas malformadas não quebram nem entram quando há filtro de período.
        invalidas = su.filtrar_movimentos(
            movimentos, data_inicio="01/02/2026", data_fim="28/02/2026"
        )
        self.assertEqual([m["id"] for m in invalidas], [2, 3])

    def test_resumo_periodo_e_saldo_anterior(self) -> None:
        movimentos = [
            _movimento(1, "2025-12-31", "Entrada", 100),
            _movimento(2, "2025-12-31", "Saída", "30,25"),
            _movimento(3, "2026-01-01", "Entrada", "50.10"),
            _movimento(4, "2026-01-01", "Saída", 20),
            _movimento(5, "2026-01-01", "Entrada", "valor inválido"),
            _movimento(6, "2026-01-01", "Outro", 999),
        ]
        resumo = su.resumo_periodo(movimentos)
        self.assertEqual(
            resumo,
            {"total_entradas": 150.10, "total_saidas": 50.25, "saldo": 99.85},
        )
        self.assertEqual(
            su.saldo_anterior(movimentos, "2026-01-01"), 69.75
        )
        self.assertEqual(su.saldo_anterior(movimentos, ""), 0.0)
        self.assertEqual(su.saldo_anterior([], date(2026, 1, 1)), 0.0)

    def test_resumo_mensal_com_saldo_anterior_e_virada_de_ano(self) -> None:
        movimentos = [
            _movimento(1, "2025-12-15", "Entrada", 200),
            _movimento(2, "2025-12-20", "Saída", 50),
            _movimento(3, "2026-01-01", "Entrada", 100),
            _movimento(4, "2026-01-31", "Saída", 40),
            _movimento(5, "2026-02-01", "Entrada", 999),
            _movimento(6, "data inválida", "Entrada", 777),
            _movimento(2.0, None, "Entrada", 888),
        ]
        janeiro = su.resumo_mensal(movimentos, 2026, 1)
        self.assertEqual(janeiro["inicio"], "2026-01-01")
        self.assertEqual(janeiro["fim"], "2026-01-31")
        self.assertEqual(janeiro["saldo_anterior"], 150.0)
        self.assertEqual(janeiro["total_entradas"], 100.0)
        self.assertEqual(janeiro["total_saidas"], 40.0)
        self.assertEqual(janeiro["saldo_final"], 210.0)
        self.assertEqual([m["id"] for m in janeiro["movimentos"]], [3, 4])

        dezembro = su.resumo_mensal(movimentos, 2025, 12)
        self.assertEqual(dezembro["inicio"], "2025-12-01")
        self.assertEqual(dezembro["fim"], "2025-12-31")
        self.assertEqual(dezembro["saldo_anterior"], 0.0)
        self.assertEqual(dezembro["saldo_final"], 150.0)

        fevereiro = su.resumo_mensal(movimentos, 2026, 2)
        self.assertEqual(fevereiro["inicio"], "2026-02-01")
        self.assertEqual(fevereiro["fim"], "2026-02-28")
        self.assertEqual(fevereiro["saldo_anterior"], 210.0)
        self.assertEqual(fevereiro["saldo_final"], 1209.0)

        bissexto = su.resumo_mensal([], 2028, 2)
        self.assertEqual(bissexto["fim"], "2028-02-29")

        with self.assertRaises(ValueError):
            su.resumo_mensal([], 2026, 0)
        with self.assertRaises(ValueError):
            su.resumo_mensal([], 2026, 13)

    def test_totais_por_categoria(self) -> None:
        movimentos = [
            _movimento(1, "2026-01-01", "Entrada", 100, categoria="Rifa"),
            _movimento(2, "2026-01-02", "Saída", 30, categoria="Rifa"),
            _movimento(3, "2026-01-03", "Entrada", 80, categoria=None),
            _movimento(4, "2026-01-04", "Entrada", 50, categoria="Evento"),
            _movimento(5, "2026-01-05", "Entrada", "x", categoria="Evento"),
        ]
        totais = su.totais_por_categoria(movimentos)
        self.assertEqual(
            totais,
            [
                {"categoria": "Rifa", "entradas": 100.0, "saidas": 30.0, "total": 130.0},
                {"categoria": "Geral", "entradas": 80.0, "saidas": 0.0, "total": 80.0},
                {"categoria": "Evento", "entradas": 50.0, "saidas": 0.0, "total": 50.0},
            ],
        )

    def test_resumo_mensal_ordena_formatos_mistos_de_data(self) -> None:
        movimentos = [
            _movimento(1, "31/01/2026", "Entrada", 10),
            _movimento(2, "2026-01-05", "Entrada", 20),
            _movimento(3, "2026-01-05", "Saída", 5),
        ]
        resumo = su.resumo_mensal(movimentos, 2026, 1)
        self.assertEqual([m["id"] for m in resumo["movimentos"]], [2, 3, 1])
        self.assertEqual(resumo["total_entradas"], 30.0)
        self.assertEqual(resumo["total_saidas"], 5.0)

    def test_resumo_campanha(self) -> None:
        campanha = {
            "id": 7,
            "nome": "Rifa da Pastoral",
            "meta": "1000,00",
            "ativo": 1,
        }
        movimentos = [
            _movimento(1, "2026-01-01", "Entrada", 600, campanha_id=7),
            _movimento(2, "2026-01-02", "Entrada", 400, campanha_id="7"),
            _movimento(3, "2026-01-03", "Saída", 50, campanha_id=7),
            _movimento(4, "2026-01-04", "Entrada", 300, campanha_id=8),
            _movimento(5, "2026-01-05", "Entrada", 999),
        ]
        resumo = su.resumo_campanha(campanha, movimentos)
        self.assertEqual(resumo["meta"], 1000.0)
        self.assertEqual(resumo["arrecadado"], 1000.0)
        self.assertEqual(resumo["percentual"], 100.0)
        self.assertEqual(resumo["restante"], 0.0)
        self.assertTrue(resumo["atingida"])
        self.assertEqual(resumo["quantidade"], 2)
        self.assertTrue(resumo["ativa"])

        parcial = su.resumo_campanha({**campanha, "meta": 4000}, movimentos)
        self.assertEqual(parcial["percentual"], 25.0)
        self.assertEqual(parcial["restante"], 3000.0)
        self.assertFalse(parcial["atingida"])

        sem_meta = su.resumo_campanha({**campanha, "meta": 0}, movimentos)
        self.assertEqual(sem_meta["percentual"], 100.0)
        self.assertTrue(sem_meta["atingida"])
        encerrada = su.resumo_campanha({**campanha, "ativo": 0}, movimentos)
        self.assertFalse(encerrada["ativa"])

    def test_calcular_estoque_vestes(self) -> None:
        coroinhas = [
            {"id": 1, "nome": "Ana", "ativo": 1, "tamanho_tunica": "M", "tamanho_sobrepeliz": "P"},
            {"id": 2, "nome": "Bia", "ativo": 1, "tamanho_tunica": "m", "tamanho_sobrepeliz": "Própria"},
            {"id": 3, "nome": "Caio", "ativo": 1, "tamanho_tunica": "GG", "tamanho_sobrepeliz": "Não informada"},
            {"id": 4, "nome": "Duda", "ativo": 0, "tamanho_tunica": "GG", "tamanho_sobrepeliz": "GG"},
            {"id": 5, "nome": "Eva", "ativo": 1, "tamanho_tunica": "G", "tamanho_sobrepeliz": "M"},
        ]
        estoque = [
            {"tipo_veste": "Túnica", "tamanho": "M", "quantidade": 1, "em_lavagem": 1},
            {"tipo_veste": "Túnica", "tamanho": "GG", "quantidade": 1, "em_lavagem": 0},
            {"tipo_veste": "Sobrepeliz", "tamanho": "P", "quantidade": 3, "em_lavagem": 0},
            {"tipo_veste": "Sobrepeliz", "tamanho": "M", "quantidade": "x", "em_lavagem": -3},
            {"tipo_veste": "Inválida", "tamanho": "M", "quantidade": 9, "em_lavagem": 0},
        ]
        calculo = su.calcular_estoque_vestes(coroinhas, estoque)
        linhas = {
            (l["tipo_veste"], l["tamanho"]): l for l in calculo["linhas"]
        }
        tunica_m = linhas[("Túnica", "M")]
        # Ana + Bia usam M (2 em uso), estoque 1, lavagem 1 => faltando 2.
        self.assertEqual(tunica_m["em_uso"], 2)
        self.assertEqual(tunica_m["em_lavagem"], 1)
        self.assertEqual(tunica_m["disponivel"], -2)
        self.assertEqual(tunica_m["faltando"], 2)
        self.assertIn("Túnica tam. M: faltam 2", calculo["alertas"][0])

        tunica_gg = linhas[("Túnica", "GG")]
        self.assertEqual(tunica_gg["em_uso"], 1)  # Caio ativo; Duda inativa
        self.assertEqual(tunica_gg["disponivel"], 0)
        self.assertEqual(tunica_gg["faltando"], 0)
        self.assertTrue(any("nenhuma unidade disponível" in a for a in calculo["alertas"]))

        sobre_m = linhas[("Sobrepeliz", "M")]
        self.assertEqual(sobre_m["total"], 0)
        self.assertEqual(sobre_m["em_uso"], 1)
        self.assertEqual(sobre_m["faltando"], 1)

        self.assertEqual(calculo["proprias"]["Sobrepeliz"], 1)
        self.assertEqual(calculo["sem_tamanho"]["Túnica"], 0)
        self.assertEqual(calculo["sem_tamanho"]["Sobrepeliz"], 1)  # Caio
        self.assertEqual(calculo["totais"]["estoque"], 5)
        self.assertEqual(calculo["totais"]["em_uso"], 6)

    def test_tamanhos_necessarios_escala_deduplica_e_sinaliza(self) -> None:
        participacoes = [
            {"coroinha_id": 1, "nome": "Ana", "funcao": "Cruz"},
            {"coroinha_id": 1, "nome": "Ana", "funcao": "Credência"},
            {"coroinha_id": 2, "nome": "Bia", "funcao": "Sino"},
            {"coroinha_id": 3, "nome": "Caio", "funcao": "Turíbulo"},
            {"coroinha_id": 99, "nome": "Sem Cadastro", "funcao": "Leitura"},
        ]
        mapa = {
            1: {"id": 1, "nome": "Ana", "tamanho_tunica": "M", "tamanho_sobrepeliz": "P"},
            2: {"id": 2, "nome": "Bia", "tamanho_tunica": "Própria", "tamanho_sobrepeliz": "Própria"},
            3: {"id": 3, "nome": "Caio", "tamanho_tunica": "Não informada", "tamanho_sobrepeliz": "G"},
        }
        dados = su.tamanhos_necessarios_escala(participacoes, mapa)
        self.assertEqual(len(dados["itens"]), 5)
        self.assertEqual(dados["contagem"]["Túnica"], {"M": 1})
        self.assertEqual(dados["contagem"]["Sobrepeliz"], {"P": 1, "G": 1})
        self.assertEqual(dados["proprias"], {"Túnica": 1, "Sobrepeliz": 1})
        self.assertEqual(dados["sem_informacao"], ["Caio", "Sem Cadastro"])
        self.assertEqual(dados["itens"][0]["funcao"], "Cruz")
        self.assertEqual(dados["itens"][0]["tamanho_tunica"], "M")
        self.assertEqual(dados["itens"][0]["tamanho_sobrepeliz"], "P")
        self.assertEqual(dados["itens"][-1]["tamanho_tunica"], "Não informada")


class TestRelatorioSacristia(unittest.TestCase):
    def test_formatadores(self) -> None:
        self.assertEqual(rsac.formatar_reais(1234.5), "R$ 1.234,50")
        self.assertEqual(rsac.formatar_reais(-10), "-R$ 10,00")
        self.assertEqual(rsac.formatar_reais("abc"), "R$ 0,00")
        self.assertEqual(rsac.formatar_reais(float("inf")), "R$ 0,00")
        self.assertEqual(rsac.formatar_reais(float("-inf")), "R$ 0,00")
        self.assertEqual(rsac.formatar_data_br("2026-02-01"), "01/02/2026")
        self.assertEqual(rsac.formatar_data_br(date(2026, 2, 1)), "01/02/2026")
        self.assertEqual(rsac.formatar_data_br("01/02/2026"), "01/02/2026")
        self.assertEqual(rsac.formatar_data_br(""), "")
        self.assertEqual(rsac.nome_arquivo_caixa_mensal_pdf(2026, 2), "livro_caixa_2026_02.pdf")
        self.assertEqual(rsac.nome_arquivo_caixa_mensal_csv(2026, 2), "livro_caixa_2026_02.csv")
        self.assertEqual(
            rsac.nome_arquivo_checklist_vestes_pdf({"data_missa": "2026-02-01"}),
            "checklist_vestes_2026-02-01.pdf",
        )
        self.assertEqual(
            rsac.nome_arquivo_checklist_vestes_pdf({}),
            "checklist_vestes_missa.pdf",
        )

    def test_csv_caixa_neutraliza_formulas_e_traz_totais(self) -> None:
        movimentos = [
            _movimento(
                1,
                "2026-02-01",
                "Entrada",
                150.5,
                "=HYPERLINK(\"http://mal\")",
                categoria="Rifa",
                forma_pagamento="Pix",
                responsavel="+Maria",
            ),
            _movimento(2, "2026-02-02", "Saída", 20.25, " @comando", categoria="Material"),
        ]
        conteudo = rsac.gerar_csv_caixa(movimentos)
        self.assertTrue(conteudo.startswith(b"\xef\xbb\xbf"))
        texto = conteudo.decode("utf-8-sig")
        linhas = list(csv.reader(io.StringIO(texto), delimiter=";"))
        self.assertEqual(
            linhas[0],
            [
                "Data",
                "Tipo",
                "Descrição",
                "Categoria",
                "Forma de Pagamento",
                "Responsável",
                "Valor",
                "Comprovante",
                "ID da Campanha",
            ],
        )
        self.assertEqual(linhas[1][0], "01/02/2026")
        self.assertTrue(linhas[1][2].startswith("'="))
        self.assertEqual(linhas[1][5], "'+Maria")
        self.assertEqual(linhas[1][6], "150,50")
        self.assertEqual(linhas[2][2], "' @comando")
        self.assertTrue(rsac._celula_csv("\n=1+1").startswith("'"))
        self.assertTrue(rsac._celula_csv(" \t=1+1").startswith("'"))
        self.assertEqual(linhas[2][6], "20,25")
        self.assertIn("Total de entradas;150,50", texto)
        self.assertIn("Total de saídas;20,25", texto)
        self.assertIn("Saldo;130,25", texto)

    def test_pdf_caixa_mensal_e_checklist(self) -> None:
        movimentos = [
            _movimento(
                1,
                "2026-01-10",
                "Entrada",
                100,
                "Doação <especial> & cia",
                categoria="Doação",
                forma_pagamento="Pix",
            ),
            _movimento(2, "2026-02-05", "Saída", 35.5, "Material", categoria="Material"),
            _movimento(3, "2026-02-20", "Entrada", 200, "Rifa", categoria="Rifa"),
        ]
        campanhas = [
            {"id": 1, "nome": "Rifa", "meta": 500, "ativo": 1},
            {"id": 2, "nome": "Encerrada", "meta": 100, "ativo": 0},
        ]
        pdf = rsac.gerar_pdf_caixa_mensal(
            movimentos, 2026, 2, campanhas=campanhas
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)

        pdf_vazio = rsac.gerar_pdf_caixa_mensal([], 2026, 2)
        self.assertTrue(pdf_vazio.startswith(b"%PDF"))

        with self.assertRaises(ValueError):
            rsac.gerar_pdf_caixa_mensal(movimentos, 2026, 13)

        participacoes = [
            {"coroinha_id": 1, "nome": "Ana", "funcao": "Cruz"},
            {"coroinha_id": 2, "nome": "Bia", "funcao": "Sino"},
        ]
        mapa = {
            1: {"nome": "Ana", "tamanho_tunica": "M", "tamanho_sobrepeliz": "P"},
            2: {"nome": "Bia", "tamanho_tunica": "G", "tamanho_sobrepeliz": "Própria"},
        }
        checklist = rsac.gerar_pdf_checklist_vestes(
            {
                "data_missa": "2026-02-01",
                "dia_semana": "Domingo",
                "capela": "Capela São Sebastião",
                "horario": "19:30",
                "tipo_celebracao": "Missa Comum",
            },
            participacoes,
            mapa,
        )
        self.assertTrue(checklist.startswith(b"%PDF"))
        with self.assertRaises(ValueError):
            rsac.gerar_pdf_checklist_vestes({}, [], mapa)


class BaseSacristiaBancoTest(unittest.TestCase):
    def setUp(self) -> None:
        self._patch_segredo = mock.patch.object(
            database, "_ler_segredo", return_value=None
        )
        self._patch_segredo.start()
        self.addCleanup(self._patch_segredo.stop)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._env_anterior = os.environ.get("PASTORAL_DB_PATH")
        self.db_path = Path(self._tmp.name) / "sacristia.db"
        os.environ["PASTORAL_DB_PATH"] = str(self.db_path)
        self.addCleanup(self._restaurar_env)
        database.init_db()

    def _restaurar_env(self) -> None:
        if self._env_anterior is None:
            os.environ.pop("PASTORAL_DB_PATH", None)
        else:
            os.environ["PASTORAL_DB_PATH"] = self._env_anterior


class TestBancoSacristia(BaseSacristiaBancoTest):
    def test_sobrepeliz_no_cadastro(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana", tamanho_tunica="M", tamanho_sobrepeliz="P"
        )
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_tunica"], "M")
        self.assertEqual(ana["tamanho_sobrepeliz"], "P")

        self.assertTrue(database.atualizar_tamanho_sobrepeliz(cid, "gg"))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_sobrepeliz"], "GG")
        self.assertEqual(ana["tamanho_tunica"], "M")

        self.assertTrue(database.atualizar_tamanho_sobrepeliz(cid, ""))
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_sobrepeliz"], "Não informada")
        self.assertFalse(database.atualizar_tamanho_sobrepeliz(9999, "M"))
        with self.assertRaises(ValueError):
            database.atualizar_tamanho_sobrepeliz(cid, "XGG")

        bruno = database.adicionar_coroinha("Bruno")
        bruno_reg = next(c for c in database.listar_coroinhas() if c["id"] == bruno)
        self.assertEqual(bruno_reg["tamanho_sobrepeliz"], "Não informada")

        self.assertTrue(
            database.atualizar_coroinha(cid, tamanho_sobrepeliz="própria")
        )
        ana = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(ana["tamanho_sobrepeliz"], "Própria")

    def test_campanha_meta_zero_e_datas_validas(self) -> None:
        cid = database.adicionar_campanha("Sem meta", 0)
        campanha = next(c for c in database.listar_campanhas() if c["id"] == cid)
        self.assertEqual(campanha["meta"], 0.0)
        cid2 = database.adicionar_campanha(
            "Datas BR", "1.000,50", "Descrição", "31/12/2026", "01/01/2027"
        )
        campanha2 = next(c for c in database.listar_campanhas() if c["id"] == cid2)
        self.assertEqual(campanha2["meta"], 1000.5)
        self.assertEqual(campanha2["data_inicio"], "2026-12-31")
        self.assertEqual(campanha2["data_fim"], "2027-01-01")
        database.adicionar_campanha("Sem datas", None)

        with self.assertRaises(ValueError):
            database.adicionar_campanha("X", 1, data_inicio="abc")
        with self.assertRaises(ValueError):
            database.adicionar_campanha("X", 1, data_inicio="31/02/2026")
        with self.assertRaises(ValueError):
            database.adicionar_campanha("X", -1)
        with self.assertRaises(ValueError):
            database.atualizar_campanha(cid, meta=-5)
        self.assertTrue(database.atualizar_campanha(cid, meta=0))
        with self.assertRaises(ValueError):
            database.atualizar_campanha(cid, data_fim="data ruim")

    def test_edicao_parcial_preserva_campos_atuais(self) -> None:
        cid = database.adicionar_campanha("Rifa", 100)
        mid = database.adicionar_movimento_caixa(
            "2026-01-10",
            "Entrada",
            "Rifa",
            100,
            "Maria",
            categoria="Rifa",
            forma_pagamento="Pix",
            comprovante="recibo.pdf",
            campanha_id=cid,
        )
        self.assertTrue(
            database.atualizar_movimento_caixa(
                mid, "2026-01-11", "Entrada", "Rifa corrigida", 120
            )
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertEqual(mov["valor"], 120.0)
        self.assertEqual(mov["descricao"], "Rifa corrigida")
        self.assertEqual(mov["responsavel"], "Maria")
        self.assertEqual(mov["categoria"], "Rifa")
        self.assertEqual(mov["forma_pagamento"], "Pix")
        self.assertEqual(mov["comprovante"], "recibo.pdf")
        self.assertEqual(mov["campanha_id"], cid)

        # Enviar explicitamente vazio/None limpa o campo.
        self.assertTrue(
            database.atualizar_movimento_caixa(
                mid, "2026-01-11", "Entrada", "Rifa", 120,
                responsavel=None, categoria=None, forma_pagamento="",
                comprovante="", campanha_id=None,
            )
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertIsNone(mov["responsavel"])
        self.assertEqual(mov["categoria"], "Geral")
        self.assertEqual(mov["forma_pagamento"], "")
        self.assertEqual(mov["comprovante"], "")
        self.assertIsNone(mov["campanha_id"])

    def test_caixa_campos_edicao_historico_e_resumo(self) -> None:
        mid = database.adicionar_movimento_caixa(
            "2026-02-01",
            "entrada",
            "Rifa",
            "150,50",
            "Maria",
            categoria="rifa",
            forma_pagamento="pix",
            comprovante="recibo.pdf",
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertEqual(mov["tipo"], "Entrada")
        self.assertEqual(mov["valor"], 150.5)
        self.assertEqual(mov["categoria"], "Rifa")
        self.assertEqual(mov["forma_pagamento"], "Pix")
        self.assertEqual(mov["comprovante"], "recibo.pdf")
        self.assertIsNone(mov["campanha_id"])
        self.assertTrue(mov["criado_em"])
        self.assertEqual(mov["atualizado_em"], mov["criado_em"])

        saida = database.adicionar_movimento_caixa(
            date(2026, 2, 3), "Saída", "Cordões", 25.75, None,
            categoria="Material", forma_pagamento="Dinheiro",
        )
        historico = database.listar_historico_caixa(mid)
        self.assertEqual(len(historico), 1)
        self.assertEqual(historico[0]["acao"], "criado")
        self.assertIsNone(historico[0]["dados_anteriores"])
        self.assertEqual(historico[0]["dados_novos"]["valor"], 150.5)

        self.assertTrue(
            database.atualizar_movimento_caixa(
                mid,
                "2026-02-02",
                "Entrada",
                "Rifa atualizada",
                200,
                "Maria",
                "Evento",
                "Pix",
                "recibo2.pdf",
            )
        )
        self.assertFalse(
            database.atualizar_movimento_caixa(
                9999, "2026-02-02", "Entrada", "X", 10
            )
        )
        mov = database.obter_movimento_caixa(mid)
        self.assertEqual(mov["descricao"], "Rifa atualizada")
        self.assertEqual(mov["valor"], 200.0)
        self.assertEqual(mov["categoria"], "Evento")
        self.assertEqual(mov["data_movimento"], "2026-02-02")
        historico = database.listar_historico_caixa(mid)
        self.assertEqual([h["acao"] for h in historico], ["editado", "criado"])
        self.assertEqual(historico[0]["dados_anteriores"]["valor"], 150.5)
        self.assertEqual(historico[0]["dados_novos"]["valor"], 200.0)

        self.assertTrue(database.excluir_movimento_caixa(saida))
        self.assertFalse(database.excluir_movimento_caixa(saida))
        self.assertIsNone(database.obter_movimento_caixa(saida))
        hist_saida = database.listar_historico_caixa(saida)
        self.assertEqual([h["acao"] for h in hist_saida], ["excluido", "criado"])
        self.assertEqual(hist_saida[0]["dados_anteriores"]["descricao"], "Cordões")
        self.assertIsNone(hist_saida[0]["dados_novos"])
        self.assertEqual(len(database.listar_historico_caixa()), 4)

        self.assertEqual(
            database.resumo_caixa(),
            {"total_entradas": 200.0, "total_saidas": 0.0, "saldo": 200.0},
        )

        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa(
                "2026-02-01", "Entrada", "X", 10, categoria="x" * 61
            )
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa(
                "2026-02-01", "Entrada", "X", 10, forma_pagamento="x" * 41
            )
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa(
                "2026-02-01", "Entrada", "X", 10, comprovante="x" * 301
            )

    def test_campanhas_crud_e_vinculo(self) -> None:
        inicio = date(2026, 2, 1)
        cid = database.adicionar_campanha(
            "Rifa 2026", 1000, "Reforma da capela", inicio, date(2026, 12, 31)
        )
        campanha = next(c for c in database.listar_campanhas() if c["id"] == cid)
        self.assertEqual(campanha["nome"], "Rifa 2026")
        self.assertEqual(campanha["meta"], 1000.0)
        self.assertEqual(campanha["data_inicio"], "2026-02-01")
        self.assertEqual(campanha["data_fim"], "2026-12-31")
        self.assertEqual(campanha["ativo"], 1)

        with self.assertRaises(ValueError):
            database.adicionar_campanha("  ", 100)
        with self.assertRaises(ValueError):
            database.adicionar_campanha("X", 100, data_inicio="2026-12-31", data_fim="2026-01-01")
        with self.assertRaises(ValueError):
            database.adicionar_campanha("X", -1)

        mid = database.adicionar_movimento_caixa(
            "2026-02-10", "Entrada", "Rifa", 150, "Ana", campanha_id=cid
        )
        self.assertEqual(database.obter_movimento_caixa(mid)["campanha_id"], cid)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa(
                "2026-02-10", "Entrada", "X", 10, campanha_id=999
            )
        with self.assertRaises(ValueError):
            database.atualizar_movimento_caixa(
                mid, "2026-02-10", "Entrada", "X", 10, campanha_id=999
            )

        self.assertTrue(database.atualizar_campanha(cid, ativo=False))
        self.assertEqual(
            [c["id"] for c in database.listar_campanhas(somente_ativas=True)], []
        )
        self.assertTrue(database.atualizar_campanha(cid, nome="Rifa 2026/2", meta=1500))
        campanha = next(c for c in database.listar_campanhas() if c["id"] == cid)
        self.assertEqual(campanha["nome"], "Rifa 2026/2")
        self.assertEqual(campanha["meta"], 1500.0)
        self.assertFalse(database.atualizar_campanha(cid))
        self.assertFalse(database.atualizar_campanha(9999, meta=10))
        with self.assertRaises(ValueError):
            database.atualizar_campanha(cid, nome=" ")
        with self.assertRaises(ValueError):
            database.atualizar_campanha(cid, data_inicio="2027-01-01")

        self.assertTrue(database.excluir_campanha(cid))
        self.assertFalse(database.excluir_campanha(cid))
        self.assertEqual(database.listar_campanhas(), [])
        self.assertIsNone(database.obter_movimento_caixa(mid)["campanha_id"])

    def test_estoque_e_movimentacoes_de_vestes(self) -> None:
        eid = database.definir_estoque_veste("Túnica", "m", 4, 1)
        self.assertEqual(eid, database.definir_estoque_veste("tunica", "M", 5, 2))
        estoque = database.listar_estoque_vestes()
        self.assertEqual(len(estoque), 1)
        self.assertEqual(estoque[0]["tipo_veste"], "Túnica")
        self.assertEqual(estoque[0]["tamanho"], "M")
        self.assertEqual(estoque[0]["quantidade"], 5)
        self.assertEqual(estoque[0]["em_lavagem"], 2)
        database.definir_estoque_veste("Sobrepeliz", "P", 2, 0)
        self.assertEqual(len(database.listar_estoque_vestes()), 2)

        for invalido in (-1, "abc", 1.5, None, True):
            with self.assertRaises(ValueError):
                database.definir_estoque_veste("Túnica", "M", invalido)
        for invalido in (-1, "abc", 1.5, None, True):
            with self.assertRaises(ValueError):
                database.definir_estoque_veste("Túnica", "M", 1, invalido)
        with self.assertRaises(ValueError):
            database.definir_estoque_veste("Sapato", "M", 1)
        with self.assertRaises(ValueError):
            database.definir_estoque_veste("Túnica", "XG", 1)

        ana = database.adicionar_coroinha("Ana", tamanho_tunica="M")
        bia = database.adicionar_coroinha("Bia", tamanho_tunica="M")
        m1 = database.registrar_movimentacao_veste(
            ana, "túnica", "m", "retirada", "2026-02-01", "bom", "Levar lavada"
        )
        m2 = database.registrar_movimentacao_veste(
            bia, "Sobrepeliz", "P", "devolucao", "2026-02-02", "", ""
        )
        movs = database.listar_movimentacoes_vestes()
        self.assertEqual([m["id"] for m in movs], [m2, m1])
        self.assertEqual(movs[0]["acao"], "Devolução")
        self.assertEqual(movs[0]["nome"], "Bia")
        self.assertIsNone(movs[0]["estado_conservacao"])
        self.assertEqual(movs[1]["acao"], "Retirada")
        self.assertEqual(movs[1]["tipo_veste"], "Túnica")
        self.assertEqual(movs[1]["tamanho"], "M")
        self.assertEqual(movs[1]["estado_conservacao"], "Bom")
        self.assertEqual(movs[1]["observacoes"], "Levar lavada")
        self.assertEqual(
            [m["id"] for m in database.listar_movimentacoes_vestes(ana)], [m1]
        )

        with self.assertRaises(ValueError):
            database.registrar_movimentacao_veste(9999, "Túnica", "M", "Retirada")
        with self.assertRaises(ValueError):
            database.registrar_movimentacao_veste(ana, "Túnica", "M", "Perdida")
        with self.assertRaises(ValueError):
            database.registrar_movimentacao_veste(ana, "Túnica", "M", "Retirada", estado_conservacao="Novo")
        with self.assertRaises(ValueError):
            database.registrar_movimentacao_veste(ana, "Túnica", "XG", "Retirada")

        # Excluir coroinha preserva o histórico (coroinha_id vira NULL e o nome fica).
        self.assertTrue(database.excluir_coroinha(ana))
        restantes = database.listar_movimentacoes_vestes()
        self.assertEqual(restantes[-1]["nome"], "Ana")
        self.assertIsNone(restantes[-1]["coroinha_id"])
        self.assertEqual(restantes[-1]["tipo_veste"], "Túnica")

    def test_migracao_de_banco_antigo_sqlite(self) -> None:
        caminho = Path(self._tmp.name) / "antigo.db"
        conn = sqlite3.connect(caminho)
        conn.executescript(
            """
            CREATE TABLE coroinhas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                data_nascimento TEXT,
                nome_pai TEXT,
                nome_mae TEXT,
                telefone_pais TEXT,
                foto_path TEXT,
                ativo INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE caixa_pastoral (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data_movimento TEXT NOT NULL,
                tipo TEXT NOT NULL,
                descricao TEXT NOT NULL,
                valor REAL NOT NULL,
                responsavel TEXT
            );
            INSERT INTO coroinhas (nome, ativo) VALUES ('Ana Antiga', 1);
            INSERT INTO caixa_pastoral (data_movimento, tipo, descricao, valor, responsavel)
            VALUES ('2026-01-10', 'Entrada', 'Oferta antiga', 50, 'Maria');
            """
        )
        conn.commit()
        conn.close()
        os.environ["PASTORAL_DB_PATH"] = str(caminho)
        database.init_db()
        database.init_db()  # idempotente

        coroinha = database.listar_coroinhas()[0]
        self.assertEqual(coroinha["nome"], "Ana Antiga")
        self.assertEqual(coroinha["tamanho_tunica"], "Não informada")
        self.assertEqual(coroinha["tamanho_sobrepeliz"], "Não informada")

        movimentos = database.listar_movimentos_caixa()
        self.assertEqual(len(movimentos), 1)
        self.assertEqual(movimentos[0]["descricao"], "Oferta antiga")
        self.assertEqual(movimentos[0]["categoria"], "Geral")
        self.assertEqual(movimentos[0]["forma_pagamento"], "")
        self.assertEqual(movimentos[0]["comprovante"], "")
        self.assertIsNone(movimentos[0]["campanha_id"])

        # Novas tabelas criadas no banco antigo.
        conn = sqlite3.connect(caminho)
        tabelas = {
            l[0]
            for l in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        conn.close()
        self.assertTrue(
            {"caixa_historico", "campanhas", "estoque_vestes", "movimentacoes_vestes"}
            <= tabelas
        )

        # Novos lançamentos funcionam no banco migrado.
        mid = database.adicionar_movimento_caixa(
            "2026-02-01", "Entrada", "Nova rifa", 100, categoria="Rifa"
        )
        self.assertEqual(database.obter_movimento_caixa(mid)["categoria"], "Rifa")
        self.assertEqual(
            database.listar_historico_caixa(mid)[0]["acao"], "criado"
        )


if __name__ == "__main__":
    unittest.main()
