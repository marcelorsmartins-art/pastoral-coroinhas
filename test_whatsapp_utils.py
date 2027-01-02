# -*- coding: utf-8 -*-
"""Testes das mensagens e links de WhatsApp."""

from __future__ import annotations

import unittest
from datetime import date
from urllib.parse import parse_qs, unquote, urlparse

import whatsapp_utils as wu


class TestTelefoneEUrl(unittest.TestCase):
    def test_limpar_telefone_adiciona_55_e_remove_formatacao(self) -> None:
        self.assertEqual(wu.limpar_telefone_whatsapp("(41) 99999-0000"), "5541999990000")
        self.assertEqual(wu.limpar_telefone_whatsapp("+55 (41) 98888-7777"), "5541988887777")
        self.assertEqual(wu.limpar_telefone_whatsapp("41 98888-7777"), "5541988887777")
        self.assertEqual(wu.limpar_telefone_whatsapp("041 98888-7777"), "5541988887777")
        self.assertEqual(wu.limpar_telefone_whatsapp("  "), "")
        self.assertEqual(wu.limpar_telefone_whatsapp(None), "")

    def test_url_whatsapp_com_mensagem_codificada(self) -> None:
        url = wu.url_whatsapp("(41) 99999-0000", "Olá, tudo bem?")
        self.assertIsNotNone(url)
        self.assertTrue(url.startswith("https://wa.me/5541999990000?text="))
        parsed = urlparse(url)
        self.assertEqual(parsed.netloc, "wa.me")
        self.assertEqual(parsed.path, "/5541999990000")
        self.assertEqual(parse_qs(parsed.query)["text"][0], "Olá, tudo bem?")
        self.assertIsNone(wu.url_whatsapp("", "oi"))

    def test_url_compartilhar_sem_destinatario(self) -> None:
        url = wu.url_whatsapp_compartilhar("Feliz Aniversário!")
        self.assertTrue(url.startswith("https://wa.me/?text="))
        self.assertEqual(unquote(url.split("text=", 1)[1]), "Feliz Aniversário!")


