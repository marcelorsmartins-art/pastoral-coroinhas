# -*- coding: utf-8 -*-
"""Testes do Álbum de Figurinhas & Passaporte das Missas."""

from __future__ import annotations

import hashlib
import inspect
import unittest
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops, ImageStat

import album_figurinhas as album
import app
import card_generator as cg
import passaporte

TITULOS_OFICIAIS = [
    "Menino Jesus",
    "Anjo da Guarda",
    "Nossa Senhora Aparecida",
    "São Tarcísio",
    "São Sebastião",
    "Santa Teresinha",
    "São José",
    "Nossa Senhora de Fátima",
    "São Bento",
    "São Francisco de Assis",
    "Santa Luzia",
    "Santo Antônio",
    "Nossa Senhora das Graças",
    "São Domingos Sávio",
    "São Carlo Acutis",
    "Santa Clara de Assis",
    "São Miguel Arcanjo",
    "Nossa Senhora Auxiliadora",
    "Sagrado Coração de Jesus",
    "Jesus Cristo Rei",
]


def _saturacao_media(imagem: Image.Image) -> float:
    r, g, b = imagem.convert("RGB").split()
    maior = ImageChops.lighter(ImageChops.lighter(r, g), b)
    menor = ImageChops.darker(ImageChops.darker(r, g), b)
    return float(ImageStat.Stat(ImageChops.subtract(maior, menor)).mean[0])


