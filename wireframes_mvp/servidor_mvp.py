#!/usr/bin/env python3
"""
Ponte FastAPI para o Wireframe MVP — Lorem Commander
====================================================
Conecta o motor original do projeto (analisador_deck.py, analisador_tematico.py,
moxfield_importer.py) ao protótipo web em wireframes_mvp/, sem alterar os
módulos originais de desktop.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

WIREFRAME_DIR = Path(__file__).resolve().parent
ROOT_DIR = WIREFRAME_DIR.parent
EXEMPLOS_DIR = ROOT_DIR / "exemplos"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import analisador_deck as motor  # noqa: E402
import analisador_tematico as tematico  # noqa: E402
import moxfield_importer  # noqa: E402
from wireframes_mvp import motor_paralelo  # noqa: E402

CACHE_ENRIQUECIDO_FILE = WIREFRAME_DIR / "cache_enriquecido.json"
CACHE_CANDIDATAS_FILE = WIREFRAME_DIR / "cache_candidatas.json"
CACHE_PTAX_FILE = WIREFRAME_DIR / "cache_ptax.json"
FEEDBACK_FILE = WIREFRAME_DIR / "feedback_testes.jsonl"

SCRYFALL_HEADERS = {
    "User-Agent": "LoremCommanderMVP/1.0 (contact: local-dev)",
    "Accept": "application/json",
}

TERRENOS_BASICOS = {
    "plains", "island", "swamp", "mountain", "forest", "wastes",
    "snow-covered plains", "snow-covered island", "snow-covered swamp",
    "snow-covered mountain", "snow-covered forest",
}

BRACKET_NOMES = {
    1: "Bracket 1 · Exibição (Casual Temático)",
    2: "Bracket 2 · Núcleo (Precon / Mesa Casual)",
    3: "Bracket 3 · Aprimorado (Synergy / High-Power)",
    4: "Bracket 4 · Otimizado (Sem trava de Game Changers)",
    5: "Bracket 5 · cEDH (Competitivo Máximo)",
}

CORES_INFO = {
    "W": {"nome": "Branco (W)", "hex": "#E2B93B"},
    "U": {"nome": "Azul (U)", "hex": "#2563EB"},
    "B": {"nome": "Preto (B)", "hex": "#2D2A32"},
    "R": {"nome": "Vermelho (R)", "hex": "#D94E34"},
    "G": {"nome": "Verde (G)", "hex": "#15803D"},
}

TIERS_META = {
    "nucleo": {
        "id": "nucleo",
        "label": "Núcleo do Deck",
        "sub": "Sem melhorias necessárias",
        "badgeClass": "badge-good",
    },
    "upgrade": {
        "id": "upgrade",
        "label": "Funciona, mas tem upgrade",
        "sub": "Bom no mesmo bracket, dá para lapidar",
        "badgeClass": "badge-mid",
    },
    "trocar": {
        "id": "trocar",
        "label": "Trocar (mesma função)",
        "sub": "Faz o papel, mas há opção mais eficiente",
        "badgeClass": "badge-warn",
    },
    "corte": {
        "id": "corte",
        "label": "Fora do plano / Corte",
        "sub": "Baixa sinergia ou banida — melhor tirar",
        "badgeClass": "badge-cut",
    },
}


# ------------------------------------------------------------------------------
# Persistência leve de caches auxiliares
# ------------------------------------------------------------------------------
def _ler_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def _salvar_json(path: Path, data: Any) -> None:
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def obter_ptax() -> dict[str, Any]:
    """Obtém a PTAX de venda do Banco Central com cache de 12 horas e fallback seguro."""
    cache = _ler_json(CACHE_PTAX_FILE, {})
    agora = time.time()
    if cache.get("valor") and agora - float(cache.get("ts", 0)) < 12 * 3600:
        return cache

    hoje = datetime.now()
    inicio = (hoje - timedelta(days=7)).strftime("%m-%d-%Y")
    fim = hoje.strftime("%m-%d-%Y")
    url = (
        "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
        f"CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
        f"?@dataInicial='{inicio}'&@dataFinalCotacao='{fim}'"
        "&$top=1&$orderby=dataHoraCotacao%20desc&$format=json"
    )
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            itens = payload.get("value", [])
            if itens and itens[0].get("cotacaoVenda"):
                res = {
                    "valor": float(itens[0]["cotacaoVenda"]),
                    "data": str(itens[0].get("dataHoraCotacao", ""))[:10],
                    "fonte": "BCB PTAX",
                    "ts": agora,
                }
                _salvar_json(CACHE_PTAX_FILE, res)
                return res
    except Exception:
        pass

    return {
        "valor": float(cache.get("valor") or 5.60),
        "data": cache.get("data") or datetime.now().strftime("%Y-%m-%d"),
        "fonte": "Estimativa padrão",
        "ts": agora,
    }


def _extrair_menor_usd(card_obj: dict[str, Any]) -> float | None:
    prices = card_obj.get("prices") or {}
    candidatos = []
    for k in ("usd", "usd_foil", "usd_etched"):
        val = prices.get(k)
        if val:
            try:
                f = float(val)
                if f > 0:
                    candidatos.append(f)
            except (TypeError, ValueError):
                pass
    return min(candidatos) if candidatos else None


def enriquecer_cartas_scryfall(nomes: list[str]) -> dict[str, dict[str, Any]]:
    """Enriquece nomes de cartas com preço USD, legalidade Commander, game_changer, produced_mana e edhrec_rank."""
    cache = _ler_json(CACHE_ENRIQUECIDO_FILE, {})
    faltantes = []
    vistos = set()
    for nome in nomes:
        chave = motor.limpar_nome_carta(nome)
        if chave and chave not in cache and chave not in vistos:
            faltantes.append(chave)
            vistos.add(chave)

    for i in range(0, len(faltantes), 75):
        lote = faltantes[i:i + 75]
        identificadores = [{"name": n.split("//")[0].strip() if "//" in n else n} for n in lote]
        payload = json.dumps({"identifiers": identificadores}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.scryfall.com/cards/collection",
            data=payload,
            headers={**SCRYFALL_HEADERS, "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8")).get("data", [])
                    for c in data:
                        cname = motor.limpar_nome_carta(c.get("name", ""))
                        info = {
                            "name": c.get("name", ""),
                            "usd": _extrair_menor_usd(c),
                            "commander_legality": (c.get("legalities") or {}).get("commander", "unknown"),
                            "game_changer": bool(c.get("game_changer", False)),
                            "produced_mana": c.get("produced_mana") or [],
                            "edhrec_rank": c.get("edhrec_rank"),
                            "color_identity": c.get("color_identity") or [],
                        }
                        if cname:
                            cache[cname] = info
                        if "//" in c.get("name", ""):
                            frente = motor.limpar_nome_carta(c["name"].split("//")[0])
                            cache[frente] = info
            time.sleep(0.12)
        except Exception:
            break

    if faltantes:
        _salvar_json(CACHE_ENRIQUECIDO_FILE, cache)
    return cache


def _extrair_image_uri(card_obj: dict[str, Any]) -> str:
    img_uris = card_obj.get("image_uris")
    if isinstance(img_uris, dict):
        return img_uris.get("normal") or img_uris.get("small") or ""
    faces = card_obj.get("card_faces") or []
    if faces and isinstance(faces[0], dict):
        f_uris = faces[0].get("image_uris") or {}
        return f_uris.get("normal") or f_uris.get("small") or ""
    return ""


def _extrair_oracle_e_mana(card_obj: dict[str, Any]) -> tuple[str, str]:
    oracle = card_obj.get("oracle_text") or ""
    mana_cost = card_obj.get("mana_cost") or ""
    faces = card_obj.get("card_faces") or []
    if not oracle and faces:
        oracle = " // ".join((f.get("oracle_text") or "") for f in faces if isinstance(f, dict)).strip(" /")
    if not mana_cost and faces and isinstance(faces[0], dict):
        mana_cost = faces[0].get("mana_cost") or ""
    return oracle, mana_cost


def _buscar_scryfall_query(query: str, max_results: int = 20) -> list[dict[str, Any]]:
    """Consulta Scryfall /cards/search com cache local em wireframes_mvp/cache_candidatas.json."""
    cache = _ler_json(CACHE_CANDIDATAS_FILE, {})
    cache_key = f"v2:{query}"
    if cache_key in cache:
        return cache[cache_key]

    url = f"https://api.scryfall.com/cards/search?q={urllib.parse.quote(query)}&order=edhrec"
    resultados: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(url, headers=SCRYFALL_HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8")).get("data", [])
                for c in data[:max_results]:
                    usd = _extrair_menor_usd(c)
                    oracle, mana_cost = _extrair_oracle_e_mana(c)
                    resultados.append({
                        "name": c.get("name", ""),
                        "cmc": float(c.get("cmc", 0.0) or 0.0),
                        "usd": usd if usd is not None else 0.5,
                        "type_line": c.get("type_line", ""),
                        "oracle_text": oracle,
                        "mana_cost": mana_cost,
                        "image_uri": _extrair_image_uri(c),
                        "game_changer": bool(c.get("game_changer", False)),
                        "edhrec_rank": c.get("edhrec_rank"),
                    })
        time.sleep(0.12)
    except Exception:
        return []

    cache[cache_key] = resultados
    _salvar_json(CACHE_CANDIDATAS_FILE, cache)
    return resultados


# ------------------------------------------------------------------------------
# Regras dos 5 Brackets, Mana (Pips x Fontes) e Notas por Carta
# ------------------------------------------------------------------------------
def _calcular_bracket_5_niveis(resultado: dict[str, Any], enriq: dict[str, dict[str, Any]]) -> dict[str, Any]:
    cartas = resultado.get("cartas_processadas", [])
    bracket_motor = resultado.get("bracket", {})
    cmc_medio = float(resultado.get("cmc_medio", 3.0) or 3.0)
    pct_early = float(resultado.get("fases", {}).get("early", {}).get("pct_deck", 30.0) or 30.0)

    banidas: list[str] = []
    game_changers: list[str] = []
    mld_cards: list[str] = []
    extra_turns: list[str] = []

    mld_padroes = ("destroy all lands", "exile all lands", "each player sacrifices all lands", "nonbasic lands are mountains")
    for c in cartas:
        nome = c["nome"]
        chave = motor.limpar_nome_carta(nome)
        info = enriq.get(chave, {})
        oracle = (c.get("dados", {}).get("oracle_text") or "").lower()

        if info.get("commander_legality") == "banned":
            banidas.append(nome)
        if info.get("game_changer"):
            game_changers.append(nome)
        if any(p in oracle for p in mld_padroes):
            mld_cards.append(nome)
        if "extra turn" in oracle and "take an extra turn" in oracle:
            extra_turns.append(nome)

    fast_mana = bracket_motor.get("fast_mana_detectada", [])
    tutores = bracket_motor.get("tutores_detectados", [])
    free_spells = bracket_motor.get("free_spells_detectadas", [])
    combos = bracket_motor.get("combos_detectados", [])
    taplands = int(bracket_motor.get("taplands_qtd", 0) or 0)

    # Piso oficial dos 5 Brackets
    b_motor_raw = int(bracket_motor.get("bracket", 2) or 2)
    if (len(fast_mana) >= 2 and len(tutores) >= 2 and len(free_spells) >= 2 and cmc_medio <= 2.2) or b_motor_raw >= 4 and len(game_changers) >= 4 and cmc_medio <= 2.35:
        bracket = 5
    elif len(game_changers) >= 4 or len(mld_cards) >= 1 or len(extra_turns) >= 2 or (b_motor_raw >= 4 and cmc_medio <= 2.6):
        bracket = 4
    elif len(game_changers) >= 1 or len(combos) >= 1 or b_motor_raw == 3 or (cmc_medio <= 2.85 and pct_early >= 35):
        bracket = 3
    elif cmc_medio <= 3.55 or pct_early >= 22:
        bracket = 2
    else:
        bracket = 1

    BRACKET_TURNOS = {
        1: "9+ turnos",
        2: "7–9 turnos",
        3: "6–7 turnos",
        4: "4–5 turnos",
        5: "Turnos 2–4 (cEDH)",
    }
    turno_vitoria = BRACKET_TURNOS.get(bracket, "7–9 turnos")

    evidencias = [
        f"Fechamento constante projetado: {turno_vitoria} (curva CMC {cmc_medio:.2f} · {pct_early:.1f}% jogável até Turno 2 · {taplands} taplands puras)"
    ]
    if game_changers:
        evidencias.append(f"{len(game_changers)} Game Changer(s) oficial(is) Scryfall: {', '.join(game_changers[:4])}")
    else:
        evidencias.append("0 Game Changers oficiais detectados (piso de regras compatível com Brackets 1–2)")
    if combos:
        evidencias.append(f"Peça(s) de combo compacto detectadas: {', '.join(combos[:3])}")
    if tutores:
        evidencias.append(f"{len(tutores)} tutor(es) eficiente(s): {', '.join(tutores[:3])}")
    if mld_cards:
        evidencias.append(f"Negação em massa de terrenos: {', '.join(mld_cards)}")
    if banidas:
        evidencias.append(f"Carta(s) banida(s) em Commander: {', '.join(banidas)} (corte obrigatório)")

    return {
        "bracket": bracket,
        "turno_vitoria": turno_vitoria,
        "evidencias": evidencias,
        "banidas": banidas,
        "game_changers": game_changers,
        "taplands": taplands,
    }


def _analisar_mana_completa(
    resultado: dict[str, Any],
    enriq: dict[str, dict[str, Any]],
    ci_comandante: list[str],
    ptax: float,
) -> dict[str, Any]:
    curva_raw = resultado.get("curva_cmc", {})
    curva = [
        {"label": "CMC 1", "qtd": int(curva_raw.get(1, 0) + curva_raw.get(0, 0))},
        {"label": "CMC 2", "qtd": int(curva_raw.get(2, 0))},
        {"label": "CMC 3", "qtd": int(curva_raw.get(3, 0))},
        {"label": "CMC 4", "qtd": int(curva_raw.get(4, 0))},
        {"label": "CMC 5", "qtd": int(curva_raw.get(5, 0))},
        {"label": "CMC 6", "qtd": int(curva_raw.get(6, 0))},
        {"label": "7+", "qtd": int(curva_raw.get("7+", 0))},
    ]

    pips_raw = resultado.get("pips_cores", {})
    cores_ativas = [c for c in ["W", "U", "B", "R", "G"] if c in ci_comandante or pips_raw.get(c, 0) > 0]
    if not cores_ativas:
        cores_ativas = ["B", "R"]

    # Conta fontes produzidas pelas lands e pedras/dorks
    fontes = Counter()
    cartas = resultado.get("cartas_processadas", [])
    for c in cartas:
        tl = (c.get("type_line") or "").lower()
        oracle = (c.get("dados", {}).get("oracle_text") or "").lower()
        qtd = int(c.get("quantidade", 1))
        if "land" not in tl and "Ramp" not in str(c.get("papeis", [])):
            continue
        chave = motor.limpar_nome_carta(c["nome"])
        prod = enriq.get(chave, {}).get("produced_mana") or []
        if "any color" in oracle or "command tower" in chave:
            for cor in cores_ativas:
                fontes[cor] += qtd
        elif prod:
            for cor in prod:
                if cor in cores_ativas:
                    fontes[cor] += qtd
        else:
            for cor in cores_ativas:
                if f"{{{cor.lower()}}}" in oracle:
                    fontes[cor] += qtd

    total_pips = sum(int(pips_raw.get(c, 0)) for c in cores_ativas) or 1
    total_fontes = sum(fontes.get(c, 0) for c in cores_ativas) or 1

    pips_list = []
    cores_deficit = []
    for cor in cores_ativas:
        qtd_pips = int(pips_raw.get(cor, 0))
        pct_pips = round((qtd_pips / total_pips) * 100)
        pct_fontes = round((fontes.get(cor, 0) / total_fontes) * 100)
        diff = pct_fontes - pct_pips
        if diff <= -5:
            nota = f"Déficit de {abs(diff)} p.p.: adicione fontes de {CORES_INFO[cor]['nome']}."
            cores_deficit.append(cor)
        elif diff >= 5:
            nota = f"Cobertura confortável (+{diff} p.p. acima da demanda de pips)."
        else:
            nota = "Proporção equilibrada entre pips e fontes."
        pips_list.append({
            "cor": CORES_INFO[cor]["nome"],
            "pips": qtd_pips,
            "pctPips": pct_pips,
            "pctFontes": pct_fontes,
            "hex": CORES_INFO[cor]["hex"],
            "nota": nota,
        })

    early = resultado.get("fases", {}).get("early", {})
    hiper = [
        {
            "label": "2+ Terrenos na mão inicial (7 cartas)",
            "valor": f"{float(early.get('prob_2_terrenos', 0.0)) * 100:.1f}%".replace(".", ","),
        },
        {
            "label": "Jogada garantida no Turno 1",
            "valor": f"{float(early.get('prob_t1', 0.0)) * 100:.1f}%".replace(".", ","),
        },
        {
            "label": "2+ jogadas nos Turnos 1 e 2",
            "valor": f"{float(early.get('prob_2_early', 0.0)) * 100:.1f}%".replace(".", ","),
        },
    ]

    papeis_tot = resultado.get("totais_papeis", {})
    ramp_detalhes = [
        f"Ramp Tradicional / Pedras & Dorks: {int(papeis_tot.get('Ramp Tradicional', 0))}",
        f"Ramp de Sinergia (Tesouros): {int(papeis_tot.get('Ramp de Sinergia (Tesouro)', 0))}",
        f"Mana de Sacrifício & Rituais: {int(papeis_tot.get('Mana de Sacrifício / Ritual', 0))}",
    ]

    # Sugestões de lands baratas na identidade de cor fora do deck
    nomes_no_deck = {motor.limpar_nome_carta(c["nome"]) for c in cartas}
    lands_sugeridas = []
    if len(cores_ativas) >= 2:
        ci_str = "".join(cores_ativas).lower()
        q = f"t:land f:commander id<={ci_str} produces>=2 usd<=2 -t:basic -o:\"enters the battlefield tapped\" -o:\"choose a creature type\" game:paper"
        cands = _buscar_scryfall_query(q, max_results=12)
        if not cands:
            q_fallback = f"t:land f:commander id<={ci_str} produces>=2 usd<=2.5 -t:basic -o:\"choose a creature type\" game:paper"
            cands = _buscar_scryfall_query(q_fallback, max_results=12)
        for lc in cands:
            if motor.limpar_nome_carta(lc["name"]) not in nomes_no_deck:
                lands_sugeridas.append({
                    "nome": lc["name"],
                    "precoBRL": round(float(lc["usd"]) * ptax, 2),
                    "motivo": "Ajuda a equilibrar as cores sem depender de tapland pura.",
                })
            if len(lands_sugeridas) >= 3:
                break

    return {
        "curva": curva,
        "pips": pips_list,
        "hipergeometrica": hiper,
        "ramp": ramp_detalhes,
        "landsSugeridas": lands_sugeridas,
        "alerta": (
            f"Atenção às fontes de {', '.join(cores_deficit)}" if cores_deficit
            else "Proporção de cores equilibrada entre lands e mágicas"
        ),
    }


def _otag_para_texto(papeis_str: str, type_line: str) -> tuple[str, str, bool]:
    """Mapeia papel e tipo para filtro Scryfall (otag + trava -t:land para não-terrenos)."""
    p = papeis_str.lower()
    tl = type_line.lower()
    e_land = "land" in tl
    trava = "" if e_land else "-t:land"

    if e_land:
        return 't:land -t:basic -o:"enters the battlefield tapped" -o:"choose a creature type"', "Terreno Desvirado", True
    if "wipe" in p or "global" in p:
        return f"otag:board-wipe {trava}".strip(), "Remoção Global", False
    if "remoção" in p:
        return f"otag:removal {trava}".strip(), "Remoção Pontual", False
    if "anulação" in p or "counter" in p:
        return f"otag:counterspell {trava}".strip(), "Anulação", False
    if "proteção" in p:
        return f"otag:protection {trava}".strip(), "Proteção", False
    if "tutor" in p:
        return f"otag:tutor {trava}".strip(), "Tutor", False
    if "compra" in p or "vantagem" in p or "card advantage" in p or "cantrip" in p:
        return f"otag:draw {trava}".strip(), "Compra de Cartas", False
    if "ramp" in p or "rampa" in p or "pedra" in p or "dork" in p or "tesouro" in p or "ritual" in p or "redução de custo" in p:
        return f"otag:ramp {trava}".strip(), "Rampa / Aceleração", False
    if "sac outlet" in p:
        return f"otag:sacrifice-outlet {trava}".strip(), "Sac Outlet", False
    if "recursão" in p or "reanima" in p:
        return f"otag:recursion {trava}".strip(), "Recursão", False
    if "wincon" in p or "drenagem" in p or "finalizador" in p:
        return f"otag:burn {trava}".strip(), "Pressão / Finalização", False
    if "creature" in tl:
        return "t:creature", "Criatura", False
    if "artifact" in tl:
        return "t:artifact", "Artefato", False
    if "enchantment" in tl:
        return "t:enchantment", "Encantamento", False
    if "instant" in tl:
        return "t:instant", "Mágica Instantânea", False
    return "t:sorcery", "Feitiço", False


def _otag_para_carta(c: dict[str, Any]) -> tuple[str, str]:
    """Compatibilidade: extrai filtro Scryfall a partir do objeto carta do motor."""
    papeis_str = " ".join(list(c.get("papeis", [])) + [c.get("papel_principal") or ""])
    otag, desc, _ = _otag_para_texto(papeis_str, c.get("type_line") or "")
    return otag, desc


def _pontuar_cartas(
    resultado: dict[str, Any],
    grafo: dict[str, Any],
    enriq: dict[str, dict[str, Any]],
    bracket_info: dict[str, Any],
    ptax: float,
) -> list[dict[str, Any]]:
    """Calcula as notas 0–100 (4 critérios objetivos) e classifica nos 4 níveis."""
    nos_por_nome = {motor.limpar_nome_carta(n["nome"]): n for n in grafo.get("nos", [])}
    cmd_nome = motor.limpar_nome_carta(resultado.get("comandante", ""))
    bracket_atual = bracket_info["bracket"]
    cartas_avaliadas = []

    for idx, c in enumerate(resultado.get("cartas_processadas", [])):
        nome = c["nome"]
        chave = motor.limpar_nome_carta(nome)
        is_basic = chave in TERRENOS_BASICOS
        is_cmd = bool(cmd_nome and chave == cmd_nome)
        if is_basic or is_cmd:
            continue

        info = enriq.get(chave, {})
        usd = info.get("usd")
        preco_brl = round(float(usd) * ptax, 2) if usd else 0.0
        banida = info.get("commander_legality") == "banned"
        gc = bool(info.get("game_changer"))
        edhrec_rank = info.get("edhrec_rank")
        tl = (c.get("type_line") or "").lower()
        oracle_raw = c.get("dados", {}).get("oracle_text") or ""
        oracle = oracle_raw.lower()
        image_uri = c.get("dados", {}).get("image_uri") or ""
        mana_cost = c.get("mana_cost") or ""
        type_line_raw = c.get("type_line") or ""
        cmc = float(c.get("cmc", 0.0) or 0.0)
        papeis = c.get("papeis") or set()
        papel_lbl = c.get("papel_principal") or "Suporte"

        no = nos_por_nome.get(chave, {})
        core_score = float(no.get("core_score", 40.0))

        if banida:
            cartas_avaliadas.append({
                "id": f"c-{idx}",
                "nome": nome,
                "cmc": int(cmc),
                "manaCost": mana_cost,
                "typeLine": type_line_raw,
                "oracleText": oracle_raw,
                "imageUri": image_uri,
                "papel": "BANIDA",
                "tier": "corte",
                "nota": 0,
                "criterios": {"papel": 0, "sinergia": 0, "mana": 0, "bracket": 0},
                "precoBRL": preco_brl,
                "economiaBRL": 0.0,
                "diagnostico": "Carta banida no formato Commander. O deck está irregular até a substituição.",
                "acaoSugerida": "Corte obrigatório: escolha uma substituta legal abaixo ou na aba Trocas.",
                "_raw": c,
                "_usd": usd or 0.0,
                "_gc": gc,
            })
            continue

        # 1. Papel Funcional (0–30)
        if "land" in tl:
            e_tapland_pura = "enters the battlefield tapped" in oracle and "unless" not in oracle
            papel_pts = 15 if e_tapland_pura else 25
        elif any(k in str(papeis).lower() for k in ("wincon", "outlet", "payoff", "remoção", "wipe", "compra", "ramp", "tutor", "proteção")):
            papel_pts = 26 if len(papeis) >= 2 else 23
        elif "Suporte" not in papel_lbl and "Combate" not in papel_lbl:
            papel_pts = 20
        else:
            papel_pts = 13

        # 2. Sinergia no Grafo (0–30) usando analisador_tematico.py
        if "land" in tl:
            sinergia_pts = 10 if ("enters the battlefield tapped" in oracle and "unless" not in oracle) else 22
        else:
            sinergia_pts = int(round(max(6.0, min(30.0, core_score * 0.30))))

        # 3. Eficiência de Mana & Ritmo (0–25)
        if "land" in tl:
            e_tapland_pura = "enters the battlefield tapped" in oracle and "unless" not in oracle
            mana_pts = 10 if e_tapland_pura else 23
        else:
            base_mana = 24 if cmc <= 2 else 21 if cmc == 3 else 16 if cmc == 4 else 12 if cmc == 5 else 9
            if edhrec_rank and edhrec_rank <= 1500:
                base_mana = min(25, base_mana + 2)
            mana_pts = base_mana

        # 4. Alinhamento de Bracket (0–15)
        if gc and bracket_atual <= 2:
            bracket_pts = 6
        elif "tutor" in papel_lbl.lower() and cmc >= 4 and bracket_atual >= 3:
            bracket_pts = 7
        else:
            bracket_pts = 13 if not gc else 14

        nota = max(1, min(100, papel_pts + sinergia_pts + mana_pts + bracket_pts))

        if nota >= 80:
            tier = "nucleo"
            diag = f"Alta aderência ao plano ({papel_lbl}, CMC {int(cmc)}, sinergia {int(core_score)}%)."
            acao = "Manter no núcleo do deck."
        elif nota >= 60:
            tier = "upgrade"
            diag = f"Cumpre bem o papel ({papel_lbl}), mas há espaço para ganhar eficiência de mana ou sinergia."
            acao = "Opcional: lapidar na aba Budget & Upgrades mantendo o bracket."
        elif nota >= 40:
            tier = "trocar"
            if "land" in tl and "enters the battlefield tapped" in oracle:
                diag = "Terreno entra virado sem condição, atrasando a curva inicial."
                acao = "Trocar por dual desvirada ou condicional barata."
            else:
                diag = f"Eficiência abaixo do ideal para o ritmo do deck (CMC {int(cmc)}, sinergia {int(core_score)}%)."
                acao = "Substituir por carta mais enxuta na mesma função."
        else:
            tier = "corte"
            diag = f"Baixo impacto no plano central do comandante ({papel_lbl}, sinergia {int(core_score)}%)."
            acao = "Candidata direta a corte para reforçar lacunas do deck."

        cartas_avaliadas.append({
            "id": f"c-{idx}",
            "nome": nome,
            "cmc": int(cmc),
            "manaCost": mana_cost,
            "typeLine": type_line_raw,
            "oracleText": oracle_raw,
            "imageUri": image_uri,
            "papel": f"{papel_lbl} · GC" if gc else papel_lbl,
            "tier": tier,
            "nota": nota,
            "criterios": {
                "papel": papel_pts,
                "sinergia": sinergia_pts,
                "mana": mana_pts,
                "bracket": bracket_pts,
            },
            "precoBRL": preco_brl,
            "economiaBRL": 0.0,
            "diagnostico": diag,
            "acaoSugerida": acao,
            "_raw": c,
            "_usd": usd or 0.0,
            "_gc": gc,
        })

    return cartas_avaliadas


def _gerar_trocas(
    cartas_avaliadas: list[dict[str, Any]],
    nomes_no_deck: set[str],
    ci_comandante: list[str],
    papeis_gaps: list[str],
    ptax: float,
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Gera a escada Budget (3 degraus), Upgrades no mesmo Bracket e Upgrades Subindo Bracket."""
    ci_str = "".join(ci_comandante).lower() or "c"
    id_filtro = f"id<={ci_str}"

    sem_perda: list[dict[str, Any]] = []
    equilibrado: list[dict[str, Any]] = []
    maxima: list[dict[str, Any]] = []
    upgrades: list[dict[str, Any]] = []
    subir_bracket: list[dict[str, Any]] = []

    usadas_entrada = set(nomes_no_deck)

    def _montar_par(
        swap_id: str,
        item: dict[str, Any],
        subst: dict[str, Any],
        forca: str,
        forca_cls: str,
        bracket_info: str,
        motivo: str,
        checked: bool = True,
    ) -> dict[str, Any]:
        return {
            "id": swap_id,
            "sai": item["nome"],
            "saiPreco": item["precoBRL"],
            "saiImage": item.get("imageUri", ""),
            "saiEffect": item.get("oracleText", ""),
            "entra": subst["name"],
            "entraPreco": round(float(subst["usd"]) * ptax, 2),
            "entraImage": subst.get("image_uri", ""),
            "entraEffect": subst.get("oracle_text", ""),
            "entraManaCost": subst.get("mana_cost", ""),
            "forca": forca,
            "forcaClass": forca_cls,
            "bracketInfo": bracket_info,
            "motivo": motivo,
            "checked": checked,
        }

    # 1. Banidas entram obrigatoriamente nos três modos
    for item in cartas_avaliadas:
        if item["papel"] == "BANIDA":
            q = f"f:commander {id_filtro} otag:ramp -t:land usd<=5 game:paper"
            cands = _buscar_scryfall_query(q, max_results=10)
            subst = next((x for x in cands if motor.limpar_nome_carta(x["name"]) not in usadas_entrada), None)
            if not subst:
                subst = {"name": "Arcane Signet", "usd": 1.4, "image_uri": "", "oracle_text": "{T}: Add one mana of any color in your commander's color identity.", "mana_cost": "{2}"}
            usadas_entrada.add(motor.limpar_nome_carta(subst["name"]))
            par = _montar_par(
                f"ban-{item['id']}",
                item,
                subst,
                "Troca Obrigatória (Banida)",
                "badge-cut",
                "Torna o deck legal",
                "Remove carta banida em Commander mantendo aceleração dentro da identidade de cor.",
                True,
            )
            sem_perda.append(par)
            upgrades.append(dict(par, id=f"up-ban-{item['id']}"))
            subir_bracket.append(dict(par, id=f"sb-ban-{item['id']}"))

    # 2. Trocas Budget para até 6 cartas caras (>= R$ 20)
    caras = sorted(
        [x for x in cartas_avaliadas if x["precoBRL"] >= 20 and x["papel"] != "BANIDA"],
        key=lambda x: x["precoBRL"],
        reverse=True,
    )[:6]

    for item in caras:
        otag, role_desc = _otag_para_carta(item["_raw"])
        usd_max = max(0.25, round(item["_usd"] * 0.5, 2))
        q = f"f:commander {id_filtro} {otag} usd<={usd_max} game:paper"
        cands = _buscar_scryfall_query(q, max_results=15)
        subst = next(
            (x for x in cands if motor.limpar_nome_carta(x["name"]) not in usadas_entrada and not x["game_changer"]),
            None,
        )
        if not subst:
            tl_q = "t:creature" if "creature" in (item["_raw"].get("type_line") or "").lower() else "t:instant"
            cands = _buscar_scryfall_query(f"f:commander {id_filtro} {tl_q} usd<={usd_max} game:paper", max_results=12)
            subst = next((x for x in cands if motor.limpar_nome_carta(x["name"]) not in usadas_entrada), None)
        if not subst:
            continue

        entra_nome = subst["name"]
        entra_brl = round(float(subst["usd"]) * ptax, 2)
        economia = max(0.0, round(item["precoBRL"] - entra_brl, 2))
        if economia < 10:
            continue

        item["economiaBRL"] = economia
        item["acaoSugerida"] = f"Alternativa budget ({role_desc}): {entra_nome} (~R$ {entra_brl:.0f}), economiza R$ {economia:.0f}."
        usadas_entrada.add(motor.limpar_nome_carta(entra_nome))

        cmc_diff = int(subst["cmc"]) - item["cmc"]
        par = _montar_par(
            f"bg-{item['id']}",
            item,
            subst,
            "Custo de mana igual/menor" if cmc_diff <= 0 else f"Pequena perda (CMC +{cmc_diff})",
            "badge-good" if cmc_diff <= 0 else "badge-warn",
            "Reduz Game Changer" if item["_gc"] else "Mantém Bracket",
            f"Substitui {item['nome']} mantendo a função ({role_desc}) com economia de R$ {economia:.0f}.",
            not item["_gc"],
        )

        if item["_gc"]:
            maxima.append(par)
        elif cmc_diff <= 0:
            sem_perda.append(par)
        else:
            equilibrado.append(par)

    # 3. Upgrades no mesmo Bracket (até 4 vagas: cortes, trocar ou gaps)
    alvos_upgrade = sorted(
        [x for x in cartas_avaliadas if x["tier"] in ("corte", "trocar", "upgrade") and x["papel"] != "BANIDA"],
        key=lambda x: x["nota"],
    )[:4]

    usadas_up = set(nomes_no_deck)
    for idx_u, item in enumerate(alvos_upgrade):
        if idx_u == 0 and "Wipes" in papeis_gaps:
            gap_tag, gap_desc = "otag:board-wipe -t:land", "Preenche gap (0 Wipes)"
        elif "land" in (item["_raw"].get("type_line") or "").lower():
            gap_tag, gap_desc = 't:land -t:basic -o:"enters the battlefield tapped" -o:"choose a creature type"', "Elimina tapland pura"
        else:
            otag, role_desc = _otag_para_carta(item["_raw"])
            gap_tag, gap_desc = otag, f"Upgrade ({role_desc})"

        q = f"f:commander {id_filtro} {gap_tag} usd<=15 -is:gamechanger game:paper"
        cands = _buscar_scryfall_query(q, max_results=12)
        subst = next((x for x in cands if motor.limpar_nome_carta(x["name"]) not in usadas_up), None)
        if not subst:
            continue
        usadas_up.add(motor.limpar_nome_carta(subst["name"]))
        upgrades.append(_montar_par(
            f"up-{item['id']}",
            item,
            subst,
            gap_desc,
            "badge-good",
            "Mantém Bracket (sem GC extra)",
            f"Substitui {item['nome']} (nota {item['nota']}/100) fortalecendo a consistência sem subir de bracket.",
            True,
        ))

    # 4. Upgrades Subindo de Bracket (inclui Game Changers & Staples de alta potência)
    alvos_sb = sorted(
        [x for x in cartas_avaliadas if not x["_gc"] and x["papel"] != "BANIDA" and x["tier"] in ("corte", "trocar", "upgrade")],
        key=lambda x: x["nota"],
    )[:5]
    usadas_sb = set(nomes_no_deck)
    for idx_s, item in enumerate(alvos_sb):
        otag, role_desc = _otag_para_carta(item["_raw"])
        # Nas 2 primeiras vagas tenta puxar Game Changers da cor/função; nas demais busca staples sem trava de bracket
        subst = None
        if idx_s < 2 and "land" not in (item["_raw"].get("type_line") or "").lower():
            q_gc = f"f:commander {id_filtro} is:gamechanger {otag} usd<=80 game:paper"
            cands_gc = _buscar_scryfall_query(q_gc, max_results=10)
            subst = next((x for x in cands_gc if motor.limpar_nome_carta(x["name"]) not in usadas_sb), None)
            if not subst:
                cands_gc = _buscar_scryfall_query(f"f:commander {id_filtro} is:gamechanger -t:land usd<=80 game:paper", max_results=12)
                subst = next((x for x in cands_gc if motor.limpar_nome_carta(x["name"]) not in usadas_sb), None)
        if not subst:
            q_st = f"f:commander {id_filtro} {otag} usd<=80 game:paper"
            cands_st = _buscar_scryfall_query(q_st, max_results=15)
            subst = next((x for x in cands_st if motor.limpar_nome_carta(x["name"]) not in usadas_sb and x["cmc"] <= max(2, item["cmc"])), None)
            if not subst:
                subst = next((x for x in cands_st if motor.limpar_nome_carta(x["name"]) not in usadas_sb), None)
        if not subst:
            continue
        usadas_sb.add(motor.limpar_nome_carta(subst["name"]))
        eh_gc = bool(subst.get("game_changer"))
        subir_bracket.append(_montar_par(
            f"sb-{item['id']}",
            item,
            subst,
            "Game Changer / Staple Top" if eh_gc else f"Alta Potência ({role_desc})",
            "badge-warn" if eh_gc else "badge-good",
            "Sobe / Pressiona Bracket (+GC)" if eh_gc else "Upgrade Irrestrito",
            f"Eleva o teto de poder no lugar de {item['nome']} (CMC {int(subst['cmc'])}, ranking EDHREC top).",
            True,
        ))

    return {"sem_perda": sem_perda, "equilibrado": equilibrado, "maxima": maxima}, upgrades, subir_bracket


