# ============================================================
# tests/test_dora.py  (KAN-7, Dia 7)
# Testes das 4 metricas DORA.  Como rodar:  uv run pytest
# ============================================================

import json
from pathlib import Path

import pytest

from dora_agents.metrics.dora import (
    change_failure_rate, deploys_por_semana, deployment_frequency,
    lead_time_for_changes, metricas_dora, recovery_time,
)


def deploy(id, em):
    return {"id": id, "em": em, "tickets": [], "falhou": False}


# ---------- 1) Deployment Frequency ----------

def test_semana_sem_deploy_conta_como_zero():
    # Semana 46 tem 2 deploys, semana 47 nenhum, semana 48 tem 1
    deploys = [
        deploy("v1", "2026-11-09T10:00-03:00"),   # segunda, W46
        deploy("v2", "2026-11-13T10:00-03:00"),   # sexta,   W46
        deploy("v3", "2026-11-23T10:00-03:00"),   # segunda, W48
    ]
    assert deploys_por_semana(deploys) == {"2026-W46": 2, "2026-W47": 0, "2026-W48": 1}
    # 3 deploys em 3 semanas = 1 por semana (e nao 1.5, se esquecessemos a W47)
    assert deployment_frequency(deploys)["media_por_semana"] == 1.0


def test_sem_nenhum_deploy():
    assert deploys_por_semana([]) == {}
    assert deployment_frequency([])["media_por_semana"] == 0.0


# ---------- 2) Lead Time for Changes ----------

def test_lead_time_for_changes():
    deploys = [deploy("v0.1.0", "2026-11-09T16:00-03:00")]
    tickets = [
        {"chave": "A", "primeiro_commit_em": "2026-11-07T16:00-03:00", "deploy_id": "v0.1.0"},  # 2 dias
        {"chave": "B", "primeiro_commit_em": "2026-11-09T04:00-03:00", "deploy_id": "v0.1.0"},  # 0.5 dia
        {"chave": "C", "primeiro_commit_em": "2026-11-10T10:00-03:00", "deploy_id": None},      # sem deploy: fora
        {"chave": "D"},                                                                         # sem commit: fora
    ]
    r = lead_time_for_changes(tickets, deploys)
    assert r["n"] == 2
    assert r["mediana"] == 1.25        # mediana de [0.5, 2.0]


# ---------- 3) Change Failure Rate ----------

def test_change_failure_rate():
    deploys = [deploy(f"d{i}", "2026-11-09T10:00-03:00") for i in range(4)]
    incidentes = [
        {"deploy_causador": "d1", "aberto_em": "x", "resolvido_em": None},
        {"deploy_causador": "d1", "aberto_em": "x", "resolvido_em": None},  # mesmo deploy: conta 1 vez
    ]
    assert change_failure_rate(deploys, incidentes) == 0.25   # 1 de 4 deploys


def test_change_failure_rate_sem_incidentes_e_sem_deploys():
    assert change_failure_rate([deploy("v1", "2026-11-09T10:00-03:00")], []) == 0.0
    assert change_failure_rate([], []) is None                # sem deploy, nao existe taxa


# ---------- 4) Recovery Time ----------

def test_recovery_time_ignora_incidente_aberto():
    incidentes = [
        {"aberto_em": "2026-11-09T10:00-03:00", "resolvido_em": "2026-11-09T13:00-03:00"},  # 3 horas
        {"aberto_em": "2026-11-10T10:00-03:00", "resolvido_em": None},                       # aberto: fora
    ]
    r = recovery_time(incidentes)
    assert r["n"] == 1
    assert r["mediana"] == 3.0


def test_recovery_time_sem_incidentes():
    assert recovery_time([]) == {"n": 0, "mediana": None, "p85": None}


# ---------- Dados sinteticos (SEMENTE = 42) ----------

def test_metricas_dora_com_dados_sinteticos():
    dados = json.loads(Path("fixtures/dados_sinteticos.json").read_text(encoding="utf-8"))
    m = metricas_dora(dados)
    assert len(m["deployment_frequency"]["por_semana"]) == 18
    assert m["deployment_frequency"]["media_por_semana"] == pytest.approx(113 / 18)
    assert round(m["lead_time_for_changes_dias"]["mediana"], 2) == 2.79
    assert m["change_failure_rate"] == pytest.approx(17 / 113)          # ~15%, como no gerador
    assert m["recovery_time_horas"]["n"] == 17
    assert round(m["recovery_time_horas"]["mediana"], 2) == 3.33