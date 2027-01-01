# -*- coding: utf-8 -*-
"""Testes das funções puras da aba Ranking & Performance."""

from __future__ import annotations

import unittest
from datetime import date

import ranking_utils as ru


def _item(
    cid: int,
    nome: str,
    serviu: int = 0,
    substituicoes: int = 0,
    faltas: int = 0,
    reunioes: int = 0,
    quiz: int = 0,
    total_registros: int | None = None,
    taxa: float | None = None,
    proxima: dict | None = None,
) -> dict:
    if total_registros is None:
        total_registros = serviu + faltas
    if taxa is None:
        taxa = round(serviu / total_registros * 100, 1) if total_registros else 0.0
    return {
        "coroinha_id": cid,
        "nome": nome,
        "ativo": 1,
        "presentes": serviu - substituicoes,
        "substituicoes": substituicoes,
        "faltas": faltas,
        "serviu": serviu,
        "total_registros": total_registros,
        "taxa_presenca": taxa,
        "pontos_quiz": quiz,
        "reunioes_presentes": reunioes,
        "medalhas": [],
        "proxima_medalha": proxima,
    }


class TestResolverPeriodo(unittest.TestCase):
    def test_todo_o_periodo(self) -> None:
        dados = ru.resolver_periodo("Todo o período", hoje=date(2026, 3, 15))
        self.assertIsNone(dados["data_inicio"])
        self.assertIsNone(dados["data_fim"])
        self.assertEqual(dados["periodo"], "Todo o período")
        self.assertEqual(dados["rotulo"], "Todo o período")

    def test_este_mes_inclui_fevereiro_bissexto_e_dezembro(self) -> None:
        fev = ru.resolver_periodo("Este mês", hoje=date(2024, 2, 10))
        self.assertEqual((fev["data_inicio"], fev["data_fim"]), ("2024-02-01", "2024-02-29"))
        self.assertEqual(fev["rotulo"], "02/2024")
        dez = ru.resolver_periodo("Este mês", hoje=date(2026, 12, 31))
        self.assertEqual((dez["data_inicio"], dez["data_fim"]), ("2026-12-01", "2026-12-31"))

    def test_este_ano(self) -> None:
        dados = ru.resolver_periodo("Este ano", hoje=date(2026, 7, 4))
        self.assertEqual(dados["data_inicio"], "2026-01-01")
        self.assertEqual(dados["data_fim"], "2026-12-31")
        self.assertEqual(dados["rotulo"], "2026")

    def test_personalizado_aceita_date_e_texto(self) -> None:
        dados = ru.resolver_periodo(
            "Personalizado", date(2026, 1, 5), "28/02/2026", hoje=date(2026, 3, 1)
        )
        self.assertEqual(dados["data_inicio"], "2026-01-05")
        self.assertEqual(dados["data_fim"], "2026-02-28")
        self.assertEqual(dados["rotulo"], "05/01/2026 a 28/02/2026")
        so_inicio = ru.resolver_periodo("Personalizado", "2026-01-05", None)
        self.assertEqual(so_inicio["rotulo"], "Desde 05/01/2026")
        self.assertIsNone(so_inicio["data_fim"])
        so_fim = ru.resolver_periodo("Personalizado", None, date(2026, 2, 28))
        self.assertEqual(so_fim["rotulo"], "Até 28/02/2026")
        self.assertIsNone(so_fim["data_inicio"])

    def test_personalizado_validacoes(self) -> None:
        with self.assertRaises(ValueError):
            ru.resolver_periodo("Personalizado")
        with self.assertRaises(ValueError):
            ru.resolver_periodo("Personalizado", "2026-02-01", "2026-01-01")
        with self.assertRaises(ValueError):
            ru.resolver_periodo("Personalizado", "01/13/2026", None)
        with self.assertRaises(ValueError):
            ru.resolver_periodo("Semana passada")