class TestColecaoAlbum(unittest.TestCase):
    def test_colecao_tem_20_figurinhas_oficiais_na_ordem(self) -> None:
        self.assertEqual(album.TOTAL_FIGURINHAS, 20)
        self.assertEqual(album.COLUNAS_ALBUM, 5)
        self.assertEqual(album.LINHAS_ALBUM, 4)
        self.assertEqual(len(album.FIGURINHAS), 20)
        self.assertEqual([f["titulo"] for f in album.FIGURINHAS], TITULOS_OFICIAIS)
        self.assertEqual([f["numero"] for f in album.FIGURINHAS], list(range(1, 21)))
        self.assertEqual(len({f["id"] for f in album.FIGURINHAS}), 20)
        for figurinha in album.FIGURINHAS:
            self.assertTrue(figurinha["descricao"])
            self.assertTrue(figurinha["criterio"])
            self.assertTrue(figurinha["nome_curto"])
            self.assertTrue(figurinha["figura"])
            self.assertTrue(figurinha["simbolo"])
            self.assertIn("fundo", figurinha["cores"])
            self.assertIn("detalhe", figurinha["cores"])
        self.assertEqual(album.FIGURINHAS[0]["tipo"], "serviu")
        self.assertEqual(album.FIGURINHAS[0]["meta"], 1)
        self.assertEqual(album.FIGURINHAS[1]["tipo"], "substituicoes")
        self.assertEqual(album.FIGURINHAS[1]["meta"], 1)
        self.assertEqual(album.FIGURINHAS[6]["tipo"], "reunioes_presentes")
        self.assertEqual(album.FIGURINHAS[6]["meta"], 1)
        self.assertEqual(album.FIGURINHAS[10]["tipo"], "pontos_quiz")
        self.assertEqual(album.FIGURINHAS[10]["meta"], 5)
        self.assertEqual(album.FIGURINHAS[13]["tipo"], "reunioes_presentes")
        self.assertEqual(album.FIGURINHAS[13]["meta"], 2)
        self.assertEqual(album.FIGURINHAS[14]["tipo"], "pontos_quiz")
        self.assertEqual(album.FIGURINHAS[14]["meta"], 10)
        self.assertEqual(album.FIGURINHAS[16]["tipo"], "substituicoes")
        self.assertEqual(album.FIGURINHAS[16]["meta"], 3)
        self.assertEqual(album.FIGURINHAS[19]["tipo"], "todas_anteriores")
        self.assertEqual(album.FIGURINHAS[19]["meta"], 19)

    def test_normalizar_metricas(self) -> None:
        self.assertEqual(
            album.normalizar_metricas(None),
            {"serviu": 0, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 0},
        )
        self.assertEqual(
            album.normalizar_metricas(
                {"serviu": "4", "substituicoes": 2, "reunioes_presentes": 1, "pontos_quiz": 7}
            ),
            {"serviu": 4, "substituicoes": 2, "reunioes_presentes": 1, "pontos_quiz": 7},
        )
        # Sem "serviu", soma presentes + substituições.
        self.assertEqual(
            album.normalizar_metricas(
                {"presentes": 3, "substituicoes": 2, "reunioes": 1, "pontos": 5}
            ),
            {"serviu": 5, "substituicoes": 2, "reunioes_presentes": 1, "pontos_quiz": 5},
        )
        self.assertEqual(
            album.normalizar_metricas({"serviu": -5, "substituicoes": "x"}),
            {"serviu": 0, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 0},
        )

    def test_regras_de_desbloqueio_por_metrica(self) -> None:
        zero = album.avaliar_figurinhas({})
        self.assertEqual(len(zero), 20)
        self.assertFalse(any(item["desbloqueada"] for item in zero))
        self.assertEqual(zero[0]["texto_falta"], "Falta 1 missa")
        self.assertEqual(zero[1]["texto_falta"], "Falta 1 substituição")
        self.assertEqual(zero[6]["texto_falta"], "Falta 1 reunião/ensaio")
        self.assertEqual(zero[10]["texto_falta"], "Faltam 5 pontos no quiz")
        self.assertEqual(zero[19]["texto_falta"], "Faltam 19 figurinhas anteriores")
        self.assertEqual(album.resumo_album({})["desbloqueadas"], 0)

        uma_missa = album.avaliar_figurinhas({"serviu": 1})
        self.assertTrue(uma_missa[0]["desbloqueada"])
        self.assertFalse(uma_missa[2]["desbloqueada"])
        self.assertEqual(uma_missa[2]["texto_falta"], "Falta 1 missa")
        self.assertEqual(uma_missa[7]["texto_falta"], "Faltam 5 missas")
        self.assertEqual(uma_missa[19]["texto_falta"], "Faltam 18 figurinhas anteriores")

        duas = album.avaliar_figurinhas({"serviu": 2, "substituicoes": 1})
        self.assertTrue(duas[0]["desbloqueada"])
        self.assertTrue(duas[1]["desbloqueada"])  # Anjo da Guarda: 1 substituição
        self.assertTrue(duas[2]["desbloqueada"])  # Aparecida: 2 missas
        self.assertFalse(duas[3]["desbloqueada"])
        self.assertEqual(duas[3]["texto_falta"], "Falta 1 missa")

        # Cada regra específica libera a sua figurinha.
        reuniao = album.avaliar_figurinhas({"reunioes_presentes": 1})
        self.assertTrue(reuniao[6]["desbloqueada"])
        self.assertFalse(reuniao[13]["desbloqueada"])
        self.assertEqual(reuniao[13]["texto_falta"], "Falta 1 reunião/ensaio")

        quiz5 = album.avaliar_figurinhas({"pontos_quiz": 5})
        self.assertTrue(quiz5[10]["desbloqueada"])
        self.assertFalse(quiz5[14]["desbloqueada"])
        self.assertEqual(quiz5[14]["texto_falta"], "Faltam 5 pontos no quiz")

        sub3 = album.avaliar_figurinhas({"substituicoes": 3})
        self.assertTrue(sub3[1]["desbloqueada"])
        self.assertTrue(sub3[16]["desbloqueada"])

        reun2_quiz10 = album.avaliar_figurinhas(
            {"reunioes_presentes": 2, "pontos_quiz": 10}
        )
        self.assertTrue(reun2_quiz10[13]["desbloqueada"])
        self.assertTrue(reun2_quiz10[14]["desbloqueada"])

    def test_metas_de_missas_e_figurinha_final(self) -> None:
        esperados = {
            1: [1],
            2: [1, 3],
            3: [1, 3, 4],
            5: [1, 3, 4, 5, 6],
            10: [1, 3, 4, 5, 6, 8, 9, 10, 12],
            20: [1, 3, 4, 5, 6, 8, 9, 10, 12, 13, 16, 18, 19],
        }
        for serviu, numeros in esperados.items():
            avaliadas = album.avaliar_figurinhas({"serviu": serviu})
            desbloqueadas = [f["numero"] for f in avaliadas if f["desbloqueada"]]
            self.assertEqual(desbloqueadas, numeros, f"serviu={serviu}")

        # Com 18 das 19 anteriores, a 20 continua bloqueada.
        metricas_18 = {
            "serviu": 15,
            "substituicoes": 3,
            "reunioes_presentes": 2,
            "pontos_quiz": 10,
        }
        avaliadas = album.avaliar_figurinhas(metricas_18)
        self.assertEqual(
            [f["numero"] for f in avaliadas if f["desbloqueada"]],
            list(range(1, 18)),
        )
        self.assertFalse(avaliadas[17]["desbloqueada"])
        self.assertEqual(avaliadas[17]["texto_falta"], "Faltam 3 missas")
        self.assertFalse(avaliadas[19]["desbloqueada"])
        self.assertEqual(avaliadas[19]["texto_falta"], "Faltam 2 figurinhas anteriores")

        # Faltando apenas a 19, a 20 informa que falta 1 figurinha anterior.
        metricas_quase = dict(metricas_18, serviu=18)
        avaliadas = album.avaliar_figurinhas(metricas_quase)
        self.assertEqual(
            [f["numero"] for f in avaliadas if f["desbloqueada"]],
            list(range(1, 19)),
        )
        self.assertEqual(avaliadas[18]["texto_falta"], "Faltam 2 missas")
        self.assertEqual(avaliadas[19]["texto_falta"], "Falta 1 figurinha anterior")

        # Com todas as 19 anteriores, a 20 (Jesus Cristo Rei) é liberada.
        metricas_19 = dict(metricas_18, serviu=20)
        avaliadas = album.avaliar_figurinhas(metricas_19)
        self.assertEqual(album.resumo_album(metricas_19)["desbloqueadas"], 20)
        self.assertTrue(all(f["desbloqueada"] for f in avaliadas))
        self.assertEqual(avaliadas[19]["texto_falta"], "")
        self.assertEqual(album.resumo_album(metricas_19)["percentual"], 100.0)
        self.assertIsNone(album.proxima_figurinha(avaliadas))

    def test_textos_de_falta_singular_e_plural(self) -> None:
        avaliadas = album.avaliar_figurinhas({"serviu": 4})
        self.assertEqual(avaliadas[7]["texto_falta"], "Faltam 2 missas")
        self.assertEqual(avaliadas[8]["texto_falta"], "Faltam 3 missas")
        resumo = album.resumo_album({"serviu": 4})
        self.assertEqual(resumo["total"], 20)
        self.assertEqual(resumo["desbloqueadas"], 4)
        self.assertEqual(resumo["faltam"], 16)
        self.assertEqual(resumo["percentual"], 20.0)
        proxima = album.proxima_figurinha(avaliadas)
        self.assertIsNotNone(proxima)
        self.assertEqual(proxima["numero"], 2)
        self.assertEqual(album.figurinha_por_numero(20)["titulo"], "Jesus Cristo Rei")
        with self.assertRaises(ValueError):
            album.figurinha_por_numero(0)
        with self.assertRaises(ValueError):
            album.figurinha_por_numero(21)

    def test_mensagem_do_album(self) -> None:
        mensagem = album.montar_mensagem_album(
            "Ana Clara", {"serviu": 1, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 0}
        )
        self.assertIn("ANA CLARA", mensagem)
        self.assertIn("1 de 20 figurinhas conquistadas", mensagem)
        self.assertIn("Faltam 19 figurinhas", mensagem)
        self.assertIn("Capela São Sebastião", mensagem)
        completa = album.montar_mensagem_album(
            "Ana Clara",
            {"serviu": 20, "substituicoes": 3, "reunioes_presentes": 2, "pontos_quiz": 10},
        )
        self.assertIn("20 de 20 figurinhas conquistadas", completa)
        self.assertIn("álbum está completo", completa)


