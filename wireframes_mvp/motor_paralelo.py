#!/usr/bin/env python3
"""
Motor Paralelo Estratégico — Lorem Commander MVP
================================================
Pipeline em 3 etapas encadeadas, sem modificar os arquivos originais do projeto:
1. Base Determinística + Enriquecimento Scryfall (textos Oracle, custos, legalidade, PTAX).
2. Auditoria Estratégica Holística via gerenciador_ia.py (JSON estrito):
   - Tese do Deck (equação do comandante, wincons reais, relógio de fechamento, gargalos).
   - Árvore de decisão carta a carta contra a tese (protegendo peças do Núcleo).
3. Validação em Lote no Scryfall (trava anti-alucinação: existência, cor, legalidade, preço e imagens).
"""

from __future__ import annotations

import hashlib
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

WIREFRAME_DIR = Path(__file__).resolve().parent
ROOT_DIR = WIREFRAME_DIR.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import analisador_deck as motor_orig  # noqa: E402
import analisador_tematico as tematico_orig  # noqa: E402
import gerenciador_ia  # noqa: E402

PIPELINE_VERSION = "paralelo-v9"
LIMIAR_CARA_BRL = 22.0
CACHE_ENRIQ_V2_FILE = WIREFRAME_DIR / "cache_enriquecido_v2.json"
CACHE_AUDITORIA_FILE = WIREFRAME_DIR / "cache_auditoria_ia.json"
CACHE_CANDIDATAS_FILE = WIREFRAME_DIR / "cache_candidatas.json"
CACHE_PTAX_FILE = WIREFRAME_DIR / "cache_ptax.json"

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

