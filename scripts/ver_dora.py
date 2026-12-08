# ============================================================
# scripts/ver_dora.py  (KAN-7, Dia 7)
# Mostra as 4 metricas DORA dos dados sinteticos e dos reais.
# Como rodar:  uv run scripts\ver_dora.py
# ============================================================

import json
from pathlib import Path

from dora_agents.metrics.dora import metricas_dora


def num(valor, formato="{:.1f}"):
    """Formata um numero, ou mostra '-' quando nao ha dado (None)."""
    return "-" if valor is None else formato.format(valor)


def mostrar(nome, caminho):
    arquivo = Path(caminho)
    if not arquivo.exists():
        print(f"{nome}: arquivo {caminho} nao encontrado\n")
        return
    m = metricas_dora(json.loads(arquivo.read_text(encoding="utf-8")))
    df = m["deployment_frequency"]
    lt = m["lead_time_for_changes_dias"]
    rt = m["recovery_time_horas"]
    cfr = m["change_failure_rate"]

    print(f"=== {nome} ===")
    print(f"  1. Deployment Frequency : {num(df['media_por_semana'], '{:.2f}')} deploys/semana "
          f"({len(df['por_semana'])} semanas)")
    print(f"  2. Lead Time for Changes: mediana {num(lt['mediana'])} dias | p85 {num(lt['p85'])} dias | n={lt['n']}")
    print(f"  3. Change Failure Rate  : {num(None if cfr is None else cfr * 100)} %")
    print(f"  4. Recovery Time        : mediana {num(rt['mediana'])} h | p85 {num(rt['p85'])} h | n={rt['n']}")
    print("     Deploys por semana:", "  ".join(f"{s[-3:]}={n}" for s, n in df["por_semana"].items()))
    print()


mostrar("Dados sinteticos", "fixtures/dados_sinteticos.json")
mostrar("Dados reais", "data/dados_reais.json")