class TestFiltroEOrdenacao(unittest.TestCase):
    def setUp(self) -> None:
        self.ranking = [
            _item(1, "José da Silva", serviu=10, faltas=2),
            _item(2, "Ana Clara", serviu=8, faltas=0, substituicoes=2),
            _item(3, "Bia Souza", serviu=8, faltas=1, quiz=20),
            _item(4, "Carla Dias", serviu=3, faltas=0, reunioes=4),
        ]
        self.cargos = {1: "Coroinha", 2: "Cerimoniário(a)", 3: "Coroinha", 4: "Cerimoniário(a)"}

    def test_busca_ignora_acento_e_exige_todos_os_termos(self) -> None:
        self.assertEqual([r["coroinha_id"] for r in ru.filtrar_ranking(self.ranking, busca="jose")], [1])
        self.assertEqual([r["coroinha_id"] for r in ru.filtrar_ranking(self.ranking, busca="SILVA jose")], [1])
        self.assertEqual(ru.filtrar_ranking(self.ranking, busca="inexistente"), [])

    def test_filtro_por_cargo(self) -> None:
        cerimoniarios = ru.filtrar_ranking(self.ranking, cargo="Cerimoniários", mapa_cargos=self.cargos)
        self.assertEqual([r["coroinha_id"] for r in cerimoniarios], [2, 4])
        coroinhas = ru.filtrar_ranking(self.ranking, cargo="Coroinhas", mapa_cargos=self.cargos)
        self.assertEqual([r["coroinha_id"] for r in coroinhas], [1, 3])
        todos = ru.filtrar_ranking(self.ranking, cargo="Todos", mapa_cargos=self.cargos)
        self.assertEqual(len(todos), 4)
        # Cargo no próprio item também funciona
        ranking_com_cargo = [dict(r, cargo=self.cargos[r["coroinha_id"]]) for r in self.ranking]
        self.assertEqual(
            [r["coroinha_id"] for r in ru.filtrar_ranking(ranking_com_cargo, cargo="Cerimoniários")],
            [2, 4],
        )
        with self.assertRaises(ValueError):
            ru.filtrar_ranking(self.ranking, cargo="Outro")

    def test_ordenar_por_colunas(self) -> None:
        self.assertEqual(
            [r["coroinha_id"] for r in ru.ordenar_ranking(self.ranking, "serviu", True)],
            [1, 2, 3, 4],
        )
        self.assertEqual(
            [r["coroinha_id"] for r in ru.ordenar_ranking(self.ranking, "nome", False)],
            [2, 3, 4, 1],
        )
        self.assertEqual(
            [r["coroinha_id"] for r in ru.ordenar_ranking(self.ranking, "faltas", False)],
            [2, 4, 3, 1],
        )
        self.assertEqual(
            [r["coroinha_id"] for r in ru.ordenar_ranking(self.ranking, "pontos_quiz", True)],
            [3, 1, 2, 4],
        )
        self.assertEqual(
            [r["coroinha_id"] for r in ru.ordenar_ranking(self.ranking, "taxa_presenca", True)][0],
            2,
        )
        # Ordenação é estável e retorna cópias
        original = [r["coroinha_id"] for r in self.ranking]
        copia = ru.ordenar_ranking(self.ranking, "reunioes_presentes", True)
        self.assertEqual(copia[0]["coroinha_id"], 4)
        self.assertEqual([r["coroinha_id"] for r in self.ranking], original)
        with self.assertRaises(ValueError):
            ru.ordenar_ranking(self.ranking, "inexistente", True)


