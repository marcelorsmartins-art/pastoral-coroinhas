# -*- coding: utf-8 -*-
"""Testes do Guia de Formação Litúrgica e do Quiz dos Coroinhas."""

from __future__ import annotations

import copy
import random
import re
import unittest
from pathlib import Path

import formacao
import quiz

BASE_DIR = Path(__file__).resolve().parent


def _termos_do_nome(nome: str) -> list[str]:
    """Separa nomes compostos ('Corporal, Sanguíneo e Pala') em termos."""
    partes = re.split(r"\s*(?:,|/|\(|\)|\bou\b|\be\b)\s*", str(nome))
    return [parte.strip() for parte in partes if parte.strip()]


class TestGuiaFormacao(unittest.TestCase):
    def test_guia_tem_6_categorias_na_ordem_e_com_as_quantidades(self) -> None:
        self.assertEqual(
            [categoria["titulo"] for categoria in formacao.CATEGORIAS_GUIA],
            [
                "Utensílios para a Eucaristia",
                "Objetos de Incensação, Purificação e Ritos",
                "Vestes Litúrgicas e Paramentos",
                "Mobiliário, Livros e Espaços da Igreja",
                "Partes da Santa Missa e Gestos do Coroinha",
                "Cores Litúrgicas",
            ],
        )
        self.assertEqual(
            [len(categoria["itens"]) for categoria in formacao.CATEGORIAS_GUIA],
            [9, 8, 7, 9, 6, 6],
        )
        for categoria in formacao.CATEGORIAS_GUIA:
            with self.subTest(categoria=categoria["titulo"]):
                self.assertTrue(categoria["id"].strip())
                self.assertTrue(categoria["icone"].strip())
                self.assertTrue(categoria["icone_secao"].strip())
                for item in categoria["itens"]:
                    with self.subTest(item=item["nome"]):
                        self.assertTrue(item["icone"].strip())
                        self.assertTrue(item["nome"].strip())
                        self.assertGreaterEqual(len(item["descricao"].strip()), 25)

    def test_itens_das_categorias_cobrem_todos_os_termos(self) -> None:
        por_id = {
            categoria["id"]: [item["nome"] for item in categoria["itens"]]
            for categoria in formacao.CATEGORIAS_GUIA
        }
        self.assertEqual(
            por_id["utensilios_eucaristia"],
            [
                "Cálice", "Patena", "Âmbula", "Cibório", "Teca", "Hóstia",
                "Galhetas", "Corporal, Sanguíneo e Pala", "Ostensório (Custódia)",
            ],
        )
        self.assertEqual(
            por_id["objetos_ritos"],
            [
                "Turíbulo", "Naveta", "Lavabo", "Caldeirinha e Asperges",
                "Sineta / Carrilhão", "Crucifixo / Cruz Processional",
                "Velas e Castiçais", "Vasos dos Santos Óleos",
            ],
        )
        self.assertEqual(
            por_id["vestes"],
            [
                "Alva ou Túnica", "Batina e Sobrepeliz", "Amito", "Cíngulo",
                "Estola", "Casula", "Dalmática",
            ],
        )
        self.assertEqual(
            por_id["mobiliario_livros"],
            [
                "Altar e Pedra D'Ara", "Credência", "Ambão", "Lecionário",
                "Evangeliário", "Missal Romano", "Sacrário (Tabernáculo)",
                "Faldistório", "Presbitério e Sacristia",
            ],
        )
        self.assertEqual(
            por_id["partes_missa"],
            [
                "Ritos Iniciais", "Liturgia da Palavra", "Ofertório",
                "Consagração", "Comunhão", "Ritos Finais",
            ],
        )
        self.assertEqual(len(formacao.OBJETOS_LITURGICOS), 9 + 8 + 7 + 9)
        etapas = formacao.PARTES_SANTA_MISSA
        self.assertTrue(all(etapa.get("quando") for etapa in etapas))
        self.assertTrue(any("coroinha" in etapa["descricao"].casefold() for etapa in etapas))

    def test_evangeliario_tem_slug_e_descricao_propria(self) -> None:
        item = formacao.objeto_por_nome("Evangeliário")
        self.assertIsNotNone(item)
        self.assertEqual(item["slug"], "evangeliario")
        self.assertEqual(item["imagem"], "evangeliario.jpg")
        self.assertIn("apenas os Evangelhos", item["descricao"])
        self.assertIn("procissão de entrada", item["descricao"])
        categoria = next(
            c for c in formacao.CATEGORIAS_GUIA
            if c["id"] == "mobiliario_livros"
        )
        nomes = [i["nome"] for i in categoria["itens"]]
        self.assertEqual(
            nomes.index("Evangeliário"), nomes.index("Lecionário") + 1
        )

    def test_33_itens_tem_foto_em_guia_imagens(self) -> None:
        itens_com_foto = [
            item
            for categoria in formacao.CATEGORIAS_GUIA
            for item in categoria["itens"]
            if item.get("imagem")
        ]
        self.assertEqual(len(itens_com_foto), 33)
        pasta = formacao.IMAGENS_GUIA_DIR
        self.assertTrue(pasta.is_dir())
        for item in itens_com_foto:
            with self.subTest(item=item["nome"], imagem=item["imagem"]):
                caminho = pasta / item["imagem"]
                self.assertTrue(caminho.is_file(), caminho)
                self.assertGreater(caminho.stat().st_size, 1000)
        arquivos = {caminho.name for caminho in pasta.glob("*.jpg")}
        self.assertEqual(arquivos, {item["imagem"] for item in itens_com_foto})

    def test_app_exibe_as_fotos_nos_cartoes_do_guia(self) -> None:
        import inspect

        import app

        fonte = inspect.getsource(app._render_guia_formacao)
        self.assertIn("_guia_imagem_data_uri", fonte)
        self.assertIn("pc-formacao-foto", fonte)
        uri = app._guia_imagem_data_uri("calice.jpg")
        self.assertTrue(uri.startswith("data:image/jpeg;base64,"))
        self.assertEqual(app._guia_imagem_data_uri("inexistente.jpg"), "")

    def test_seis_cores_liturgicas_com_significado_e_cor(self) -> None:
        nomes = [item["nome"] for item in formacao.CORES_LITURGICAS]
        self.assertEqual(
            nomes,
            ["Verde", "Roxo", "Branco/Dourado", "Vermelho", "Rosa", "Preto"],
        )
        for cor in formacao.CORES_LITURGICAS:
            with self.subTest(cor=cor["nome"]):
                self.assertTrue(cor["icone"].strip())
                self.assertTrue(cor["quando"].strip())
                self.assertGreaterEqual(len(cor["descricao"].strip()), 30)
                self.assertRegex(cor["cor_hex"], r"^#[0-9a-fA-F]{6}$")
        preto = formacao.cor_por_nome("Preto")
        self.assertIn("Sexta-feira Santa", preto["quando"])
        self.assertIn("exéquias", preto["quando"])

    def test_busca_por_nome_ignora_maiusculas_e_aceita_aliases(self) -> None:
        self.assertEqual(
            formacao.objeto_por_nome("turíbulo")["nome"], "Turíbulo"
        )
        self.assertEqual(formacao.objeto_por_nome("cálice")["nome"], "Cálice")
        self.assertEqual(formacao.objeto_por_nome("Manustérgio")["nome"], "Lavabo")
        self.assertEqual(formacao.objeto_por_nome("Missal")["nome"], "Missal Romano")
        self.assertEqual(
            formacao.objeto_por_nome("Pedra D'Ara")["nome"], "Altar e Pedra D'Ara"
        )
        self.assertEqual(
            formacao.objeto_por_nome("Tabernáculo")["nome"],
            "Sacrário (Tabernáculo)",
        )
        self.assertIsNone(formacao.objeto_por_nome("Guardanapo"))
        self.assertEqual(formacao.cor_por_nome("VERMELHO")["nome"], "Vermelho")
        self.assertEqual(
            formacao.cor_por_nome("Branco")["nome"], "Branco/Dourado"
        )
        self.assertEqual(formacao.cor_por_nome("PRETO")["nome"], "Preto")
        self.assertIsNone(formacao.cor_por_nome("Azul"))
        self.assertEqual(
            formacao.item_do_guia("partes_missa", "Consagração")["nome"],
            "Consagração",
        )


