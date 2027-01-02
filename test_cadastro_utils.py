# -*- coding: utf-8 -*-
"""Testes das funções puras da aba Cadastro de Coroinhas."""

from __future__ import annotations

import unittest
from datetime import date

import cadastro_utils as cu


def _coroinha(**extras):
    base = {
        "id": 1,
        "nome": "Ana Clara",
        "data_nascimento": "2014-05-10",
        "data_ingresso": "2024-01-15",
        "nome_pai": "João",
        "nome_mae": "Maria",
        "telefone_pais": "(11) 99999-1111",
        "foto_path": "fotos/ana.png",
        "ativo": 1,
        "nivel_experiencia": "Intermediário",
        "restricoes_dias": None,
        "cargo": "Coroinha",
        "tamanho_tunica": "M",
        "pontos_quiz": 10,
    }
    base.update(extras)
    return base


class TestPendencias(unittest.TestCase):
    def test_cadastro_completo_nao_tem_pendencias(self) -> None:
        self.assertEqual(cu.pendencias_coroinha(_coroinha()), [])

    def test_lista_campos_faltantes(self) -> None:
        incompleto = _coroinha(
            telefone_pais="",
            foto_path=None,
            data_nascimento=None,
            data_ingresso="",
            nome_pai=None,
            nome_mae="",
        )
        self.assertEqual(
            cu.pendencias_coroinha(incompleto),
            [
                "Sem telefone dos pais",
                "Sem foto",
                "Sem data de nascimento",
                "Sem data de ingresso",
                "Sem nome do pai",
                "Sem nome da mãe",
            ],
        )

    def test_resumo_pendencias_conta_por_tipo(self) -> None:
        coroinhas = [
            _coroinha(id=1),
            _coroinha(id=2, nome="Bruno", telefone_pais=None, foto_path=""),
            _coroinha(id=3, nome="Carla", telefone_pais="", nome_mae=""),
        ]
        resumo = cu.resumo_pendencias(coroinhas)
        self.assertEqual(resumo["Sem telefone dos pais"], 2)
        self.assertEqual(resumo["Sem foto"], 1)
        self.assertEqual(resumo["Sem nome da mãe"], 1)
        self.assertEqual(resumo["Sem data de ingresso"], 0)


