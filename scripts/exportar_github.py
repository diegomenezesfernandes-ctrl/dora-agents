# ============================================================
# scripts/exportar_github.py  (KAN-6, Dia 5)
# Objetivo: juntar Jira + GitHub num unico arquivo, no MESMO
#           formato do JSON sintetico (tickets, deploys, incidentes).
# Antes:   rode  uv run scripts\exportar_jira.py
# Como rodar:  uv run scripts\exportar_github.py
# Saida:   data\dados_reais.json
# ============================================================

import json
from pathlib import Path

from dotenv import load_dotenv
from dora_agents.clients.github import (
    GitHubClient, carregar_mapa_chaves, chaves_do_commit, ligar_commits_a_releases,
)

load_dotenv()
gh = GitHubClient.do_ambiente()
mapa = carregar_mapa_chaves()

# 1) Busca os dados do GitHub
commits = gh.commits()
releases = gh.releases()
print(f"Commits: {len(commits)}   Releases (deploys): {len(releases)}\n")

# 2) Mostra cada commit e a qual ticket ele foi ligado
print("Commits e tickets:")
for c in commits:
    titulo = c["mensagem"].splitlines()[0][:55]             # so a 1a linha da mensagem
    chaves = chaves_do_commit(c["mensagem"], mapa)
    destino = ", ".join(chaves) if chaves else "(sem ticket)"
    print(f"  {c['sha']}  {c['em']}  -> {destino:<12} {titulo}")

# 3) Liga commits a releases
por_ticket, deploys = ligar_commits_a_releases(commits, releases, mapa)

# 4) Junta com os tickets do Jira (gerados no Dia 4)
jira = json.loads(Path("data/jira_tickets.json").read_text(encoding="utf-8"))
tickets = jira["tickets"]
for t in tickets:
    info = por_ticket.get(t["chave"], {})
    t["primeiro_commit_em"] = info.get("primeiro_commit_em")
    t["deploy_id"] = info.get("deploy_id")

# Aviso util: commits citando chaves que nao existem no Jira
chaves_jira = {t["chave"] for t in tickets}
orfas = sorted(set(por_ticket) - chaves_jira)
if orfas:
    print(f"\nAtencao: commits citam chaves que nao existem no Jira: {orfas}")
    print("Se forem chaves antigas, adicione-as em config/chaves_antigas.json")

# 5) Salva no formato padrao
saida = {"tickets": tickets, "deploys": deploys, "incidentes": []}
Path("data/dados_reais.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")

print("\nTickets com commit:")
for t in tickets:
    if t["primeiro_commit_em"]:
        deploy = t["deploy_id"] or "(ainda nao foi para producao)"
        print(f"  {t['chave']:<7} 1o commit {t['primeiro_commit_em']}  deploy: {deploy}")
print("\nArquivo gerado: data\\dados_reais.json")