class TestIlustracoesEImagemAlbum(unittest.TestCase):
    def test_as_20_artes_sacras_oficiais_existem(self) -> None:
        self.assertTrue(album.IMAGENS_DIR.is_dir())
        for numero in range(1, 21):
            caminho = album.caminho_imagem(numero)
            self.assertTrue(caminho.is_file(), f"Arte ausente: {caminho}")
            with Image.open(caminho) as arte:
                self.assertGreaterEqual(arte.size[0], 400)
                self.assertGreaterEqual(arte.size[1], 400)
        self.assertEqual(album.caminho_imagem(1).name, "01_menino_jesus.jpg")
        self.assertEqual(album.caminho_imagem(20).name, "20_jesus_cristo_rei.jpg")
        self.assertEqual(len(list(album.IMAGENS_DIR.glob("*.jpg"))), 20)

    def test_20_estampas_distintas_desbloqueadas_e_bloqueadas(self) -> None:
        hashes_coloridas: set[str] = set()
        for numero in range(1, 21):
            colorida = cg.gerar_figurinha_album(numero, desbloqueada=True, largura=140)
            self.assertEqual(colorida.size, (140, 196))
            self.assertEqual(colorida.mode, "RGBA")
            hashes_coloridas.add(hashlib.sha256(colorida.tobytes()).hexdigest())

            bloqueada = cg.gerar_figurinha_album(
                numero, desbloqueada=False, texto_falta="Faltam 2 missas", largura=140
            )
            self.assertEqual(bloqueada.size, (140, 196))
            # Bloqueada fica em sépia (muito menos colorida) e é diferente.
            self.assertLess(
                _saturacao_media(bloqueada),
                _saturacao_media(colorida) - 3.0,
                f"Figurinha {numero} bloqueada deveria estar em sépia",
            )
            self.assertNotEqual(colorida.tobytes(), bloqueada.tobytes())
        self.assertEqual(len(hashes_coloridas), 20)

    def test_png_da_figurinha_e_cache_por_status(self) -> None:
        png_ok = cg.gerar_figurinha_album_png(1, desbloqueada=True, largura=120)
        png_bloq = cg.gerar_figurinha_album_png(
            1, desbloqueada=False, texto_falta="Falta 1 missa", largura=120
        )
        self.assertTrue(png_ok.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(png_bloq.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertNotEqual(png_ok, png_bloq)
        with self.assertRaises(ValueError):
            cg.gerar_figurinha_album(25)
        with self.assertRaises(ValueError):
            cg.gerar_figurinha_album_png(0)

    def test_aceita_dicionario_avaliado_como_figurinha(self) -> None:
        avaliada = album.avaliar_figurinhas({"serviu": 1})[0]
        imagem = cg.gerar_figurinha_album(avaliada, largura=120)
        self.assertEqual(imagem.size, (120, 168))
        bloqueada = album.avaliar_figurinhas({"serviu": 1})[2]
        imagem_bloq = cg.gerar_figurinha_album(bloqueada, largura=120)
        self.assertNotEqual(imagem.tobytes(), imagem_bloq.tobytes())

    def test_imagem_album_1080x1350_retrato(self) -> None:
        parciais = {
            "serviu": 12,
            "substituicoes": 2,
            "reunioes_presentes": 1,
            "pontos_quiz": 7,
        }
        completa = {
            "serviu": 20,
            "substituicoes": 3,
            "reunioes_presentes": 2,
            "pontos_quiz": 10,
        }
        hashes: set[str] = set()
        for metricas in (parciais, completa):
            imagem, png = cg.gerar_imagem_album(
                "Ana Clara de Souza", metricas, capela="Capela São Sebastião"
            )
            self.assertEqual(imagem.size, (1080, 1350))
            self.assertEqual(imagem.mode, "RGB")
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(png), 100_000)
            desvio = ImageStat.Stat(imagem.convert("L")).stddev[0]
            self.assertGreater(desvio, 15)
            hashes.add(hashlib.sha256(imagem.tobytes()).hexdigest())
        self.assertEqual(len(hashes), 2)

        # Também aceita o status já avaliado e nome vazio.
        imagem, _ = cg.gerar_imagem_album(
            "", None, status=album.avaliar_figurinhas(completa)
        )
        self.assertEqual(imagem.size, (1080, 1350))


class TestPassaportePDF(unittest.TestCase):
    def _abrir_pdf(self, pdf: bytes):
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf[-160:])
        documento = pymupdf.open(stream=pdf, filetype="pdf")
        self.assertEqual(
            (round(documento[0].rect.width, 2), round(documento[0].rect.height, 2)),
            (595.28, 841.89),
        )
        return documento

    def test_passaporte_um_coroinha_4_cartoes_com_20_quadrinhos(self) -> None:
        pdf = passaporte.gerar_passaporte_pdf("Ana Clara de Souza")
        documento = self._abrir_pdf(pdf)
        self.assertEqual(documento.page_count, 1)
        texto = documento[0].get_text()
        self.assertEqual(texto.count("Ana Clara de Souza"), 4)
        self.assertEqual(texto.count("PASSAPORTE DAS MISSÕES"), 4)
        self.assertEqual(texto.count("Cole aqui os adesivos"), 4)
        for numero in ("1", "2", "3", "10", "19", "20"):
            self.assertIn(numero, texto)
        for nome_curto in (
            "Menino Jesus", "Anjo da Guarda", "São Tarcísio", "São Bento",
            "Santa Clara", "Jesus Cristo Rei",
        ):
            self.assertIn(nome_curto, texto)
        documento.close()

    def test_passaporte_varios_coroinhas_4_por_folha(self) -> None:
        nomes = ["Ana Clara", "Bia", "Caio", "Duda", "Eva"]
        pdf = passaporte.gerar_passaporte_pdf(nomes)
        documento = self._abrir_pdf(pdf)
        self.assertEqual(documento.page_count, 2)
        texto_p1 = documento[0].get_text()
        texto_p2 = documento[1].get_text()
        for nome in nomes[:4]:
            self.assertIn(nome, texto_p1)
        self.assertNotIn("Eva", texto_p1)
        self.assertIn("Eva", texto_p2)
        self.assertEqual(texto_p2.count("Nome:"), 3)
        self.assertEqual(texto_p1.count("PASSAPORTE DAS MISSÕES"), 4)
        documento.close()

        # Sem preencher os espaços restantes, a última página fica só com Eva.
        pdf_sem = passaporte.gerar_passaporte_pdf(nomes, repetir_para_preencher=False)
        documento = self._abrir_pdf(pdf_sem)
        self.assertEqual(documento.page_count, 2)
        self.assertNotIn("Nome:", documento[1].get_text())
        documento.close()

    def test_passaporte_aceita_dicts_e_valida_entrada(self) -> None:
        pdf = passaporte.gerar_passaporte_pdf(
            [{"nome": "Ana Clara"}, {"nome": "Bia"}],
            capela="Capela São Sebastião",
        )
        documento = self._abrir_pdf(pdf)
        self.assertEqual(documento.page_count, 1)
        texto = documento[0].get_text()
        self.assertIn("Ana Clara", texto)
        self.assertIn("Bia", texto)
        self.assertEqual(texto.count("Nome:"), 2)
        documento.close()

        with self.assertRaises(ValueError):
            passaporte.gerar_passaporte_pdf([])
        with self.assertRaises(ValueError):
            passaporte.gerar_passaporte_pdf(None)
        self.assertEqual(
            passaporte.nome_arquivo_passaporte("Ana Clara de Souza"),
            "passaporte_missoes_ana_clara_de_souza.pdf",
        )


