# -*- coding: utf-8 -*-
"""Testes da exportação de chamada de missas e listas de reuniões."""

from __future__ import annotations

import unittest
from datetime import date

import relatorio_chamada as rc


def _escala(**extras) -> dict:
    base = {
        "data_missa": "2026-01-04",
        "dia_semana": "Domingo",
        "capela": "Capela São José",
        "responsaveis": "Maria e João",
        "chamada_realizada": 0,
    }
    base.update(extras)
    return base


def _participacoes() -> list[dict]:
    return [
        {"id": 1, "funcao": "Cruz", "nome": "Ana <Clara> & Cia", "status": "Presente"},
        {"id": 2, "funcao": "Turíbulo", "nome": "Bruno Souza", "status": "Faltou"},
        {
            "id": 3,
            "funcao": "Missal",
            "nome": "Eduardo Lima",
            "status": "Substituido",
            "substituto_de_nome": "Carla Dias",
        },
    ]


def _reuniao() -> dict:
    return {
        "data_reuniao": "2026-03-08",
        "tema": "Ensaio São Sebastião",
        "observacoes": "Levar veste <nova> & livro",
    }


class TestRelatorioChamada(unittest.TestCase):
    def test_formatar_data_br(self) -> None:
        self.assertEqual(rc.formatar_data_br("2026-01-04"), "04/01/2026")
        self.assertEqual(rc.formatar_data_br(date(2026, 1, 4)), "04/01/2026")
        self.assertEqual(rc.formatar_data_br("04/01/2026"), "04/01/2026")
        self.assertEqual(rc.formatar_data_br(""), "")
        self.assertEqual(rc.formatar_data_br("texto"), "texto")

    def test_escapar_html(self) -> None:
        self.assertEqual(rc._escapar("Ana <Clara> & Cia"), "Ana &lt;Clara&gt; &amp; Cia")
        self.assertEqual(rc._escapar(None), "")

    def test_folha_em_branco(self) -> None:
        pendente = _escala()
        self.assertTrue(
            rc.folha_chamada_em_branco(
                pendente, [{"status": "Presente"}, {}]
            )
        )
        self.assertFalse(
            rc.folha_chamada_em_branco(
                pendente, [{"status": "Presente"}, {"status": "Faltou"}]
            )
        )
        self.assertFalse(
            rc.folha_chamada_em_branco(
                _escala(chamada_realizada=1), [{"status": "Presente"}]
            )
        )
        self.assertFalse(
            rc.chamada_tem_marcacoes([{"status": "Presente"}, {}])
        )
        self.assertTrue(
            rc.chamada_tem_marcacoes([{"status": "Substituido"}])
        )

    def test_csv_chamada_em_branco_e_realizada(self) -> None:
        participacoes_padrao = [
            {"id": 1, "funcao": "Cruz", "nome": "Ana Clara", "status": "Presente"},
            {"id": 2, "funcao": "Missal", "nome": "Bruno Souza", "status": "Presente"},
        ]
        em_branco = rc.gerar_csv_chamada(_escala(), participacoes_padrao)
        self.assertTrue(em_branco.startswith(b"\xef\xbb\xbf"))
        linhas = em_branco.decode("utf-8-sig").splitlines()
        self.assertEqual(linhas[0], ";".join(rc.CABECALHOS_CSV_CHAMADA))
        self.assertEqual(len(linhas), 3)
        self.assertIn(";Pendente;;Não", linhas[1])
        self.assertTrue(all(";Pendente;" in linha for linha in linhas[1:]))

        realizada = rc.gerar_csv_chamada(
            _escala(chamada_realizada=1), _participacoes()
        )
        linhas = realizada.decode("utf-8-sig").splitlines()
        self.assertIn("Cruz;Ana <Clara> & Cia;Presente;;Sim", linhas[1])
        self.assertIn("Turíbulo;Bruno Souza;Faltou;;Sim", linhas[2])
        self.assertIn(
            "Missal;Eduardo Lima;Substituído;Carla Dias;Sim", linhas[3]
        )
        with self.assertRaises(ValueError):
            rc.gerar_csv_chamada(_escala(), [])

    def test_pdf_chamada_valido(self) -> None:
        pdf = rc.gerar_pdf_chamada(_escala(chamada_realizada=1), _participacoes())
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)
        pdf_branco = rc.gerar_pdf_chamada(_escala(), _participacoes())
        self.assertTrue(pdf_branco.startswith(b"%PDF"))
        with self.assertRaises(ValueError):
            rc.gerar_pdf_chamada(_escala(), [])

    def test_csv_neutraliza_formulas(self) -> None:
        escala = _escala(capela="@capela", responsaveis="=CMD()")
        participacoes = [
            {"funcao": "+funcao", "nome": "-Ana", "status": "Faltou"},
        ]
        linhas = rc.gerar_csv_chamada(escala, participacoes).decode(
            "utf-8-sig"
        ).splitlines()
        self.assertEqual(
            linhas[1],
            "04/01/2026;Domingo;'@capela;'=CMD();'+funcao;'-Ana;Faltou;;Não",
        )
        reuniao = {"data_reuniao": "2026-03-08", "tema": "=HYPERLINK()"}
        linhas_r = rc.gerar_csv_lista_reuniao(
            reuniao, [{"nome": "+Ana"}], [{"nome": "@Bruno"}]
        ).decode("utf-8-sig").splitlines()
        self.assertEqual(
            linhas_r[1], "08/03/2026;'=HYPERLINK();'+Ana;Presente"
        )
        self.assertEqual(
            linhas_r[2], "08/03/2026;'=HYPERLINK();'@Bruno;Ausente"
        )
        self.assertEqual(rc._celula_csv(" =SOMA(A1)"), "' =SOMA(A1)")
        self.assertEqual(rc._celula_csv("Ana"), "Ana")

    def test_csv_lista_reuniao(self) -> None:
        conteudo = rc.gerar_csv_lista_reuniao(
            _reuniao(),
            [{"nome": "Ana Clara"}, "Bruno Souza"],
            [{"nome": "Carla Dias"}],
        )
        self.assertTrue(conteudo.startswith(b"\xef\xbb\xbf"))
        linhas = conteudo.decode("utf-8-sig").splitlines()
        self.assertEqual(linhas[0], ";".join(rc.CABECALHOS_CSV_REUNIAO))
        self.assertEqual(linhas[1], "08/03/2026;Ensaio São Sebastião;Ana Clara;Presente")
        self.assertEqual(linhas[2], "08/03/2026;Ensaio São Sebastião;Bruno Souza;Presente")
        self.assertEqual(linhas[3], "08/03/2026;Ensaio São Sebastião;Carla Dias;Ausente")

    def test_pdf_lista_reuniao_valido(self) -> None:
        pdf = rc.gerar_pdf_lista_reuniao(
            _reuniao(),
            [{"nome": "Ana Clara"}, "Bruno Souza"],
            [{"nome": "Carla Dias"}],
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)
        pdf_vazio = rc.gerar_pdf_lista_reuniao(_reuniao(), [], [])
        self.assertTrue(pdf_vazio.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