class TestLideresEQuaseLa(unittest.TestCase):
    def test_lideres_por_categoria(self) -> None:
        ranking = [
            _item(1, "Ana", serviu=10, faltas=0, substituicoes=1, reunioes=2, quiz=5),
            _item(2, "Bia", serviu=8, faltas=0, substituicoes=4, reunioes=6, quiz=12),
            _item(3, "Caio", serviu=6, faltas=2, substituicoes=0, reunioes=1, quiz=3),
            _item(4, "Duda", serviu=0, faltas=0, total_registros=0, taxa=0.0),
        ]
        lideres = {lider["chave"]: lider for lider in ru.lideres_por_categoria(ranking)}
        self.assertEqual(lideres["serviu"]["item"]["coroinha_id"], 1)
        self.assertEqual(lideres["serviu"]["texto"], "10 missas servidas")
        self.assertEqual(lideres["substituicoes"]["item"]["coroinha_id"], 2)
        self.assertEqual(lideres["substituicoes"]["texto"], "4 substituições")
        self.assertEqual(lideres["reunioes_presentes"]["item"]["coroinha_id"], 2)
        self.assertEqual(lideres["pontos_quiz"]["item"]["coroinha_id"], 2)
        self.assertEqual(lideres["pontos_quiz"]["texto"], "12 pts")
        # Melhor assiduidade ignora quem não tem nenhum registro
        self.assertEqual(lideres["taxa_presenca"]["item"]["coroinha_id"], 1)
        self.assertEqual(lideres["taxa_presenca"]["texto"], "100,0%")

    def test_sem_lideres_quando_tudo_zero(self) -> None:
        ranking = [_item(1, "Ana"), _item(2, "Bia")]
        self.assertEqual(ru.lideres_por_categoria(ranking), [])

    def test_quase_la_ordena_e_limita(self) -> None:
        ranking = [
            _item(1, "Ana", serviu=9, proxima={"id": "dez_missas", "nome": "10 Missas Servidas", "percentual": 90, "restante": 1, "alvo": 10}),
            _item(2, "Bia", serviu=5, proxima={"id": "dez_missas", "nome": "10 Missas Servidas", "percentual": 50, "restante": 5, "alvo": 10}),
            _item(3, "Caio", serviu=9, proxima={"id": "dez_missas", "nome": "10 Missas Servidas", "percentual": 90, "restante": 1, "alvo": 10}),
            _item(4, "Duda", serviu=10, proxima=None),
            _item(5, "Eva", serviu=0, proxima={"id": "dez_missas", "nome": "10 Missas Servidas", "percentual": 0, "restante": 10, "alvo": 10}),
        ]
        itens = ru.quase_la(ranking, limite=3)
        self.assertEqual([par["item"]["coroinha_id"] for par in itens], [1, 3, 2])
        self.assertEqual(len(ru.quase_la(ranking, limite=10)), 4)