BRACKET_TURNOS = {
    1: "9+ turnos",
    2: "7–9 turnos",
    3: "6–7 turnos",
    4: "4–5 turnos",
    5: "Turnos 2–4 (cEDH)",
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
# Utilitários de Cache & PTAX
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


_RE_REMINDER_BOILERPLATE = re.compile(
    r"\s*\((?:"
    r"To proliferate[^)]*"
    r"|Choose any number of permanents[^)]*"
    r"|Effects that say[^)]*"
    r"|Your artifacts can help[^)]*"
    r"|This spell costs \{1\} less[^)]*"
    r"|This land enters tapped[^)]*"
    r"|\{T\}:\s*Add[^)]*"
    r"|\{[WUBRG]/P\} can be paid[^)]*"
    r"|A player with ten or more poison[^)]*"
    r"|Artifacts, legendaries, and Sagas[^)]*"
    r"|Whenever a creature with melee[^)]*"
    r"|You may pay an additional[^)]*"
    r"|This creature enters with[^)]*"
    r"|If you have no speed[^)]*"
    r"|The copy becomes a token[^)]*"
    r"|Treat phased-out[^)]*"
    r"|[0-9{}WUBRGC/]+,\s*Discard this card:[^)]*"
    r")\)",
    re.IGNORECASE,
)


def _resumir_oracle(oracle: str, limite: int = 195) -> str:
    """Remove reminder text repetitivo mantendo o texto mecânico e wincons inteiras."""
    txt = (oracle or "").replace("\n", " // ").strip()
    if not txt:
        return ""
    txt = _RE_REMINDER_BOILERPLATE.sub("", txt)
    txt = re.sub(r"\s{2,}", " ", txt).strip()
    return txt[:limite]


def enriquecer_cartas_lote_v2(nomes: list[str]) -> dict[str, dict[str, Any]]:
    """Busca dados completos em lotes de 75 no Scryfall e salva em cache_enriquecido_v2.json."""
    cache = _ler_json(CACHE_ENRIQ_V2_FILE, {})
    faltantes: list[str] = []
    vistos: set[str] = set()
    for nome in nomes:
        nome_limpo = re.sub(r"\s*\([^)]*\)\s*$", "", str(nome)).strip()
        chave = motor_orig.limpar_nome_carta(nome_limpo)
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
            with urllib.request.urlopen(req, timeout=14) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8")).get("data", [])
                    for c in data:
                        cname = motor_orig.limpar_nome_carta(c.get("name", ""))
                        oracle, mana_cost = _extrair_oracle_e_mana(c)
                        info = {
                            "name": c.get("name", ""),
                            "cmc": float(c.get("cmc", 0.0) or 0.0),
                            "mana_cost": mana_cost,
                            "type_line": c.get("type_line", ""),
                            "oracle_text": oracle,
                            "image_uri": _extrair_image_uri(c),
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
                            frente = motor_orig.limpar_nome_carta(c["name"].split("//")[0])
                            cache[frente] = info
            time.sleep(0.12)
        except Exception:
            break

    if faltantes:
        _salvar_json(CACHE_ENRIQ_V2_FILE, cache)
    return cache


def _buscar_lands_duais_baratas(cores_ativas: list[str], nomes_no_deck: set[str], ptax: float) -> list[dict[str, Any]]:
    if len(cores_ativas) < 2:
        return []
    ci_str = "".join(cores_ativas).lower()
    q = f't:land f:commander id<={ci_str} produces>=2 usd<=2 -t:basic -o:"enters the battlefield tapped" -o:"choose a creature type" game:paper'
    cache = _ler_json(CACHE_CANDIDATAS_FILE, {})
    cache_key = f"v2:{q}"
    cands = cache.get(cache_key)
    if cands is None:
        url = f"https://api.scryfall.com/cards/search?q={urllib.parse.quote(q)}&order=edhrec"
        cands = []
        try:
            req = urllib.request.Request(url, headers=SCRYFALL_HEADERS)
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8")).get("data", [])
                    for c in data[:12]:
                        usd = _extrair_menor_usd(c)
                        cands.append({
                            "name": c.get("name", ""),
                            "usd": usd if usd is not None else 0.5,
                        })
            cache[cache_key] = cands
            _salvar_json(CACHE_CANDIDATAS_FILE, cache)
            time.sleep(0.12)
        except Exception:
            cands = []

    saida = []
    for lc in cands:
        if motor_orig.limpar_nome_carta(lc["name"]) not in nomes_no_deck:
            saida.append({
                "nome": lc["name"],
                "precoBRL": round(float(lc["usd"]) * ptax, 2),
                "motivo": "Ajuda a equilibrar as cores sem depender de tapland pura.",
            })
        if len(saida) >= 3:
            break
    return saida


# ------------------------------------------------------------------------------
# Orquestrador JSON usando gerenciador_ia.py (sem alterar o original)
# ------------------------------------------------------------------------------
def _extrair_json_texto(texto: str) -> dict[str, Any]:
    s = (texto or "").strip()
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.DOTALL).strip()
    if "</think>" in s:
        s = s.split("</think>", 1)[1].strip()
    fence = re.search(r"```(?:json)?\s*(.*?)\s*```", s, re.DOTALL)
    if fence:
        s = fence.group(1).strip()
    elif s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    idx = s.find('{"')
    if idx == -1:
        idx = s.find("{")
    ridx = s.rfind("}")
    if idx != -1 and ridx > idx:
        obj = json.loads(s[idx:ridx + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError("Resposta da IA não contém JSON válido.")


_GROQ_120B_BLOQUEADO_ATE: float = 0.0


def chamar_ia_json(
    prompt: str,
    descricao_acao: str,
    campos_obrigatorios: tuple[str, ...] = ("tese",),
    max_tokens: int = 4200,
    min_itens_campo: int = 1,
    reasoning_effort: str = "low",
) -> tuple[dict[str, Any], str]:
    """Prioriza groq_gpt_oss_120b (com circuit-breaker TPD) e faz failover robusto para Gemini 3.6/3.1-lite."""
    global _GROQ_120B_BLOQUEADO_ATE
    config = gerenciador_ia.carregar_config_ia()
    erros: list[str] = []
    provedores = config.get("provedores_secundarios") or {}

    def _validar_campos(parsed: dict[str, Any]) -> None:
        for campo in campos_obrigatorios:
            val_c = parsed.get(campo)
            if not isinstance(val_c, (dict, list)) or len(val_c) < min_itens_campo:
                tam = len(val_c) if isinstance(val_c, (dict, list)) else 0
                raise ValueError(f"Campo '{campo}' vazio ou incompleto ({tam} < {min_itens_campo}).")

    def _chamar_openai_compat(nome_prov: str, dados_prov: dict[str, Any], usar_json_mode: bool = True) -> tuple[dict[str, Any], str]:
        api_key = (dados_prov.get("api_key") or "").strip()
        modelo = dados_prov.get("modelo") or ""
        base_url = dados_prov.get("base_url") or ""
        t0 = time.perf_counter()

        body_dict: dict[str, Any] = {
            "model": modelo,
            "messages": [
                {"role": "system", "content": "Responda ESTRITAMENTE com um objeto JSON válido, sem texto fora do JSON."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_tokens": max_tokens,
        }
        if usar_json_mode and "groq.com" in base_url.lower():
            body_dict["response_format"] = {"type": "json_object"}
        if "gpt-oss" in modelo.lower():
            body_dict["reasoning_effort"] = reasoning_effort

        corpo = json.dumps(body_dict).encode("utf-8")
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "LoremCommanderMVP/1.0",
        }
        req = urllib.request.Request(url, data=corpo, headers=headers)
        with urllib.request.urlopen(req, timeout=26) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
            txt = (dados["choices"][0]["message"]["content"] or "").strip()
            parsed = _extrair_json_texto(txt)
            _validar_campos(parsed)
            uso_raw = dados.get("usage") or {}
            uso = {
                "tokens_entrada": gerenciador_ia._int_seguro(uso_raw.get("prompt_tokens")),
                "tokens_saida": gerenciador_ia._int_seguro(uso_raw.get("completion_tokens")),
                "tokens_total": gerenciador_ia._int_seguro(uso_raw.get("total_tokens")),
            }
            gerenciador_ia.registrar_uso_ia(nome_prov, modelo, descricao_acao, uso, time.perf_counter() - t0, len(prompt), len(txt))
            return parsed, f"{nome_prov} ({modelo})"

    def _extrair_espera_429(e: urllib.error.HTTPError) -> tuple[float, bool]:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        cota_diaria = "per day" in err_body.lower()
        ra_raw = (e.headers.get("Retry-After") or "").strip()
        try:
            ra = float(ra_raw)
            if ra > 0:
                return ra, cota_diaria
        except ValueError:
            pass
        m_ms = re.search(r"try again in (\d+(?:\.\d+)?)ms", err_body)
        if m_ms:
            return float(m_ms.group(1)) / 1000.0, cota_diaria
        m_min = re.search(r"try again in (\d+)m(\d+(?:\.\d+)?)s", err_body)
        if m_min:
            return float(m_min.group(1)) * 60.0 + float(m_min.group(2)), cota_diaria
        m_s = re.search(r"try again in (\d+(?:\.\d+)?)s", err_body)
        if m_s:
            return float(m_s.group(1)), cota_diaria
        return 8.0, cota_diaria

    def _tentar_com_pacing(nome_prov: str, max_tentativas: int) -> tuple[dict[str, Any], str] | None:
        global _GROQ_120B_BLOQUEADO_ATE
        if nome_prov == "openrouter_free_router":
            return None
        dp = provedores.get(nome_prov)
        if not dp:
            return None
        api_key = (dp.get("api_key") or "").strip()
        modelo = dp.get("modelo") or ""
        base_url = dp.get("base_url") or ""
        if not ((dp.get("ativo") or api_key) and api_key and base_url and modelo):
            return None
        usar_json_mode = True
        for tent in range(max_tentativas):
            try:
                return _chamar_openai_compat(nome_prov, dp, usar_json_mode=usar_json_mode)
            except urllib.error.HTTPError as e:
                if e.code == 400 and usar_json_mode and tent < max_tentativas - 1:
                    usar_json_mode = False
                    erros.append(f"{nome_prov}: HTTP 400 (retry sem json_mode)")
                    continue
                if e.code == 429:
                    espera_s, cota_diaria = _extrair_espera_429(e)
                    if cota_diaria:
                        if nome_prov == "groq_gpt_oss_120b":
                            _GROQ_120B_BLOQUEADO_ATE = time.time() + 600.0
                        erros.append(f"{nome_prov}: HTTP 429 (cota diária)")
                        break
                    if tent < max_tentativas - 1:
                        time.sleep(min(max(espera_s + 0.8, 4.0), 35.0))
                        continue
                erros.append(f"{nome_prov}: HTTP {e.code}")
                break
            except Exception as e:
                erros.append(f"{nome_prov}: {str(e)[:90]}")
                break
        return None

    # 1. Modelo principal 120B (respeitando circuit-breaker de TPD)
    if time.time() >= _GROQ_120B_BLOQUEADO_ATE:
        res_120b = _tentar_com_pacing("groq_gpt_oss_120b", max_tentativas=6)
        if res_120b is not None:
            return res_120b

    # 2. Fallback Google Gemini com timeout 45s, thinking_budget=0 e retry curto em 429 por minuto
    keys_gemini = [k.strip() for k in config.get("gemini_api_keys", []) if k and k.strip()]
    modelos_gemini = ["gemini-3.6-flash", "gemini-3.1-flash-lite", "gemini-3.5-flash"]
    if keys_gemini:
        try:
            from google import genai
            from google.genai import types
            for idx_k, key in enumerate(keys_gemini, 1):
                client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=45000))
                for modelo in modelos_gemini:
                    for tent_g in range(3):
                        try:
                            t0 = time.perf_counter()
                            resp = client.models.generate_content(
                                model=modelo,
                                contents=prompt,
                                config=types.GenerateContentConfig(
                                    response_mime_type="application/json",
                                    temperature=0.2,
                                    max_output_tokens=min(8192, max_tokens + 2000),
                                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                                ),
                            )
                            txt = (getattr(resp, "text", None) or "").strip()
                            if not txt:
                                raise ValueError("Resposta vazia do Gemini.")
                            parsed = _extrair_json_texto(txt)
                            _validar_campos(parsed)
                            uso = gerenciador_ia._extrair_uso_generate_content(resp)
                            gerenciador_ia.registrar_uso_ia("gemini", modelo, descricao_acao, uso, time.perf_counter() - t0, len(prompt), len(txt))
                            return parsed, f"Gemini ({modelo})"
                        except Exception as e:
                            msg = str(e)
                            if ("429" in msg or "RESOURCE_EXHAUSTED" in msg) and not any(
                                tag in msg for tag in ("PerDay", "per_day", "GenerateRequestsPerDay")
                            ) and tent_g < 2:
                                m_g = re.search(r"retry(?:Delay[\"']?:\s*[\"']| in )(\d+(?:\.\d+)?)s", msg)
                                espera_g = float(m_g.group(1)) if m_g else 14.0
                                time.sleep(min(max(espera_g + 0.5, 4.0), 25.0))
                                continue
                            erros.append(f"Gemini {modelo} (k{idx_k}): {msg[:90]}")
                            break
        except Exception as e:
            erros.append(f"Gemini init: {str(e)[:90]}")

    # 3. Fallback emergencial groq_gpt_oss_20b (reasoning_effort=medium, 2 tentativas)
    res_20b = _tentar_com_pacing("groq_gpt_oss_20b", max_tentativas=2)
    if res_20b is not None:
        return res_20b

    raise RuntimeError("Falha em todos os provedores de IA: " + " | ".join(erros))


# ------------------------------------------------------------------------------
# Etapas 1, 2 e 3 da Pipeline Paralela
# ------------------------------------------------------------------------------
def _analisar_mana_base(resultado: dict[str, Any], enriq: dict[str, dict[str, Any]], ci_cmd: list[str], ptax: float) -> dict[str, Any]:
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
    cores_ativas = [c for c in ["W", "U", "B", "R", "G"] if c in ci_cmd or pips_raw.get(c, 0) > 0]
    if not cores_ativas:
        cores_ativas = list(ci_cmd) or ["C"]

    fontes = Counter()
    cartas = resultado.get("cartas_processadas", [])
    for c in cartas:
        tl = (c.get("type_line") or "").lower()
        oracle = (c.get("dados", {}).get("oracle_text") or "").lower()
        qtd = int(c.get("quantidade", 1))
        if "land" not in tl and "Ramp" not in str(c.get("papeis", [])):
            continue
        chave = motor_orig.limpar_nome_carta(c["nome"])
        prod = enriq.get(chave, {}).get("produced_mana") or []
        if "any color" in oracle or "command tower" in chave:
            for cor in cores_ativas:
                if cor in CORES_INFO:
                    fontes[cor] += qtd
        elif prod:
            for cor in prod:
                if cor in cores_ativas:
                    fontes[cor] += qtd
        else:
            for cor in cores_ativas:
                if f"{{{cor.lower()}}}" in oracle:
                    fontes[cor] += qtd

    total_pips = sum(int(pips_raw.get(c, 0)) for c in cores_ativas if c in CORES_INFO) or 1
    total_fontes = sum(fontes.get(c, 0) for c in cores_ativas if c in CORES_INFO) or 1

    pips_list = []
    cores_deficit = []
    for cor in cores_ativas:
        if cor not in CORES_INFO:
            continue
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
        {"label": "2+ Terrenos na mão inicial (7 cartas)", "valor": f"{float(early.get('prob_2_terrenos', 0.0)) * 100:.1f}%".replace(".", ",")},
        {"label": "Jogada garantida no Turno 1", "valor": f"{float(early.get('prob_t1', 0.0)) * 100:.1f}%".replace(".", ",")},
        {"label": "2+ jogadas nos Turnos 1 e 2", "valor": f"{float(early.get('prob_2_early', 0.0)) * 100:.1f}%".replace(".", ",")},
    ]

    papeis_tot = resultado.get("totais_papeis", {})
    ramp_detalhes = [
        f"Ramp Tradicional / Pedras & Dorks: {int(papeis_tot.get('Ramp Tradicional', 0))}",
        f"Ramp de Sinergia (Tesouros): {int(papeis_tot.get('Ramp de Sinergia (Tesouro)', 0))}",
        f"Mana de Sacrifício & Rituais: {int(papeis_tot.get('Mana de Sacrifício / Ritual', 0))}",
    ]

    nomes_no_deck = {motor_orig.limpar_nome_carta(c["nome"]) for c in cartas}
    lands_sugeridas = _buscar_lands_duais_baratas([c for c in cores_ativas if c in CORES_INFO], nomes_no_deck, ptax)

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


def _sugerir_upgrades_focados(
    tese: dict[str, Any],
    cartas_a: dict[str, Any],
    itens_entrada: list[dict[str, Any]],
    comandante_nome: str,
    ci_cmd: list[str],
) -> dict[str, Any]:
    """Etapa 2.3A: Escolhe upgrades (Mesmo Bracket + Subir Bracket) apenas para cartas NÃO-núcleo e NÃO forte-e-cara."""
    ordem_t = {"corte": 0, "trocar": 1, "upgrade": 2, "nucleo": 3}
    banidas_list = []
    magicas_candidatas = []
    lands_candidatas = []

    for it in itens_entrada:
        ia_c = cartas_a.get(it["sid"]) or {}
        t = ia_c.get("t", "upgrade")
        if it["banida"]:
            t = "corte"
        crit = ia_c.get("c") or [20, 20, 18, 12]
        nota = 0 if it["banida"] else sum(int(x) for x in crit[:4])
        forte_e_cara = (it["preco_brl"] >= LIMIAR_CARA_BRL) and (t == "nucleo" or nota >= 78) and (not it["banida"])
        e_land = "land" in (it["type_line"] or "").lower()
        row = (ordem_t.get(t, 2), nota, it, ia_c)
        if it["banida"]:
            banidas_list.append(row)
        elif t != "nucleo" and not forte_e_cara:
            if e_land:
                lands_candidatas.append(row)
            else:
                magicas_candidatas.append(row)

    magicas_candidatas.sort(key=lambda x: (x[0], x[1]))
    lands_candidatas.sort(key=lambda x: (x[0], x[1]))
    alvos_up = [(x[2], x[3]) for x in (banidas_list + magicas_candidatas[:5] + lands_candidatas[:2])[:7]]
    if not alvos_up:
        return {}

    proibidas = ", ".join(sorted({it["nome"] for it in itens_entrada} | {comandante_nome}))
    linhas_alvos = []
    for it, ia_c in alvos_up:
        oracle_short = _resumir_oracle(it["oracle_text"], 170) or "Sem texto no Scryfall"
        flag_ban = " [BANIDA - CORTE OBRIGATÓRIO]" if it["banida"] else ""
        linhas_alvos.append(
            f'{it["sid"]}| {it["nome"]}{flag_ban} | {it["mana_cost"]} | {it["type_line"]} | R${it["preco_brl"]:.0f} | '
            f'tier={ia_c.get("t","upgrade")} | papel={ia_c.get("p","")} | {oracle_short}'
        )

    cores_txt = ",".join(ci_cmd) or "Incolor"
    prompt_up = f"""Você é um deckbuilder sênior de Magic: The Gathering Commander (EDH).
TESE DO DECK ({comandante_nome} — cores permitidas: {cores_txt}):
- Arquétipo: {tese.get('arquetipo', '')}
- Postura Macro: {tese.get('postura', '')}
- Plano Central: {tese.get('plano_central', '')}
- Gatilho do Comandante: {tese.get('gatilho_comandante', '')}
- Habilitadores-Chave: {tese.get('habilitadores_chave', '')}
- Gargalos do Deck: {', '.join(tese.get('gargalos') or [])}

CARTAS PROIBIDAS (JÁ ESTÃO NO DECK — NUNCA SUGIRA NENHUMA DESTAS):
{proibidas}

CARTAS-ALVO FRACAS/LENTAS PARA MELHORIA (responda para TODOS os IDs abaixo):
{chr(10).join(linhas_alvos)}

REGRAS ESTRITAS:
1. PROIBIDO repetir o nome da própria carta-alvo ou qualquer carta da lista PROIBIDAS. Cada nome em `sm` e `ss` DEVE ser uma carta nova, legal em Commander e 100% dentro da identidade de cor `{cores_txt}`.
2. Nunca sugira terreno para substituir não-terreno, e nunca sugira mágica para substituir terreno.
3. Para CADA ID:
   - `sm` (Mesmo Bracket): 4 cartas reais em inglês (NÃO Game Changers, preço razoável) que melhorem este slot na **MESMA função ou cubram gargalos** com sinergia real com este comandante (ex.: se o alvo for tapland comum, dê dual/utility que entra em pé ou sinergia de artefato; se for filler sem sinergia, dê peça do motor ou interação limpa).
   - `ss` (Subir de Bracket): 4 cartas reais em inglês que tornem o plano geral do deck mais veloz, resiliente e capaz de **fechar o jogo em menos turnos de forma constante** (motores sinérgicos, tutores do plano, aceleradores ou finalizadores — NÃO se limite a staples genéricas/Game Changers).

SAÍDA JSON PURA:
{{"substitutas": {{"<ID>": {{"sm": ["Card A", "Card B", "Card C", "Card D"], "ss": ["Card W", "Card X", "Card Y", "Card Z"], "motivo_troca": "1 frase curta em PT-BR explicando o ganho para este deck"}}}}}}"""

    parsed_up, _ = chamar_ia_json(
        prompt_up,
        "Auditoria Estratégica 2.3A (Upgrades e Subir Bracket)",
        ("substitutas",),
        max_tokens=4800,
        min_itens_campo=max(1, len(alvos_up) // 2),
        reasoning_effort="medium",
    )
    return parsed_up.get("substitutas") or {}


def _sugerir_budget_focados(
    tese: dict[str, Any],
    cartas_a: dict[str, Any],
    itens_entrada: list[dict[str, Any]],
    comandante_nome: str,
    ci_cmd: list[str],
) -> dict[str, Any]:
    """Etapa 2.3B: Escolhe alternativas Budget com equivalência funcional estrita APENAS para cartas caras (>= R$ 22)."""
    caras = [
        (it["preco_brl"], it, cartas_a.get(it["sid"]) or {})
        for it in itens_entrada
        if it["preco_brl"] >= LIMIAR_CARA_BRL and not it["banida"]
    ]
    caras.sort(key=lambda x: x[0], reverse=True)
    alvos_bg = [(x[1], x[2]) for x in caras[:6]]
    if not alvos_bg:
        return {}

    proibidas = ", ".join(sorted({it["nome"] for it in itens_entrada} | {comandante_nome}))
    linhas_bg = []
    for it, ia_c in alvos_bg:
        oracle_short = _resumir_oracle(it["oracle_text"], 170)
        teto_brl = it["preco_brl"] * 0.45
        teto_usd = teto_brl / 5.6
        linhas_bg.append(
            f'{it["sid"]}| {it["nome"]} | {it["mana_cost"]} | {it["type_line"]} | papel={ia_c.get("p","")} | '
            f'Preço atual: R${it["preco_brl"]:.0f} -> Sugira equivalentes abaixo de R${teto_brl:.0f} (~US${teto_usd:.1f}) | {oracle_short}'
        )

    cores_txt = ",".join(ci_cmd) or "Incolor"
    prompt_bg = f"""Você é um especialista em otimização Budget de Magic: The Gathering Commander (EDH).
TESE DO DECK ({comandante_nome} — cores permitidas: {cores_txt}):
- Arquétipo: {tese.get('arquetipo', '')}
- Plano Central: {tese.get('plano_central', '')}
- Gatilho do Comandante: {tese.get('gatilho_comandante', '')}

CARTAS PROIBIDAS (JÁ ESTÃO NO DECK — NUNCA SUGIRA NENHUMA DESTAS):
{proibidas}

CARTAS CARAS (>= R$ {LIMIAR_CARA_BRL:.0f}) PARA ALTERNATIVAS MAIS BARATAS (responda para TODOS os IDs abaixo):
{chr(10).join(linhas_bg)}

REGRAS ESTRITAS DE EQUIVALÊNCIA FUNCIONAL:
1. PROIBIDO incluir o nome da própria carta cara ou cartas já no deck, e PROIBIDO sugerir cartas fora das cores `{cores_txt}`.
2. Nunca sugira terreno para substituir não-terreno, e nunca sugira mágica para substituir terreno.
3. A alternativa `sb` PRECISA cumprir **EXATAMENTE a mesma função mecânica** da carta cara (nunca troque proteção por ramp/terreno, nunca troque compra de cartas por criatura 0/2, nunca troque engine de contadores por pedra de mana!):
   - Proteção instantânea de mesa (`Dawn's Truce`, `Ripples of Potential`): SOMENTE proteção instantânea de mesa/permanentes (ex.: `Boros Charm`, `Unbreakable Formation`, `Your Temple Is Under Attack`, `Make a Stand`, `Clever Concealment`, `March of Swirling Mist`).
   - Counterspell (`Swan Song`): SOMENTE counterspell eficiente de 1–2 manas (ex.: `An Offer You Can't Refuse`, `Negate`, `Arcane Denial`, `Dovin's Veto`, `Stubborn Denial`).
   - Gerador/movedor recorrente de charge counters (`Energy Chamber`): SOMENTE carta que coloque/mova charge counters ou prolifere todo turno (ex.: `Power Conduit`, `Thrummingbird`, `Flux Channeler`).
   - Engine de compra com artefatos (`Uthros Research Craft`): SOMENTE engine barato de compra/vantagem ao conjurar artefatos (ex.: `Vedalken Archmage`, `Sai, Master Thopterist`, `Idol of Oblivion`, `Padeem, Consul of Innovation`, `Research Thief`).
   - Terreno colorido de artefatos (`Glimmervoid`): SOMENTE terreno barato sinérgico com artefatos ou multicolorido (ex.: `Darksteel Citadel`, `Treasure Vault`, `Path of Ancestry`, `Scene of the Crime`).
4. Se não existir alternativa budget honesta que cumpra exatamente a mesma função mecânica abaixo do teto de preço, retorne `sb: []`.

SAÍDA JSON PURA:
{{"budget": {{"<ID>": {{"sb": ["Cheaper A", "Cheaper B", "Cheaper C", "Cheaper D"], "motivo_budget": "1 frase curta em PT-BR explicando a equivalência mecânica exata"}}}}}}"""

    parsed_bg, _ = chamar_ia_json(
        prompt_bg,
        "Auditoria Estratégica 2.3B (Alternativas Budget)",
        ("budget",),
        max_tokens=4200,
        min_itens_campo=1,
        reasoning_effort="medium",
    )
    return parsed_bg.get("budget") or {}


def _gerar_tese_holistica(
    comandante_nome: str,
    cmd_cost: str,
    cmd_tl: str,
    ci_cmd: list[str],
    cmd_oracle: str,
    resultado: dict[str, Any],
    pips_resumo: str,
    game_changers: list[str],
    banidas: list[str],
    itens_entrada: list[dict[str, Any]],
) -> tuple[dict[str, Any], str]:
    """Etapa 2.1: Visão holística com texto Oracle completo (sem reminder text) para ler postura macro e wincons reais."""
    linhas_compactas = []
    for it in itens_entrada:
        oracle_short = _resumir_oracle(it["oracle_text"], 165) or "Sem texto Scryfall"
        linhas_compactas.append(f'{it["nome"]} | {it["mana_cost"]} | {it["type_line"]} | {oracle_short}')

    prompt_tese = f"""Você é um estrategista sênior de Magic: The Gathering Commander (EDH).
Analise o deck INTEIRO abaixo para compreender sua postura real (aggro, midrange, controle assimétrico, combo), seu pacote de interação/proteção, suas linhas REAIS de vitória conforme o texto Oracle exato das cartas, e seu relógio constante de fechamento.

COMANDANTE:
- Nome: {comandante_nome} ({cmd_cost}) — {cmd_tl}
- Identidade de Cor: {','.join(ci_cmd) or 'Incolor'}
- Texto Oracle: {_resumir_oracle(cmd_oracle, 320)}

RESUMO MATEMÁTICO DO DECK:
- Total: {resultado.get('total_cartas')} cartas ({resultado.get('terrenos')} terrenos, {resultado.get('nao_terrenos')} mágicas)
- CMC Médio (sem terrenos): {resultado.get('cmc_medio', 0.0):.2f}
- Cores: {pips_resumo}
- Game Changers oficiais na lista: {', '.join(game_changers) if game_changers else 'Nenhum'}
- Banidas detectadas: {', '.join(banidas) if banidas else 'Nenhuma'}

LISTA COMPLETA DE CARTAS NÃO-BÁSICAS DO DECK (Nome | Custo | Tipo | Efeito Oracle completo):
{chr(10).join(linhas_compactas)}

REGRAS OBRIGATÓRIAS:
1. POSTURA MACRO E ESCUDO DE CONTROLE (`postura` e `pacote_controle`):
   - Observe se o deck usa artefatos/encantamentos não-criatura ou proteções indestrutíveis (ex.: `Inspirit 8+` protegendo artefatos) combinados com múltiplos board wipes, counters e remoções pontuais. Se sim, descreva explicitamente que se trata de **Controle Assimétrico** e que proteções, counterspells, remoções pontuais e board wipes são pilares vitais do plano!
2. LINHAS REAIS DE VITÓRIA (`linhas_vitoria`):
   - Cite 2 a 4 caminhos reais de vitória **estritamente fiéis ao texto Oracle escrito acima** (**PROIBIDO inventar combos ou efeitos que não estejam escritos nas cartas**, como "Wake the Past 3 vezes" ou "Blasphemous Act ganhar jogo sozinho"!).
   - Exemplo fiel quando aplicável: `Magistrate's Scepter` (3 charge counters = turno extra; com `Inspirit` colocando 2 charge counters por combate + 1 de `Coretapper`/`Energy Chamber`/`Surge Node`/proliferate gera turnos extras contínuos); `Darksteel Reactor` (20 charge counters = vitória, acelerado por `Inspirit`, `Aetheric Amplifier` dobrando contadores, `Moxite Refinery` transferindo contadores e proliferate); finalização de combate animando artefatos com `Cyberdrive Awakener` (4/4 flying) ou `Depthshaker Titan` / `Wake the Past` + `Alibou`, ou poison com `Virulent Silencer` + proliferate.
3. GARGALOS E BRACKET:
   - Estime o Bracket oficial (1 a 5) pelo **tempo constante que o deck leva para fechar o jogo** (B1: 9+ turnos; B2: 7–9 turnos; B3: 6–7 turnos; B4: 4–5 turnos; B5 cEDH: 2–4 turnos).

SAÍDA JSON PURA:
{{
  "tese": {{
    "arquetipo": "string curta em PT-BR (ex: Controle Assimétrico de Artefatos & Charge Counters)",
    "postura": "1-2 frases explicando a postura macro e por que wipes assimétricos, proteções e interação pontual são vitais neste deck",
    "plano_central": "1-2 frases explicando como o deck controla a mesa e fecha o jogo",
    "gatilho_comandante": "o que habilita o comandante + payoff",
    "habilitadores_chave": "padrões exatos de texto Oracle que alimentam o motor e devem ser protegidos como nucleo",
    "pacote_controle": "resumo das proteções, counters, remoções pontuais e board wipes da lista que formam o escudo e NÃO devem ser cortados",
    "linhas_vitoria": ["wincon real 1 citando cartas e efeitos exatos da lista", "wincon real 2", "wincon real 3"],
    "bracket_estimado": 3,
    "fechamento_constante": "Turnos 6–7",
    "gargalos": ["gargalo 1", "gargalo 2"]
  }}
}}"""

    dados_tese, modelo_tese = chamar_ia_json(
        prompt_tese,
        "Auditoria Estratégica 2.1 (Tese Holística)",
        ("tese",),
        max_tokens=2200,
        min_itens_campo=6,
        reasoning_effort="medium",
    )
    return (dados_tese.get("tese") or {}), modelo_tese


def _classificar_lote_cartas(
    lote_itens: list[dict[str, Any]],
    lote_idx: int,
    tese: dict[str, Any],
    comandante_nome: str,
    cmd_oracle: str,
    ci_cmd: list[str],
) -> dict[str, Any]:
    """Etapa 2.2: Classifica ~26–31 cartas contra a Tese, blindando Motor + Escudo de Controle/Wipes + Mana Eficiente."""
    linhas_lote = []
    for it in lote_itens:
        oracle_raw = _resumir_oracle(it["oracle_text"], 195)
        if not it["type_line"] and not oracle_raw:
            oracle_short = "[NÃO ENCONTRADA NO SCRYFALL — classificar como trocar nota 50 pedindo para conferir grafia]"
        else:
            oracle_short = oracle_raw
        flags = []
        if it["banida"]:
            flags.append("BANIDA")
        if it["gc"]:
            flags.append("GC")
        flag_str = f" [{','.join(flags)}]" if flags else ""
        linhas_lote.append(
            f'{it["sid"]}| {it["nome"]} | {it["mana_cost"]} | {it["type_line"]} | R${it["preco_brl"]:.0f}{flag_str} | {oracle_short}'
        )

    prompt_lote = f"""Você é um estrategista sênior de Magic: The Gathering Commander (EDH).
Com base na TESE DO DECK já definida, classifique CADA CARTA do lote abaixo usando a árvore de decisão.

COMANDANTE: {comandante_nome} (cores {','.join(ci_cmd) or 'Incolor'})
Texto Oracle do Comandante: {_resumir_oracle(cmd_oracle, 260)}

TESE DO DECK:
- Arquétipo: {tese.get('arquetipo', '')}
- Postura Macro: {tese.get('postura', '')}
- Plano Central: {tese.get('plano_central', '')}
- Gatilho do Comandante: {tese.get('gatilho_comandante', '')}
- Habilitadores-Chave do Motor (PROTEGER): {tese.get('habilitadores_chave', '')}
- Escudo de Controle / Interação / Wipes (PROTEGER): {tese.get('pacote_controle', '')}
- Linhas de Vitória: {', '.join(tese.get('linhas_vitoria') or [])}

ÁRVORE DE DECISÃO POR CARTA (responda OBRIGATORIAMENTE para TODOS os {len(lote_itens)} IDs do lote):
- "nucleo" (nota 80–100):
  1) **Motor, Contadores e Wincons:** Qualquer carta cujo texto Oracle alimente o gatilho/habilitadores do comandante ou integre as linhas de vitória (ex.: `Coretapper`, `Darksteel Reactor`, `Magistrate's Scepter`, `Aetheric Amplifier`, `Moxite Refinery`, `Energy Chamber`, `Surge Node`, `Surge Conductor`, `Kilo`, `Cyberdrive Awakener`, `Depthshaker Titan`, `Wake the Past`, `Kappa Cannoneer`, `Uthros Research Craft`, `Insight Engine`, `Jhoira`, `Shimmer Myr`, `Thought Monitor`, etc.).
  2) **Escudo de Controle, Proteção, Interação Pontual e Board Wipes Assimétricos:** Em decks de controle/artefatos, remoções pontuais eficientes (`Swords to Plowshares`, `Dispatch`), counterspells (`Swan Song`, `Defabricate`), proteções de mesa (`Dawn's Truce`, `Ripples of Potential`, `Sejiri Shelter`) e board wipes (`Organic Extinction`, `Supreme Verdict`, `Blasphemous Act`, `Time Wipe`, `Dismantling Wave`) SÃO ESSENCIAIS (`"nucleo"`, nota 82–96). **PROIBIDO** rebaixar ou cortar proteção, remoção, counter ou board wipe sob o argumento de "não gerar charge counters"!
  3) **Mana Eficiente e Terrenos de Artefato:** Pedras CMC <= 2 (`Sol Ring`, `Arcane Signet`, `Mind Stone`, `Everflowing Chalice`, `Pentad Prism`), terrenos de artefato (`Ancient Den`, `Seat of the Synod`, `Great Furnace`, `Power Depot`, `The Mycosynth Gardens`, bridges) e terrenos duais que entram em pé (`Command Tower`, `Exotic Orchard`, `Spire of Industry`, painlands, filterlands como `Cascade Bluffs`/`Rugged Prairie`, checklands).
- "upgrade" (nota 62–79): Peça útil que funciona no plano ou wipe/draw secundário (ex.: `Fumigate`, `Deafening Clarion`, `Pull from Tomorrow`), mas existe versão claramente mais enxuta/sinérgica no mesmo bracket.
- "trocar" (nota 35–61): Vaga funcional que atrasa ou está frágil: tapland comum sem ser artefato (`Mystic Monastery`, `Irrigated Farmland`, `Glittering Massif`, `Radiant Summit`, `Perilous Landscape`), terreno arriscado (`Glimmervoid`), ou carta lenta no slot (`Astral Cornucopia`).
- "corte" (nota 0–34): APENAS carta banida no formato OU carta realmente sem encaixe nem no motor nem no escudo de controle (ex.: `Katara, Bending Prodigy`, `Water Whip`).

CARTAS DO LOTE {lote_idx} (ID| Nome | Custo | Tipo | Preço | Efeito Oracle):
{chr(10).join(linhas_lote)}

SAÍDA JSON PURA (inclua TODOS os {len(lote_itens)} IDs numéricos antes de `|` como chaves):
{{
  "cartas": {{
    "{lote_itens[0]['sid']}": {{
      "t": "nucleo",
      "c": [28, 28, 23, 14],
      "p": "Papel funcional curto em PT-BR (NÃO repita o nome da carta)",
      "m": "1 frase curta em PT-BR explicando o papel/nota neste deck (NÃO copie o texto Oracle em inglês)"
    }}
  }}
}}
Notas dos critérios `c`: `[papel_0_30, sinergia_0_30, mana_0_25, bracket_0_15]` (se banida, `[0,0,0,0]`)."""

    dados_lote, _ = chamar_ia_json(
        prompt_lote,
        f"Auditoria Estratégica 2.2 (Lote {lote_idx})",
        ("cartas",),
        max_tokens=4800,
        min_itens_campo=max(1, int(len(lote_itens) * 0.75)),
        reasoning_effort="low",
    )
    return dados_lote.get("cartas") or {}


def _auditar_deck_estrategico(
    comandante_nome: str,
    dados_cmd: dict[str, Any],
    itens_entrada: list[dict[str, Any]],
    resultado: dict[str, Any],
    mana_obj: dict[str, Any],
    game_changers: list[str],
    banidas: list[str],
) -> tuple[dict[str, Any], str]:
    """Etapa 2 completa em gpt-oss-120b (medium): 2.1 Tese -> 2.2 Classificação (3 lotes ~30) -> 2.3A Upgrades + 2.3B Budget."""
    assinatura = json.dumps({
        "v": PIPELINE_VERSION,
        "cmd": motor_orig.limpar_nome_carta(comandante_nome or ""),
        "itens": sorted(f"{x['quantidade']}:{motor_orig.limpar_nome_carta(x['nome'])}" for x in itens_entrada),
    }, ensure_ascii=False)
    hash_deck = hashlib.sha256(assinatura.encode("utf-8")).hexdigest()[:24]

    cache_aud = _ler_json(CACHE_AUDITORIA_FILE, {})
    if hash_deck in cache_aud:
        salvo = cache_aud[hash_deck]
        return salvo["dados"], salvo.get("modelo", "Cache IA")

    cmd_oracle = (dados_cmd.get("oracle_text") or "").replace("\n", " ")
    cmd_cost = dados_cmd.get("mana_cost") or ""
    cmd_tl = dados_cmd.get("type_line") or ""
    ci_cmd = dados_cmd.get("color_identity") or dados_cmd.get("colors") or []
    pips_resumo = ", ".join(f"{p['cor']}: {p['pctPips']}% pips / {p['pctFontes']}% fontes" for p in mana_obj.get("pips", []))

    # Etapa 2.1 — Tese Holística
    tese_a, modelo_tese = _gerar_tese_holistica(
        comandante_nome, cmd_cost, cmd_tl, ci_cmd, cmd_oracle,
        resultado, pips_resumo, game_changers, banidas, itens_entrada,
    )

    # Etapa 2.2 — Classificação em 2 lotes (~45 cartas/lote) para economizar chamadas
    meio = max(1, (len(itens_entrada) + 1) // 2)
    lotes = [itens_entrada[:meio], itens_entrada[meio:]]

    cartas_a: dict[str, Any] = {}
    for idx_l, lote_itens in enumerate(lotes, 1):
        if not lote_itens:
            continue
        bruto = _classificar_lote_cartas(
            lote_itens, idx_l, tese_a, comandante_nome, cmd_oracle, ci_cmd,
        )
        for k, v in bruto.items():
            sid_norm = re.sub(r"^c-", "", str(k).split("|")[0].strip())
            if sid_norm and isinstance(v, dict):
                cartas_a[sid_norm] = v

    # Etapa 2.3A — Upgrades e Subir de Bracket
    subs_up: dict[str, Any] = {}
    try:
        subs_up = _sugerir_upgrades_focados(tese_a, cartas_a, itens_entrada, comandante_nome, ci_cmd)
    except Exception as exc:
        print(f"[WARN 2.3A] {exc}")
        subs_up = {}

    for sid, sub_obj in subs_up.items():
        sid_norm = re.sub(r"^c-", "", str(sid).split("|")[0].strip())
        if sid_norm in cartas_a and isinstance(cartas_a[sid_norm], dict) and isinstance(sub_obj, dict):
            cartas_a[sid_norm]["sm"] = sub_obj.get("sm") or []
            cartas_a[sid_norm]["ss"] = sub_obj.get("ss") or []
            if sub_obj.get("motivo_troca"):
                cartas_a[sid_norm]["motivo_troca"] = sub_obj["motivo_troca"]

    # Etapa 2.3B — Alternativas Budget
    subs_bg: dict[str, Any] = {}
    try:
        subs_bg = _sugerir_budget_focados(tese_a, cartas_a, itens_entrada, comandante_nome, ci_cmd)
    except Exception as exc:
        print(f"[WARN 2.3B] {exc}")
        subs_bg = {}

    for sid, bg_obj in subs_bg.items():
        sid_norm = re.sub(r"^c-", "", str(sid).split("|")[0].strip())
        if sid_norm in cartas_a and isinstance(cartas_a[sid_norm], dict) and isinstance(bg_obj, dict):
            cartas_a[sid_norm]["sb"] = bg_obj.get("sb") or []
            if bg_obj.get("motivo_budget"):
                cartas_a[sid_norm]["motivo_budget"] = bg_obj["motivo_budget"]

    dados_ia = {"tese": tese_a, "cartas": cartas_a}
    if len(cartas_a) >= int(len(itens_entrada) * 0.8) and bool(subs_up):
        cache_aud[hash_deck] = {"dados": dados_ia, "modelo": modelo_tese, "ts": time.time()}
        _salvar_json(CACHE_AUDITORIA_FILE, cache_aud)
    return dados_ia, modelo_tese


def _validar_candidata(
    nome: str,
    enriq: dict[str, dict[str, Any]],
    nomes_no_deck: set[str],
    ci_set: set[str],
    e_land_origem: bool,
    modo: str,
    preco_origem_brl: float,
    origem_era_gc: bool,
    ptax: float,
) -> dict[str, Any] | None:
    nome = re.sub(r"\s*\([^)]*\)\s*$", "", str(nome)).strip()
    chave = motor_orig.limpar_nome_carta(nome)
    chave_frente = chave.split("//")[0].strip() if "//" in chave else chave
    if not chave or chave in nomes_no_deck or chave_frente in nomes_no_deck or chave in TERRENOS_BASICOS:
        return None
    info = enriq.get(chave)
    if not info or not info.get("name"):
        return None
    nome_real_limpo = motor_orig.limpar_nome_carta(info["name"])
    nome_real_frente = nome_real_limpo.split("//")[0].strip() if "//" in nome_real_limpo else nome_real_limpo
    if nome_real_limpo in nomes_no_deck or nome_real_frente in nomes_no_deck:
        return None
    if info.get("commander_legality") != "legal":
        return None
    cand_ci = set(info.get("color_identity") or [])
    if not cand_ci.issubset(ci_set):
        return None

    tl = (info.get("type_line") or "").lower()
    cand_e_land = "land" in tl
    if e_land_origem != cand_e_land:
        return None

    if modo == "mesmo_bracket" and info.get("game_changer") and not origem_era_gc:
        return None

    usd = info.get("usd")
    preco_brl = round(float(usd) * ptax, 2) if usd else 0.0
    if modo == "mesmo_bracket" and preco_brl > max(120.0, preco_origem_brl * 2.5):
        return None
    if modo == "budget":
        if preco_origem_brl <= 0 or preco_brl <= 0:
            return None
        if preco_brl > preco_origem_brl * 0.55 or (preco_origem_brl - preco_brl) < 8:
            return None

    return {
        "nome": info["name"],
        "cmc": int(float(info.get("cmc", 0.0) or 0.0)),
        "manaCost": info.get("mana_cost", ""),
        "typeLine": info.get("type_line", ""),
        "oracleText": info.get("oracle_text", ""),
        "imageUri": info.get("image_uri", ""),
        "precoBRL": preco_brl,
        "gameChanger": bool(info.get("game_changer")),
    }


# ------------------------------------------------------------------------------
# Entrada Principal do Motor Paralelo
# ------------------------------------------------------------------------------
def executar_analise_paralela(texto: str) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as tmp:
        tmp.write(texto.strip() + "\n")
        tmp_path = Path(tmp.name)

    try:
        cache_motor = motor_orig.carregar_cache()
        cartas_main, comandante_nome, _ = motor_orig.carregar_decklist(str(tmp_path), cache_motor)
        if not cartas_main:
            raise ValueError("Nenhuma carta reconhecida na lista enviada.")
        resultado = motor_orig.analisar_deck(cartas_main, comandante_nome, cotar_precos=False)
        tematico_orig.analisar_tematica_e_grafo(resultado.get("cartas_processadas", []), comandante_nome)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    todos_nomes = [c["nome"] for c in resultado.get("cartas_processadas", [])]
    if comandante_nome:
        todos_nomes.append(comandante_nome)
    enriq = enriquecer_cartas_lote_v2(todos_nomes)

    ptax_info = obter_ptax()
    ptax = float(ptax_info["valor"])

    cmd_chave = motor_orig.limpar_nome_carta(comandante_nome or "")
    dados_cmd = enriq.get(cmd_chave) or resultado.get("dados_comandante") or {}
    ci_cmd = dados_cmd.get("color_identity") or dados_cmd.get("colors") or []
    ci_set = set(ci_cmd)

    # Preço total + flags do deck
    preco_total_brl = 0.0
    banidas: list[str] = []
    game_changers: list[str] = []
    mld_cards: list[str] = []
    extra_turns: list[str] = []
    mld_padroes = ("destroy all lands", "exile all lands", "each player sacrifices all lands", "nonbasic lands are mountains")

    itens_entrada: list[dict[str, Any]] = []
    nomes_no_deck: set[str] = set()
    if cmd_chave:
        nomes_no_deck.add(cmd_chave)

    sid_counter = 0
    for c in resultado.get("cartas_processadas", []):
        nome = c["nome"]
        chave = motor_orig.limpar_nome_carta(nome)
        nomes_no_deck.add(chave)
        if "//" in chave:
            nomes_no_deck.add(chave.split("//")[0].strip())
        info = enriq.get(chave, {})
        if info.get("name"):
            nm_real = motor_orig.limpar_nome_carta(info["name"])
            nomes_no_deck.add(nm_real)
            if "//" in nm_real:
                nomes_no_deck.add(nm_real.split("//")[0].strip())
        usd = info.get("usd")
        preco_brl = round(float(usd) * ptax, 2) if usd else 0.0
        qtd = int(c.get("quantidade", 1))
        if usd:
            preco_total_brl += float(usd) * ptax * qtd

        banida = info.get("commander_legality") == "banned"
        gc = bool(info.get("game_changer"))
        oracle = info.get("oracle_text") or c.get("dados", {}).get("oracle_text") or ""
        oracle_low = oracle.lower()
        if banida:
            banidas.append(nome)
        if gc:
            game_changers.append(nome)
        if any(p in oracle_low for p in mld_padroes):
            mld_cards.append(nome)
        if "extra turn" in oracle_low and "take an extra turn" in oracle_low:
            extra_turns.append(nome)

        is_basic = chave in TERRENOS_BASICOS
        is_cmd = bool(cmd_chave and chave == cmd_chave)
        if is_basic or is_cmd:
            continue

        itens_entrada.append({
            "sid": str(sid_counter),
            "nome": info.get("name") or nome,
            "quantidade": qtd,
            "cmc": int(float(info.get("cmc", c.get("cmc", 0.0)) or 0.0)),
            "mana_cost": info.get("mana_cost") or c.get("mana_cost") or "",
            "type_line": info.get("type_line") or c.get("type_line") or "",
            "oracle_text": oracle,
            "image_uri": info.get("image_uri") or c.get("dados", {}).get("image_uri") or "",
            "preco_brl": preco_brl,
            "banida": banida,
            "gc": gc,
            "papel_motor": c.get("papel_principal") or "Suporte",
        })
        sid_counter += 1

    preco_total_brl = round(preco_total_brl, 2)
    mana_obj = _analisar_mana_base(resultado, enriq, ci_cmd, ptax)

    # Etapa 2: Auditoria Estratégica IA
    auditoria, modelo_usado = _auditar_deck_estrategico(
        comandante_nome or "Não identificado",
        dados_cmd,
        itens_entrada,
        resultado,
        mana_obj,
        game_changers,
        banidas,
    )

    tese = auditoria.get("tese") or {}
    cartas_ia = auditoria.get("cartas") or {}

    # Etapa 3: Validação em lote de TODAS as substitutas sugeridas pela IA no Scryfall
    nomes_candidatas: list[str] = []
    for entry in cartas_ia.values():
        if isinstance(entry, dict):
            for k in ("sm", "ss", "sb"):
                vals = entry.get(k) or []
                if isinstance(vals, list):
                    nomes_candidatas.extend(str(v).strip() for v in vals if v)
    enriq_completo = enriquecer_cartas_lote_v2(nomes_candidatas)

    # Bracket com piso oficial de regras + leitura holística da IA
    bracket_ia = int(tese.get("bracket_estimado") or 2)
    bracket_ia = max(1, min(5, bracket_ia))
    if len(game_changers) >= 4 or len(mld_cards) >= 1 or len(extra_turns) >= 2:
        bracket_final = max(4, bracket_ia)
    elif len(game_changers) >= 1 or resultado.get("bracket", {}).get("combos_detectados"):
        bracket_final = max(3, bracket_ia)
    else:
        bracket_final = bracket_ia
    turno_vitoria = tese.get("fechamento_constante") or BRACKET_TURNOS.get(bracket_final, "7–9 turnos")

    evidencias = [
        f"Fechamento constante projetado: {turno_vitoria} ({tese.get('plano_central', '')})".strip(),
    ]
    if game_changers:
        evidencias.append(f"{len(game_changers)} Game Changer(s) oficial(is) Scryfall: {', '.join(game_changers[:4])}")
    else:
        evidencias.append("0 Game Changers oficiais detectados (piso de regras compatível com Brackets 1–2)")
    if mld_cards:
        evidencias.append(f"Negação em massa de terrenos: {', '.join(mld_cards)}")
    if banidas:
        evidencias.append(f"Carta(s) banida(s) em Commander: {', '.join(banidas)} (corte obrigatório)")

    # Monta cartas avaliadas + substitutas validadas + pacotes de troca
    cartas_avaliadas: list[dict[str, Any]] = []
    sem_perda: list[dict[str, Any]] = []
    equilibrado: list[dict[str, Any]] = []
    maxima: list[dict[str, Any]] = []
    trocas_upgrade: list[dict[str, Any]] = []
    trocas_subir_bracket: list[dict[str, Any]] = []

    usadas_budget: set[str] = set()
    usadas_up: set[str] = set()
    usadas_sb: set[str] = set()

    for it in itens_entrada:
        ia_c = cartas_ia.get(it["sid"]) or {}
        tier = ia_c.get("t", "upgrade")
        if tier not in TIERS_META:
            tier = "upgrade"
        if it["banida"]:
            tier = "corte"

        crit = ia_c.get("c")
        if not (isinstance(crit, list) and len(crit) == 4):
            crit = [0, 0, 0, 0] if it["banida"] else [22, 20, 18, 12]
        papel_pts = max(0, min(30, int(crit[0])))
        sinergia_pts = max(0, min(30, int(crit[1])))
        mana_pts = max(0, min(25, int(crit[2])))
        bracket_pts = max(0, min(15, int(crit[3])))
        nota = 0 if it["banida"] else max(1, min(100, papel_pts + sinergia_pts + mana_pts + bracket_pts))

        forte_e_cara = (it["preco_brl"] >= LIMIAR_CARA_BRL) and (tier == "nucleo" or nota >= 78) and (not it["banida"])
        e_land = "land" in it["type_line"].lower()
        subs_validadas = {"mesmo_bracket": [], "budget": [], "subir_bracket": []}
        for modo_key, ia_key in (("mesmo_bracket", "sm"), ("budget", "sb"), ("subir_bracket", "ss")):
            if modo_key == "budget" and it["preco_brl"] < LIMIAR_CARA_BRL:
                continue
            if modo_key != "budget" and (tier == "nucleo" or forte_e_cara):
                continue
            for nome_cand in (ia_c.get(ia_key) or []):
                val = _validar_candidata(
                    str(nome_cand),
                    enriq_completo,
                    nomes_no_deck,
                    ci_set,
                    e_land,
                    modo_key,
                    it["preco_brl"],
                    it["gc"],
                    ptax,
                )
                if val and all(x["nome"] != val["nome"] for x in subs_validadas[modo_key]):
                    motivo_especifico = ia_c.get("motivo_budget") if modo_key == "budget" else ia_c.get("motivo_troca")
                    val["motivo"] = (
                        motivo_especifico
                        or (f"Alternativa budget no mesmo papel ({ia_c.get('p') or it['papel_motor']})." if modo_key == "budget" else ia_c.get("m") or "Substituta contextual alinhada à tese do deck.")
                    )
                    subs_validadas[modo_key].append(val)

        economia_brl = 0.0
        if subs_validadas["budget"]:
            melhor_b = subs_validadas["budget"][0]
            economia_brl = round(max(0.0, it["preco_brl"] - melhor_b["precoBRL"]), 2)

        papel_exib = "BANIDA" if it["banida"] else (ia_c.get("p") or it["papel_motor"])
        if it["gc"] and not it["banida"]:
            papel_exib = f"{papel_exib} · GC"

        carta_obj = {
            "id": f"c-{it['sid']}",
            "nome": it["nome"],
            "cmc": it["cmc"],
            "manaCost": it["mana_cost"],
            "typeLine": it["type_line"],
            "oracleText": it["oracle_text"],
            "imageUri": it["image_uri"],
            "papel": papel_exib,
            "tier": tier,
            "nota": nota,
            "criterios": {
                "papel": papel_pts,
                "sinergia": sinergia_pts,
                "mana": mana_pts,
                "bracket": bracket_pts,
            },
            "precoBRL": it["preco_brl"],
            "economiaBRL": economia_brl,
            "diagnostico": ia_c.get("m") or "Avaliada no contexto da tese do comandante.",
            "acaoSugerida": (
                "Corte obrigatório: carta banida em Commander."
                if it["banida"]
                else ("Peça do Núcleo: manter no deck." if tier == "nucleo" else f"Opções sugeridas disponíveis para {it['nome']}.")
            ),
            "substitutas": subs_validadas,
            "_gc": it["gc"],
            "_banida": it["banida"],
        }
        cartas_avaliadas.append(carta_obj)

        def _par_swap(sid: str, cand: dict[str, Any], forca: str, forca_cls: str, bracket_txt: str, motivo: str, checked: bool) -> dict[str, Any]:
            return {
                "id": sid,
                "sai": it["nome"],
                "saiPreco": it["preco_brl"],
                "saiImage": it["image_uri"],
                "saiEffect": it["oracle_text"],
                "entra": cand["nome"],
                "entraPreco": cand["precoBRL"],
                "entraImage": cand["imageUri"],
                "entraEffect": cand["oracleText"],
                "entraManaCost": cand["manaCost"],
                "forca": forca,
                "forcaClass": forca_cls,
                "bracketInfo": bracket_txt,
                "motivo": motivo,
                "checked": checked,
            }

        # Budget swaps
        if subs_validadas["budget"]:
            cand_b = next((x for x in subs_validadas["budget"] if x["nome"] not in usadas_budget), subs_validadas["budget"][0])
            usadas_budget.add(cand_b["nome"])
            cmc_diff = cand_b["cmc"] - it["cmc"]
            motivo_bg_base = ia_c.get("motivo_budget") or ia_c.get("m") or ""
            par_b = _par_swap(
                f"bg-{it['sid']}",
                cand_b,
                "Mesma mecânica / CMC ≤" if cmc_diff <= 0 else f"Troca Budget (CMC +{cmc_diff})",
                "badge-good" if cmc_diff <= 0 else "badge-warn",
                "Reduz Game Changer" if it["gc"] else "Mantém Bracket",
                f"{motivo_bg_base} Economia estimada de R$ {it['preco_brl'] - cand_b['precoBRL']:.0f}.".strip(),
                not it["gc"],
            )
            if cmc_diff <= 0 and not it["gc"]:
                sem_perda.append(par_b)
            elif cmc_diff <= 1:
                equilibrado.append(par_b)
            else:
                maxima.append(par_b)

        # Mesmo Bracket swaps (banidas + cortes + trocar/upgrade, excluindo fortes e caras)
        if tier != "nucleo" and not forte_e_cara and subs_validadas["mesmo_bracket"]:
            cand_u = next((x for x in subs_validadas["mesmo_bracket"] if x["nome"] not in usadas_up), None)
            if cand_u:
                usadas_up.add(cand_u["nome"])
                trocas_upgrade.append(_par_swap(
                    f"up-{it['sid']}",
                    cand_u,
                    "Troca Obrigatória (Banida)" if it["banida"] else ("Cobre gargalo / corte" if tier == "corte" else f"Upgrade ({papel_exib})"),
                    "badge-cut" if it["banida"] else "badge-good",
                    "Torna o deck legal" if it["banida"] else "Mantém Bracket",
                    ia_c.get("motivo_troca") or ia_c.get("m") or cand_u["motivo"],
                    True,
                ))

        # Subir de Bracket swaps
        if tier != "nucleo" and not forte_e_cara and subs_validadas["subir_bracket"]:
            cand_s = next((x for x in subs_validadas["subir_bracket"] if x["nome"] not in usadas_sb), None)
            if cand_s:
                usadas_sb.add(cand_s["nome"])
                trocas_subir_bracket.append(_par_swap(
                    f"sb-{it['sid']}",
                    cand_s,
                    "Acelera Wincon / Plano" if not cand_s["gameChanger"] else "Acelera Plano (+Game Changer)",
                    "badge-good" if not cand_s["gameChanger"] else "badge-warn",
                    "Sobe / Pressiona Bracket" if cand_s["gameChanger"] else "Eficiência Máxima do Plano",
                    ia_c.get("motivo_troca") or ia_c.get("m") or cand_s["motivo"],
                    True,
                ))

    # Ordena trocas colocando banidas e cortes no topo, limitando a lista principal a 8 pares limpos
    ordem_tier = {"corte": 0, "trocar": 1, "upgrade": 2, "nucleo": 3}
    nota_por_nome = {c["nome"]: (0 if c["_banida"] else 1, ordem_tier.get(c["tier"], 2), c["nota"]) for c in cartas_avaliadas}
    trocas_upgrade.sort(key=lambda s: nota_por_nome.get(s["sai"], (2, 2, 50)))
    trocas_subir_bracket.sort(key=lambda s: nota_por_nome.get(s["sai"], (2, 2, 50)))
    trocas_upgrade = trocas_upgrade[:8]
    trocas_subir_bracket = trocas_subir_bracket[:8]

    # Papéis macro & gaps do motor original
    totais_papeis = resultado.get("totais_papeis", {})
    ramp_qtd = int(totais_papeis.get("Ramp Tradicional", 0)) + int(totais_papeis.get("Ramp de Sinergia (Tesouro)", 0)) + int(totais_papeis.get("Mana de Sacrifício / Ritual", 0))
    compra_qtd = int(totais_papeis.get("Compra de Cartas Tradicional", 0)) + int(totais_papeis.get("Compra por Sacrifício", 0)) + int(totais_papeis.get("Vantagem de Cartas (Impulso)", 0))
    remocao_qtd = int(totais_papeis.get("Remoção Pontual", 0))
    wipe_qtd = int(totais_papeis.get("Remoção Global (Board Wipe)", 0))
    recursao_qtd = int(totais_papeis.get("Recursão de Cemitério", 0)) + int(totais_papeis.get("Fodder Recorrente (Cemitério)", 0))
    wincon_qtd = len(resultado.get("fases", {}).get("late", {}).get("wincons", []))

    papeis_resumo = [
        {"nome": "Rampa / Aceleração", "qtd": ramp_qtd, "meta": "10–13", "ok": ramp_qtd >= 8},
        {"nome": "Compra / Vantagem", "qtd": compra_qtd, "meta": "10–12", "ok": compra_qtd >= 8},
        {"nome": "Remoção Pontual", "qtd": remocao_qtd, "meta": "8–12", "ok": remocao_qtd >= 6},
        {"nome": "Remoções em Massa (Wipes)", "qtd": wipe_qtd, "meta": "2–4", "ok": wipe_qtd >= 1},
        {"nome": "Recursão de Cemitério", "qtd": recursao_qtd, "meta": "3–5", "ok": recursao_qtd >= 2},
        {"nome": "Finalizadores / Wincons", "qtd": wincon_qtd, "meta": "4–6", "ok": wincon_qtd >= 2},
    ]

    cartas_json = [{k: v for k, v in c.items() if not k.startswith("_")} for c in cartas_avaliadas]
    trocas_budget = {"sem_perda": sem_perda, "equilibrado": equilibrado, "maxima": maxima}
    economia_max = round(
        sum(max(0.0, s["saiPreco"] - s["entraPreco"]) for deg in trocas_budget.values() for s in deg),
        2,
    )

    return {
        "nome": comandante_nome or "Deck Analisado",
        "comandante": comandante_nome or "Não identificado",
        "custo": dados_cmd.get("mana_cost", ""),
        "cores": ci_cmd,
        "arquetipo": tese.get("arquetipo") or resultado.get("sinergia_comandante", {}).get("arquetipo", "Geral"),
        "tese": {
            "arquetipo": tese.get("arquetipo", ""),
            "postura": tese.get("postura", ""),
            "plano_central": tese.get("plano_central", ""),
            "gatilho_comandante": tese.get("gatilho_comandante", ""),
            "linhas_vitoria": tese.get("linhas_vitoria") or [],
            "gargalos": tese.get("gargalos") or [],
            "modelo_ia": modelo_usado,
        },
        "totalCartas": int(resultado.get("total_cartas", 0)),
        "terrenos": int(resultado.get("terrenos", 0)),
        "magicas": int(resultado.get("nao_terrenos", 0)),
        "cmcMedio": round(float(resultado.get("cmc_medio", 0.0)), 2),
        "precoEstimadoBRL": preco_total_brl,
        "economiaPotencialBRL": economia_max,
        "ptaxInfo": ptax_info,
        "bracketDetectado": bracket_final,
        "turnoVitoria": turno_vitoria,
        "bracketNomes": BRACKET_NOMES,
        "evidenciasBracket": evidencias,
        "banidas": banidas,
        "papeis": papeis_resumo,
        "mana": mana_obj,
        "tiers": TIERS_META,
        "cartas": cartas_json,
        "trocasBudget": trocas_budget,
        "trocasUpgrade": trocas_upgrade,
        "trocasSubirBracket": trocas_subir_bracket,
    }


def buscar_substitutas_contextual(
    nome: str,
    papel: str,
    type_line: str,
    preco_brl: float,
    cores: list[str],
    nomes_no_deck: list[str],
    modo: str,
    tese: dict[str, Any] | None = None,
    oracle_text: str = "",
) -> list[dict[str, Any]]:
    """Busca contextual sob demanda (sem fallback burro) quando uma carta Núcleo pede redundância."""
    ptax = float(obter_ptax()["valor"])
    ci_set = set(cores or [])
    nomes_deck_set: set[str] = set()
    for n in [*(nomes_no_deck or []), nome]:
        if not n:
            continue
        limpo = motor_orig.limpar_nome_carta(n)
        if limpo:
            nomes_deck_set.add(limpo)
            if "//" in limpo:
                nomes_deck_set.add(limpo.split("//")[0].strip())
    e_land = "land" in (type_line or "").lower()

    tese_txt = ""
    if tese:
        tese_txt = (
            f"Plano do deck: {tese.get('plano_central', '')} | "
            f"Gatilho do comandante: {tese.get('gatilho_comandante', '')} | "
            f"Gargalos: {', '.join(tese.get('gargalos') or [])}"
        )

    objetivo = {
        "budget": f"Alternativas MUITO mais baratas (<= 50% de R$ {preco_brl:.0f}) que façam o mesmo papel mecânico neste plano.",
        "subir_bracket": "Cartas que tornem este plano mais eficiente e acelerem o fechamento constante do deck (sem se limitar a staples/GCs).",
        "mesmo_bracket": "Cartas de redundância ou eficiência no mesmo bracket (sem adicionar Game Changers) alinhadas exatamente a este plano.",
    }.get(modo, "Alternativas alinhadas ao plano do deck.")

    lista_proibidas = ", ".join(sorted({n for n in [*(nomes_no_deck or []), nome] if n}))
    prompt = f"""Você é especialista em Magic: The Gathering Commander.
{tese_txt}
Carta analisada: {nome} ({type_line}) — Papel: {papel} — Efeito: {oracle_text[:260]}
Identidade de cor permitida: {','.join(cores) or 'Incolor'}
Objetivo ({modo}): {objetivo}

Retorne APENAS JSON puro com 4 a 6 nomes exatos de cartas reais em inglês que NÃO estejam nesta lista: {lista_proibidas}.
Formato:
{{"candidatas": [{{"nome": "Exact Card Name", "motivo": "1 frase curta em PT-BR explicando a sinergia com este deck"}}]}}"""

    parsed, _ = chamar_ia_json(
        prompt,
        f"Substitutas contextuais ({modo})",
        ("candidatas",),
        max_tokens=1600,
        min_itens_campo=1,
        reasoning_effort="low",
    )
    itens = parsed.get("candidatas") or []
    nomes_cands = [str(x.get("nome", "")).strip() for x in itens if isinstance(x, dict) and x.get("nome")]
    enriq = enriquecer_cartas_lote_v2(nomes_cands)

    saida: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for x in itens:
        if not isinstance(x, dict):
            continue
        nm = str(x.get("nome", "")).strip()
        val = _validar_candidata(nm, enriq, nomes_deck_set, ci_set, e_land, modo, preco_brl, False, ptax)
        if val and val["nome"] not in vistos:
            vistos.add(val["nome"])
            val["motivo"] = str(x.get("motivo") or "Sinérgica com a tese do deck.")
            saida.append(val)
        if len(saida) >= 4:
            break
    return saida
