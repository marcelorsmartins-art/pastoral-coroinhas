# -*- coding: utf-8 -*-
"""Testes do backup completo em Excel (.xlsx) — executar: python -m unittest -v test_backup."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from openpyxl import load_workbook

import backup
import database


class TestBackupXlsx(unittest.TestCase):
    def setUp(self) -> None:
        self._patch_segredo = mock.patch.object(
            database, "_ler_segredo", return_value=None
        )
        self._patch_segredo.start()
        self.addCleanup(self._patch_segredo.stop)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._env_anterior = os.environ.get("PASTORAL_DB_PATH")
        os.environ["PASTORAL_DB_PATH"] = str(Path(self._tmp.name) / "backup.db")
        self.addCleanup(self._restaurar_env)
        database.init_db()

    def _restaurar_env(self) -> None:
        if self._env_anterior is None:
            os.environ.pop("PASTORAL_DB_PATH", None)
        else:
            os.environ["PASTORAL_DB_PATH"] = self._env_anterior

    def _abrir(self, conteudo: bytes):
        return load_workbook(io.BytesIO(conteudo))

    def test_quatro_abas_com_dados_e_campos_novos(self) -> None:
        ana = database.adicionar_coroinha(
            "Ana Clara",
            data_nascimento=date(2012, 3, 10),
            nome_pai="José",
            nome_mae="Maria",
            telefone_pais="(11) 99999-1111",
            foto_path="fotos_coroinhas/ana.jpg",
            nivel_experiencia="Experiente",
            restricoes_dias="Apenas Domingos",
            indisponivel_ate=date(2026, 12, 31),
            tamanho_tunica="M",
            data_ingresso=date(2021, 5, 10),
            cargo="Coordenador(a)",
        )
        database.adicionar_pontos_quiz(ana, 3)
        bruno = database.adicionar_coroinha("Bruno Souza")
        eid = database.salvar_escala(
            date(2026, 1, 18),
            capela="Capela São Sebastião",
            responsaveis="Maria e João",
            funcoes={"Cruz": ana, "Credência": [ana, bruno]},
            horario="19:30",
            observacoes="Chegar 20 min antes",
            tipo_celebracao="Missa Comum",
        )
        p_bruno = next(
            p for p in database.obter_participacoes_escala(eid)
            if p["coroinha_id"] == bruno
        )
        database.atualizar_presenca(p_bruno["id"], "Faltou")
        database.adicionar_movimento_caixa(
            date(2026, 2, 10),
            "Entrada",
            "Rifa da Pastoral",
            150.5,
            responsavel="Maria",
            categoria="Rifas e Eventos",
            forma_pagamento="Pix",
            comprovante="comprovante.pdf",
        )

        conteudo = backup.gerar_backup_xlsx()
        self.assertIsInstance(conteudo, bytes)
        self.assertGreater(len(conteudo), 1000)

        wb = self._abrir(conteudo)
        self.assertEqual(
            wb.sheetnames,
            ["Coroinhas", "Escalas", "Participacoes", "Caixa"],
        )

        ws = wb["Coroinhas"]
        self.assertEqual(
            [c.value for c in ws[1]], list(backup.CABECALHOS_COROINHAS)
        )
        self.assertEqual(ws.max_row, 3)
        cab = [c.value for c in ws[1]]
        linha_ana = dict(zip(cab, [c.value for c in ws[2]]))
        self.assertEqual(linha_ana["Nome"], "Ana Clara")
        self.assertEqual(linha_ana["Data de Nascimento"], "2012-03-10")
        self.assertEqual(linha_ana["Data de Ingresso"], "2021-05-10")
        self.assertEqual(linha_ana["Telefone/WhatsApp dos Pais"], "(11) 99999-1111")
        self.assertEqual(linha_ana["Ativo"], "Sim")
        self.assertEqual(linha_ana["Nível de Experiência"], "Experiente")
        self.assertEqual(linha_ana["Restrições de Dias"], "Apenas Domingos")
        self.assertEqual(linha_ana["Indisponível Até"], "2026-12-31")
        self.assertEqual(linha_ana["Pontos do Quiz"], 3)
        self.assertEqual(linha_ana["Tamanho da Túnica"], "M")
        self.assertEqual(linha_ana["Tamanho da Sobrepeliz"], "Não informada")
        self.assertEqual(linha_ana["Cargo"], "Coordenador(a)")
        linha_bruno = dict(zip(cab, [c.value for c in ws[3]]))
        self.assertEqual(linha_bruno["Nome"], "Bruno Souza")
        self.assertIsNone(linha_bruno["Data de Ingresso"])
        self.assertEqual(linha_bruno["Nível de Experiência"], "Intermediário")
        self.assertIsNone(linha_bruno["Restrições de Dias"])
        self.assertIsNone(linha_bruno["Indisponível Até"])
        self.assertEqual(linha_bruno["Pontos do Quiz"], 0)
        self.assertEqual(linha_bruno["Tamanho da Túnica"], "Não informada")
        self.assertEqual(linha_bruno["Cargo"], "Coroinha")

        ws = wb["Escalas"]
        self.assertEqual([c.value for c in ws[1]], list(backup.CABECALHOS_ESCALAS))
        self.assertEqual(ws.max_row, 2)
        linha_escala = dict(zip([c.value for c in ws[1]], [c.value for c in ws[2]]))
        self.assertEqual(linha_escala["Data da Missa"], "2026-01-18")
        self.assertEqual(linha_escala["Dia da Semana"], "Domingo")
        self.assertEqual(linha_escala["Capela"], "Capela São Sebastião")
        self.assertEqual(linha_escala["Responsáveis"], "Maria e João")
        self.assertIn("Ana Clara", linha_escala["Funções (JSON)"])
        self.assertIn("Credência", linha_escala["Funções (JSON)"])
        self.assertEqual(linha_escala["Horário"], "19:30")
        self.assertEqual(linha_escala["Observações"], "Chegar 20 min antes")
        self.assertEqual(linha_escala["Tipo de Celebração"], "Missa Comum")

        ws = wb["Participacoes"]
        self.assertEqual(
            [c.value for c in ws[1]], list(backup.CABECALHOS_PARTICIPACOES)
        )
        self.assertEqual(ws.max_row, 4)
        linhas = [
            dict(zip([c.value for c in ws[1]], [c.value for c in row]))
            for row in ws.iter_rows(min_row=2)
        ]
        self.assertEqual(
            [(l["Nome do Coroinha"], l["Função"], l["Status"]) for l in linhas],
            [
                ("Ana Clara", "Cruz", "Presente"),
                ("Ana Clara", "Credência", "Presente"),
                ("Bruno Souza", "Credência", "Faltou"),
            ],
        )
        self.assertEqual(linhas[0]["Data da Missa"], "2026-01-18")
        self.assertEqual(linhas[0]["Capela"], "Capela São Sebastião")

        ws = wb["Caixa"]
        self.assertEqual([c.value for c in ws[1]], list(backup.CABECALHOS_CAIXA))
        self.assertEqual(ws.max_row, 2)
        linha_caixa = dict(
            zip([c.value for c in ws[1]], [c.value for c in ws[2]])
        )
        self.assertEqual(linha_caixa["Data do Movimento"], "2026-02-10")
        self.assertEqual(linha_caixa["Tipo"], "Entrada")
        self.assertEqual(linha_caixa["Descrição"], "Rifa da Pastoral")
        self.assertEqual(linha_caixa["Categoria"], "Rifas e Eventos")
        self.assertEqual(linha_caixa["Forma de Pagamento"], "Pix")
        self.assertEqual(linha_caixa["Responsável"], "Maria")
        self.assertEqual(linha_caixa["Valor"], 150.5)
        self.assertEqual(linha_caixa["Comprovante"], "comprovante.pdf")

    def test_backup_vazio_tem_as_quatro_abas_com_cabecalhos(self) -> None:
        wb = self._abrir(backup.gerar_backup_xlsx())
        self.assertEqual(
            wb.sheetnames,
            ["Coroinhas", "Escalas", "Participacoes", "Caixa"],
        )
        self.assertEqual(wb["Coroinhas"].max_row, 1)
        self.assertEqual(wb["Escalas"].max_row, 1)
        self.assertEqual(wb["Participacoes"].max_row, 1)
        self.assertEqual(wb["Caixa"].max_row, 1)

    def test_backup_neutraliza_formulas_das_celulas(self) -> None:
        database.adicionar_movimento_caixa(
            "2026-02-10",
            "Entrada",
            '=HYPERLINK("http://mal")',
            10,
            responsavel="+Maria",
            comprovante="@comando",
        )
        wb = self._abrir(backup.gerar_backup_xlsx())
        ws = wb["Caixa"]
        cab = [c.value for c in ws[1]]
        linha = dict(zip(cab, [c.value for c in ws[2]]))
        self.assertEqual(linha["Descrição"], '\'=HYPERLINK("http://mal")')
        self.assertEqual(linha["Responsável"], "'+Maria")
        self.assertEqual(linha["Comprovante"], "'@comando")
        for coluna in ("Descrição", "Responsável", "Comprovante"):
            celula = ws.cell(row=2, column=cab.index(coluna) + 1)
            self.assertEqual(celula.data_type, "s")

    def test_nome_arquivo_backup(self) -> None:
        from datetime import datetime

        self.assertEqual(
            backup.nome_arquivo_backup(datetime(2026, 12, 29, 14, 5, 9)),
            "backup_coroinhas_20261229_140509.xlsx",
        )


if __name__ == "__main__":
    unittest.main()