class TestFiltros(unittest.TestCase):
    def setUp(self) -> None:
        self.hoje = date(2027, 1, 1)
        self.coroinhas = [
            _coroinha(
                id=1,
                nome="Ágata Souza",
                data_nascimento="2014-01-20",
                data_ingresso="2024-01-15",
                nivel_experiencia="Iniciante",
                restricoes_dias="Apenas Domingos",
                cargo="Coroinha",
            ),
            _coroinha(
                id=2,
                nome="Bruno Lima",
                data_nascimento="2012-07-10",
                data_ingresso="2020-03-01",
                nivel_experiencia="Experiente",
                restricoes_dias="Apenas Sábados",
                cargo="Cerimoniário(a)",
                ativo=0,
            ),
            _coroinha(
                id=3,
                nome="Carla Dias",
                data_nascimento="2013-03-05",
                data_ingresso="2026-11-01",
                nivel_experiencia="Intermediário",
                restricoes_dias=None,
                cargo="Coordenador(a)",
                telefone_pais=None,
            ),
            _coroinha(
                id=4,
                nome="Diego Alves",
                data_nascimento="2015-01-30",
                data_ingresso="2026-12-20",
                nivel_experiencia="Iniciante",
                restricoes_dias="Todos os dias",
                cargo="Coroinha",
                foto_path=None,
            ),
        ]

    def _nomes(self, lista):
        return [c["nome"] for c in lista]

    def test_busca_ignora_acentos_e_varios_termos(self) -> None:
        filtrados = cu.filtrar_coroinhas(self.coroinhas, busca="agata souza")
        self.assertEqual(self._nomes(filtrados), ["Ágata Souza"])
        por_mae = cu.filtrar_coroinhas(self.coroinhas, busca="maria")
        self.assertEqual(len(por_mae), 4)
        por_telefone = cu.filtrar_coroinhas(
            self.coroinhas, busca="11999991111"
        )
        self.assertEqual(
            self._nomes(por_telefone),
            ["Ágata Souza", "Bruno Lima", "Diego Alves"],
        )

    def test_filtros_novatos_veteranos_cargos(self) -> None:
        novatos = cu.filtrar_coroinhas(
            self.coroinhas, filtro_rapido=cu.FILTRO_NOVATOS, hoje=self.hoje
        )
        self.assertEqual(self._nomes(novatos), ["Carla Dias", "Diego Alves"])
        veteranos = cu.filtrar_coroinhas(
            self.coroinhas, filtro_rapido=cu.FILTRO_VETERANOS, hoje=self.hoje
        )
        self.assertEqual(self._nomes(veteranos), ["Bruno Lima"])
        cerimoniarios = cu.filtrar_coroinhas(
            self.coroinhas, filtro_rapido=cu.FILTRO_CERIMONIARIOS
        )
        self.assertEqual(self._nomes(cerimoniarios), ["Bruno Lima"])
        coordenadores = cu.filtrar_coroinhas(
            self.coroinhas, filtro_rapido=cu.FILTRO_COORDENADORES
        )
        self.assertEqual(self._nomes(coordenadores), ["Carla Dias"])

    def test_filtro_pendentes_e_aniversariantes_do_mes(self) -> None:
        pendentes = cu.filtrar_coroinhas(
            self.coroinhas, filtro_rapido=cu.FILTRO_PENDENTES
        )
        self.assertEqual(self._nomes(pendentes), ["Carla Dias", "Diego Alves"])
        aniversariantes = cu.filtrar_coroinhas(
            self.coroinhas,
            filtro_rapido=cu.FILTRO_ANIVERSARIANTES,
            hoje=self.hoje,
        )
        self.assertEqual(
            self._nomes(aniversariantes),
            ["Ágata Souza", "Diego Alves"],
        )

    def test_filtros_de_status_nivel_e_disponibilidade(self) -> None:
        inativos = cu.filtrar_coroinhas(
            self.coroinhas, status=cu.STATUS_INATIVOS
        )
        self.assertEqual(self._nomes(inativos), ["Bruno Lima"])
        ativos = cu.filtrar_coroinhas(self.coroinhas, status=cu.STATUS_ATIVOS)
        self.assertEqual(len(ativos), 3)
        iniciantes = cu.filtrar_coroinhas(
            self.coroinhas, nivel="Iniciante"
        )
        self.assertEqual(self._nomes(iniciantes), ["Ágata Souza", "Diego Alves"])
        sabados = cu.filtrar_coroinhas(
            self.coroinhas, disponibilidade="Apenas Sábados"
        )
        self.assertEqual(self._nomes(sabados), ["Bruno Lima"])
        todos_os_dias = cu.filtrar_coroinhas(
            self.coroinhas, disponibilidade="Todos os dias"
        )
        self.assertEqual(self._nomes(todos_os_dias), ["Carla Dias", "Diego Alves"])

    def test_filtros_combinados(self) -> None:
        filtrados = cu.filtrar_coroinhas(
            self.coroinhas,
            busca="dias",
            filtro_rapido=cu.FILTRO_NOVATOS,
            status=cu.STATUS_ATIVOS,
            nivel="Intermediário",
            disponibilidade="Todos os dias",
            hoje=self.hoje,
        )
        self.assertEqual(self._nomes(filtrados), ["Carla Dias"])


