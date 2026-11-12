# ============================================================
# src/dora_agents/metrics/fluxo.py  (KAN-7, Dia 6)
# Metricas de FLUXO: lead time e cycle time, com mediana e p85.
#
# Todas sao FUNCOES PURAS:
#   - recebem dados, devolvem um resultado;
#   - nao leem arquivo, nao chamam API, nao imprimem nada;
#   - mesma entrada => sempre a mesma saida.
# Por isso sao faceis de testar (ver tests/test_fluxo.py).
# ============================================================

import math
from datetime import datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))


def parse_data(texto):
    """Converte texto ISO em data/hora.

    Os dados reais vem com fuso ('2026-10-22T16:31-03:00').
    Os sinteticos vem sem fuso ('2026-06-02T09:00'): nesse caso
    assumimos horario de Brasilia, para poder comparar os dois."""
    momento = datetime.fromisoformat(texto)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=BRASILIA)
    return momento


def _dias(inicio, fim):
    """Diferenca entre duas datas (texto), em dias com casas decimais."""
    return (parse_data(fim) - parse_data(inicio)).total_seconds() / 86400


def _ultima_entrada_em(ticket, status):
    """Data da ULTIMA vez que o ticket entrou no status (ou None)."""
    entradas = [h["em"] for h in ticket["historico_status"] if h["para"] == status]
    return entradas[-1] if entradas else None


def _primeira_entrada_em(ticket, status):
    """Data da PRIMEIRA vez que o ticket entrou no status (ou None)."""
    entradas = [h["em"] for h in ticket["historico_status"] if h["para"] == status]
    return entradas[0] if entradas else None


def lead_time_dias(ticket):
    """Lead time: criado -> ultima vez em Done.
    Responde: 'quanto o cliente esperou desde o pedido?'
    Devolve None se o ticket ainda nao foi concluido."""
    fim = _ultima_entrada_em(ticket, "Done")
    if fim is None:
        return None
    return _dias(ticket["criado_em"], fim)


def cycle_time_dias(ticket):
    """Cycle time: primeira vez em In Progress -> ultima vez em Done.
    Responde: 'quanto tempo o time levou trabalhando nisso?'
    Devolve None se nao foi concluido ou se nunca passou por In Progress."""
    inicio = _primeira_entrada_em(ticket, "In Progress")
    fim = _ultima_entrada_em(ticket, "Done")
    if inicio is None or fim is None:
        return None
    return _dias(inicio, fim)


def percentil(valores, p):
    """Valor abaixo do qual estao p% dos dados, com interpolacao linear.
    Ex.: percentil([1, 2, 3, 4], 50) = 2.5"""
    if not valores:
        return None
    ordenados = sorted(valores)
    posicao = (len(ordenados) - 1) * p / 100
    baixo, alto = math.floor(posicao), math.ceil(posicao)
    return ordenados[baixo] + (ordenados[alto] - ordenados[baixo]) * (posicao - baixo)


def resumo(valores):
    """Resumo estatistico de uma lista de tempos: quantidade, mediana e p85."""
    return {
        "n": len(valores),
        "mediana": percentil(valores, 50),
        "p85": percentil(valores, 85),
    }


def metricas_de_fluxo(tickets, tipos=None):
    """Calcula lead time e cycle time de todos os tickets concluidos.

    tipos -> filtra por tipo, ex.: ["Historia"]. None = todos.
    Tickets nao concluidos sao ignorados (ainda nao tem lead time)."""
    selecionados = [t for t in tickets if tipos is None or t["tipo"] in tipos]
    leads = [v for v in map(lead_time_dias, selecionados) if v is not None]
    cycles = [v for v in map(cycle_time_dias, selecionados) if v is not None]
    return {"lead_time": resumo(leads), "cycle_time": resumo(cycles)}