# ------------------------------------------------------------------------------
# Aplicação FastAPI + Rotas
# ------------------------------------------------------------------------------
app = FastAPI(title="Lorem Commander MVP Bridge", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ImportarLinkReq(BaseModel):
    url: str


class AnalisarReq(BaseModel):
    texto: str
    bracket_override: int | None = None


class FeedbackReq(BaseModel):
    score: str
    text: str
    comandante: str | None = None


class SubstitutasReq(BaseModel):
    nome: str
    papel: str = ""
    type_line: str = ""
    cmc: int = 2
    preco_brl: float = 0.0
    cores: list[str] = []
    nomes_no_deck: list[str] = []
    modo: str = "mesmo_bracket"  # mesmo_bracket | budget | subir_bracket
    oracle_text: str = ""
    tese: dict[str, Any] | None = None


@app.get("/")
def serve_index():
    return FileResponse(WIREFRAME_DIR / "index.html")


@app.get("/styles.css")
def serve_css():
    return FileResponse(WIREFRAME_DIR / "styles.css")


@app.get("/app.js")
def serve_js():
    return FileResponse(WIREFRAME_DIR / "app.js")


@app.get("/api/exemplos")
def listar_exemplos():
    if not EXEMPLOS_DIR.exists():
        return {"exemplos": []}
    arquivos = sorted(EXEMPLOS_DIR.glob("*.txt"))
    # Prioriza deck_exemplo_ob_nixilis.txt primeiro
    arquivos.sort(key=lambda p: (0 if "ob_nixilis" in p.name else 1, p.name))
    exemplos = []
    for p in arquivos:
        exemplos.append({
            "id": p.stem,
            "nome": p.stem.replace("_", " ").replace("-", " ").title(),
            "arquivo": p.name,
            "texto": p.read_text(encoding="utf-8", errors="ignore"),
        })
    return {"exemplos": exemplos}


@app.post("/api/importar-link")
def importar_link(req: ImportarLinkReq):
    url = req.url.strip()
    if not url:
        return {"ok": False, "erro": "Informe uma URL válida do Moxfield."}
    if "moxfield.com" not in url and not re.match(r"^[a-zA-Z0-9_\-]{6,}$", url):
        return {
            "ok": False,
            "erro": "Importação direta por link suporta apenas Moxfield no momento. Cole o texto exportado na aba 'Colar Lista'.",
        }
    try:
        res = moxfield_importer.importar_deck_moxfield(url)
        return {"ok": True, "nome": res["nome"], "texto": res["conteudo_txt"]}
    except Exception as exc:
        return {
            "ok": False,
            "erro": f"O site bloqueou a leitura automática ({exc}). Exporte o deck como texto e cole na aba 'Colar Lista'.",
        }


@app.post("/api/analisar")
def analisar_endpoint(req: AnalisarReq):
    texto = (req.texto or "").strip()
    if not texto:
        raise HTTPException(status_code=400, detail="Cole uma lista de cartas antes de analisar.")
    try:
        dados = motor_paralelo.executar_analise_paralela(texto)
        return JSONResponse(dados)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Falha na pipeline paralela: {exc}")


@app.post("/api/substitutas")
def buscar_substitutas_carta(req: SubstitutasReq):
    """Busca substitutas contextuais via IA + validação Scryfall (para redundância sob demanda)."""
    try:
        saida = motor_paralelo.buscar_substitutas_contextual(
            nome=req.nome,
            papel=req.papel,
            type_line=req.type_line,
            preco_brl=req.preco_brl,
            cores=req.cores,
            nomes_no_deck=req.nomes_no_deck,
            modo=req.modo,
            tese=req.tese,
            oracle_text=req.oracle_text,
        )
        return {"candidatas": saida}
    except Exception as exc:
        return {"candidatas": [], "erro": str(exc)}


@app.post("/api/feedback")
def salvar_feedback(req: FeedbackReq):
    linha = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "score": req.score,
        "text": req.text,
        "comandante": req.comandante or "",
    }
    with open(FEEDBACK_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return {"ok": True}