class TestMensagens(unittest.TestCase):
    def test_formatar_data_curta(self) -> None:
        self.assertEqual(wu.formatar_data_curta(date(2026, 12, 29)), "29/12")
        self.assertEqual(wu.formatar_data_curta("2027-01-17"), "17/01")
        self.assertEqual(wu.formatar_data_curta("17/01/2027"), "17/01")
        self.assertEqual(wu.formatar_data_curta("17/01"), "17/01")

    def test_mensagem_escala_individual_exata(self) -> None:
        mensagem = wu.mensagem_escala_individual(
            "José",
            "Ana Clara",
            "Capela São Sebastião",
            date(2027, 1, 17),
            "Domingo",
            "Librífero",
        )
        self.assertEqual(
            mensagem,
            "Olá José! A paz de Cristo e o amor de Maria 🙏. O(a) Ana Clara está "
            "escalado(a) para servir na Capela São Sebastião no dia 17/01 (Domingo) "
            "na função de Librífero. Podemos confirmar a presença?",
        )
        self.assertEqual(
            wu.mensagem_escala_individual(
                "MARCELO ROBERTO DA SILVA MARTINS",
                "Luiza Sotoski Martins",
                "Capela São Sebastião",
                "2026-12-29",
                "Terça-feira",
                "Microfone",
            ),
            "Olá MARCELO ROBERTO DA SILVA MARTINS! A paz de Cristo e o amor de "
            "Maria 🙏. O(a) Luiza Sotoski Martins está escalado(a) para servir na "
            "Capela São Sebastião no dia 29/12 (Terça-feira) na função de "
            "Microfone. Podemos confirmar a presença?",
        )

    def test_nome_responsavel_e_descricao_pais(self) -> None:
        self.assertEqual(
            wu.nome_responsavel({"nome_pai": "José", "nome_mae": "Maria"}), "José"
        )
        self.assertEqual(
            wu.nome_responsavel({"nome_pai": "", "nome_mae": "Maria"}), "Maria"
        )
        self.assertEqual(wu.nome_responsavel({}), "Responsável")
        self.assertEqual(
            wu.descricao_pais({"nome_pai": "José", "nome_mae": "Maria"}),
            "Pai: José • Mãe: Maria",
        )
        self.assertEqual(
            wu.descricao_pais({"nome_pai": "", "nome_mae": ""}),
            "Pais/responsáveis não informados",
        )

    def test_mensagem_aniversario(self) -> None:
        mensagem = wu.mensagem_aniversario("Ana Clara")
        self.assertIn("Ana Clara", mensagem)
        self.assertIn("Feliz Aniversário!", mensagem)
        self.assertIn("São Tarcísio e São Sebastião", mensagem)
        personalizada = wu.mensagem_aniversario(
            "Ana Clara", "Que Nossa Senhora abençoe sempre a sua vida!"
        )
        self.assertIn("Ana Clara", personalizada)
        self.assertIn("Nossa Senhora", personalizada)
        self.assertNotIn("São Tarcísio", personalizada)

    def test_data_completa_e_dia_da_semana_reuniao(self) -> None:
        self.assertEqual(wu.formatar_data_completa("2027-01-17"), "17/01/2027")
        self.assertEqual(wu.formatar_data_completa(date(2027, 1, 17)), "17/01/2027")
        self.assertEqual(wu.dia_semana_reuniao("2027-01-17"), "Domingo")
        self.assertEqual(wu.dia_semana_reuniao("2026-03-08"), "Domingo")
        self.assertEqual(wu.dia_semana_reuniao("2026-03-09"), "Segunda-feira")
        self.assertEqual(wu.dia_semana_reuniao("data inválida"), "")
        self.assertEqual(wu.formatar_data_completa("data inválida"), "data inválida")

    def test_mensagem_convite_reuniao(self) -> None:
        mensagem = wu.mensagem_convite_reuniao(
            "José",
            "Ana Clara",
            date(2027, 1, 17),
            "Ensaio Festa de São Sebastião",
            "Levar a veste.",
        )
        self.assertEqual(
            mensagem,
            "Olá José! A paz de Cristo e o amor de Maria 🙏. Lembramos que haverá "
            "Ensaio Festa de São Sebastião no dia 17/01/2027 (Domingo). Contamos "
            "com a presença do(a) Ana Clara! Observações: Levar a veste.",
        )
        sem_obs = wu.mensagem_convite_reuniao(
            "", "", "2027-01-17", "   ", None
        )
        self.assertIn("Olá Responsável!", sem_obs)
        self.assertIn("no dia 17/01/2027 (Domingo)", sem_obs)
        self.assertIn("Reunião / Ensaio", sem_obs)
        self.assertIn("do(a) Coroinha!", sem_obs)
        self.assertNotIn("Observações:", sem_obs)

    def test_mensagem_reuniao_grupo(self) -> None:
        mensagem = wu.mensagem_reuniao_grupo(
            date(2027, 1, 17),
            "Formação Mensal",
            "Trazer a Bíblia",
            "Capela São Sebastião",
        )
        self.assertIn("PASTORAL DOS COROINHAS", mensagem)
        self.assertIn("17/01/2027 (Domingo)", mensagem)
        self.assertIn("*Tema:* Formação Mensal", mensagem)
        self.assertIn("*Local:* Capela São Sebastião", mensagem)
        self.assertIn("*Observações:* Trazer a Bíblia", mensagem)
        simples = wu.mensagem_reuniao_grupo("2027-01-17", "Ensaio")
        self.assertIn("Ensaio", simples)
        self.assertNotIn("*Local:*", simples)
        self.assertNotIn("*Observações:*", simples)


if __name__ == "__main__":
    unittest.main(verbosity=2)
