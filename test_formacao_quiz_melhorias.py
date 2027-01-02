# -*- coding: utf-8 -*-
"""Testes das 9 melhorias da aba Formação & Quiz.

Cobre as funções puras de ``formacao_utils``, os relatórios PDF/CSV de
Formação e do painel do Álbum, a migração v9 e os textos/estruturas da
interface no ``app.py``.
"""

from __future__ import annotations

import inspect
import random
import unittest
from pathlib import Path

import formacao
import formacao_utils as fu
import quiz
import relatorio_album as ralb
import relatorio_formacao as rform

BASE_DIR = Path(__file__).resolve().parent


class TestMapaPerguntasGuia(unittest.TestCase):
    def test_mapa_cobre_as_82_perguntas_e_todos_os_itens_existem(self) -> None:
        self.assertEqual(fu.TOTAL_ITENS_GUIA, 45)
        self.assertEqual(len(fu.todos_itens_guia()), 45)
        self.assertEqual(len(fu.MAPA_GUIA_PERGUNTAS), 82)
        self.assertEqual(
            set(fu.MAPA_GUIA_PERGUNTAS.keys()), set(range(82))
        )
        for indice in range(82):
            with self.subTest(indice=indice):
                info = fu.mapa_pergunta_guia(indice)
                self.assertIsNotNone(info)
                self.assertIsNotNone(info["item"])
                self.assertEqual(info["item"]["nome"], info["item_nome"])
                self.assertEqual(info["pergunta_id"], indice)
                self.assertTrue(info["categoria_titulo"])
                self.assertTrue(info["item_id"].startswith(info["categoria_id"] + "::"))
        self.assertIsNone(fu.mapa_pergunta_guia(999))
        self.assertIsNone(fu.mapa_pergunta_guia("abc"))

    def test_ids_estaveis_dos_itens_e_busca_por_id(self) -> None:
        self.assertEqual(
            fu.item_id_guia("cores", "Branco/Dourado"),
            "cores::branco_dourado",
        )
        self.assertEqual(
            fu.item_id_guia("utensilios_eucaristia", "Cálice"),
            "utensilios_eucaristia::calice",
        )
        item = fu.item_guia_por_id("cores::verde")
        self.assertIsNotNone(item)
        self.assertEqual(item["nome"], "Verde")
        self.assertEqual(item["categoria_id"], "cores")
        self.assertIsNone(fu.item_guia_por_id("cores::inexistente"))

    def test_mini_quiz_por_categoria(self) -> None:
        esperados = [16, 13, 10, 17, 20, 6]
        self.assertEqual(
            [len(fu.perguntas_da_categoria(c["id"])) for c in formacao.CATEGORIAS_GUIA],
            esperados,
        )
        for categoria in formacao.CATEGORIAS_GUIA:
            with self.subTest(categoria=categoria["id"]):
                mini = fu.sortear_mini_quiz(
                    categoria["id"], 3, rng=random.Random(7)
                )
                self.assertEqual(len(mini), 3)
                for pergunta in mini:
                    info = fu.mapa_pergunta_guia(pergunta["id"])
                    self.assertEqual(info["categoria_id"], categoria["id"])
                    self.assertIn(pergunta["correta"], range(len(pergunta["alternativas"])))
                    base = quiz.PERGUNTAS[pergunta["id"]]
                    self.assertEqual(
                        pergunta["alternativas"][pergunta["correta"]],
                        base["alternativas"][base["correta"]],
                    )
                self.assertEqual(len(fu.sortear_mini_quiz(categoria["id"], 1)), 1)
        with self.assertRaises(ValueError):
            fu.sortear_mini_quiz("cores", 0)
        with self.assertRaises(ValueError):
            fu.sortear_mini_quiz("cores", 4)
        with self.assertRaises(ValueError):
            fu.sortear_mini_quiz("nao_existe", 1)


