# ============================================================
# scripts/ver_fluxo.py  (KAN-7, Dia 6)
# Mostra as metricas de fluxo dos dados sinteticos e dos reais.
# Como rodar:  uv run scripts\ver_fluxo.py
# ============================================================

import json
from pathlib import Path

from dora_agents.metrics.fluxo import metricas_de_fluxo


def mostrar(nome, caminho):
    arquivo = Path(caminho)
    if not arquivo.exists():
        print(f"{nome}: arquivo {caminho} nao encontrado\n")
        return
    tickets = json.loads(arquivo.read_text(encoding="utf-8"))["tickets"]
    m = metricas_de_fluxo(tickets)
    print(f"=== {nome} ===")
    for metrica in ("lead_time", "cycle_time"):
        r = m[metrica]
        if r["n"] == 0:
            print(f"  {metrica:<11} sem tickets concluidos")
        else:
            print(f"  {metrica:<11} n={r['n']:<3} mediana={r['mediana']:5.1f} dias   p85={r['p85']:5.1f} dias")
    print()


mostrar("Dados sinteticos", "fixtures/dados_sinteticos.json")
mostrar("Dados reais", "data/dados_reais.json")