class TestEvolucaoMensal(unittest.TestCase):
    def _participacoes(self) -> list[dict]:
        return [
            {"escala_id": 1, "coroinha_id": 1, "data_missa": "2026-01-04", "status": "Presente"},
            {"escala_id": 1, "coroinha_id": 1, "data_missa": "2026-01-04", "status": "Faltou"},
            {"escala_id": 2, "coroinha_id": 1, "data_missa": "2026-01-11", "status": "Substituido"},
            {"escala_id": 3, "coroinha_id": 1, "data_missa": "2026-02-01", "status": "Faltou"},
            {"escala_id": 4, "coroinha_id": 2, "data_missa": "2026-02-08", "status": "Presente"},
            {"escala_id": 5, "coroinha_id": 1, "data_missa": "2026-03-01", "status": "Presente"},
            {"escala_id": 6, "coroinha_id": 1, "data_missa": "2025-12-25", "status": "Presente"},
            {"escala_id": 7, "coroinha_id": 1, "data_missa": "2026-01-18", "status": "Cancelado"},
        ]

    def test_evolucao_por_pessoa_e_todos(self) -> None:
        participacoes = self._participacoes()
        serie = ru.evolucao_mensal(
            participacoes, coroinha_id=1, meses=4, hoje=date(2026, 3, 15)
        )
        self.assertEqual([m["mes"] for m in serie], ["2025-12", "2026-01", "2026-02", "2026-03"])
        self.assertEqual([m["rotulo"] for m in serie], ["dez/25", "jan/26", "fev/26", "mar/26"])
        dez, jan, fev, mar = serie
        # Prioridade Presente > Substituido > Faltou e uma missa por escala
        self.assertEqual((jan["presentes"], jan["substituicoes"], jan["faltas"], jan["serviu"]), (1, 1, 0, 2))
        self.assertEqual((fev["faltas"], fev["serviu"]), (1, 0))
        self.assertEqual((mar["serviu"], dez["serviu"]), (1, 1))
        todos = ru.evolucao_mensal(participacoes, meses=4, hoje=date(2026, 3, 15))
        fev_todos = todos[2]
        self.assertEqual((fev_todos["presentes"], fev_todos["faltas"], fev_todos["serviu"]), (1, 1, 1))

    def test_resumo_sequencia_e_variacao(self) -> None:
        serie = [
            {"rotulo": "jan/26", "serviu": 1, "faltas": 0},
            {"rotulo": "fev/26", "serviu": 2, "faltas": 0},
            {"rotulo": "mar/26", "serviu": 1, "faltas": 1},
            {"rotulo": "abr/26", "serviu": 0, "faltas": 0},
        ]
        resumo = ru.resumo_evolucao(serie)
        self.assertEqual(resumo["sequencia_meses"], 3)
        self.assertEqual(resumo["variacao_absoluta"], -1)
        self.assertEqual(resumo["variacao_percentual"], -100.0)
        self.assertEqual(resumo["tendencia"], "caiu")
        subiu = ru.resumo_evolucao(
            [
                {"rotulo": "jan/26", "serviu": 2, "faltas": 0},
                {"rotulo": "fev/26", "serviu": 4, "faltas": 0},
            ]
        )
        self.assertEqual(subiu["variacao_absoluta"], 2)
        self.assertEqual(subiu["variacao_percentual"], 100.0)
        self.assertEqual(subiu["tendencia"], "subiu")
        sem_anterior = ru.resumo_evolucao(
            [{"rotulo": "jan/26", "serviu": 3, "faltas": 0}]
        )
        self.assertIsNone(sem_anterior["variacao_percentual"])
        self.assertEqual(sem_anterior["sequencia_meses"], 1)
        vazio = ru.resumo_evolucao([])
        self.assertEqual(vazio["sequencia_meses"], 0)
        self.assertEqual(vazio["tendencia"], "igual")
        igual = ru.resumo_evolucao(
            [
                {"rotulo": "jan/26", "serviu": 2, "faltas": 1},
                {"rotulo": "fev/26", "serviu": 2, "faltas": 0},
            ]
        )
        self.assertEqual(igual["tendencia"], "igual")
        self.assertEqual(igual["variacao_percentual"], 0.0)


class TestEstatisticasGrafico(unittest.TestCase):
    def test_top10_todos_e_media(self) -> None:
        ranking = [_item(i, f"Pessoa {i}", serviu=i) for i in range(1, 13)]
        top = ru.estatisticas_ranking(ranking, mostrar_todos=False)
        self.assertEqual(len(top["itens"]), 10)
        self.assertEqual(top["total"], 12)
        self.assertEqual(top["media"], 6.5)
        todos = ru.estatisticas_ranking(ranking, mostrar_todos=True)
        self.assertEqual(len(todos["itens"]), 12)
        self.assertEqual(ru.estatisticas_ranking([])["media"], 0.0)

    def test_cores_do_podio(self) -> None:
        self.assertEqual(ru.cor_barra_ranking(0), "#e3b23c")
        self.assertEqual(ru.cor_barra_ranking(1), "#9aa4b2")
        self.assertEqual(ru.cor_barra_ranking(2), "#c98a4b")
        self.assertEqual(ru.cor_barra_ranking(3), "#c9a227")
        self.assertEqual(ru.cor_barra_ranking(10), "#c9a227")


if __name__ == "__main__":
    unittest.main(verbosity=2)