class TestBuscaGuia(unittest.TestCase):
    def test_busca_sem_acentos_e_por_categoria(self) -> None:
        nomes_calice = [i["nome"] for i in fu.buscar_itens_guia("calice")]
        self.assertIn("Cálice", nomes_calice)
        self.assertEqual(
            [i["nome"] for i in fu.buscar_itens_guia("CÁLICE")],
            nomes_calice,
        )
        self.assertIn(
            "Lavabo", [i["nome"] for i in fu.buscar_itens_guia("manustergio")]
        )
        self.assertEqual(len(fu.buscar_itens_guia("")), 45)
        self.assertEqual(len(fu.buscar_itens_guia("  ")), 45)
        self.assertEqual(
            len(fu.buscar_itens_guia("", "utensilios_eucaristia")), 9
        )
        self.assertEqual(len(fu.buscar_itens_guia("", "todas")), 45)
        verdes = fu.buscar_itens_guia("verde", "cores")
        self.assertEqual([i["nome"] for i in verdes], ["Verde"])
        self.assertEqual(fu.buscar_itens_guia("xyzabc"), [])
        with self.assertRaises(ValueError):
            fu.buscar_itens_guia("verde", "categoria_inexistente")

    def test_progresso_dos_45_itens(self) -> None:
        vazio = fu.progresso_guia(None)
        self.assertEqual(vazio["total"], 45)
        self.assertEqual(vazio["estudados"], 0)
        self.assertEqual(vazio["percentual"], 0.0)
        progresso = fu.progresso_guia(
            {
                "cores::verde": "estudei",
                "cores::roxo": "revisar",
                "cores::preto": "estudei",
                "cores::rosa": "valor_invalido",
                "x::y": "estudei",
            }
        )
        self.assertEqual(progresso["total"], 45)
        self.assertEqual(progresso["estudados"], 2)
        self.assertEqual(progresso["revisar"], 1)
        self.assertEqual(progresso["pendentes"], 42)
        self.assertEqual(progresso["percentual"], 4.4)
        self.assertNotIn("cores::rosa", progresso["marcacoes"])
        self.assertNotIn("x::y", progresso["marcacoes"])


class TestPontuacaoEEstatisticas(unittest.TestCase):
    def test_calcular_pontos_rodada_com_limite_diario(self) -> None:
        self.assertEqual(fu.LIMITE_PONTOS_DIA, 10)
        self.assertEqual(fu.calcular_pontos_rodada(5, 0), 5)
        self.assertEqual(fu.calcular_pontos_rodada(5, 8), 2)
        self.assertEqual(fu.calcular_pontos_rodada(5, 10), 0)
        self.assertEqual(fu.calcular_pontos_rodada(5, 12), 0)
        self.assertEqual(fu.calcular_pontos_rodada(0, 0), 0)
        self.assertEqual(
            fu.calcular_pontos_rodada(5, 0, vale_pontos=False), 0
        )
        self.assertEqual(fu.calcular_pontos_rodada("abc", 0), 0)
        self.assertEqual(
            fu.calcular_pontos_rodada(5, 0, limite=3), 3
        )

    def test_estatisticas_quiz_evolucao_niveis_e_erros(self) -> None:
        tentativas = [
            {
                "id": 1,
                "data_hora": "2027-01-01 10:00:00",
                "nivel": "🌱 Primeiros Passos",
                "acertos": 3,
                "total": 5,
                "vale_pontos": True,
                "pontos_creditados": 3,
                "erros": [0, 1],
            },
            {
                "id": 2,
                "data_hora": "2027-01-01 11:00:00",
                "nivel": "🌱 Primeiros Passos",
                "acertos": 5,
                "total": 5,
                "vale_pontos": True,
                "pontos_creditados": 5,
                "erros_json": "[]",
            },
            {
                "id": 3,
                "data_hora": "2027-01-01 12:00:00",
                "nivel": "🔥 Desafio dos Veteranos / Cerimoniários",
                "acertos": 2,
                "total": 5,
                "vale_pontos": False,
                "pontos_creditados": 0,
                "erros": "[0, 2, 99]",
            },
        ]
        stats = fu.estatisticas_quiz(tentativas)
        self.assertEqual(stats["total_tentativas"], 3)
        self.assertEqual(stats["total_acertos"], 10)
        self.assertEqual(stats["total_perguntas"], 15)
        self.assertEqual(stats["percentual_medio"], 66.7)
        self.assertEqual(
            stats["melhor_resultado"],
            {
                "acertos": 5,
                "total": 5,
                "percentual": 100.0,
                "nivel": "🌱 Primeiros Passos",
                "data_hora": "2027-01-01 11:00:00",
            },
        )
        self.assertEqual(
            [e["percentual"] for e in stats["evolucao"]], [60.0, 100.0, 40.0]
        )
        self.assertEqual(
            list(stats["por_nivel"].keys()),
            [quiz.NIVEL_INICIANTE, "🔥 Desafio dos Veteranos / Cerimoniários"],
        )
        self.assertEqual(stats["por_nivel"][quiz.NIVEL_INICIANTE]["tentativas"], 2)
        self.assertEqual(stats["por_nivel"][quiz.NIVEL_INICIANTE]["acertos"], 8)
        self.assertEqual(
            stats["por_nivel"][quiz.NIVEL_INICIANTE]["percentual"], 80.0
        )
        mais_erradas = stats["perguntas_mais_erradas"]
        self.assertEqual(
            [(item["pergunta_id"], item["erros"]) for item in mais_erradas],
            [(0, 2), (1, 1), (2, 1)],
        )
        self.assertEqual(
            mais_erradas[0]["resposta_correta"],
            quiz.PERGUNTAS[0]["alternativas"][quiz.PERGUNTAS[0]["correta"]],
        )
        vazio = fu.estatisticas_quiz(None)
        self.assertEqual(vazio["total_tentativas"], 0)
        self.assertIsNone(vazio["melhor_resultado"])
        self.assertEqual(vazio["evolucao"], [])

    def test_montar_perguntas_por_ids_para_refazer_erradas(self) -> None:
        rodada = quiz.montar_perguntas_por_ids(
            [2, 2, -1, 99, "x", "5"], rng=random.Random(3)
        )
        self.assertEqual([p["id"] for p in rodada], [2, 5])
        for pergunta in rodada:
            base = quiz.PERGUNTAS[pergunta["id"]]
            self.assertEqual(
                pergunta["alternativas"][pergunta["correta"]],
                base["alternativas"][base["correta"]],
            )
        self.assertEqual(quiz.montar_perguntas_por_ids([]), [])


