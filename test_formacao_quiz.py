# -*- coding: utf-8 -*-
"""Testes do guia de formação litúrgica e do Quiz dos Coroinhas."""

from __future__ import annotations

import copy
import random
import re
import unittest
from pathlib import Path

import formacao
import quiz

BASE_DIR = Path(__file__).resolve().parent


class TestGuiaFormacao(unittest.TestCase):
    def test_nove_objetos_do_altar_com_icone_e_explicacao(self) -> None:
        nomes = [item["nome"] for item in formacao.OBJETOS_LITURGICOS]
        self.assertEqual(
            nomes,
            [
                "Turíbulo", "Naveta", "Credência", "Galhetas", "Corporal",
                "Sanguíneo", "Pala", "Manustérgio", "Missal",
            ],
        )
        self.assertEqual(len(nomes), 9)
        for item in formacao.OBJETOS_LITURGICOS:
            with self.subTest(objeto=item["nome"]):
                self.assertTrue(item["icone"].strip())
                self.assertGreaterEqual(len(item["descricao"].strip()), 30)

    def test_cinco_cores_liturgicas_com_significado_e_cor(self) -> None:
        nomes = [item["nome"] for item in formacao.CORES_LITURGICAS]
        self.assertEqual(nomes, ["Verde", "Roxo", "Branco", "Vermelho", "Rosa"])
        for cor in formacao.CORES_LITURGICAS:
            with self.subTest(cor=cor["nome"]):
                self.assertTrue(cor["icone"].strip())
                self.assertTrue(cor["quando"].strip())
                self.assertGreaterEqual(len(cor["descricao"].strip()), 30)
                self.assertRegex(cor["cor_hex"], r"^#[0-9a-fA-F]{6}$")

    def test_busca_por_nome_ignora_maiusculas(self) -> None:
        self.assertEqual(
            formacao.objeto_por_nome("turíbulo")["nome"], "Turíbulo"
        )
        self.assertEqual(formacao.cor_por_nome("VERMELHO")["nome"], "Vermelho")
        self.assertIsNone(formacao.objeto_por_nome("Cálice"))
        self.assertIsNone(formacao.cor_por_nome("Azul"))


class TestQuiz(unittest.TestCase):
    def test_banco_tem_15_perguntas_validas_e_distintas(self) -> None:
        self.assertEqual(len(quiz.PERGUNTAS), 15)
        self.assertEqual(quiz.QUANTIDADE_POR_RODADA, 5)
        textos = set()
        for pergunta in quiz.PERGUNTAS:
            with self.subTest(pergunta=pergunta["pergunta"]):
                self.assertTrue(pergunta["pergunta"].strip())
                self.assertNotIn(pergunta["pergunta"], textos)
                textos.add(pergunta["pergunta"])
                alternativas = pergunta["alternativas"]
                self.assertEqual(len(alternativas), 4)
                self.assertEqual(len(set(alternativas)), 4)
                self.assertTrue(all(str(a).strip() for a in alternativas))
                self.assertIsInstance(pergunta["correta"], int)
                self.assertTrue(0 <= pergunta["correta"] < 4)
                self.assertGreaterEqual(len(pergunta["explicacao"].strip()), 20)

    def test_sorteia_5_perguntas_distintas_sem_repetir(self) -> None:
        for semente in range(20):
            rodada = quiz.sortear_perguntas(rng=random.Random(semente))
            self.assertEqual(len(rodada), 5)
            ids = [p["id"] for p in rodada]
            self.assertEqual(len(set(ids)), 5)
            self.assertTrue(all(0 <= i < 15 for i in ids))
            for pergunta in rodada:
                self.assertEqual(len(pergunta["alternativas"]), 4)
                self.assertTrue(0 <= pergunta["correta"] < 4)

    def test_sorteio_embaralha_alternativas_mantendo_resposta_correta(self) -> None:
        original = copy.deepcopy(quiz.PERGUNTAS)
        rodada = quiz.sortear_perguntas(quantidade=15, rng=random.Random(7))
        self.assertEqual(len(rodada), 15)
        self.assertEqual(quiz.PERGUNTAS, original)  # não altera o banco
        for pergunta in rodada:
            base = quiz.PERGUNTAS[pergunta["id"]]
            self.assertEqual(
                sorted(pergunta["alternativas"]), sorted(base["alternativas"])
            )
            self.assertEqual(
                pergunta["alternativas"][pergunta["correta"]],
                base["alternativas"][base["correta"]],
            )

    def test_sorteio_reproducivel_com_mesma_semente(self) -> None:
        primeira = quiz.sortear_perguntas(rng=random.Random(123))
        segunda = quiz.sortear_perguntas(rng=random.Random(123))
        self.assertEqual(primeira, segunda)

    def test_sorteio_quantidades_invalidas(self) -> None:
        with self.assertRaises(ValueError):
            quiz.sortear_perguntas(0)
        with self.assertRaises(ValueError):
            quiz.sortear_perguntas(16)
        with self.assertRaises(ValueError):
            quiz.sortear_perguntas("muitas")

    def test_corrigir_resposta_e_calcular_acertos(self) -> None:
        pergunta = {
            "alternativas": ("A", "B", "C", "D"),
            "correta": 2,
        }
        self.assertTrue(quiz.corrigir_resposta(pergunta, 2))
        self.assertTrue(quiz.corrigir_resposta(pergunta, "2"))
        self.assertFalse(quiz.corrigir_resposta(pergunta, 0))
        self.assertFalse(quiz.corrigir_resposta(pergunta, None))
        self.assertFalse(quiz.corrigir_resposta(pergunta, True))
        self.assertFalse(quiz.corrigir_resposta(pergunta, 9))
        self.assertFalse(quiz.corrigir_resposta(pergunta, "x"))
        self.assertFalse(quiz.corrigir_resposta({}, 0))
        self.assertEqual(
            quiz.calcular_acertos([True, False, True, True, False]), 3
        )
        self.assertEqual(quiz.calcular_acertos([]), 0)

    def test_perguntas_cobrem_objetos_e_cores_do_guia(self) -> None:
        todas = " ".join(
            " ".join(p["alternativas"]) + " " + p["pergunta"]
            for p in quiz.PERGUNTAS
        ).casefold()
        for objeto in formacao.OBJETOS_LITURGICOS:
            self.assertIn(objeto["nome"].casefold(), todas)
        for cor in formacao.CORES_LITURGICAS:
            self.assertIn(cor["nome"].casefold(), todas)


