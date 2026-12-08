# ============================================================
# src/dora_agents/metrics/dora.py  (KAN-7, Dia 7)
# As 4 metricas DORA, como funcoes puras:
#   1. Deployment Frequency       -> quantos deploys por semana
#   2. Lead Time for Changes      -> 1o commit -> deploy em producao
#   3. Change Failure Rate        -> % de deploys que causaram incidente
#   4. Failed Deployment Recovery -> incidente aberto -> resolvido
# ============================================================

from datetime import timedelta

from dora_agents.metrics.fluxo import parse_data, resumo


def semana_iso(texto):
    """'2026-11-16T15:00-03:00' -> '2026-W47' (semana ISO: comeca na segunda)."""
    ano, semana, _ = parse_data(texto).isocalendar()
    return f"{ano}-W{semana:02d}"


# ---------- 1) Deployment Frequency ----------

def deploys_por_semana(deploys):
    """Conta deploys em cada semana, INCLUINDO as semanas sem nenhum deploy.

    Por que incluir as semanas vazias? Se o time fez 4 deploys na semana 1,
    nenhum nas semanas 2 e 3, e 4 na semana 4, a frequencia real e
    2 por semana (8 / 4), e nao 4 (8 / 2). Esquecer as semanas com zero
    deixa o time parecer melhor do que e."""
    if not deploys:
        return {}
    datas = sorted(parse_data(d["em"]) for d in deploys)
    # Volta cada data para a segunda-feira da sua semana
    segunda = lambda dt: (dt - timedelta(days=dt.weekday())).date()
    atual, ultima = segunda(datas[0]), segunda(datas[-1])

    contagem = {}
    while atual <= ultima:                                 # cria TODAS as semanas, com zero
        ano, semana, _ = atual.isocalendar()
        contagem[f"{ano}-W{semana:02d}"] = 0
        atual += timedelta(weeks=1)
    for d in deploys:                                      # soma os deploys de cada uma
        contagem[semana_iso(d["em"])] += 1
    return contagem


def deployment_frequency(deploys):
    por_semana = deploys_por_semana(deploys)
    total_semanas = len(por_semana)
    return {
        "por_semana": por_semana,
        "media_por_semana": (len(deploys) / total_semanas) if total_semanas else 0.0,
    }


# ---------- 2) Lead Time for Changes ----------

def lead_time_for_changes(tickets, deploys):
    """Para cada ticket com codigo em producao: horario do deploy - 1o commit, em DIAS.
    Tickets sem commit ou ainda sem deploy ficam de fora."""
    quando = {d["id"]: d["em"] for d in deploys}           # id do deploy -> horario
    tempos = []
    for t in tickets:
        inicio = t.get("primeiro_commit_em")
        deploy = quando.get(t.get("deploy_id"))
        if inicio and deploy:
            tempos.append((parse_data(deploy) - parse_data(inicio)).total_seconds() / 86400)
    return resumo(tempos)


# ---------- 3) Change Failure Rate ----------

def change_failure_rate(deploys, incidentes):
    """Fracao de deploys que causaram pelo menos um incidente (0.15 = 15%).
    Devolve None se nao houve deploy: sem deploy, nao existe taxa."""
    if not deploys:
        return None
    ids = {d["id"] for d in deploys}
    causadores = {i["deploy_causador"] for i in incidentes if i.get("deploy_causador") in ids}
    return len(causadores) / len(deploys)


# ---------- 4) Failed Deployment Recovery Time ----------

def recovery_time(incidentes):
    """Tempo para resolver cada incidente, em HORAS (incidente se mede em horas, nao dias).
    Incidentes ainda abertos ficam de fora."""
    tempos = [
        (parse_data(i["resolvido_em"]) - parse_data(i["aberto_em"])).total_seconds() / 3600
        for i in incidentes
        if i.get("resolvido_em")
    ]
    return resumo(tempos)


# ---------- Tudo junto ----------

def metricas_dora(dados):
    """Recebe o JSON padrao (tickets, deploys, incidentes) e devolve as 4 metricas."""
    deploys = dados.get("deploys", [])
    incidentes = dados.get("incidentes", [])
    return {
        "deployment_frequency": deployment_frequency(deploys),
        "lead_time_for_changes_dias": lead_time_for_changes(dados.get("tickets", []), deploys),
        "change_failure_rate": change_failure_rate(deploys, incidentes),
        "recovery_time_horas": recovery_time(incidentes),
    }