class TestOrdenacaoEAniversario(unittest.TestCase):
    def test_ordenar_por_nome_sem_acentos(self) -> None:
        coroinhas = [
            _coroinha(id=1, nome="Bruno"),
            _coroinha(id=2, nome="Ágata"),
            _coroinha(id=3, nome="Carla"),
        ]
        ordenados = cu.ordenar_coroinhas(coroinhas, cu.ORDENAR_NOME)
        self.assertEqual(
            [c["nome"] for c in ordenados], ["Ágata", "Bruno", "Carla"]
        )

    def test_ordenar_por_aniversario_proximo(self) -> None:
        hoje = date(2027, 1, 10)
        coroinhas = [
            _coroinha(id=1, nome="Sem data", data_nascimento=None),
            _coroinha(id=2, nome="Julho", data_nascimento="2012-07-10"),
            _coroinha(id=3, nome="Janeiro", data_nascimento="2014-01-20"),
            _coroinha(id=4, nome="Hoje", data_nascimento="2013-01-10"),
        ]
        ordenados = cu.ordenar_coroinhas(
            coroinhas, cu.ORDENAR_ANIVERSARIO, hoje=hoje
        )
        self.assertEqual(
            [c["nome"] for c in ordenados],
            ["Hoje", "Janeiro", "Julho", "Sem data"],
        )

    def test_ordenar_por_mais_recentes_e_tempo_de_pastoral(self) -> None:
        coroinhas = [
            _coroinha(id=1, nome="Antigo", data_ingresso="2019-01-01"),
            _coroinha(id=3, nome="Recente", data_ingresso=None),
            _coroinha(id=2, nome="Medio", data_ingresso="2023-06-01"),
        ]
        por_id = cu.ordenar_coroinhas(coroinhas, cu.ORDENAR_RECENTES)
        self.assertEqual([c["id"] for c in por_id], [3, 2, 1])
        por_tempo = cu.ordenar_coroinhas(
            coroinhas, cu.ORDENAR_TEMPO_PASTORAL
        )
        self.assertEqual(
            [c["nome"] for c in por_tempo], ["Antigo", "Medio", "Recente"]
        )

    def test_proximo_aniversario(self) -> None:
        self.assertEqual(
            cu.proximo_aniversario("2014-01-20", date(2027, 1, 1)),
            (date(2027, 1, 20), 19),
        )
        self.assertEqual(
            cu.proximo_aniversario("2014-01-01", date(2027, 1, 1)),
            (date(2027, 1, 1), 0),
        )
        self.assertEqual(
            cu.proximo_aniversario("2014-12-25", date(2027, 1, 1)),
            (date(2027, 12, 25), 358),
        )
        self.assertEqual(
            cu.proximo_aniversario("2012-02-29", date(2027, 2, 1)),
            (date(2027, 2, 28), 27),
        )
        self.assertIsNone(cu.proximo_aniversario(None, date(2027, 1, 1)))


