# -*- coding: utf-8 -*-
"""Testes da importação em massa de coroinhas por planilha Excel/CSV."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

from openpyxl import Workbook, load_workbook

import database
import importacao_coroinhas as imp


def _xlsx(linhas: list[list[object]]) -> bytes:
    workbook = Workbook()
    planilha = workbook.active
    for linha in linhas:
        planilha.append(linha)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


class TestNormalizacaoDataIngresso(unittest.TestCase):
    def test_aceita_data_completa_ano_e_rejeita_invalida(self) -> None:
        hoje = date(2026, 12, 30)
        self.assertEqual(
            imp._normalizar_data_ingresso("10/03/2021", hoje),
            ("2021-03-10", None),
        )
        self.assertEqual(
            imp._normalizar_data_ingresso("2020", hoje),
            ("2020-01-01", None),
        )
        self.assertEqual(imp._normalizar_data_ingresso("", hoje), (None, None))
        self.assertIsNotNone(imp._normalizar_data_ingresso("31/02/2020", hoje)[1])
        self.assertIsNotNone(imp._normalizar_data_ingresso("2030", hoje)[1])


class TestPlanilhaModelo(unittest.TestCase):
    def test_colunas_exatas_e_arquivo_valido(self) -> None:
        self.assertEqual(
            imp.COLUNAS_MODELO,
            (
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
            ),
        )
        dados = imp.gerar_modelo_xlsx()
        self.assertTrue(dados.startswith(b"PK"))
        workbook = load_workbook(io.BytesIO(dados))
        self.assertEqual(workbook.sheetnames[0], "Coroinhas")
        planilha = workbook["Coroinhas"]
        self.assertEqual(
            [celula.value for celula in planilha[1]], list(imp.COLUNAS_MODELO)
        )
        self.assertEqual(planilha.max_row, 1)
        self.assertIn("Instruções", workbook.sheetnames)
        # Ler o próprio modelo não deve falhar nem inventar linhas.
        self.assertEqual(imp.ler_planilha(dados, "modelo.xlsx"), [])


class TestLeituraPlanilha(unittest.TestCase):
    def test_le_xlsx_com_cabecalhos_e_linhas(self) -> None:
        dados = _xlsx(
            [
                list(imp.COLUNAS_MODELO),
                [
                    "Ana Clara", date(2012, 3, 10), "Pai", "Mãe",
                    "(11) 99999-1111", "Experiente", "Apenas Domingos", "M",
                    date(2021, 5, 10),
                ],
                [None, None, None, None, None, None, None, None, None],
            ]
        )
        linhas = imp.ler_planilha(dados, "coroinhas.XLSX")
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0]["_linha"], 2)
        self.assertEqual(linhas[0]["nome"], "Ana Clara")
        self.assertEqual(linhas[0]["data_nascimento"].date(), date(2012, 3, 10))
        self.assertEqual(linhas[0]["nivel_experiencia"], "Experiente")
        self.assertEqual(linhas[0]["tamanho_tunica"], "M")
        self.assertEqual(linhas[0]["data_ingresso"].date(), date(2021, 5, 10))

    def test_aceita_cabecalhos_com_acentos_espacos_e_colunas_extras(self) -> None:
        dados = _xlsx(
            [
                [
                    "Nome Completo", "Data de Nascimento", "Nome do Pai",
                    "Nome da Mãe", "Telefone/WhatsApp dos Pais",
                    "Nível de Experiência", "Disponibilidade de Dias",
                    "Tamanho da Túnica", "Coluna extra",
                ],
                [
                    "José", "05/04/2011", "", "", "41999990000",
                    "Iniciante", "Apenas Sábados", "GG", "ignorar",
                ],
            ]
        )
        linhas = imp.ler_planilha(dados, "lista.xlsx")
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0]["nome"], "José")
        self.assertEqual(linhas[0]["nivel_experiencia"], "Iniciante")
        self.assertEqual(linhas[0]["restricoes_dias"], "Apenas Sábados")
        self.assertEqual(linhas[0]["tamanho_tunica"], "GG")

    def test_le_csv_com_ponto_e_virgula_e_utf8(self) -> None:
        conteudo = (
            "nome;data_nascimento;nome_pai;nome_mae;telefone_pais;"
            "nivel_experiencia;restricoes_dias;tamanho_tunica\n"
            "Ana Clara;10/03/2012;Pai da Ana;Mãe da Ana;(11) 99999-1111;"
            "Experiente;Apenas Domingos;M\n"
            ";;;;;;;;\n"
            "João;2011-07-22;;;;Iniciante;;\n"
        ).encode("utf-8-sig")
        linhas = imp.ler_planilha(conteudo, "coroinhas.csv")
        self.assertEqual([l["nome"] for l in linhas], ["Ana Clara", "João"])
        self.assertEqual(linhas[0]["data_nascimento"], "10/03/2012")
        self.assertEqual(linhas[0]["nome_mae"], "Mãe da Ana")
        self.assertEqual(linhas[1]["data_nascimento"], "2011-07-22")

    def test_le_csv_com_virgula_e_latin1(self) -> None:
        conteudo = (
            "nome,data_nascimento,telefone_pais\n"
            "José da Silva,05/04/2011,(11) 98888-7777\n"
        ).encode("latin-1")
        linhas = imp.ler_planilha(conteudo, "lista.csv")
        self.assertEqual(len(linhas), 1)
        self.assertEqual(linhas[0]["nome"], "José da Silva")
        self.assertEqual(linhas[0]["telefone_pais"], "(11) 98888-7777")

    def test_erros_de_arquivo(self) -> None:
        with self.assertRaises(ValueError):
            imp.ler_planilha(b"", "vazio.xlsx")
        with self.assertRaises(ValueError):
            imp.ler_planilha(b"abc", "lista.txt")
        with self.assertRaises(ValueError):
            imp.ler_planilha(b"nao e xlsx", "lista.xlsx")
        with self.assertRaises(ValueError):
            imp.ler_planilha(_xlsx([["data_nascimento"], ["10/03/2012"]]), "a.xlsx")
        with self.assertRaises(ValueError):
            imp.ler_planilha(_xlsx([]), "vazia.xlsx")
        with self.assertRaises(ValueError):
            imp.ler_planilha(b"   ", "vazio.csv")


class TestPrepararImportacao(unittest.TestCase):
    def test_prepara_e_ignora_vazios_existentes_e_duplicados(self) -> None:
        linhas = [
            {
                "_linha": 2, "nome": " Ana  Clara ", "data_nascimento": date(2012, 3, 10),
                "nome_pai": "Pai", "nome_mae": "Mãe", "telefone_pais": "11999991111",
                "nivel_experiencia": "experiente", "restricoes_dias": "Domingos",
                "tamanho_tunica": "m", "data_ingresso": "10/03/2021",
            },
            {"_linha": 3, "nome": "   ", "data_nascimento": "10/03/2012"},
            {"_linha": 4, "nome": "bruno  souza", "data_nascimento": "2011-07-22"},
            {
                "_linha": 5, "nome": "ANA CLARA", "data_nascimento": "11/03/2012",
                "nivel_experiencia": "Iniciante",
            },
            {
                "_linha": 6, "nome": "José", "data_nascimento": "05/04/2011",
                "nivel_experiencia": "", "restricoes_dias": "Todos os dias",
                "tamanho_tunica": "",
            },
            {
                "_linha": 7, "nome": "Jose", "data_nascimento": "2011-04-05",
            },
            {
                "_linha": 8, "nome": "Data Ruim", "data_nascimento": "31/02/2012",
            },
            {
                "_linha": 9, "nome": "Nível Ruim", "nivel_experiencia": "Avançado",
            },
            {
                "_linha": 10, "nome": "Tamanho Ruim", "tamanho_tunica": "XG",
            },
            {
                "_linha": 11, "nome": "Futuro", "data_nascimento": "01/01/2030",
            },
            {
                "_linha": 12, "nome": "Ingresso Ruim", "data_ingresso": "31/02/2020",
            },
            {
                "_linha": 13, "nome": "Ingresso Futuro", "data_ingresso": "01/01/2030",
            },
            {
                "_linha": 14, "nome": "Coordenação", "cargo": "Coordenador(a)",
            },
            {
                "_linha": 15, "nome": "Cargo Ruim", "cargo": "Tesoureiro",
            },
            {
                "_linha": 16, "nome": "Cerimonial", "cargo": "Cerimoniário(a)",
            },
        ]
        resultado = imp.preparar_importacao(
            linhas,
            nomes_existentes=["Bruno Souza", "Carla"],
            hoje=date(2026, 12, 29),
        )
        prontos = resultado["prontos"]
        self.assertEqual(
            [p["nome"] for p in prontos],
            ["Ana Clara", "José", "Coordenação", "Cerimonial"],
        )
        self.assertEqual(prontos[2]["cargo"], "Coordenador(a)")
        self.assertEqual(prontos[3]["cargo"], "Cerimoniário(a)")
        self.assertEqual(prontos[0]["data_nascimento"], "2012-03-10")
        self.assertEqual(prontos[0]["nivel_experiencia"], "Experiente")
        self.assertEqual(prontos[0]["restricoes_dias"], "Apenas Domingos")
        self.assertEqual(prontos[0]["tamanho_tunica"], "M")
        self.assertEqual(prontos[0]["data_ingresso"], "2021-03-10")
        self.assertEqual(prontos[0]["cargo"], "Coroinha")
        self.assertEqual(prontos[1]["data_nascimento"], "2011-04-05")
        self.assertEqual(prontos[1]["nivel_experiencia"], "Intermediário")
        self.assertIsNone(prontos[1]["restricoes_dias"])
        self.assertEqual(prontos[1]["tamanho_tunica"], "Não informada")
        self.assertEqual(prontos[1]["cargo"], "Coroinha")

        motivos = {
            (linha["linha"], linha["nome"]): linha["motivo"]
            for linha in resultado["ignorados"]
        }
        self.assertEqual(motivos[(3, "")], "Nome vazio")
        self.assertEqual(motivos[(4, "bruno souza")], "Já cadastrado")
        self.assertEqual(motivos[(5, "ANA CLARA")], "Duplicado na planilha")
        self.assertIn("Data de nascimento inválida", motivos[(8, "Data Ruim")])
        self.assertIn("Nível de experiência inválido", motivos[(9, "Nível Ruim")])
        self.assertIn("Tamanho da túnica inválido", motivos[(10, "Tamanho Ruim")])
        self.assertIn("intervalo permitido", motivos[(11, "Futuro")])
        self.assertIn("Data de ingresso inválida", motivos[(12, "Ingresso Ruim")])
        self.assertIn(
            "intervalo permitido", motivos[(13, "Ingresso Futuro")]
        )
        self.assertIn("Função/cargo inválido", motivos[(15, "Cargo Ruim")])
        self.assertEqual(len(resultado["linhas"]), 15)

    def test_integra_leitura_e_preparacao_com_planilha(self) -> None:
        dados = _xlsx(
            [
                list(imp.COLUNAS_MODELO),
                ["Ana Clara", datetime(2012, 3, 10), "Pai", "Mãe", "11999991111",
                 "Experiente", "Apenas Domingos", "M"],
                ["", "2011-01-01", "", "", "", "", "", ""],
                ["Bruno", "2011-07-22", "", "", "", "", "", ""],
                ["Maria", "2010-05-05", "", "", "", "", "Todos os dias", "P"],
                ["Ana Clara", "2012-03-10", "", "", "", "", "", ""],
            ]
        )
        linhas = imp.ler_planilha(dados, "importar.xlsx")
        preparo = imp.preparar_importacao(
            linhas, nomes_existentes=["Bruno"], hoje=date(2026, 12, 29)
        )
        self.assertEqual([p["nome"] for p in preparo["prontos"]], ["Ana Clara", "Maria"])
        self.assertEqual(
            [i["motivo"] for i in preparo["ignorados"]],
            ["Nome vazio", "Já cadastrado", "Duplicado na planilha"],
        )


class TestImportarCoroinhas(unittest.TestCase):
    def test_importa_com_avatar_e_captura_erros(self) -> None:
        recebidos: list[dict[str, object]] = []

        def adicionar(**kwargs: object) -> int:
            if kwargs["nome"] == "Erro":
                raise ValueError("falha simulada")
            recebidos.append(kwargs)
            return len(recebidos) + 9

        def criar_avatar(nome: str) -> str | None:
            if nome == "Bia":
                raise RuntimeError("storage indisponível")
            return f"fotos_coroinhas/avatar_{nome}.png"

        prontos = [
            {
                "nome": "Ana Clara", "data_nascimento": "2012-03-10",
                "nome_pai": "Pai", "nome_mae": "Mãe",
                "telefone_pais": "11999991111", "nivel_experiencia": "Experiente",
                "restricoes_dias": "Apenas Domingos", "tamanho_tunica": "M",
                "data_ingresso": "2021-05-10", "cargo": "Coordenador(a)",
            },
            {
                "nome": "Bia", "data_nascimento": "", "nome_pai": "",
                "nome_mae": "", "telefone_pais": "", "nivel_experiencia": "",
                "restricoes_dias": None, "tamanho_tunica": "",
            },
            {"nome": "Erro", "data_nascimento": "", "nivel_experiencia": "",
             "tamanho_tunica": ""},
        ]
        resultado = imp.importar_coroinhas(prontos, adicionar, criar_avatar)

        self.assertEqual(
            resultado["criados"],
            [
                {"id": 10, "nome": "Ana Clara"},
                {"id": 11, "nome": "Bia"},
            ],
        )
        self.assertEqual(resultado["erros"], ["Erro: falha simulada"])
        self.assertEqual(recebidos[0]["foto_path"], "fotos_coroinhas/avatar_Ana Clara.png")
        self.assertEqual(recebidos[0]["tamanho_tunica"], "M")
        self.assertEqual(recebidos[0]["restricoes_dias"], "Apenas Domingos")
        self.assertEqual(recebidos[0]["data_ingresso"], "2021-05-10")
        self.assertEqual(recebidos[0]["cargo"], "Coordenador(a)")
        self.assertEqual(recebidos[1]["cargo"], "Coroinha")
        self.assertIsNone(recebidos[1]["data_ingresso"])
        self.assertIsNone(recebidos[1]["foto_path"])
        self.assertIsNone(recebidos[1]["data_nascimento"])
        self.assertIsNone(recebidos[1]["nome_pai"])
        self.assertIsNone(recebidos[1]["restricoes_dias"])
        self.assertEqual(recebidos[1]["nivel_experiencia"], "Intermediário")
        self.assertEqual(recebidos[1]["tamanho_tunica"], "Não informada")

    def test_cadastra_no_sqlite_com_todos_os_campos(self) -> None:
        patch = mock.patch.object(database, "_ler_segredo", return_value=None)
        patch.start()
        self.addCleanup(patch.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env_anterior = os.environ.get("PASTORAL_DB_PATH")
        os.environ["PASTORAL_DB_PATH"] = str(Path(tmp.name) / "importacao.db")
        self.addCleanup(
            lambda: os.environ.pop("PASTORAL_DB_PATH", None)
            if env_anterior is None
            else os.environ.__setitem__("PASTORAL_DB_PATH", env_anterior)
        )
        database.init_db()

        prontos = [
            {
                "nome": "Ana Clara", "data_nascimento": "2012-03-10",
                "nome_pai": "Pai", "nome_mae": "Mãe",
                "telefone_pais": "(11) 99999-1111",
                "nivel_experiencia": "Experiente",
                "restricoes_dias": "Apenas Domingos",
                "tamanho_tunica": "M",
                "data_ingresso": "2021-05-10",
                "cargo": "Coordenador(a) Geral",
            },
            {
                "nome": "João", "data_nascimento": None, "nome_pai": "",
                "nome_mae": "", "telefone_pais": "",
                "nivel_experiencia": "Intermediário",
                "restricoes_dias": None, "tamanho_tunica": "Não informada",
            },
        ]
        resultado = imp.importar_coroinhas(
            prontos,
            database.adicionar_coroinha,
            lambda nome: f"fotos_coroinhas/avatar_{nome}.png",
        )
        self.assertEqual(len(resultado["criados"]), 2)
        self.assertEqual(resultado["erros"], [])
        lista = {c["nome"]: c for c in database.listar_coroinhas()}
        ana = lista["Ana Clara"]
        self.assertEqual(ana["data_nascimento"], "2012-03-10")
        self.assertEqual(ana["nome_pai"], "Pai")
        self.assertEqual(ana["nome_mae"], "Mãe")
        self.assertEqual(ana["telefone_pais"], "(11) 99999-1111")
        self.assertEqual(ana["nivel_experiencia"], "Experiente")
        self.assertEqual(ana["restricoes_dias"], "Apenas Domingos")
        self.assertEqual(ana["tamanho_tunica"], "M")
        self.assertEqual(ana["data_ingresso"], "2021-05-10")
        self.assertEqual(ana["cargo"], "Coordenador(a) Geral")
        self.assertEqual(ana["foto_path"], "fotos_coroinhas/avatar_Ana Clara.png")
        self.assertEqual(ana["ativo"], 1)
        self.assertEqual(lista["João"]["tamanho_tunica"], "Não informada")
        self.assertEqual(lista["João"]["nivel_experiencia"], "Intermediário")
        self.assertEqual(lista["João"]["cargo"], "Coroinha")
        self.assertIsNone(lista["João"]["data_ingresso"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
