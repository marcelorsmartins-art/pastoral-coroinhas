"""Testes da camada de banco de dados (executar: python -m unittest -v test_database).

Cada teste usa um banco temporário próprio via PASTORAL_DB_PATH, sem tocar
no arquivo pastoral.db do projeto.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

import database


class BaseBancoTest(unittest.TestCase):
    def setUp(self) -> None:
        # Estes testes cobrem o modo SQLite: ignora um eventual secrets.toml
        # local (que aponta para o Supabase) durante a execução dos testes.
        self._patch_segredo = mock.patch.object(database, "_ler_segredo", return_value=None)
        self._patch_segredo.start()
        self.addCleanup(self._patch_segredo.stop)
        self._tmp = tempfile.TemporaryDirectory()
        self._env_anterior = os.environ.get("PASTORAL_DB_PATH")
        self.db_path = Path(self._tmp.name) / "teste.db"
        os.environ["PASTORAL_DB_PATH"] = str(self.db_path)
        database.init_db()

    def tearDown(self) -> None:
        if self._env_anterior is None:
            os.environ.pop("PASTORAL_DB_PATH", None)
        else:
            os.environ["PASTORAL_DB_PATH"] = self._env_anterior
        self._tmp.cleanup()

    def _cadastrar_coroinhas(self) -> dict[str, int]:
        ids = {
            "Ana": database.adicionar_coroinha("Ana", date(2012, 3, 10)),
            "Bruno": database.adicionar_coroinha("Bruno", "2011-07-22"),
            "Carla": database.adicionar_coroinha("Carla"),
            "Diego": database.adicionar_coroinha("Diego"),
        }
        return ids


class TestInicializacao(BaseBancoTest):
    def test_cria_tabelas_e_colunas(self) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            self.assertTrue(
                {
                    "coroinhas", "escalas", "participacoes", "caixa_pastoral",
                    "reunioes", "presencas_reunioes",
                }
                <= tabelas
            )

            colunas_coroinhas = [l[1] for l in conn.execute("PRAGMA table_info(coroinhas)")]
            self.assertEqual(
                colunas_coroinhas,
                [
                    "id", "nome", "data_nascimento", "data_ingresso",
                    "nome_pai", "nome_mae", "telefone_pais", "foto_path",
                    "ativo", "nivel_experiencia", "restricoes_dias",
                    "indisponivel_ate", "pontos_quiz", "tamanho_tunica",
                    "tamanho_sobrepeliz", "cargo",
                ],
            )
            colunas_caixa = [
                l[1] for l in conn.execute("PRAGMA table_info(caixa_pastoral)")
            ]
            self.assertEqual(
                colunas_caixa,
                [
                    "id", "data_movimento", "tipo", "descricao", "valor",
                    "responsavel", "categoria", "forma_pagamento",
                    "comprovante", "campanha_id", "criado_em",
                    "atualizado_em",
                ],
            )
            colunas_reunioes = [
                l[1] for l in conn.execute("PRAGMA table_info(reunioes)")
            ]
            self.assertEqual(
                colunas_reunioes,
                ["id", "data_reuniao", "tema", "observacoes"],
            )
            colunas_presencas_reunioes = [
                l[1] for l in conn.execute("PRAGMA table_info(presencas_reunioes)")
            ]
            self.assertEqual(
                colunas_presencas_reunioes,
                ["id", "reuniao_id", "coroinha_id", "presente"],
            )
            info_presente = [
                l for l in conn.execute("PRAGMA table_info(presencas_reunioes)")
                if l[1] == "presente"
            ][0]
            self.assertEqual(str(info_presente[4]).strip("'"), "1")
            colunas_escalas = [l[1] for l in conn.execute("PRAGMA table_info(escalas)")]
            self.assertEqual(
                colunas_escalas,
                [
                    "id", "data_missa", "dia_semana", "capela", "responsaveis",
                    "funcoes_json", "criado_em", "chamada_realizada",
                    "horario", "observacoes", "tipo_celebracao",
                ],
            )
            colunas_participacoes = [
                l[1] for l in conn.execute("PRAGMA table_info(participacoes)")
            ]
            self.assertEqual(
                colunas_participacoes,
                [
                    "id", "escala_id", "coroinha_id", "funcao", "status",
                    "substituto_de_id", "substituto_de_nome",
                ],
            )

            # ativo tem DEFAULT 1
            info_ativo = [l for l in conn.execute("PRAGMA table_info(coroinhas)") if l[1] == "ativo"][0]
            self.assertEqual(info_ativo[4], "1")
            # nivel_experiencia tem DEFAULT 'Intermediário'
            info_nivel = [
                l for l in conn.execute("PRAGMA table_info(coroinhas)")
                if l[1] == "nivel_experiencia"
            ][0]
            self.assertEqual(str(info_nivel[4]).strip("'"), "Intermediário")
            self.assertEqual(info_nivel[3], 0)  # coluna opcional (aceita NULL)
            # pontos_quiz tem DEFAULT 0
            info_quiz = [
                l for l in conn.execute("PRAGMA table_info(coroinhas)")
                if l[1] == "pontos_quiz"
            ][0]
            self.assertEqual(str(info_quiz[4]).strip("'"), "0")
            # tamanho_tunica tem DEFAULT 'Não informada'
            info_veste = [
                l for l in conn.execute("PRAGMA table_info(coroinhas)")
                if l[1] == "tamanho_tunica"
            ][0]
            self.assertEqual(str(info_veste[4]).strip("'"), "Não informada")
        finally:
            conn.close()

    def test_init_db_idempotente(self) -> None:
        database.init_db()
        database.init_db()
        ids = self._cadastrar_coroinhas()
        self.assertEqual(len(ids), 4)

    def test_init_db_migra_banco_sqlite_antigo_sem_apagar_dados(self) -> None:
        # Cria um banco no esquema antigo (sem as colunas da migração v2).
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executescript(
                """
                DROP TABLE IF EXISTS participacoes;
                DROP TABLE IF EXISTS escalas;
                DROP TABLE IF EXISTS coroinhas;
                CREATE TABLE coroinhas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL,
                    data_nascimento TEXT,
                    nome_pai TEXT,
                    nome_mae TEXT,
                    telefone_pais TEXT,
                    foto_path TEXT,
                    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1))
                );
                INSERT INTO coroinhas (nome, telefone_pais) VALUES ('Luiza', '41999990000');
                """
            )
            conn.commit()
        finally:
            conn.close()

        database.init_db()

        conn = sqlite3.connect(self.db_path)
        try:
            colunas = [l[1] for l in conn.execute("PRAGMA table_info(coroinhas)")]
        finally:
            conn.close()
        self.assertIn("nivel_experiencia", colunas)
        self.assertIn("restricoes_dias", colunas)
        self.assertIn("indisponivel_ate", colunas)
        self.assertIn("pontos_quiz", colunas)
        self.assertIn("tamanho_tunica", colunas)
        self.assertIn("data_ingresso", colunas)
        self.assertIn("cargo", colunas)
        conn = sqlite3.connect(self.db_path)
        try:
            tabelas = {
                linha[0]
                for linha in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        finally:
            conn.close()
        self.assertIn("caixa_pastoral", tabelas)
        lista = database.listar_coroinhas()
        self.assertEqual(len(lista), 1)
        self.assertEqual(lista[0]["nome"], "Luiza")
        self.assertEqual(lista[0]["telefone_pais"], "41999990000")
        self.assertEqual(lista[0]["nivel_experiencia"], "Intermediário")
        self.assertIsNone(lista[0]["restricoes_dias"])
        self.assertIsNone(lista[0]["indisponivel_ate"])
        self.assertEqual(lista[0]["pontos_quiz"], 0)
        self.assertEqual(lista[0]["tamanho_tunica"], "Não informada")
        self.assertIsNone(lista[0]["data_ingresso"])
        self.assertEqual(lista[0]["cargo"], "Coroinha")


class TestCoroinhas(BaseBancoTest):
    def test_adicionar_e_listar(self) -> None:
        cid = database.adicionar_coroinha(
            "  Ana Clara  ",
            data_nascimento=date(2012, 3, 10),
            nome_pai="José",
            nome_mae="Maria",
            telefone_pais="(99) 99999-0000",
            foto_path="fotos_coroinhas/ana.jpg",
        )
        self.assertIsInstance(cid, int)

        lista = database.listar_coroinhas()
        self.assertEqual(len(lista), 1)
        ana = lista[0]
        self.assertEqual(ana["id"], cid)
        self.assertEqual(ana["nome"], "Ana Clara")
        self.assertEqual(ana["data_nascimento"], "2012-03-10")
        self.assertEqual(ana["nome_pai"], "José")
        self.assertEqual(ana["nome_mae"], "Maria")
        self.assertEqual(ana["telefone_pais"], "(99) 99999-0000")
        self.assertEqual(ana["foto_path"], "fotos_coroinhas/ana.jpg")
        self.assertEqual(ana["ativo"], 1)
        self.assertEqual(ana["nivel_experiencia"], "Intermediário")
        self.assertIsNone(ana["restricoes_dias"])
        self.assertIsNone(ana["indisponivel_ate"])

    def test_novos_campos_adicionar_listar_e_atualizar(self) -> None:
        cid = database.adicionar_coroinha(
            "Pedro Henrique",
            nivel_experiencia="experiente",
            restricoes_dias="Apenas Domingos",
            indisponivel_ate=date(2026, 12, 31),
        )
        pedro = database.listar_coroinhas()[0]
        self.assertEqual(pedro["nivel_experiencia"], "Experiente")
        self.assertEqual(pedro["restricoes_dias"], "Apenas Domingos")
        self.assertEqual(pedro["indisponivel_ate"], "2026-12-31")

        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nivel_experiencia="Iniciante",
                restricoes_dias="Apenas Sábados",
                indisponivel_ate="2027-01-15",
            )
        )
        pedro = database.listar_coroinhas()[0]
        self.assertEqual(pedro["nivel_experiencia"], "Iniciante")
        self.assertEqual(pedro["restricoes_dias"], "Apenas Sábados")
        self.assertEqual(pedro["indisponivel_ate"], "2027-01-15")

        # Vazio/None limpa restrições e indisponibilidade; nível volta ao padrão.
        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nivel_experiencia="",
                restricoes_dias="",
                indisponivel_ate=None,
            )
        )
        pedro = database.listar_coroinhas()[0]
        self.assertEqual(pedro["nivel_experiencia"], "Intermediário")
        self.assertIsNone(pedro["restricoes_dias"])
        self.assertIsNone(pedro["indisponivel_ate"])

        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Zeca", nivel_experiencia="Mestre")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, nivel_experiencia="Mestre")

    def test_cargo_padrao_coordenadores_e_helpers(self) -> None:
        padrao = database.adicionar_coroinha("Ana")
        cerimoniario = database.adicionar_coroinha(
            "Clara", cargo="cerimoniaria"
        )
        coord = database.adicionar_coroinha("Maria", cargo="coordenadora")
        geral = database.adicionar_coroinha("João", cargo="Coordenador Geral")
        itens = {c["id"]: c for c in database.listar_coroinhas()}
        self.assertEqual(itens[padrao]["cargo"], "Coroinha")
        self.assertEqual(itens[cerimoniario]["cargo"], "Cerimoniário(a)")
        self.assertEqual(itens[coord]["cargo"], "Coordenador(a)")
        self.assertEqual(itens[geral]["cargo"], "Coordenador(a) Geral")

        self.assertFalse(database.eh_cerimoniario(itens[padrao]))
        self.assertTrue(database.eh_cerimoniario(itens[cerimoniario]))
        self.assertFalse(database.eh_cerimoniario(itens[coord]))
        self.assertFalse(database.eh_coordenador(itens[padrao]))
        self.assertFalse(database.eh_coordenador(itens[cerimoniario]))
        self.assertTrue(database.eh_coordenador(itens[coord]))
        self.assertTrue(database.eh_coordenador(itens[geral]))
        self.assertFalse(database.eh_coordenador_geral(itens[coord]))
        self.assertTrue(database.eh_coordenador_geral(itens[geral]))
        self.assertFalse(database.eh_coordenador_geral(itens[padrao]))

        self.assertTrue(database.atualizar_coroinha(padrao, cargo="Coordenador(a) Geral"))
        self.assertEqual(
            next(c for c in database.listar_coroinhas() if c["id"] == padrao)["cargo"],
            "Coordenador(a) Geral",
        )
        # Vazio volta ao padrão 'Coroinha'.
        self.assertTrue(database.atualizar_coroinha(coord, cargo=""))
        self.assertEqual(
            next(c for c in database.listar_coroinhas() if c["id"] == coord)["cargo"],
            "Coroinha",
        )
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Zeca", cargo="Tesoureiro")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(geral, cargo="Tesoureiro")

    def test_ordem_alfabetica_e_filtro_ativos(self) -> None:
        ids = self._cadastrar_coroinhas()
        nomes = [c["nome"] for c in database.listar_coroinhas()]
        self.assertEqual(nomes, ["Ana", "Bruno", "Carla", "Diego"])

        self.assertTrue(database.atualizar_status_coroinha(ids["Bruno"], 0))
        self.assertEqual(
            [c["nome"] for c in database.listar_coroinhas(somente_ativos=True)],
            ["Ana", "Carla", "Diego"],
        )
        self.assertEqual(len(database.listar_coroinhas()), 4)

        bruno = [c for c in database.listar_coroinhas() if c["id"] == ids["Bruno"]][0]
        self.assertEqual(bruno["ativo"], 0)

        self.assertTrue(database.atualizar_status_coroinha(ids["Bruno"], True))
        bruno = [c for c in database.listar_coroinhas() if c["id"] == ids["Bruno"]][0]
        self.assertEqual(bruno["ativo"], 1)

    def test_atualizar_status_inexistente_retorna_false(self) -> None:
        self.assertFalse(database.atualizar_status_coroinha(9999, 0))

    def test_atualizar_coroinha_campos_parciais_e_limpar(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana Clara",
            data_nascimento=date(2012, 3, 10),
            nome_pai="José",
            nome_mae="Maria",
            telefone_pais="(99) 99999-0000",
            foto_path="fotos_coroinhas/ana.jpg",
        )
        # Só o telefone muda; os demais campos continuam iguais.
        self.assertTrue(database.atualizar_coroinha(cid, telefone_pais="(11) 98888-7777"))
        ana = database.listar_coroinhas()[0]
        self.assertEqual(ana["telefone_pais"], "(11) 98888-7777")
        self.assertEqual(ana["nome"], "Ana Clara")
        self.assertEqual(ana["data_nascimento"], "2012-03-10")
        self.assertEqual(ana["nome_pai"], "José")
        self.assertEqual(ana["nome_mae"], "Maria")
        self.assertEqual(ana["foto_path"], "fotos_coroinhas/ana.jpg")

        # Vários campos de uma vez; None/"" limpam o campo.
        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nome="  Ana Clara Souza ",
                data_nascimento=date(2013, 5, 1),
                nome_pai="",
                nome_mae=None,
                telefone_pais="(11) 91234-5678",
                foto_path=None,
            )
        )
        ana = database.listar_coroinhas()[0]
        self.assertEqual(ana["nome"], "Ana Clara Souza")
        self.assertEqual(ana["data_nascimento"], "2013-05-01")
        self.assertIsNone(ana["nome_pai"])
        self.assertIsNone(ana["nome_mae"])
        self.assertEqual(ana["telefone_pais"], "(11) 91234-5678")
        self.assertIsNone(ana["foto_path"])

        # data_nascimento=None limpa a data; status ativo não é alterado.
        self.assertTrue(database.atualizar_coroinha(cid, data_nascimento=None))
        self.assertIsNone(database.listar_coroinhas()[0]["data_nascimento"])
        self.assertEqual(database.listar_coroinhas()[0]["ativo"], 1)

        self.assertFalse(database.atualizar_coroinha(9999, telefone_pais="(11) 90000-0000"))
        self.assertFalse(database.atualizar_coroinha(cid))  # nenhum campo informado
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, nome="   ")

    def test_data_ingresso_adicionar_listar_atualizar_e_limpar(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana Clara", data_ingresso=date(2021, 5, 10)
        )
        ana = database.listar_coroinhas()[0]
        self.assertEqual(ana["data_ingresso"], "2021-05-10")

        self.assertTrue(
            database.atualizar_coroinha(cid, data_ingresso="15/03/2022")
        )
        ana = database.listar_coroinhas()[0]
        self.assertEqual(ana["data_ingresso"], "2022-03-15")

        self.assertTrue(database.atualizar_coroinha(cid, data_ingresso="2021"))
        self.assertEqual(database.listar_coroinhas()[0]["data_ingresso"], "2021-01-01")

        self.assertTrue(database.atualizar_coroinha(cid, data_ingresso=None))
        self.assertIsNone(database.listar_coroinhas()[0]["data_ingresso"])

        # Campo opcional: vazio/inválido não quebra o cadastro vazio.
        outro = database.adicionar_coroinha("Bia", data_ingresso="")
        self.assertIsNone(
            next(c for c in database.listar_coroinhas() if c["id"] == outro)[
                "data_ingresso"
            ]
        )
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Caio", data_ingresso="data errada")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, data_ingresso="31/02/2020")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, data_ingresso="2021-13-01")
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Duda", data_ingresso="2030")

    def test_nome_obrigatorio(self) -> None:
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("   ")

    def test_adicionar_inativo(self) -> None:
        cid = database.adicionar_coroinha("Novo", ativo=0)
        self.assertEqual(
            [c for c in database.listar_coroinhas() if c["id"] == cid][0]["ativo"], 0
        )


class TestCadastroMelhorias(BaseBancoTest):
    def test_normalizar_telefone_formatos(self) -> None:
        self.assertEqual(
            database._normalizar_telefone("11999991111"), "(11) 99999-1111"
        )
        self.assertEqual(
            database._normalizar_telefone("(11) 9999-1111"), "(11) 9999-1111"
        )
        self.assertEqual(
            database._normalizar_telefone("+55 (11) 98888-7777"),
            "(11) 98888-7777",
        )
        self.assertIsNone(database._normalizar_telefone(None))
        self.assertIsNone(database._normalizar_telefone("   "))
        for invalido in ("123", "11 99999", "telefone", "123456789012345"):
            with self.assertRaises(ValueError):
                database._normalizar_telefone(invalido)

    def test_adicionar_e_atualizar_padronizam_telefone(self) -> None:
        cid = database.adicionar_coroinha("Ana Clara", telefone_pais="11988887777")
        coroinha = database.listar_coroinhas()[0]
        self.assertEqual(coroinha["telefone_pais"], "(11) 98888-7777")
        self.assertTrue(
            database.atualizar_coroinha(cid, telefone_pais="(21) 3333-4444")
        )
        coroinha = database.listar_coroinhas()[0]
        self.assertEqual(coroinha["telefone_pais"], "(21) 3333-4444")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, telefone_pais="123")
        self.assertEqual(
            database.listar_coroinhas()[0]["telefone_pais"], "(21) 3333-4444"
        )
        self.assertTrue(database.atualizar_coroinha(cid, telefone_pais=""))
        self.assertIsNone(database.listar_coroinhas()[0]["telefone_pais"])

    def test_nome_duplicado_normalizado_bloqueia(self) -> None:
        ana_id = database.adicionar_coroinha("Ana Clara")
        bruno_id = database.adicionar_coroinha("Bruno Souza")
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("  ana   CLARA ")
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Ána Clára")
        # Nome diferente pode ser cadastrado normalmente.
        database.adicionar_coroinha("Ana")
        self.assertEqual(len(database.listar_coroinhas()), 3)
        # Atualizar para o nome de outro coroinha também é bloqueado.
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(bruno_id, nome="ANA CLARA")
        self.assertEqual(
            next(
                c["nome"]
                for c in database.listar_coroinhas()
                if c["id"] == bruno_id
            ),
            "Bruno Souza",
        )
        # Atualizar o próprio cadastro mantendo o mesmo nome é permitido.
        self.assertTrue(
            database.atualizar_coroinha(ana_id, nome="Ana Clara", nome_mae="Mãe")
        )
        self.assertTrue(
            database.atualizar_coroinha(ana_id, nome="Ana Clara Souza")
        )

    def test_excluir_coroinha_sem_historico(self) -> None:
        cid = database.adicionar_coroinha("Sem Historico")
        self.assertTrue(database.excluir_coroinha(cid))
        self.assertEqual(database.listar_coroinhas(), [])
        self.assertFalse(database.excluir_coroinha(cid))

    def test_editar_cadastro_legado_sem_travar(self) -> None:
        cid = database.adicionar_coroinha(
            "Ana Clara", telefone_pais="(11) 99999-1111"
        )
        with database._conectar() as conn:
            conn.execute(
                "UPDATE coroinhas SET telefone_pais = ? WHERE id = ?",
                ("99999-8888", cid),
            )
        self.assertTrue(
            database.atualizar_coroinha(
                cid,
                nome="Ana Clara",
                telefone_pais="99999-8888",
                tamanho_tunica="M",
            )
        )
        atual = database.listar_coroinhas()[0]
        self.assertEqual(atual["telefone_pais"], "99999-8888")
        self.assertEqual(atual["tamanho_tunica"], "M")
        with self.assertRaises(ValueError):
            database.atualizar_coroinha(cid, telefone_pais="123")
        # Duplicidade legada: editar mantendo o próprio nome funciona mesmo
        # havendo outro registro com o mesmo nome normalizado.
        with database._conectar() as conn:
            conn.execute(
                "INSERT INTO coroinhas (nome, ativo) VALUES (?, 1)",
                ("ana clara",),
            )
        self.assertTrue(
            database.atualizar_coroinha(
                cid, nome="Ana Clara", cargo="Cerimoniário(a)"
            )
        )
        atual = next(
            c for c in database.listar_coroinhas() if c["id"] == cid
        )
        self.assertEqual(atual["cargo"], "Cerimoniário(a)")

    def test_excluir_coroinha_com_historico_bloqueia(self) -> None:
        cid = database.adicionar_coroinha("Com Escala")
        database.salvar_escala(
            "2026-01-04", funcoes={"Cruz": cid}
        )
        with self.assertRaises(ValueError):
            database.excluir_coroinha(cid)
        self.assertEqual(
            [c["id"] for c in database.listar_coroinhas()], [cid]
        )

        cid_reuniao = database.adicionar_coroinha("Com Reuniao")
        database.salvar_reuniao(
            "2026-02-01", "Ensaio", presentes=[cid_reuniao]
        )
        with self.assertRaises(ValueError):
            database.excluir_coroinha(cid_reuniao)
        self.assertIn(
            cid_reuniao, [c["id"] for c in database.listar_coroinhas()]
        )


class TestEscalas(BaseBancoTest):
    def test_listar_participacoes_com_nome_e_escala(self) -> None:
        ids = self._cadastrar_coroinhas()
        e1 = database.salvar_escala(
            "2026-01-04", capela="Capela São José", funcoes={"Cruz": "Ana", "Missal": ids["Bruno"]}
        )
        e2 = database.salvar_escala(
            "2026-01-11", capela="Matriz", funcoes={"Credência": ["Carla", "Diego"]}
        )
        partes = database.listar_participacoes()
        self.assertEqual(len(partes), 4)
        self.assertEqual(
            set(partes[0].keys()),
            {
                "id", "escala_id", "coroinha_id", "nome", "data_missa", "capela",
                "funcao", "status",
            },
        )
        self.assertEqual(
            [(p["data_missa"], p["nome"], p["funcao"], p["status"]) for p in partes],
            [
                ("2026-01-04", "Ana", "Cruz", "Presente"),
                ("2026-01-04", "Bruno", "Missal", "Presente"),
                ("2026-01-11", "Carla", "Credência", "Presente"),
                ("2026-01-11", "Diego", "Credência", "Presente"),
            ],
        )
        self.assertEqual([p["escala_id"] for p in partes], [e1, e1, e2, e2])
        self.assertEqual(partes[2]["capela"], "Matriz")

    def test_salvar_escala_com_nomes_e_ids(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            data_missa="2026-01-04",
            dia_semana="",
            capela="Capela São José",
            responsaveis="Sr. João e Sra. Rita",
            funcoes={
                "Cruz": "Ana",
                "Turíbulo": ids["Bruno"],
                "Missal": "  carla  ",
                "Velas": None,
            },
        )
        self.assertIsInstance(escala_id, int)

        escalas = database.listar_escalas()
        self.assertEqual(len(escalas), 1)
        escala = escalas[0]
        self.assertEqual(escala["id"], escala_id)
        self.assertEqual(escala["data_missa"], "2026-01-04")
        self.assertEqual(escala["dia_semana"], "Domingo")  # calculado automaticamente
        self.assertEqual(escala["capela"], "Capela São José")
        self.assertEqual(escala["responsaveis"], "Sr. João e Sra. Rita")
        self.assertEqual(
            escala["funcoes"],
            {"Cruz": "Ana", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        self.assertEqual(escala["total_participacoes"], 3)
        self.assertIsInstance(escala["funcoes_json"], str)
        self.assertTrue(escala["criado_em"])

        particoes = database.obter_participacoes_escala(escala_id)
        self.assertEqual(len(particoes), 3)
        self.assertEqual(
            [(p["nome"], p["funcao"], p["status"]) for p in particoes],
            [
                ("Ana", "Cruz", "Presente"),
                ("Bruno", "Turíbulo", "Presente"),
                ("Carla", "Missal", "Presente"),
            ],
        )
        self.assertTrue(all(p["escala_id"] == escala_id for p in particoes))

    def test_salvar_escala_com_lista_e_json(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            data_missa=date(2026, 1, 11),
            capela="Matriz",
            responsaveis=["Maria", "Pedro"],
            funcoes_json='{"Leitura": ["Ana", "Carla"], "Cruz": "Diego"}',
        )
        escala = [e for e in database.listar_escalas() if e["id"] == escala_id][0]
        self.assertEqual(escala["responsaveis"], "Maria, Pedro")
        self.assertEqual(escala["funcoes"]["Leitura"], ["Ana", "Carla"])
        self.assertEqual(escala["funcoes"]["Cruz"], "Diego")
        self.assertEqual(len(database.obter_participacoes_escala(escala_id)), 3)
        self.assertEqual(ids["Ana"], 1)

    def test_salvar_escala_validacoes(self) -> None:
        database.adicionar_coroinha("Ana")
        with self.assertRaises(ValueError):
            database.salvar_escala(data_missa="")
        with self.assertRaises(ValueError):
            database.salvar_escala(data_missa="2026-01-04", funcoes={"Cruz": "Inexistente"})
        with self.assertRaises(ValueError):
            database.salvar_escala(data_missa="2026-01-04", funcoes_json="não é json")
        with self.assertRaises(ValueError):
            database.salvar_escala(data_missa="2026-01-04", funcoes=["Cruz", "Ana"])
        # Nada foi salvo nas tentativas com erro
        self.assertEqual(database.listar_escalas(), [])

    def test_listar_escalas_ordem_e_filtros(self) -> None:
        database.adicionar_coroinha("Ana")
        e1 = database.salvar_escala("2026-01-04", capela="Matriz", funcoes={"Cruz": "Ana"})
        e2 = database.salvar_escala("2026-02-01", capela="Capela São José", funcoes={"Cruz": "Ana"})
        e3 = database.salvar_escala("2026-01-18", capela="Matriz", funcoes={"Cruz": "Ana"})

        ids = [e["id"] for e in database.listar_escalas()]
        self.assertEqual(ids, [e2, e3, e1])  # mais recente primeiro

        ids_matriz = [e["id"] for e in database.listar_escalas(capela="matriz")]
        self.assertEqual(ids_matriz, [e3, e1])

        ids_periodo = [
            e["id"] for e in database.listar_escalas(data_inicio="2026-01-10", data_fim="2026-01-31")
        ]
        self.assertEqual(ids_periodo, [e3])

    def test_listar_escalas_traz_chamada_e_contagens(self) -> None:
        self._cadastrar_coroinhas()
        eid = database.salvar_escala(
            "2026-01-04",
            capela="Matriz",
            funcoes={"Cruz": "Ana", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        escala = database.listar_escalas()[0]
        self.assertEqual(escala["id"], eid)
        self.assertEqual(escala["chamada_realizada"], 0)
        self.assertEqual(escala["total_presentes"], 3)
        self.assertEqual(escala["total_faltas"], 0)
        self.assertEqual(escala["total_substituicoes"], 0)

        parts = database.obter_participacoes_escala(eid)
        self.assertEqual(
            set(parts[0].keys()),
            {
                "id", "escala_id", "coroinha_id", "nome", "foto_path",
                "funcao", "status", "substituto_de_id", "substituto_de_nome",
            },
        )
        self.assertIsNone(parts[0]["substituto_de_id"])
        self.assertIsNone(parts[0]["substituto_de_nome"])

    def test_migracao_v8_adiciona_colunas_e_marca_chamadas_antigas(self) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executescript(
                """
                DROP TABLE IF EXISTS participacoes;
                DROP TABLE IF EXISTS escalas;
                CREATE TABLE escalas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    data_missa TEXT NOT NULL,
                    dia_semana TEXT,
                    capela TEXT,
                    responsaveis TEXT,
                    funcoes_json TEXT,
                    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
                );
                CREATE TABLE participacoes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    escala_id INTEGER NOT NULL,
                    coroinha_id INTEGER NOT NULL,
                    funcao TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Presente'
                        CHECK (status IN ('Presente', 'Faltou', 'Substituido')),
                    FOREIGN KEY (escala_id) REFERENCES escalas (id) ON DELETE CASCADE,
                    FOREIGN KEY (coroinha_id) REFERENCES coroinhas (id) ON DELETE CASCADE
                );
                INSERT INTO coroinhas (nome) VALUES ('Ana'), ('Bruno');
                INSERT INTO escalas (id, data_missa, capela, funcoes_json)
                    VALUES (1, '2026-01-04', 'Matriz', '{"Cruz": "Ana"}'),
                           (2, '2026-01-11', 'Matriz', '{"Cruz": "Bruno"}');
                INSERT INTO participacoes (escala_id, coroinha_id, funcao, status)
                    VALUES (1, 1, 'Cruz', 'Presente'),
                           (2, 2, 'Cruz', 'Faltou');
                """
            )
            conn.commit()
        finally:
            conn.close()

        database.init_db()

        conn = sqlite3.connect(self.db_path)
        try:
            colunas_escalas = {
                l[1] for l in conn.execute("PRAGMA table_info(escalas)")
            }
            colunas_participacoes = {
                l[1] for l in conn.execute("PRAGMA table_info(participacoes)")
            }
        finally:
            conn.close()
        self.assertIn("chamada_realizada", colunas_escalas)
        self.assertIn("substituto_de_id", colunas_participacoes)
        self.assertIn("substituto_de_nome", colunas_participacoes)

        escalas = {e["id"]: e for e in database.listar_escalas()}
        self.assertEqual(escalas[1]["chamada_realizada"], 0)
        self.assertEqual(escalas[2]["chamada_realizada"], 1)
        self.assertEqual(escalas[1]["total_presentes"], 1)
        self.assertEqual(escalas[2]["total_faltas"], 1)


class TestPresencaESubstituicao(BaseBancoTest):
    def test_atualizar_presenca(self) -> None:
        database.adicionar_coroinha("Ana")
        escala_id = database.salvar_escala("2026-01-04", capela="Matriz", funcoes={"Cruz": "Ana"})
        participacao = database.obter_participacoes_escala(escala_id)[0]

        self.assertTrue(database.atualizar_presenca(participacao["id"], "Faltou"))
        self.assertEqual(
            database.obter_participacoes_escala(escala_id)[0]["status"], "Faltou"
        )
        # aceita variações de caixa/acento
        self.assertTrue(database.atualizar_presenca(participacao["id"], "substituído"))
        self.assertEqual(
            database.obter_participacoes_escala(escala_id)[0]["status"], "Substituido"
        )
        self.assertTrue(database.atualizar_presenca(participacao["id"], "Presente"))

        self.assertFalse(database.atualizar_presenca(9999, "Faltou"))
        with self.assertRaises(ValueError):
            database.atualizar_presenca(participacao["id"], "Atrasado")

    def test_registrar_substituicao(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            "2026-01-04",
            capela="Matriz",
            funcoes={"Cruz": "Ana", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        particoes = database.obter_participacoes_escala(escala_id)
        part_ana = [p for p in particoes if p["nome"] == "Ana"][0]

        self.assertTrue(database.registrar_substituicao(part_ana["id"], ids["Diego"]))

        particoes = database.obter_participacoes_escala(escala_id)
        self.assertEqual(len(particoes), 3)  # a vaga continua sendo uma só
        self.assertEqual(
            [(p["nome"], p["funcao"], p["status"]) for p in particoes],
            [
                ("Diego", "Cruz", "Substituido"),
                ("Bruno", "Turíbulo", "Presente"),
                ("Carla", "Missal", "Presente"),
            ],
        )
        # funcoes_json acompanha a troca e a substituição é registrada
        escala = database.listar_escalas()[0]
        self.assertEqual(
            escala["funcoes"],
            {"Cruz": "Diego", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        self.assertEqual(escala["chamada_realizada"], 1)
        self.assertEqual(escala["total_substituicoes"], 1)
        parte_diego = database.obter_participacoes_escala(escala_id)[0]
        self.assertEqual(parte_diego["substituto_de_id"], ids["Ana"])
        self.assertEqual(parte_diego["substituto_de_nome"], "Ana")

        # substituto inexistente / igual ao escalado / vaga já substituída
        with self.assertRaises(ValueError):
            database.registrar_substituicao(part_ana["id"], 9999)
        with self.assertRaises(ValueError):
            database.registrar_substituicao(part_ana["id"], ids["Diego"])
        with self.assertRaises(ValueError):
            database.registrar_substituicao(part_ana["id"], ids["Bruno"])
        self.assertFalse(database.registrar_substituicao(9999, ids["Ana"]))

    def test_registrar_substituicao_em_funcao_com_lista(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            "2026-01-04", capela="Matriz", funcoes={"Leitura": ["Ana", "Carla"]}
        )
        part_ana = [p for p in database.obter_participacoes_escala(escala_id) if p["nome"] == "Ana"][0]
        self.assertTrue(database.registrar_substituicao(part_ana["id"], ids["Diego"]))
        escala = database.listar_escalas()[0]
        self.assertEqual(escala["funcoes"]["Leitura"], ["Diego", "Carla"])

    def test_registrar_substituicao_bloqueia_substituto_ja_escalado(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            "2026-01-04",
            capela="Matriz",
            funcoes={"Cruz": "Ana", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        part_ana = database.obter_participacoes_escala(escala_id)[0]
        with self.assertRaises(ValueError):
            database.registrar_substituicao(part_ana["id"], ids["Bruno"])
        # Nada foi alterado
        partes = database.obter_participacoes_escala(escala_id)
        self.assertEqual(partes[0]["nome"], "Ana")
        self.assertEqual(partes[0]["status"], "Presente")

        # Diego não está escalado: pode substituir
        self.assertTrue(database.registrar_substituicao(part_ana["id"], ids["Diego"]))

    def test_desfazer_substituicao(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            "2026-01-04",
            capela="Matriz",
            funcoes={"Leitura": ["Ana", "Carla"], "Cruz": "Bruno"},
        )
        part_ana = [p for p in database.obter_participacoes_escala(escala_id) if p["nome"] == "Ana"][0]
        self.assertTrue(database.registrar_substituicao(part_ana["id"], ids["Diego"]))

        self.assertTrue(database.desfazer_substituicao(part_ana["id"]))
        partes = database.obter_participacoes_escala(escala_id)
        self.assertEqual(partes[0]["nome"], "Ana")
        self.assertEqual(partes[0]["status"], "Presente")
        self.assertIsNone(partes[0]["substituto_de_id"])
        self.assertIsNone(partes[0]["substituto_de_nome"])
        escala = database.listar_escalas()[0]
        self.assertEqual(escala["funcoes"]["Leitura"], ["Ana", "Carla"])
        self.assertEqual(escala["chamada_realizada"], 1)
        self.assertEqual(escala["total_substituicoes"], 0)

        self.assertFalse(database.desfazer_substituicao(9999))
        with self.assertRaises(ValueError):
            database.desfazer_substituicao(part_ana["id"])

    def test_atualizar_presenca_bloqueia_vaga_substituida(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            "2026-01-04",
            capela="Matriz",
            funcoes={"Cruz": "Ana", "Turíbulo": "Bruno"},
        )
        part = database.obter_participacoes_escala(escala_id)[0]
        self.assertTrue(database.registrar_substituicao(part["id"], ids["Diego"]))
        with self.assertRaises(ValueError):
            database.atualizar_presenca(part["id"], "Presente")
        with self.assertRaises(ValueError):
            database.atualizar_presenca(part["id"], "Faltou")
        atual = database.obter_participacoes_escala(escala_id)[0]
        self.assertEqual(atual["nome"], "Diego")
        self.assertEqual(atual["status"], "Substituido")
        self.assertEqual(atual["substituto_de_nome"], "Ana")
        # Depois de desfazer a substituição, a presença volta a ser editável.
        self.assertTrue(database.desfazer_substituicao(part["id"]))
        self.assertTrue(database.atualizar_presenca(part["id"], "Faltou"))

    def test_marcar_todos_presentes_e_chamada_realizada(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            "2026-01-04",
            capela="Matriz",
            funcoes={"Cruz": "Ana", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        partes = database.obter_participacoes_escala(escala_id)
        database.atualizar_presenca(partes[0]["id"], "Faltou")
        database.atualizar_presenca(partes[1]["id"], "Faltou")
        # Ana faltou e foi substituída por Diego (que não estava escalado).
        database.registrar_substituicao(partes[0]["id"], ids["Diego"])
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 1)

        self.assertTrue(database.marcar_todos_presentes(escala_id))
        partes = database.obter_participacoes_escala(escala_id)
        self.assertEqual(
            [(p["nome"], p["status"]) for p in partes],
            [("Diego", "Substituido"), ("Bruno", "Presente"), ("Carla", "Presente")],
        )
        escala = database.listar_escalas()[0]
        self.assertEqual(escala["chamada_realizada"], 1)
        self.assertEqual(escala["total_presentes"], 2)
        self.assertEqual(escala["total_substituicoes"], 1)
        self.assertEqual(escala["total_faltas"], 0)

        self.assertTrue(database.definir_chamada_realizada(escala_id, False))
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 0)
        self.assertTrue(database.definir_chamada_realizada(escala_id, True))
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 1)

        self.assertFalse(database.marcar_todos_presentes(9999))
        self.assertFalse(database.definir_chamada_realizada(9999, True))

    def test_limpar_chamada_desfaz_substituicoes_e_reabre(self) -> None:
        ids = self._cadastrar_coroinhas()
        escala_id = database.salvar_escala(
            "2026-01-04",
            capela="Matriz",
            funcoes={"Cruz": "Ana", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        partes = database.obter_participacoes_escala(escala_id)
        database.registrar_substituicao(partes[0]["id"], ids["Diego"])
        database.atualizar_presenca(partes[1]["id"], "Faltou")
        self.assertEqual(database.listar_escalas()[0]["chamada_realizada"], 1)

        self.assertTrue(database.limpar_chamada(escala_id))
        partes = database.obter_participacoes_escala(escala_id)
        self.assertEqual(
            [(p["nome"], p["status"]) for p in partes],
            [("Ana", "Presente"), ("Bruno", "Presente"), ("Carla", "Presente")],
        )
        self.assertTrue(all(p["substituto_de_id"] is None for p in partes))
        escala = database.listar_escalas()[0]
        self.assertEqual(escala["funcoes"]["Cruz"], "Ana")
        self.assertEqual(escala["chamada_realizada"], 0)
        self.assertEqual(escala["total_presentes"], 3)
        self.assertEqual(escala["total_faltas"], 0)
        self.assertEqual(escala["total_substituicoes"], 0)

        self.assertFalse(database.limpar_chamada(9999))


class TestRanking(BaseBancoTest):
    def _cenario(self) -> dict[str, int]:
        ids = self._cadastrar_coroinhas()  # Ana, Bruno, Carla, Diego

        e1 = database.salvar_escala(
            "2026-01-04", capela="Matriz",
            funcoes={"Cruz": "Ana", "Turíbulo": "Bruno", "Missal": "Carla"},
        )
        e2 = database.salvar_escala(
            "2026-01-11", capela="Matriz",
            funcoes={"Cruz": "Bruno", "Turíbulo": "Ana", "Missal": "Carla"},
        )
        e3 = database.salvar_escala(
            "2026-01-18", capela="Matriz",
            funcoes={"Cruz": "Carla", "Turíbulo": "Bruno", "Missal": "Ana"},
        )

        def part(escala_id: int, nome: str) -> dict:
            return [p for p in database.obter_participacoes_escala(escala_id) if p["nome"] == nome][0]

        # Escala 1: Bruno faltou; Ana e Carla presentes (status inicial)
        database.atualizar_presenca(part(e1, "Bruno")["id"], "Faltou")
        # Escala 2: Diego substituiu Bruno; Carla faltou
        database.registrar_substituicao(part(e2, "Bruno")["id"], ids["Diego"])
        database.atualizar_presenca(part(e2, "Carla")["id"], "Faltou")
        # Escala 3: Bruno faltou; Carla e Ana presentes
        database.atualizar_presenca(part(e3, "Bruno")["id"], "Faltou")

        return ids

    def test_ranking_conta_serviu_faltas_e_substituicoes(self) -> None:
        ids = self._cenario()
        ranking = database.obter_ranking_performance()
        por_nome = {r["nome"]: r for r in ranking}

        esperado = {
            "Ana":   {"presentes": 3, "substituicoes": 0, "faltas": 0, "serviu": 3, "total_registros": 3, "taxa_presenca": 100.0},
            "Carla": {"presentes": 2, "substituicoes": 0, "faltas": 1, "serviu": 2, "total_registros": 3, "taxa_presenca": 66.7},
            "Diego": {"presentes": 0, "substituicoes": 1, "faltas": 0, "serviu": 1, "total_registros": 1, "taxa_presenca": 100.0},
            "Bruno": {"presentes": 0, "substituicoes": 0, "faltas": 2, "serviu": 0, "total_registros": 2, "taxa_presenca": 0.0},
        }
        for nome, valores in esperado.items():
            for chave, valor in valores.items():
                self.assertEqual(por_nome[nome][chave], valor, f"{nome}.{chave}")
            self.assertEqual(por_nome[nome]["coroinha_id"], ids[nome])

        # Medalhas calculadas automaticamente no ranking
        self.assertEqual(
            [m["nome"] for m in por_nome["Ana"]["medalhas"]], ["100% Assíduo"]
        )
        self.assertEqual(por_nome["Carla"]["medalhas"], [])
        self.assertEqual(por_nome["Diego"]["medalhas"], [])
        self.assertEqual(por_nome["Bruno"]["medalhas"], [])

        # Ordem: serviu desc, faltas asc, nome asc
        self.assertEqual([r["nome"] for r in ranking], ["Ana", "Carla", "Diego", "Bruno"])

    def _inserir_participacoes(
        self,
        coroinha_id: int,
        *,
        presentes: int = 0,
        substituicoes: int = 0,
        faltas: int = 0,
    ) -> None:
        with database._conectar() as conn:
            for status, quantidade in (
                ("Presente", presentes),
                ("Substituido", substituicoes),
                ("Faltou", faltas),
            ):
                for _ in range(quantidade):
                    # Cada registro representa uma missa diferente.
                    escala_id = int(
                        conn.execute(
                            "INSERT INTO escalas (data_missa, dia_semana, capela, responsaveis, funcoes_json) "
                            "VALUES ('2026-01-04', 'Domingo', 'Capela São Sebastião', '', '{}')"
                        ).lastrowid
                    )
                    conn.execute(
                        "INSERT INTO participacoes (escala_id, coroinha_id, funcao, status) "
                        "VALUES (?, ?, 'Procissão', ?)",
                        (escala_id, coroinha_id, status),
                    )

    def test_ranking_calcula_medalhas_nos_limites(self) -> None:
        ids = {
            "Dez": database.adicionar_coroinha("Dez"),
            "VinteCinco": database.adicionar_coroinha("VinteCinco"),
            "Anjo": database.adicionar_coroinha("Anjo"),
            "Faltoso": database.adicionar_coroinha("Faltoso"),
            "Quase": database.adicionar_coroinha("Quase"),
            "Dois": database.adicionar_coroinha("Dois"),
        }
        self._inserir_participacoes(ids["Dez"], presentes=10)
        self._inserir_participacoes(ids["VinteCinco"], presentes=25)
        self._inserir_participacoes(ids["Anjo"], substituicoes=3)
        self._inserir_participacoes(ids["Faltoso"], presentes=10, faltas=1)
        self._inserir_participacoes(ids["Quase"], presentes=9, faltas=2)
        self._inserir_participacoes(ids["Dois"], presentes=2)

        por_id = {r["coroinha_id"]: r for r in database.obter_ranking_performance()}

        def nomes(cid: int) -> list[str]:
            return [m["nome"] for m in por_id[cid]["medalhas"]]

        self.assertEqual(nomes(ids["Dez"]), ["10 Missas Servidas", "100% Assíduo"])
        self.assertEqual(
            nomes(ids["VinteCinco"]),
            ["10 Missas Servidas", "25 Missas Servidas", "100% Assíduo"],
        )
        self.assertEqual(nomes(ids["Anjo"]), ["Anjo da Guarda", "100% Assíduo"])
        self.assertEqual(nomes(ids["Faltoso"]), ["10 Missas Servidas"])
        self.assertEqual(nomes(ids["Quase"]), [])
        self.assertEqual(nomes(ids["Dois"]), [])

    def test_ranking_inclui_coroinhas_sem_registros(self) -> None:
        database.adicionar_coroinha("Zeca")
        ranking = database.obter_ranking_performance()
        self.assertEqual(len(ranking), 1)
        zeca = ranking[0]
        self.assertEqual(
            (zeca["presentes"], zeca["substituicoes"], zeca["faltas"], zeca["serviu"], zeca["taxa_presenca"]),
            (0, 0, 0, 0, 0.0),
        )

    def test_ranking_filtro_somente_ativos(self) -> None:
        ids = self._cenario()
        database.atualizar_status_coroinha(ids["Bruno"], 0)
        todos = database.obter_ranking_performance()
        ativos = database.obter_ranking_performance(somente_ativos=True)
        self.assertEqual(len(todos), 4)
        self.assertEqual(sorted(r["nome"] for r in ativos), ["Ana", "Carla", "Diego"])
        self.assertEqual(len(database.obter_ranking_performance(somente_ativos=False)), 4)

    def test_ranking_filtra_por_periodo(self) -> None:
        ids = self._cenario()
        # Reuniões em meses diferentes para conferir o filtro de reuniões
        database.salvar_reuniao("2026-01-10", "Ensaio de janeiro", "", [ids["Ana"]])
        database.salvar_reuniao("2026-02-10", "Ensaio de fevereiro", "", [ids["Ana"]])

        jan = {
            r["coroinha_id"]: r
            for r in database.obter_ranking_performance(
                data_inicio="2026-01-01", data_fim="2026-01-31"
            )
        }
        self.assertEqual(jan[ids["Ana"]]["serviu"], 3)
        self.assertEqual(jan[ids["Ana"]]["reunioes_presentes"], 1)
        self.assertEqual(jan[ids["Diego"]]["substituicoes"], 1)

        meio = {
            r["coroinha_id"]: r
            for r in database.obter_ranking_performance(
                data_inicio="2026-01-11", data_fim="2026-01-18"
            )
        }
        self.assertEqual(meio[ids["Ana"]]["serviu"], 2)
        self.assertEqual(meio[ids["Ana"]]["reunioes_presentes"], 0)
        self.assertEqual(meio[ids["Carla"]]["serviu"], 1)
        self.assertEqual(meio[ids["Carla"]]["faltas"], 1)
        self.assertEqual(meio[ids["Diego"]]["substituicoes"], 1)
        self.assertEqual(meio[ids["Bruno"]]["faltas"], 1)
        self.assertEqual(meio[ids["Bruno"]]["serviu"], 0)
        # Mesmo no recorte do período, medalhas e próxima medalha continuam
        # sendo calculadas sobre o histórico completo de Ana (3 missas, 0 faltas).
        self.assertEqual(
            [m["nome"] for m in meio[ids["Ana"]]["medalhas"]],
            ["100% Assíduo"],
        )
        self.assertEqual(
            meio[ids["Ana"]]["proxima_medalha"]["id"], "coroinha_aplicado"
        )
        self.assertEqual(meio[ids["Ana"]]["proxima_medalha"]["atual"], 2)
        self.assertEqual(meio[ids["Ana"]]["proxima_medalha"]["restante"], 1)

        fev = {
            r["coroinha_id"]: r
            for r in database.obter_ranking_performance(
                data_inicio="2026-02-01", data_fim="2026-02-28"
            )
        }
        self.assertEqual(fev[ids["Ana"]]["serviu"], 0)
        self.assertEqual(fev[ids["Ana"]]["reunioes_presentes"], 1)

        fora = database.obter_ranking_performance(data_inicio="2027-01-01")
        self.assertTrue(all(r["serviu"] == 0 for r in fora))

    def test_ranking_inclui_proxima_medalha(self) -> None:
        ids = self._cenario()
        ranking = {r["coroinha_id"]: r for r in database.obter_ranking_performance()}
        proxima = ranking[ids["Ana"]]["proxima_medalha"]
        self.assertIsNotNone(proxima)
        self.assertEqual(proxima["id"], "dez_missas")
        self.assertEqual((proxima["atual"], proxima["alvo"], proxima["restante"]), (3, 10, 7))

    def test_ranking_conta_uma_missa_por_escala_mesmo_com_varias_funcoes(self) -> None:
        ids = self._cadastrar_coroinhas()
        ana = ids["Ana"]

        # Mesma missa com Ana em três funções: conta como uma única missa.
        database.salvar_escala(
            "2026-02-01",
            funcoes={
                "Procissão": "Ana",
                "Leitura 1": "Ana",
                "Credência": "Ana",
            },
        )
        # Mesma missa com uma função Presente e outra Faltou: prevalece Presente.
        e_parcial = database.salvar_escala(
            "2026-02-08",
            funcoes={"Procissão": "Ana", "Leitura 1": "Ana"},
        )
        parts_parcial = database.obter_participacoes_escala(e_parcial)
        database.atualizar_presenca(parts_parcial[0]["id"], "Faltou")
        database.atualizar_presenca(parts_parcial[1]["id"], "Presente")
        # Mesma missa com todas as funções Faltou: conta como uma falta.
        e_falta = database.salvar_escala(
            "2026-02-15",
            funcoes={"Procissão": "Ana", "Leitura 1": "Ana"},
        )
        for p in database.obter_participacoes_escala(e_falta):
            database.atualizar_presenca(p["id"], "Faltou")

        ranking = {r["coroinha_id"]: r for r in database.obter_ranking_performance()}
        registro = ranking[ana]
        self.assertEqual(registro["presentes"], 2)
        self.assertEqual(registro["substituicoes"], 0)
        self.assertEqual(registro["faltas"], 1)
        self.assertEqual(registro["serviu"], 2)
        self.assertEqual(registro["total_registros"], 3)
        self.assertEqual(registro["taxa_presenca"], 66.7)


class TestPontosQuiz(BaseBancoTest):
    def test_pontos_quiz_comecam_em_zero_e_somam(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        ana = database.listar_coroinhas()[0]
        self.assertEqual(ana["pontos_quiz"], 0)

        self.assertEqual(database.adicionar_pontos_quiz(cid, 3), 3)
        self.assertEqual(database.adicionar_pontos_quiz(cid, 2), 5)
        self.assertEqual(database.adicionar_pontos_quiz(cid, 0), 5)
        ana = database.listar_coroinhas()[0]
        self.assertEqual(ana["pontos_quiz"], 5)

    def test_pontos_quiz_validacoes(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        with self.assertRaises(ValueError):
            database.adicionar_pontos_quiz(cid, -1)
        with self.assertRaises(ValueError):
            database.adicionar_pontos_quiz(cid, "abc")
        with self.assertRaises(ValueError):
            database.adicionar_pontos_quiz(cid, True)
        with self.assertRaises(ValueError):
            database.adicionar_pontos_quiz(9999, 2)
        self.assertEqual(database.listar_coroinhas()[0]["pontos_quiz"], 0)

    def test_ranking_mostra_bonus_sem_alterar_missas_servidas(self) -> None:
        ana = database.adicionar_coroinha("Ana")
        bruno = database.adicionar_coroinha("Bruno")
        database.salvar_escala("2026-01-04", funcoes={"Cruz": ana})

        database.adicionar_pontos_quiz(bruno, 10)
        database.adicionar_pontos_quiz(ana, 2)
        ranking = database.obter_ranking_performance()
        por_nome = {r["nome"]: r for r in ranking}

        self.assertEqual(por_nome["Ana"]["serviu"], 1)
        self.assertEqual(por_nome["Ana"]["pontos_quiz"], 2)
        self.assertEqual(por_nome["Bruno"]["serviu"], 0)
        self.assertEqual(por_nome["Bruno"]["pontos_quiz"], 10)
        # Bônus não muda a ordem oficial (baseada em missas servidas).
        self.assertEqual([r["nome"] for r in ranking], ["Ana", "Bruno"])
        # Também não altera os totais/medalhas oficiais.
        self.assertEqual(por_nome["Bruno"]["total_registros"], 0)
        self.assertEqual(por_nome["Bruno"]["medalhas"], [])


class TestTamanhoTunica(BaseBancoTest):
    def test_padrao_e_normalizacao(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        ana = database.listar_coroinhas()[0]
        self.assertEqual(ana["tamanho_tunica"], "Não informada")

        for valor, esperado in (
            ("PP", "PP"),
            ("p", "P"),
            (" m ", "M"),
            ("g", "G"),
            ("GG", "GG"),
            ("propria", "Própria"),
            ("Própria", "Própria"),
            ("", "Não informada"),
            (None, "Não informada"),
            ("Não informada", "Não informada"),
        ):
            self.assertTrue(database.atualizar_tamanho_tunica(cid, valor))
            ana = database.listar_coroinhas()[0]
            self.assertEqual(ana["tamanho_tunica"], esperado, valor)

    def test_adicionar_com_tamanho_e_campo_parcial(self) -> None:
        cid = database.adicionar_coroinha("Bruno", tamanho_tunica="g")
        bruno = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(bruno["tamanho_tunica"], "G")
        self.assertEqual(bruno["nome"], "Bruno")

        self.assertTrue(database.atualizar_coroinha(cid, tamanho_tunica="PP"))
        bruno = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(bruno["tamanho_tunica"], "PP")
        # Atualizar outros campos não mexe no tamanho da veste.
        self.assertTrue(database.atualizar_coroinha(cid, nome="Bruno Souza"))
        bruno = next(c for c in database.listar_coroinhas() if c["id"] == cid)
        self.assertEqual(bruno["tamanho_tunica"], "PP")
        self.assertEqual(bruno["nome"], "Bruno Souza")

    def test_tamanho_tunica_validacoes(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        with self.assertRaises(ValueError):
            database.adicionar_coroinha("Bruno", tamanho_tunica="Gigante")
        with self.assertRaises(ValueError):
            database.atualizar_tamanho_tunica(cid, "XG")
        self.assertFalse(database.atualizar_tamanho_tunica(9999, "M"))
        self.assertEqual(database.listar_coroinhas()[0]["tamanho_tunica"], "Não informada")


class TestCaixaPastoral(BaseBancoTest):
    def test_lancar_listar_resumo_e_excluir(self) -> None:
        mid1 = database.adicionar_movimento_caixa(
            "2026-02-01", "Entrada", "Pastelada", "150,50", "Maria"
        )
        mid2 = database.adicionar_movimento_caixa(
            date(2026, 2, 2), "Saída", "Compra de cordões", 25.75, "João"
        )
        mid3 = database.adicionar_movimento_caixa(
            "2026-02-03", "entrada", "  Rifa  ", 100, None
        )
        self.assertEqual((mid1, mid2, mid3), (1, 2, 3))

        movimentos = database.listar_movimentos_caixa()
        self.assertEqual([m["id"] for m in movimentos], [3, 2, 1])
        self.assertEqual(movimentos[0]["tipo"], "Entrada")
        self.assertEqual(movimentos[0]["descricao"], "Rifa")
        self.assertEqual(movimentos[0]["valor"], 100.0)
        self.assertIsNone(movimentos[0]["responsavel"])
        self.assertEqual(movimentos[1]["tipo"], "Saída")
        self.assertEqual(movimentos[1]["data_movimento"], "2026-02-02")
        self.assertEqual(movimentos[1]["valor"], 25.75)
        self.assertEqual(movimentos[2]["responsavel"], "Maria")

        self.assertEqual(
            database.resumo_caixa(),
            {"total_entradas": 250.5, "total_saidas": 25.75, "saldo": 224.75},
        )
        self.assertEqual(
            database.resumo_caixa([]),
            {"total_entradas": 0.0, "total_saidas": 0.0, "saldo": 0.0},
        )

        self.assertTrue(database.excluir_movimento_caixa(mid2))
        self.assertFalse(database.excluir_movimento_caixa(mid2))
        self.assertFalse(database.excluir_movimento_caixa(9999))
        self.assertEqual(
            [m["id"] for m in database.listar_movimentos_caixa()], [3, 1]
        )
        self.assertEqual(database.resumo_caixa()["saldo"], 250.5)

    def test_caixa_validacoes(self) -> None:
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Doação", "X", 10)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "   ", 10)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "X", 0)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "X", -5)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "X", "abc")
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("2026-02-01", "Entrada", "X", True)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("31/12/2026", "Entrada", "X", 5)
        with self.assertRaises(ValueError):
            database.adicionar_movimento_caixa("", "Entrada", "X", 5)

        with self.assertRaises(ValueError):
            database.excluir_movimento_caixa("abc")
        self.assertEqual(database.listar_movimentos_caixa(), [])

    def test_saldo_negativo_e_arredondamento(self) -> None:
        database.adicionar_movimento_caixa("2026-02-01", "Entrada", "Doação", 10.10)
        database.adicionar_movimento_caixa("2026-02-01", "Saída", "Lanche", 15.25)
        database.adicionar_movimento_caixa("2026-02-01", "Saída", "Cordões", 5.10)
        resumo = database.resumo_caixa()
        self.assertEqual(resumo["total_entradas"], 10.1)
        self.assertEqual(resumo["total_saidas"], 20.35)
        self.assertEqual(resumo["saldo"], -10.25)

    def test_resumo_caixa_ignora_tipos_desconhecidos(self) -> None:
        resumo = database.resumo_caixa(
            [
                {"tipo": "Entrada", "valor": "10,50"},
                {"tipo": "Saída", "valor": 5},
                {"tipo": "Outro", "valor": 100},
                {"tipo": "Entrada", "valor": "invalido"},
            ]
        )
        self.assertEqual(resumo, {"total_entradas": 10.5, "total_saidas": 5.0, "saldo": 5.5})


class TestReunioes(BaseBancoTest):
    def test_salvar_listar_presencas_e_excluir(self) -> None:
        ids = self._cadastrar_coroinhas()
        r1 = database.salvar_reuniao(
            "2026-03-01",
            "Formação Mensal",
            "Tema: liturgia",
            [ids["Ana"], ids["Bruno"], ids["Ana"]],
        )
        r2 = database.salvar_reuniao(
            date(2026, 3, 8),
            "Ensaio Festa de São Sebastião",
            None,
            [ids["Ana"]],
        )
        r3 = database.salvar_reuniao("2026-03-15", "Formação Mensal", "", [])
        self.assertEqual((r1, r2, r3), (1, 2, 3))

        reunioes = database.listar_reunioes()
        self.assertEqual([r["id"] for r in reunioes], [3, 2, 1])
        self.assertEqual(reunioes[2]["data_reuniao"], "2026-03-01")
        self.assertEqual(reunioes[2]["tema"], "Formação Mensal")
        self.assertEqual(reunioes[2]["observacoes"], "Tema: liturgia")
        self.assertEqual(reunioes[2]["total_presentes"], 2)
        self.assertEqual(reunioes[1]["total_presentes"], 1)
        self.assertIsNone(reunioes[1]["observacoes"])
        self.assertEqual(reunioes[0]["total_presentes"], 0)

        presencas = database.listar_presencas_reunioes()
        self.assertEqual(
            [(p["reuniao_id"], p["nome"], p["presente"]) for p in presencas],
            [
                (1, "Ana", 1),
                (1, "Bruno", 1),
                (2, "Ana", 1),
            ],
        )

        # Presença com presente=0 não conta como comparecimento.
        with database._conectar() as conn:
            conn.execute(
                "INSERT INTO presencas_reunioes (reuniao_id, coroinha_id, presente) "
                "VALUES (?, ?, 0)",
                (r1, ids["Carla"]),
            )
        ranking = {r["nome"]: r for r in database.obter_ranking_performance()}
        self.assertEqual(ranking["Ana"]["reunioes_presentes"], 2)
        self.assertEqual(ranking["Carla"]["reunioes_presentes"], 0)

        self.assertTrue(database.excluir_reuniao(r1))
        self.assertFalse(database.excluir_reuniao(r1))
        self.assertFalse(database.excluir_reuniao(9999))
        self.assertEqual([r["id"] for r in database.listar_reunioes()], [3, 2])
        self.assertEqual(
            [p["reuniao_id"] for p in database.listar_presencas_reunioes()],
            [2],
        )

    def test_atualizar_reuniao_e_presencas(self) -> None:
        ids = self._cadastrar_coroinhas()
        rid = database.salvar_reuniao(
            "2026-03-01",
            "Formação Mensal",
            "Tema: liturgia",
            [ids["Ana"], ids["Bruno"]],
        )
        self.assertTrue(
            database.atualizar_reuniao(
                rid,
                date(2026, 3, 2),
                "Formação Mensal (atualizada)",
                "Novo tema",
                [ids["Ana"], ids["Carla"]],
            )
        )
        reunioes = database.listar_reunioes()
        self.assertEqual(len(reunioes), 1)
        self.assertEqual(reunioes[0]["data_reuniao"], "2026-03-02")
        self.assertEqual(reunioes[0]["tema"], "Formação Mensal (atualizada)")
        self.assertEqual(reunioes[0]["observacoes"], "Novo tema")
        self.assertEqual(reunioes[0]["total_presentes"], 2)
        self.assertEqual(
            [(p["nome"], p["presente"]) for p in database.listar_presencas_reunioes()],
            [("Ana", 1), ("Carla", 1)],
        )

        # Lista vazia limpa as presenças
        self.assertTrue(
            database.atualizar_reuniao(rid, "2026-03-03", "Ensaio", "", [])
        )
        self.assertEqual(database.listar_presencas_reunioes(), [])
        self.assertEqual(database.listar_reunioes()[0]["total_presentes"], 0)

        self.assertFalse(
            database.atualizar_reuniao(9999, "2026-03-04", "Ensaio", None, [])
        )
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "31/03/2026", "Ensaio", None, [])
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "2026-03-04", "   ", None, [])
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "2026-03-04", "Ensaio", None, [9999])
        with self.assertRaises(ValueError):
            database.atualizar_reuniao(rid, "2026-03-04", "Ensaio", None, "abc")
        # Reunião original intacta após erros
        self.assertEqual(database.listar_reunioes()[0]["data_reuniao"], "2026-03-03")

    def test_reunioes_validacoes(self) -> None:
        ids = self._cadastrar_coroinhas()
        with self.assertRaises(ValueError):
            database.salvar_reuniao("", "Formação")
        with self.assertRaises(ValueError):
            database.salvar_reuniao("31/03/2026", "Formação")
        with self.assertRaises(ValueError):
            database.salvar_reuniao("2026-03-01", "   ")
        with self.assertRaises(ValueError):
            database.salvar_reuniao("2026-03-01", "Formação", None, [9999])
        with self.assertRaises(ValueError):
            database.salvar_reuniao("2026-03-01", "Formação", None, "abc")
        with self.assertRaises(ValueError):
            database.salvar_reuniao("2026-03-01", "Formação", None, [True])
        with self.assertRaises(ValueError):
            database.excluir_reuniao("abc")
        self.assertEqual(database.listar_reunioes(), [])
        self.assertEqual(ids["Ana"], 1)

    def test_medalha_coroinha_aplicado_no_ranking(self) -> None:
        ids = self._cadastrar_coroinhas()
        for dia in ("2026-03-01", "2026-03-08", "2026-03-15"):
            database.salvar_reuniao(dia, "Formação Mensal", None, [ids["Ana"]])
        database.salvar_reuniao("2026-03-22", "Ensaio", None, [ids["Bruno"]])

        ranking = {r["nome"]: r for r in database.obter_ranking_performance()}
        self.assertEqual(ranking["Ana"]["reunioes_presentes"], 3)
        self.assertIn(
            "Coroinha Aplicado",
            [m["nome"] for m in ranking["Ana"]["medalhas"]],
        )
        self.assertEqual(ranking["Bruno"]["reunioes_presentes"], 1)
        self.assertNotIn(
            "Coroinha Aplicado",
            [m["nome"] for m in ranking["Bruno"]["medalhas"]],
        )
        # Reuniões não alteram o total oficial de missas servidas.
        self.assertEqual(ranking["Ana"]["serviu"], 0)


class TestQuizHistoricoEPontos(BaseBancoTest):
    def test_tentativas_historico_limite_diario_e_pratica(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        r1 = database.registrar_tentativa_quiz(
            cid, "🌱 Primeiros Passos", 5, 5, erros=[1],
            quando=datetime(2027, 1, 1, 10, 0, 0),
        )
        self.assertEqual(r1["pontos_creditados"], 5)
        self.assertEqual(r1["total_pontos"], 5)
        r2 = database.registrar_tentativa_quiz(
            cid, "🌱 Primeiros Passos", 4, 5, erros=["1", 2, 2],
            quando=datetime(2027, 1, 1, 11, 0, 0),
        )
        self.assertEqual(r2["erros"], [1, 2])
        self.assertEqual(r2["pontos_creditados"], 4)
        r3 = database.registrar_tentativa_quiz(
            cid, "🔥 Desafio dos Veteranos / Cerimoniários", 5, 5,
            quando=datetime(2027, 1, 1, 12, 0, 0),
        )
        self.assertEqual(r3["pontos_creditados"], 1)
        self.assertEqual(r3["total_pontos"], 10)
        r4 = database.registrar_tentativa_quiz(
            cid, None, 5, 5, quando=datetime(2027, 1, 1, 13, 0, 0)
        )
        self.assertEqual(r4["pontos_creditados"], 0)
        r5 = database.registrar_tentativa_quiz(
            cid, "📖 Formação Litúrgica", 5, 5, vale_pontos=False,
            quando=datetime(2027, 1, 2, 9, 0, 0),
        )
        self.assertEqual(r5["pontos_creditados"], 0)
        self.assertEqual(database.pontos_quiz_hoje(cid, "2027-01-01"), 10)
        self.assertEqual(database.pontos_quiz_hoje(cid, "2027-01-02"), 0)
        self.assertEqual(database.listar_coroinhas()[0]["pontos_quiz"], 10)
        r6 = database.registrar_tentativa_quiz(
            cid, "📖 Formação Litúrgica", 2, 5,
            quando=datetime(2027, 1, 2, 10, 0, 0),
        )
        self.assertEqual(r6["pontos_creditados"], 2)
        self.assertEqual(r6["total_pontos"], 12)
        tentativas = database.listar_tentativas_quiz(cid)
        self.assertEqual(len(tentativas), 6)
        self.assertEqual([t["acertos"] for t in tentativas], [5, 4, 5, 5, 5, 2])
        self.assertEqual(tentativas[0]["nivel"], "🌱 Primeiros Passos")
        self.assertEqual(tentativas[3]["nivel"], "Todos os níveis")
        self.assertEqual(tentativas[2]["erros"], [])
        self.assertTrue(tentativas[0]["vale_pontos"])
        self.assertFalse(tentativas[4]["vale_pontos"])
        self.assertEqual(len(database.listar_tentativas_quiz()), 6)

    def test_validacoes_tentativa(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        for acertos, total in ((6, 5), (-1, 5), (1, 0), (True, 5)):
            with self.assertRaises(ValueError):
                database.registrar_tentativa_quiz(cid, "Nível", acertos, total)
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(cid, "Nível", 1, 5, erros=[-1])
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(cid, "Nível", 1, 5, erros=[82])
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(cid, "Nível", 1, 5, erros=[99])
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(cid, "Nível", 1, 5, erros="abc")
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(
                cid, "Nível", 1, 5, quando="data-invalida"
            )
        with self.assertRaises(ValueError):
            database.registrar_tentativa_quiz(9999, "Nível", 1, 5)
        with self.assertRaises(ValueError):
            database.pontos_quiz_hoje(cid, "2027-13-40")
        with self.assertRaises(ValueError):
            database.listar_tentativas_quiz("abc")
        self.assertEqual(database.listar_tentativas_quiz(cid), [])

    def test_vale_pontos_texto_data_normalizada_e_fuso_pastoral(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        r = database.registrar_tentativa_quiz(
            cid, "Nível", 5, 5, vale_pontos="false",
            quando=datetime(2027, 1, 1, 10, 0, 0),
        )
        self.assertFalse(r["vale_pontos"])
        self.assertEqual(r["pontos_creditados"], 0)
        r2 = database.registrar_tentativa_quiz(
            cid, "Nível", 3, 5, vale_pontos="0",
            quando=datetime(2027, 1, 1, 11, 0, 0),
        )
        self.assertEqual(r2["pontos_creditados"], 0)
        # "2027-1-1" é normalizado para "2027-01-01" ao consultar o dia.
        self.assertEqual(database.pontos_quiz_hoje(cid, "2027-1-1"), 0)
        r3 = database.registrar_tentativa_quiz(
            cid, "Nível", 2, 5, quando=datetime(2027, 1, 1, 12, 0, 0)
        )
        self.assertEqual(r3["pontos_creditados"], 2)
        self.assertEqual(database.pontos_quiz_hoje(cid, "2027-1-1"), 2)
        self.assertEqual(database.pontos_quiz_hoje(cid, "2027-01-01"), 2)

        # 01:00 UTC de 02/01 ainda é 22:00 de 01/01 em Brasília.
        from datetime import timezone

        data_hora_iso, data_iso = database._preparar_momento_quiz(
            datetime(2027, 1, 2, 1, 0, tzinfo=timezone.utc)
        )
        self.assertEqual(data_iso, "2027-01-01")
        self.assertEqual(data_hora_iso, "2027-01-01 22:00:00")
        agora = database._agora_pastoral()
        self.assertIsNotNone(agora.tzinfo)
        self.assertEqual(database._hoje_pastoral(), agora.date())


class TestGuiaProgressoBanco(BaseBancoTest):
    def test_progresso_guia_por_coroinha_e_geral(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        self.assertEqual(database.obter_progresso_guia(cid), {})
        self.assertTrue(
            database.definir_progresso_guia(cid, "cores::verde", "estudei")
        )
        self.assertTrue(
            database.definir_progresso_guia(cid, "cores::roxo", "Quero revisar")
        )
        self.assertEqual(
            database.obter_progresso_guia(cid),
            {"cores::verde": "estudei", "cores::roxo": "revisar"},
        )
        self.assertTrue(
            database.definir_progresso_guia(cid, "cores::verde", "revisar")
        )
        self.assertEqual(
            database.obter_progresso_guia(cid)["cores::verde"], "revisar"
        )
        self.assertFalse(
            database.definir_progresso_guia(cid, "cores::verde", None)
        )
        self.assertNotIn("cores::verde", database.obter_progresso_guia(cid))
        self.assertTrue(
            database.definir_progresso_guia(0, "cores::branco_dourado", "estudei")
        )
        self.assertEqual(
            database.obter_progresso_guia(), {"cores::branco_dourado": "estudei"}
        )
        with self.assertRaises(ValueError):
            database.definir_progresso_guia(cid, "cores::verde", "invalido")
        with self.assertRaises(ValueError):
            database.definir_progresso_guia(cid, "", "estudei")
        with self.assertRaises(ValueError):
            database.definir_progresso_guia(9999, "cores::verde", "estudei")
        with self.assertRaises(ValueError):
            database.obter_progresso_guia(-5)

    def test_excluir_coroinha_limpa_tabelas_novas(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        database.registrar_tentativa_quiz(cid, "Nível", 3, 5)
        database.definir_progresso_guia(cid, "cores::verde", "estudei")
        database.garantir_token_portal(cid)
        self.assertTrue(database.excluir_coroinha(cid))
        self.assertEqual(database.listar_tentativas_quiz(cid), [])
        self.assertEqual(database.obter_progresso_guia(cid), {})
        self.assertIsNone(database.obter_token_portal(cid))


class TestPortalLinksBanco(BaseBancoTest):
    def test_tokens_opacos_idempotentes_e_rotacao(self) -> None:
        cid = database.adicionar_coroinha("Ana")
        self.assertIsNone(database.obter_token_portal(cid))
        token1 = database.garantir_token_portal(cid)
        self.assertGreaterEqual(len(token1), 16)
        self.assertNotEqual(token1, str(cid))
        self.assertEqual(database.garantir_token_portal(cid), token1)
        self.assertEqual(database.obter_token_portal(cid), token1)
        self.assertEqual(database.coroinha_por_token_portal(token1)["id"], cid)
        token2 = database.gerar_novo_token_portal(cid)
        self.assertNotEqual(token2, token1)
        self.assertIsNone(database.coroinha_por_token_portal(token1))
        self.assertEqual(database.coroinha_por_token_portal(token2)["nome"], "Ana")
        self.assertIsNone(database.coroinha_por_token_portal(""))
        self.assertIsNone(database.coroinha_por_token_portal("curto"))
        self.assertIsNone(database.coroinha_por_token_portal("x" * 20 + "!"))
        with self.assertRaises(ValueError):
            database.garantir_token_portal(9999)
        with self.assertRaises(ValueError):
            database.gerar_novo_token_portal(9999)


if __name__ == "__main__":
    unittest.main(verbosity=2)