class TestAlbumApp(unittest.TestCase):
    def test_metricas_do_coroinha_com_ranking(self) -> None:
        coroinha = {"id": 7, "nome": "Ana", "pontos_quiz": 2}
        ranking = {
            7: {
                "coroinha_id": 7,
                "serviu": 6,
                "substituicoes": 1,
                "reunioes_presentes": 2,
                "pontos_quiz": 8,
            }
        }
        self.assertEqual(
            app._metricas_album_de_coroinha(coroinha, ranking),
            {"serviu": 6, "substituicoes": 1, "reunioes_presentes": 2, "pontos_quiz": 8},
        )
        # Sem ranking, usa os pontos de quiz do cadastro e zera o restante.
        self.assertEqual(
            app._metricas_album_de_coroinha(coroinha, {}),
            {"serviu": 0, "substituicoes": 0, "reunioes_presentes": 0, "pontos_quiz": 2},
        )

    def test_html_da_grade_5x4_com_20_cartoes(self) -> None:
        avaliadas = album.avaliar_figurinhas(
            {"serviu": 4, "substituicoes": 1, "reunioes_presentes": 0, "pontos_quiz": 0}
        )
        html = app._html_grid_album(avaliadas)
        self.assertEqual(html.count('class="pc-album-card'), 20)
        self.assertEqual(html.count("pc-album-card--unlocked"), 5)
        self.assertEqual(html.count("pc-album-card--locked"), 15)
        self.assertEqual(html.count("data:image/png;base64,"), 20)
        self.assertIn("grid-template-columns: repeat(5", app._CSS_ALBUM)
        self.assertIn("repeat(5, minmax(0, 1fr))", app._CSS_ALBUM)
        self.assertIn("pc-album-grid", html)
        self.assertIn("Faltam 2 missas", html)

    def test_uri_e_metricas_para_download(self) -> None:
        uri = app._figurinha_album_data_uri(1, True, "", 120)
        self.assertTrue(uri.startswith("data:image/png;base64,"))
        self.assertEqual(
            app._tupla_metricas_album(
                {"serviu": 1, "substituicoes": 2, "reunioes_presentes": 3, "pontos_quiz": 4}
            ),
            (1, 2, 3, 4),
        )
        self.assertEqual(app._slug_album("Ana Clara de Souza"), "ana_clara_de_souza")
        self.assertIn(
            "?portal=album&token=token-seguro-123",
            app._url_portal_publico_album("token-seguro-123"),
        )

    def test_rotas_e_textos_do_album_no_app(self) -> None:
        fonte = Path(app.__file__).read_text(encoding="utf-8")
        self.assertIn("_render_formacao_quiz_conteudo", fonte)
        self.assertIn("?portal=album&token=", fonte)
        self.assertNotIn("?portal=album&id=", fonte)
        self.assertIn("_render_portal_publico_album", fonte)
        self.assertIn("20 figurinhas", fonte)
        self.assertIn("4 cartões por folha", fonte)
        self.assertEqual(
            app._ROTULOS_SUB_ABAS_FORMACAO,
            (
                "Álbum de 20 Figurinhas & Passaporte",
                "Quiz dos Coroinhas",
                "Guia de Formação Litúrgica",
            ),
        )

    def test_album_virou_sub_aba_de_formacao_e_quiz(self) -> None:
        fonte = Path(app.__file__).read_text(encoding="utf-8")
        fonte_formacao = inspect.getsource(app._render_aba_formacao)
        self.assertIn("_render_formacao_quiz_conteudo()", fonte_formacao)
        fonte_conteudo = inspect.getsource(app._render_formacao_quiz_conteudo)
        self.assertIn("_ROTULOS_SUB_ABAS_FORMACAO", fonte_conteudo)
        for trecho in (
            "sub_album, sub_quiz, sub_guia = st.tabs(",
            "key=\"pc_sub_abas_formacao\"",
            "_render_aba_album()",
            "_render_quiz_coroinhas()",
            "_render_guia_formacao()",
        ):
            self.assertIn(trecho, fonte_conteudo)
        # A aba principal "Álbum & Passaporte" saiu do topo (6 abas originais).
        fonte_main = inspect.getsource(app.main)
        self.assertNotIn("Álbum & Passaporte", fonte_main)
        self.assertNotIn("aba_album", fonte_main)
        for rotulo in (
            "Escala & WhatsApp",
            "Chamada & Reuniões",
            "Ranking & Certificados",
            "Coroinhas",
            "Formação & Quiz",
            "Sacristia & Caixa",
        ):
            self.assertIn(f'"{rotulo}"', fonte_main)
        self.assertIn("key=\"pc_abas_principais\"", fonte_main)
        self.assertEqual(fonte.count("key=\"pc_sub_abas_formacao\""), 1)

    def test_portal_publico_usa_as_mesmas_3_sub_abas(self) -> None:
        fonte_portal = inspect.getsource(app._render_portal_publico_album)
        self.assertIn("_render_formacao_quiz_conteudo(", fonte_portal)
        self.assertIn("modo_publico=True", fonte_portal)
        self.assertIn("coroinha_publico=coroinha", fonte_portal)
        self.assertIn("metricas_publicas=metricas", fonte_portal)

    def test_album_tem_botoes_png_whatsapp_e_passaporte_pdf(self) -> None:
        fonte_corpo = inspect.getsource(app._render_album_corpo)
        self.assertIn("Baixar Imagem do Álbum (WhatsApp)", fonte_corpo)
        self.assertIn("Imprimir Passaporte PDF", fonte_corpo)
        self.assertIn("Enviar no WhatsApp dos Pais", fonte_corpo)
        self.assertIn("wu.url_whatsapp(", fonte_corpo)
        self.assertIn("wu.url_whatsapp_compartilhar(", fonte_corpo)


if __name__ == "__main__":
    unittest.main(verbosity=2)