class TestResumoFicha(unittest.TestCase):
    def setUp(self) -> None:
        self.hoje = date(2027, 1, 1)
        self.coroinha = _coroinha(id=7, data_nascimento="2014-01-20")
        self.participacoes = [
            {
                "id": 1,
                "escala_id": 10,
                "coroinha_id": 7,
                "data_missa": "2026-12-20",
                "capela": "Matriz",
                "funcao": "Cruz",
                "status": "Presente",
            },
            {
                # Mesma missa, outra função: não pode contar duas vezes.
                "id": 2,
                "escala_id": 10,
                "coroinha_id": 7,
                "data_missa": "2026-12-20",
                "capela": "Matriz",
                "funcao": "Missal",
                "status": "Faltou",
            },
            {
                "id": 3,
                "escala_id": 11,
                "coroinha_id": 7,
                "data_missa": "2026-12-27",
                "capela": "Capela",
                "funcao": "Turíbulo",
                "status": "Faltou",
            },
            {
                "id": 4,
                "escala_id": 12,
                "coroinha_id": 7,
                "data_missa": "2027-01-03",
                "capela": "Matriz",
                "funcao": "Cruz",
                "status": "Presente",
            },
            {
                "id": 5,
                "escala_id": 13,
                "coroinha_id": 99,
                "data_missa": "2026-12-25",
                "capela": "Matriz",
                "funcao": "Cruz",
                "status": "Presente",
            },
        ]
        self.reunioes = [
            {"id": 1, "data_reuniao": "2026-11-10", "tema": "Ensaio"},
            {"id": 2, "data_reuniao": "2026-12-15", "tema": "Formação"},
        ]
        self.presencas = [
            {"id": 1, "reuniao_id": 1, "coroinha_id": 7, "presente": 1},
            {"id": 2, "reuniao_id": 2, "coroinha_id": 7, "presente": 0},
            {"id": 3, "reuniao_id": 1, "coroinha_id": 99, "presente": 1},
        ]

    def test_resumo_sem_item_do_ranking(self) -> None:
        resumo = cu.resumo_ficha(
            self.coroinha,
            None,
            self.participacoes,
            self.reunioes,
            self.presencas,
            hoje=self.hoje,
        )
        self.assertEqual(resumo["presentes"], 1)
        self.assertEqual(resumo["substituicoes"], 0)
        self.assertEqual(resumo["faltas"], 1)
        self.assertEqual(resumo["serviu"], 1)
        self.assertEqual(resumo["taxa_presenca"], 50.0)
        self.assertEqual(resumo["reunioes_presentes"], 1)
        self.assertEqual(resumo["total_reunioes"], 2)
        self.assertEqual(resumo["taxa_reunioes"], 50.0)
        self.assertEqual(resumo["pontos_quiz"], 10)
        self.assertEqual(resumo["ultima_missa"]["data"], "2026-12-27")
        self.assertEqual(resumo["ultima_missa"]["status"], "Faltou")
        self.assertEqual(resumo["proxima_missa"]["data"], "2027-01-03")
        self.assertEqual(resumo["ultima_reuniao"]["tema"], "Ensaio")
        self.assertEqual(resumo["ultima_reuniao"]["data"], "2026-11-10")
        self.assertEqual(
            resumo["proximo_aniversario"], {"data": "2027-01-20", "dias": 19}
        )

    def test_resumo_usa_item_do_ranking_e_medalhas(self) -> None:
        item = {
            "presentes": 10,
            "substituicoes": 2,
            "faltas": 1,
            "serviu": 12,
            "taxa_presenca": 92.3,
            "pontos_quiz": 30,
            "reunioes_presentes": 2,
            "medalhas": [{"id": "dez_missas", "nome": "10 Missas Servidas"}],
            "proxima_medalha": {"id": "vinte_cinco_missas", "restante": 13},
        }
        resumo = cu.resumo_ficha(
            self.coroinha,
            item,
            self.participacoes,
            self.reunioes,
            self.presencas,
            hoje=self.hoje,
        )
        self.assertEqual(resumo["serviu"], 1)
        self.assertEqual(resumo["taxa_presenca"], 50.0)
        self.assertEqual(resumo["pontos_quiz"], 30)
        self.assertEqual(len(resumo["medalhas"]), 1)
        self.assertEqual(resumo["proxima_medalha"]["restante"], 13)
        self.assertEqual(resumo["total_reunioes"], 2)
        self.assertEqual(resumo["reunioes_presentes"], 1)
        self.assertEqual(resumo["taxa_reunioes"], 50.0)

    def test_reunioes_consideram_ingresso_e_data_futura(self) -> None:
        coroinha = _coroinha(id=7, data_ingresso="2026-12-01")
        reunioes = [
            {"id": 1, "data_reuniao": "2026-11-01", "tema": "Antiga"},
            {"id": 2, "data_reuniao": "2026-12-15", "tema": "Válida"},
            {"id": 3, "data_reuniao": "2027-02-01", "tema": "Futura"},
        ]
        presencas = [
            {"id": 1, "reuniao_id": 1, "coroinha_id": 7, "presente": 1},
            {"id": 2, "reuniao_id": 2, "coroinha_id": 7, "presente": 1},
            {"id": 3, "reuniao_id": 3, "coroinha_id": 7, "presente": 1},
        ]
        resumo = cu.resumo_ficha(
            coroinha, None, [], reunioes, presencas, hoje=self.hoje
        )
        self.assertEqual(resumo["total_reunioes"], 1)
        self.assertEqual(resumo["reunioes_presentes"], 1)
        self.assertEqual(resumo["taxa_reunioes"], 100.0)
        self.assertEqual(resumo["ultima_reuniao"]["data"], "2026-12-15")
        self.assertEqual(resumo["ultima_reuniao"]["tema"], "Válida")

    def test_sem_participacoes(self) -> None:
        resumo = cu.resumo_ficha(
            _coroinha(id=5), None, [], [], [], hoje=self.hoje
        )
        self.assertEqual(resumo["serviu"], 0)
        self.assertEqual(resumo["taxa_presenca"], 0.0)
        self.assertIsNone(resumo["ultima_missa"])
        self.assertIsNone(resumo["proxima_missa"])
        self.assertIsNone(resumo["ultima_reuniao"])
        self.assertEqual(resumo["taxa_reunioes"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