class TestMigracaoV3(unittest.TestCase):
    def test_arquivo_migracao_v3_tem_alter_table(self) -> None:
        caminho = BASE_DIR / "supabase_migration_v3.sql"
        self.assertTrue(caminho.is_file())
        sql = caminho.read_text(encoding="utf-8")
        self.assertIn(
            "ALTER TABLE coroinhas\n"
            "    ADD COLUMN IF NOT EXISTS pontos_quiz INTEGER DEFAULT 0;",
            sql,
        )
        self.assertIn("NOTIFY pgrst, 'reload schema';", sql)

    def test_schema_tambem_tem_pontos_quiz(self) -> None:
        sql = (BASE_DIR / "supabase_schema.sql").read_text(encoding="utf-8")
        self.assertRegex(
            sql, re.compile(r"pontos_quiz\s+integer\s+default\s+0", re.IGNORECASE)
        )
        self.assertRegex(
            sql,
            re.compile(
                r"add column if not exists pontos_quiz\s+integer\s+default\s+0",
                re.IGNORECASE,
            ),
        )


class TestMigracaoV4(unittest.TestCase):
    def test_arquivo_migracao_v4_tem_coluna_e_tabela_caixa(self) -> None:
        caminho = BASE_DIR / "supabase_migration_v4.sql"
        self.assertTrue(caminho.is_file())
        sql = caminho.read_text(encoding="utf-8")
        self.assertIn("tamanho_tunica", sql)
        self.assertIn("caixa_pastoral", sql)
        self.assertIn("NOTIFY pgrst, 'reload schema';", sql)

    def test_schema_tambem_tem_tamanho_tunica_e_caixa_pastoral(self) -> None:
        sql = (BASE_DIR / "supabase_schema.sql").read_text(encoding="utf-8")
        self.assertRegex(
            sql,
            re.compile(r"tamanho_tunica\s+text\s+default\s+'Não informada'", re.IGNORECASE),
        )
        self.assertRegex(
            sql, re.compile(r"create table if not exists public\.caixa_pastoral", re.IGNORECASE)
        )


class TestMigracaoV5(unittest.TestCase):
    def test_arquivo_migracao_v5_tem_reunioes_e_presencas(self) -> None:
        caminho = BASE_DIR / "supabase_migration_v5.sql"
        self.assertTrue(caminho.is_file())
        sql = caminho.read_text(encoding="utf-8")
        self.assertIn("public.reunioes", sql)
        self.assertIn("public.presencas_reunioes", sql)
        self.assertIn("presente INTEGER NOT NULL DEFAULT 1", sql)
        self.assertIn("NOTIFY pgrst, 'reload schema';", sql)

    def test_schema_tambem_tem_reunioes_e_presencas(self) -> None:
        sql = (BASE_DIR / "supabase_schema.sql").read_text(encoding="utf-8")
        self.assertRegex(
            sql, re.compile(r"create table if not exists public\.reunioes", re.IGNORECASE)
        )
        self.assertRegex(
            sql,
            re.compile(
                r"create table if not exists public\.presencas_reunioes",
                re.IGNORECASE,
            ),
        )


class TestMigracaoV6(unittest.TestCase):
    def test_arquivo_migracao_v6_tem_data_ingresso(self) -> None:
        caminho = BASE_DIR / "supabase_migration_v6.sql"
        self.assertTrue(caminho.is_file())
        sql = caminho.read_text(encoding="utf-8")
        self.assertIn(
            "ADD COLUMN IF NOT EXISTS data_ingresso TEXT",
            sql,
        )
        self.assertIn("NOTIFY pgrst, 'reload schema';", sql)

    def test_schema_tambem_tem_data_ingresso(self) -> None:
        sql = (BASE_DIR / "supabase_schema.sql").read_text(encoding="utf-8")
        self.assertRegex(
            sql, re.compile(r"data_ingresso\s+text", re.IGNORECASE)
        )
        self.assertRegex(
            sql,
            re.compile(
                r"add column if not exists data_ingresso\s+text",
                re.IGNORECASE,
            ),
        )


if __name__ == "__main__":
    unittest.main()
