# -*- coding: utf-8 -*-
"""Testes da exportação CSV/PDF da lista de coroinhas."""

from __future__ import annotations

import csv
import io
import unittest

import relatorio_cadastro as rc


def _coroinha(**extras):
    base = {
        "id": 1,
        "nome": "Ana Clara",
        "cargo": "Coroinha",
        "nivel_experiencia": "Intermediário",
        "data_nascimento": "2014-05-10",
        "data_ingresso": "2024-01-15",
        "nome_pai": "João",
        "nome_mae": "Maria",
        "telefone_pais": "(11) 99999-1111",
        "restricoes_dias": "Apenas Domingos",
        "tamanho_tunica": "M",
        "ativo": 1,
        "foto_path": "fotos/ana.png",
    }
    base.update(extras)
    return base


class TestCsvCoroinhas(unittest.TestCase):
    def test_csv_tem_bom_cabecalho_e_dados(self) -> None:
        dados = rc.gerar_csv_coroinhas(
            [
                _coroinha(),
                _coroinha(
                    id=2,
                    nome="Bruno Souza",
                    data_nascimento="2012-07-10",
                    data_ingresso=None,
                    nome_pai="",
                    nome_mae="",
                    telefone_pais=None,
                    restricoes_dias=None,
                    tamanho_tunica=None,
                    ativo=0,
                ),
            ]
        )
        self.assertTrue(dados.startswith(b"\xef\xbb\xbf"))
        texto = dados.decode("utf-8-sig")
        linhas = list(csv.reader(io.StringIO(texto), delimiter=";"))
        self.assertEqual(list(linhas[0]), list(rc.CABECALHOS_CSV))
        self.assertEqual(linhas[1][0], "Ana Clara")
        self.assertEqual(linhas[1][2], "Intermediário")
        self.assertEqual(linhas[1][3], "10/05/2014")
        self.assertEqual(linhas[1][4], "15/01/2024")
        self.assertEqual(linhas[1][5], "João")
        self.assertEqual(linhas[1][6], "Maria")
        self.assertEqual(linhas[1][7], "(11) 99999-1111")
        self.assertEqual(linhas[1][8], "Apenas Domingos")
        self.assertEqual(linhas[1][9], "M")
        self.assertEqual(linhas[1][10], "Ativo")
        self.assertEqual(linhas[1][11], "")
        self.assertEqual(linhas[2][7], "")
        self.assertEqual(linhas[2][9], "Não informada")
        self.assertEqual(linhas[2][10], "Inativo")
        self.assertEqual(
            linhas[2][11],
            "Sem telefone dos pais; Sem data de ingresso; "
            "Sem nome do pai; Sem nome da mãe",
        )

    def test_csv_neutraliza_formulas(self) -> None:
        dados = rc.gerar_csv_coroinhas(
            [
                _coroinha(
                    id=2,
                    nome="=HYPERLINK(\"http://x\")",
                    nome_pai="+55 11 99999-9999",
                    nome_mae="@MAE",
                ),
                _coroinha(id=3, nome="-2+3", tamanho_tunica="  =SOMA(A1)"),
            ]
        )
        linhas = list(
            csv.reader(
                io.StringIO(dados.decode("utf-8-sig")), delimiter=";"
            )
        )
        self.assertEqual(linhas[1][0], "'=HYPERLINK(\"http://x\")")
        self.assertEqual(linhas[1][5], "'+55 11 99999-9999")
        self.assertEqual(linhas[1][6], "'@MAE")
        self.assertEqual(linhas[2][0], "'-2+3")
        self.assertEqual(linhas[2][9], "'  =SOMA(A1)")

    def test_csv_lista_vazia_levanta_erro(self) -> None:
        with self.assertRaises(ValueError):
            rc.gerar_csv_coroinhas([])


class TestPdfCoroinhas(unittest.TestCase):
    def test_pdf_comeca_com_cabecalho_pdf(self) -> None:
        pdf = rc.gerar_pdf_coroinhas(
            [
                _coroinha(),
                _coroinha(
                    id=2,
                    nome='Bruno <Souza> & "Lima"',
                    nome_mae="",
                ),
            ],
            titulo="Cadastro de Coroinhas",
            subtitulo="Filtro: ⚠️ Com pendências • Ordenação: Nome",
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)

    def test_pdf_lista_vazia_levanta_erro(self) -> None:
        with self.assertRaises(ValueError):
            rc.gerar_pdf_coroinhas([])

    def test_formatar_data_br(self) -> None:
        self.assertEqual(rc.formatar_data_br("2024-01-15"), "15/01/2024")
        self.assertEqual(rc.formatar_data_br("15/01/2024"), "15/01/2024")
        self.assertEqual(rc.formatar_data_br(None), "")
        self.assertEqual(rc.formatar_data_br("2024"), "2024")


if __name__ == "__main__":
    unittest.main(verbosity=2)
