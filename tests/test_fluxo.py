# ============================================================
# tests/test_fluxo.py  (KAN-7, Dia 6)
# Testes automaticos das metricas de fluxo.
# Como rodar:  uv run pytest
#
# Cada funcao que comeca com "test_" e um teste.
# "assert X" significa: "garanta que X e verdade; se nao for, FALHE".
# ============================================================

import json
from pathlib import Path

import pytest

from dora_agents.metrics.fluxo import (
    cycle_time_dias, lead_time_dias, metricas_de_fluxo, percentil,
)


def ticket(criado, *mudancas, tipo="Task"):
    """Atalho para montar um ticket de teste.
    Ex.: ticket("2026-11-01T09:00", ("In Progress", "2026-11-02T09:00"))"""
    return {
        "chave": "TESTE-1",
        "tipo": tipo,
        "criado_em": criado,
        "historico_status": [{"de": "?", "para": para, "em": em} for para, em in mudancas],
    }


# ---------- 1) Casos simples, com resposta conhecida "de cabeca" ----------

def test_lead_time_de_um_ticket_simples():
    t = ticket(
        "2026-11-01T09:00",
        ("In Progress", "2026-11-02T09:00"),
        ("Done", "2026-11-04T09:00"),
    )
    assert lead_time_dias(t) == 3.0      # 01 -> 04 = 3 dias
    assert cycle_time_dias(t) == 2.0     # 02 -> 04 = 2 dias


def test_ticket_nao_concluido_nao_tem_lead_time():
    t = ticket("2026-11-01T09:00", ("In Progress", "2026-11-02T09:00"))
    assert lead_time_dias(t) is None
    assert cycle_time_dias(t) is None


# ---------- 2) Casos de borda: as situacoes "estranhas" da vida real ----------

def test_ticket_reaberto_usa_a_ultima_conclusao():
    # Igual ao KAN-5: foi para Done, voltou, e foi para Done de novo
    t = ticket(
        "2026-11-01T09:00",
        ("In Progress", "2026-11-02T09:00"),
        ("Done", "2026-11-03T09:00"),
        ("In Progress", "2026-11-03T10:00"),
        ("Done", "2026-11-05T09:00"),
    )
    assert lead_time_dias(t) == 4.0      # ate a ULTIMA conclusao (05)
    assert cycle_time_dias(t) == 3.0     # desde a PRIMEIRA vez em andamento (02)


def test_ticket_movido_no_mesmo_minuto_tem_cycle_time_zero():
    # Igual ao KAN-1 e KAN-4: movidos para In Progress e Done juntos
    t = ticket(
        "2026-10-22T16:09-03:00",
        ("In Progress", "2026-10-26T15:40-03:00"),
        ("Done", "2026-10-26T15:40-03:00"),
    )
    assert cycle_time_dias(t) == 0.0
    assert lead_time_dias(t) == pytest.approx(3.98, abs=0.01)


def test_data_sem_fuso_e_tratada_como_horario_de_brasilia():
    # 09:00 sem fuso == 09:00-03:00, entao a diferenca e exatamente 1 dia
    t = ticket("2026-11-01T09:00", ("Done", "2026-11-02T09:00-03:00"))
    assert lead_time_dias(t) == 1.0


def test_percentil():
    assert percentil([1, 2, 3, 4], 50) == 2.5
    assert percentil([1, 2, 3, 4], 85) == pytest.approx(3.55)
    assert percentil([7], 85) == 7       # um valor so: ele mesmo
    assert percentil([], 85) is None     # lista vazia: sem resposta, sem erro


# ---------- 3) Teste com o arquivo sintetico do Dia 2 ----------

def test_metricas_com_dados_sinteticos():
    # Como o gerador usa SEMENTE = 42, sabemos exatamente o resultado esperado
    dados = json.loads(Path("fixtures/dados_sinteticos.json").read_text(encoding="utf-8"))
    m = metricas_de_fluxo(dados["tickets"])
    assert m["lead_time"]["n"] == 96
    assert round(m["lead_time"]["mediana"], 1) == 4.8
    assert round(m["lead_time"]["p85"], 1) == 11.0
    # O cycle time e sempre menor ou igual ao lead time
    assert m["cycle_time"]["mediana"] <= m["lead_time"]["mediana"]


def test_filtro_por_tipo():
    tickets = [
        ticket("2026-11-01T09:00", ("Done", "2026-11-02T09:00"), tipo="Historia"),
        ticket("2026-11-01T09:00", ("Done", "2026-11-11T09:00"), tipo="Tarefa"),
    ]
    assert metricas_de_fluxo(tickets, tipos=["Historia"])["lead_time"]["mediana"] == 1.0
    assert metricas_de_fluxo(tickets)["lead_time"]["n"] == 2