class TestRelatoriosFormacaoAlbum(unittest.TestCase):
    def test_pdfs_do_guia_e_do_modo_estudo(self) -> None:
        pdf_guia = rform.gerar_pdf_guia_resumido()
        self.assertTrue(pdf_guia.startswith(b"%PDF"))
        self.assertGreater(len(pdf_guia), 10000)
        pdf_estudo = rform.gerar_pdf_modo_estudo()
        self.assertTrue(pdf_estudo.startswith(b"%PDF"))
        self.assertGreater(len(pdf_estudo), len(pdf_guia))
        pdf_parcial = rform.gerar_pdf_modo_estudo(
            capela="Capela Teste", perguntas=quiz.PERGUNTAS[:2]
        )
        self.assertTrue(pdf_parcial.startswith(b"%PDF"))
        self.assertEqual(rform._escapar("A & B <C>"), "A &amp; B &lt;C&gt;")
        sem_nivel = [
            {"pergunta": "Sem nível?", "alternativas": ["A", "B"], "correta": 1},
            {
                "pergunta": "Nível novo?",
                "nivel": "Nível Personalizado",
                "alternativas": ["A", "B"],
                "correta": 0,
            },
            dict(quiz.PERGUNTAS[0]),
        ]
        grupos = rform._agrupar_perguntas_por_nivel(sem_nivel)
        titulos = [titulo for titulo, _ in grupos]
        self.assertIn("Outras perguntas", titulos)
        self.assertIn("Nível Personalizado", titulos)
        total_agrupado = sum(len(lista) for _, lista in grupos)
        self.assertEqual(total_agrupado, 3)
        pdf_sem_nivel = rform.gerar_pdf_modo_estudo(
            perguntas=sem_nivel
        )
        self.assertTrue(pdf_sem_nivel.startswith(b"%PDF"))

    def test_painel_album_csv_e_pdf(self) -> None:
        coroinhas = [
            {
                "id": 2,
                "nome": "Bruno Souza",
                "cargo": "Coroinha",
                "pontos_quiz": 10,
                "ativo": 1,
            },
            {
                "id": 1,
                "nome": "Ana Clara",
                "cargo": "Cerimoniário(a)",
                "pontos_quiz": 0,
                "ativo": 1,
            },
        ]
        ranking = {
            1: {
                "serviu": 20,
                "substituicoes": 3,
                "reunioes_presentes": 2,
                "pontos_quiz": 10,
            },
            2: {
                "serviu": 6,
                "substituicoes": 1,
                "reunioes_presentes": 2,
                "pontos_quiz": 8,
            },
        }
        painel = ralb.montar_painel_album(coroinhas, ranking)
        self.assertEqual(painel["total_coroinhas"], 2)
        self.assertEqual([l["nome"] for l in painel["linhas"]], ["Ana Clara", "Bruno Souza"])
        ana, bruno = painel["linhas"]
        self.assertTrue(ana["completo"])
        self.assertIsNone(ana["proxima_titulo"])
        self.assertFalse(bruno["completo"])
        self.assertIsNotNone(bruno["proxima_titulo"])
        self.assertEqual(painel["completos"], 1)
        self.assertEqual(painel["total_possivel"], 40)
        self.assertEqual(
            painel["total_figurinhas"], ana["conquistadas"] + bruno["conquistadas"]
        )
        self.assertEqual(
            painel["percentual_coletivo"],
            round(painel["total_figurinhas"] / 40 * 100, 1),
        )

        csv_bytes = ralb.gerar_csv_painel_album(painel)
        self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
        texto = csv_bytes.decode("utf-8-sig")
        linhas = texto.strip().splitlines()
        self.assertEqual(
            linhas[0],
            "Nome;Cargo;Figurinhas Conquistadas;Total de Figurinhas;"
            "Percentual (%);Próxima Figurinha;Critério da Próxima;"
            "Falta para a Próxima",
        )
        self.assertIn("Ana Clara;Cerimoniário(a);20;20;100.0;Álbum completo", linhas[1])
        self.assertIn("Bruno Souza;Coroinha;", linhas[2])

        pdf_bytes = ralb.gerar_pdf_painel_album(painel)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        with self.assertRaises(ValueError):
            ralb.gerar_csv_painel_album([])
        with self.assertRaises(ValueError):
            ralb.gerar_pdf_painel_album([])

    def test_csv_neutraliza_formulas_e_aceita_lista(self) -> None:
        self.assertEqual(ralb._celula_csv("=SOMA(A1:A2)"), "'=SOMA(A1:A2)")
        self.assertEqual(ralb._celula_csv("+1+1"), "'+1+1")
        self.assertEqual(ralb._celula_csv("-2"), "'-2")
        self.assertEqual(ralb._celula_csv("@cmd"), "'@cmd")
        self.assertEqual(ralb._celula_csv("  =perigo"), "'  =perigo")
        self.assertEqual(ralb._celula_csv(" \t=1+1"), "' \t=1+1")
        self.assertEqual(ralb._celula_csv("\t=1"), "'\t=1")
        self.assertEqual(ralb._celula_csv("Texto normal"), "Texto normal")
        coroinhas = [
            {"id": 1, "nome": "=HYPERLINK(1)", "cargo": "Coroinha", "pontos_quiz": 0}
        ]
        csv_bytes = ralb.gerar_csv_painel_album(coroinhas, {})
        self.assertIn("'=HYPERLINK(1)", csv_bytes.decode("utf-8-sig"))