class TestQuiz(unittest.TestCase):
    def test_formacao_exporta_guia_e_as_82_perguntas_do_quiz(self) -> None:
        self.assertEqual(len(formacao.CATEGORIAS_GUIA), 6)
        self.assertEqual(formacao.PERGUNTAS, quiz.PERGUNTAS)
        self.assertEqual(len(formacao.PERGUNTAS), 82)
        self.assertEqual(len(formacao.PERGUNTAS_QUIZ), 82)
        self.assertEqual(formacao.NIVEIS_QUIZ, quiz.NIVEIS_QUIZ)

    def test_banco_tem_82_perguntas_validas_e_distintas(self) -> None:
        self.assertEqual(len(quiz.PERGUNTAS), 82)
        self.assertEqual(quiz.QUANTIDADE_POR_RODADA, 5)
        textos = set()
        for pergunta in quiz.PERGUNTAS:
            with self.subTest(pergunta=pergunta["pergunta"]):
                self.assertTrue(pergunta["pergunta"].strip())
                self.assertNotIn(pergunta["pergunta"], textos)
                textos.add(pergunta["pergunta"])
                self.assertIn(pergunta.get("nivel"), quiz.NIVEIS_QUIZ)
                alternativas = pergunta["alternativas"]
                self.assertEqual(len(alternativas), 4)
                self.assertEqual(len(set(alternativas)), 4)
                self.assertTrue(all(str(a).strip() for a in alternativas))
                self.assertIsInstance(pergunta["correta"], int)
                self.assertTrue(0 <= pergunta["correta"] < 4)
                self.assertGreaterEqual(len(pergunta["explicacao"].strip()), 20)

    def test_tres_niveis_com_ao_menos_20_perguntas_cada(self) -> None:
        self.assertEqual(len(quiz.NIVEIS_QUIZ), 3)
        self.assertIn(
            "🔥 Desafio dos Veteranos / Cerimoniários", quiz.NIVEIS_QUIZ
        )
        contagem = {
            nivel: sum(1 for p in quiz.PERGUNTAS if p["nivel"] == nivel)
            for nivel in quiz.NIVEIS_QUIZ
        }
        self.assertTrue(all(quantidade >= 20 for quantidade in contagem.values()))
        self.assertEqual(sum(contagem.values()), 82)
        self.assertEqual(
            len([p for p in quiz.PERGUNTAS if p["nivel"] == quiz.NIVEL_VETERANOS]),
            35,
        )

    def test_termos_especificos_aparecem_no_nivel_veteranos(self) -> None:
        veteranos = [
            p for p in quiz.PERGUNTAS if p["nivel"] == quiz.NIVEL_VETERANOS
        ]
        texto = " ".join(
            " ".join(
                (
                    p["pergunta"],
                    " ".join(p["alternativas"]),
                    p["explicacao"],
                )
            )
            for p in veteranos
        ).casefold()
        for termo in (
            "Teca",
            "Cibório",
            "Lavabo",
            "Lecionário",
            "Evangeliário",
            "Pedra D'Ara",
            "Amito",
            "Vasos dos Santos Óleos",
            "Faldistório",
        ):
            with self.subTest(termo=termo):
                self.assertIn(termo.casefold(), texto)

    def test_sorteia_5_perguntas_distintas_sem_repetir(self) -> None:
        for semente in range(20):
            rodada = quiz.sortear_perguntas(rng=random.Random(semente))
            self.assertEqual(len(rodada), 5)
            ids = [p["id"] for p in rodada]
            self.assertEqual(len(set(ids)), 5)
            self.assertTrue(all(0 <= i < len(quiz.PERGUNTAS) for i in ids))
            for pergunta in rodada:
                self.assertEqual(len(pergunta["alternativas"]), 4)
                self.assertTrue(0 <= pergunta["correta"] < 4)

    def test_sorteio_por_nivel_respeita_o_nivel(self) -> None:
        for nivel in quiz.NIVEIS_QUIZ:
            with self.subTest(nivel=nivel):
                rodada = quiz.sortear_perguntas(
                    quantidade=5, rng=random.Random(11), nivel=nivel
                )
                self.assertEqual(len(rodada), 5)
                self.assertTrue(all(p["nivel"] == nivel for p in rodada))

    def test_sorteio_embaralha_alternativas_mantendo_resposta_correta(self) -> None:
        original = copy.deepcopy(quiz.PERGUNTAS)
        rodada = quiz.sortear_perguntas(quantidade=82, rng=random.Random(7))
        self.assertEqual(len(rodada), 82)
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
            quiz.sortear_perguntas(83)
        with self.assertRaises(ValueError):
            quiz.sortear_perguntas("muitas")
        with self.assertRaises(ValueError):
            quiz.sortear_perguntas(nivel="Nível inexistente")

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

    def test_perguntas_cobrem_objetos_cores_etapas_e_livros_do_guia(self) -> None:
        todas = " ".join(
            " ".join(
                (
                    p["pergunta"],
                    " ".join(p["alternativas"]),
                    p["explicacao"],
                )
            )
            for p in quiz.PERGUNTAS
        ).casefold()
        for objeto in formacao.OBJETOS_LITURGICOS:
            for termo in _termos_do_nome(objeto["nome"]):
                with self.subTest(objeto=objeto["nome"], termo=termo):
                    self.assertIn(termo.casefold(), todas)
        for etapa in formacao.PARTES_SANTA_MISSA:
            with self.subTest(etapa=etapa["nome"]):
                self.assertIn(etapa["nome"].casefold(), todas)
        for cor in formacao.CORES_LITURGICAS:
            for termo in _termos_do_nome(cor["nome"]):
                with self.subTest(cor=cor["nome"], termo=termo):
                    self.assertIn(termo.casefold(), todas)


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
            sql, re.compile(r"tamanho_tunica\s+text\s+default\s+'Não informada'", re.IGNORECASE)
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
