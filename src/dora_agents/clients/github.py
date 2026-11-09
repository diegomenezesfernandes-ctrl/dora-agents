# ============================================================
# src/dora_agents/clients/github.py  (KAN-6, Dia 5)
# Objetivo: buscar commits e releases (deploys) do repositorio
#           e ligar cada commit ao ticket do Jira pela chave.
# ============================================================

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

# Horario de Brasilia (sem horario de verao desde 2019).
# Convertemos tudo para -03:00, igual aos dados do Jira.
BRASILIA = timezone(timedelta(hours=-3))

# Chave de ticket: letras maiusculas, hifen, numero. Ex.: KAN-12, DORA-3
PADRAO_CHAVE = re.compile(r"\b([A-Z][A-Z0-9]+-\d+)\b")


class GitHubClient:
    def __init__(self, token, repo, http=None):
        self.repo = repo                                    # ex.: "usuario/dora-agents"
        self.base = f"https://api.github.com/repos/{repo}"
        self.http = http or httpx.Client(
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
            timeout=30,
        )

    @classmethod
    def do_ambiente(cls):
        return cls(token=os.environ["GITHUB_TOKEN"], repo=os.environ["GITHUB_REPO"])

    def _buscar_todas_paginas(self, caminho):
        """Terceiro jeito de paginar (o do GitHub): cada resposta traz um
        cabecalho 'Link' com o endereco da proxima pagina. Seguimos esse
        endereco ate ele nao existir mais."""
        itens = []
        url = f"{self.base}/{caminho}"
        params = {"per_page": 100}
        paginas = 0
        while url:
            resp = self.http.get(url, params=params)
            resp.raise_for_status()
            itens.extend(resp.json())
            url = resp.links.get("next", {}).get("url")     # None quando acabou
            params = None                                   # a URL "next" ja traz os parametros
            paginas += 1
            if paginas >= 1000:
                raise RuntimeError("Mais de 1000 paginas: algo esta errado na paginacao.")
        return itens

    def commits(self):
        """Commits do branch principal: [{sha, mensagem, em}], do mais antigo ao mais novo."""
        brutos = self._buscar_todas_paginas("commits")
        resultado = [
            {
                "sha": c["sha"][:7],                                    # versao curta do id
                "mensagem": c["commit"]["message"],
                "em": _para_brasilia(c["commit"]["author"]["date"]),    # quando foi escrito
            }
            for c in brutos
        ]
        resultado.sort(key=lambda c: c["em"])
        return resultado

    def releases(self):
        """Releases publicadas = nossos deploys: [{id, em}], em ordem cronologica."""
        brutos = self._buscar_todas_paginas("releases")
        resultado = [
            {"id": r["tag_name"], "em": _para_brasilia(r["published_at"])}
            for r in brutos
            if not r.get("draft") and r.get("published_at")             # rascunho nao e deploy
        ]
        resultado.sort(key=lambda r: r["em"])
        return resultado


def _para_brasilia(texto_utc):
    """'2026-10-22T19:20:00Z' -> '2026-10-22T16:20-03:00'"""
    momento = datetime.fromisoformat(texto_utc.replace("Z", "+00:00"))
    return momento.astimezone(BRASILIA).isoformat(timespec="minutes")


def carregar_mapa_chaves(caminho="config/chaves_antigas.json"):
    """Le o mapa de chaves antigas (ex.: DORA-1 -> KAN-1). Se nao existir, mapa vazio."""
    arquivo = Path(caminho)
    if not arquivo.exists():
        return {}
    return json.loads(arquivo.read_text(encoding="utf-8"))


def chaves_do_commit(mensagem, mapa):
    """Extrai as chaves de ticket de uma mensagem de commit, ja traduzidas pelo mapa.
    Ex.: 'DORA-2: cria gerador' -> ['KAN-4']"""
    chaves = PADRAO_CHAVE.findall(mensagem)
    return sorted({mapa.get(c, c) for c in chaves})       # set = sem repetidas


def ligar_commits_a_releases(commits, releases, mapa):
    """Para cada ticket, descobre:
      - primeiro_commit_em: o commit mais antigo que cita o ticket
      - deploy_id: a primeira release publicada DEPOIS desse commit

    Simplificacao consciente: como trabalhamos direto no 'main', uma
    release inclui todos os commits feitos antes dela."""
    por_ticket = {}
    for c in commits:                                     # commits ja estao em ordem
        for chave in chaves_do_commit(c["mensagem"], mapa):
            por_ticket.setdefault(chave, {"primeiro_commit_em": c["em"], "commits": []})
            por_ticket[chave]["commits"].append(c["sha"])

    deploys = [{"id": r["id"], "em": r["em"], "tickets": [], "falhou": False} for r in releases]
    for chave, info in por_ticket.items():
        deploy = next((d for d in deploys if d["em"] >= info["primeiro_commit_em"]), None)
        info["deploy_id"] = deploy["id"] if deploy else None    # None = ainda nao foi para producao
        if deploy:
            deploy["tickets"].append(chave)
    return por_ticket, deploys