class TestMigracaoV9(unittest.TestCase):
    def test_migracao_v9_e_schema_tem_as_tres_tabelas(self) -> None:
        caminho = BASE_DIR / "supabase_migration_v9.sql"
        self.assertTrue(caminho.is_file())
        sql = caminho.read_text(encoding="utf-8").lower()
        for termo in (
            "create table if not exists public.quiz_tentativas",
            "create table if not exists public.guia_progresso",
            "create table if not exists public.portal_links",
            "unique (coroinha_id, item_id)",
            "token text not null unique",
            "quiz_tentativas_acertos_total check (acertos <= total)",
            "enable row level security",
            "notify pgrst",
        ):
            self.assertIn(termo, sql)
        schema = (BASE_DIR / "supabase_schema.sql").read_text(encoding="utf-8").lower()
        for tabela in ("quiz_tentativas", "guia_progresso", "portal_links"):
            self.assertIn(f"create table if not exists public.{tabela}", schema)
            self.assertIn(f"alter table public.{tabela} enable row level security", schema)


class TestAppFormacaoMelhorias(unittest.TestCase):
    def test_quiz_historico_pratica_e_estudo_no_guia_no_app(self) -> None:
        import app

        fonte_quiz = inspect.getsource(app._render_quiz_coroinhas)
        for trecho in (
            "registrar_tentativa_quiz",
            "Praticar sem valer pontos",
            "Refazer só as erradas",
            "Estudar no Guia",
            "montar_perguntas_por_ids",
            "_ir_para_guia",
        ):
            self.assertIn(trecho, fonte_quiz)
        self.assertIn(
            'st.session_state["pc_sub_abas_formacao"] = '
            "_ROTULOS_SUB_ABAS_FORMACAO[2]",
            inspect.getsource(app._ir_para_guia),
        )
        self.assertIn(
            'on_change="rerun"',
            inspect.getsource(app._render_formacao_quiz_conteudo),
        )
        self.assertIn(
            "_definir_flash",
            inspect.getsource(app._salvar_marcacao_guia),
        )
        fonte_stats = inspect.getsource(app._render_estatisticas_quiz)
        for trecho in (
            "estatisticas_quiz",
            "Histórico de tentativas",
            "perguntas_mais_erradas",
            "Taxa de acerto por nível",
            "line_chart",
        ):
            self.assertIn(trecho, fonte_stats)

    def test_guia_busca_progresso_mini_quiz_e_pdfs_no_app(self) -> None:
        import app

        fonte = inspect.getsource(app._render_guia_formacao)
        for trecho in (
            "Buscar no guia",
            "Filtrar por categoria",
            "buscar_itens_guia",
            "progresso_guia",
            "Já estudei",
            "Quero revisar",
            "Testar esta categoria",
            "Baixar Guia Resumido (PDF)",
            "Modo Estudo — 82 perguntas",
            "_salvar_marcacao_guia",
        ):
            self.assertIn(trecho, fonte)
        self.assertIn(
            "definir_progresso_guia",
            inspect.getsource(app._salvar_marcacao_guia),
        )

    def test_painel_album_tokens_e_portal_no_app(self) -> None:
        import app

        fonte_painel = inspect.getsource(app._render_painel_album_coordenacao)
        for trecho in (
            "montar_painel_album",
            "Exportar Painel em CSV",
            "Exportar Painel em PDF",
        ):
            self.assertIn(trecho, fonte_painel)
        fonte_coord = inspect.getsource(app._render_album_coordenacao)
        for trecho in (
            "garantir_token_portal",
            "gerar_novo_token_portal",
            "Gerar novo link",
            "_url_portal_publico_album",
        ):
            self.assertIn(trecho, fonte_coord)
        fonte_portal = inspect.getsource(app._render_portal_publico_album)
        self.assertIn("coroinha_por_token_portal", fonte_portal)
        self.assertIn("token_param", fonte_portal)
        fonte_main = inspect.getsource(app.main)
        self.assertIn('st.query_params.get("token", "")', fonte_main)
        self.assertNotIn('st.query_params.get("id"', fonte_main)
        fonte_aba_album = inspect.getsource(app._render_aba_album)
        self.assertIn("_render_painel_album_coordenacao(coroinhas, ranking_map)", fonte_aba_album)

    def test_css_album_responsivo_sem_largura_minima_fixa(self) -> None:
        import app

        css = app._CSS_ALBUM
        self.assertIn("grid-template-columns: repeat(5", css)
        self.assertIn("repeat(5, minmax(0, 1fr))", css)
        self.assertIn("@media (max-width: 760px)", css)
        self.assertIn("repeat(3, minmax(0, 1fr))", css)
        self.assertNotIn("min-width: 640px", css)


if __name__ == "__main__":
    unittest.main(verbosity=2)
