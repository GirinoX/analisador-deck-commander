#!/usr/bin/env python3
"""
Analisador Estratégico Avançado de Decks Commander (Magic: The Gathering / EDH)
================================================================================
Implementa fielmente a esteira de análise arquitetada no fluxograma:
1. Ingestão e validação de 100 cartas e identificação precisa do Comandante.
2. Extração de dados da API Scryfall com cache local ultrarrápido.
3. Criação de arquivo companheiro com todas as cartas detalhadas (custo, efeitos, timing e até 5 palavras-chave).
4. Análise de curva de mana, pips e distribuição de geração por custo e cor.
5. Análise do efeito do Comandante e definição de seu papel no tempo (Iniciador de Motor, Payoff ou Combo Finisher).
6. Timing de conjuração real: diferenciação entre jogadas proativas on-curve (T1-T3) e jogadas reativas/situacionais.
7. Relatório detalhado de consistência, turno projetado de vitória e classificação oficial de Bracket (1 a 4).
8. Auditoria peça por peça com IA (Google Gemini):
   - Cartas CORE do deck -> Recomendações de cartas semelhantes fora da lista (redundância).
   - Cartas com importância, mas fracas/não recomendadas -> Investigação de motivo & opções estritamente melhores.
   - Cartas de importância mínima -> Investigação de motivo & alternativas otimizadas.
   - Cartas que não são boas para o deck -> Investigação de sinergia oculta vs. recomendação de retirada.
   - Upgrades específicos para transição de Bracket 3 para Bracket 4 (cEDH) e opções orçamentárias (budget).
"""

import os
import sys
import re
import json
import time
import math
import urllib.parse
import urllib.request
import argparse
from pathlib import Path
from collections import Counter

# Assegura suporte a UTF-8 no terminal Windows
if sys.platform.startswith("win"):
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR = get_base_dir()
CACHE_FILE = BASE_DIR / "cache_cartas.json"
SCRYFALL_API = "https://api.scryfall.com"
CONFIG_IA_FILE = BASE_DIR / "config_ia.json"
CONFIG_IA_ALT = BASE_DIR.parent / "assistente_de_video" / "config_ia.json"
PASTA_EXEMPLOS = BASE_DIR / "exemplos"
PASTA_ANALISADOS = BASE_DIR / "decks analisados"

try:
    from scraper_ligamagic import buscar_preco_ligamagic, carregar_cache as carregar_cache_liga
except ImportError:
    buscar_preco_ligamagic = None
    carregar_cache_liga = None


# ==============================================================================
# 1. GERENCIAMENTO DE CACHE E SCRYFALL API
# ==============================================================================

def carregar_cache():
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                c = json.load(f)
                # Purga do cache qualquer entrada corrompida ou com type_line 'Desconhecido'
                return {k: v for k, v in c.items() if isinstance(v, dict) and v.get("type_line") != "Desconhecido"}
        except Exception:
            return {}
    return {}


def salvar_cache(cache):
    try:
        # Não persiste entradas com type_line 'Desconhecido' para permitir nova tentativa
        cache_limpo = {k: v for k, v in cache.items() if isinstance(v, dict) and v.get("type_line") != "Desconhecido"}
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache_limpo, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Aviso] Falha ao salvar cache: {e}")


def limpar_nome_carta(nome_carta: str) -> str:
    """Higieniza o nome da carta removendo sufixos de edições, foiling e tags."""
    if not nome_carta:
        return ""
    n = nome_carta.strip().lower()
    n = re.sub(r"\s*\([A-Za-z0-9_]+\).*$", "", n).strip()
    n = re.sub(r"\s*\[[A-Za-z0-9_]+].*$", "", n).strip()
    n = re.sub(r"\s*\*.*?\*", "", n).strip()
    n = re.sub(r"\s*#.*$", "", n).strip()
    return n


def extrair_dados_carta(dados: dict, nome_fallback: str) -> dict:
    """Extrai informações canônicas da carta do Scryfall, com suporte total a cartas Dupla Face (DFCs)."""
    nome = dados.get("name", nome_fallback.title())
    mana_cost = dados.get("mana_cost", "")
    oracle = dados.get("oracle_text", "")
    type_line = dados.get("type_line", "")
    img_uri = dados.get("image_uris", {}).get("normal", "")

    # Suporte a cartas de dupla face (Transform, Modal DFCs, Battles)
    if "card_faces" in dados and dados["card_faces"]:
        faces = dados["card_faces"]
        if not img_uri and "image_uris" in faces[0]:
            img_uri = faces[0]["image_uris"].get("normal", "")
        if not mana_cost and "mana_cost" in faces[0]:
            mana_cost = faces[0].get("mana_cost", "")
        if not oracle:
            oracle = "\n//\n".join([f.get("oracle_text", "") for f in faces if f.get("oracle_text")])
        if not type_line and "type_line" in faces[0]:
            type_line = " // ".join([f.get("type_line", "") for f in faces if f.get("type_line")])

    return {
        "name": nome,
        "mana_cost": mana_cost,
        "cmc": dados.get("cmc", 0.0),
        "type_line": type_line,
        "oracle_text": oracle,
        "colors": dados.get("colors", []),
        "color_identity": dados.get("color_identity", []),
        "power": dados.get("power"),
        "toughness": dados.get("toughness"),
        "image_uri": img_uri
    }


def buscar_cartas_lote_scryfall(nomes: list, cache: dict) -> dict:
    """
    Busca cartas na API oficial do Scryfall usando o endpoint de alta performance /cards/collection.
    Divide em lotes de até 75 cartas por requisição (limite da API).
    Trata erros de Rate Limit (HTTP 429) com backoff automático e preenche o cache.
    """
    headers = {
        "User-Agent": "CommanderDeckAnalyzer/3.0",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    # Identifica nomes que precisam de consulta
    nomes_para_buscar = []
    nomes_vistos = set()
    for n in nomes:
        n_limpo = limpar_nome_carta(n)
        if not n_limpo or n_limpo in nomes_vistos:
            continue
        c_existente = cache.get(n_limpo)
        if not c_existente or c_existente.get("type_line") == "Desconhecido" or not c_existente.get("image_uri"):
            nomes_vistos.add(n_limpo)
            nomes_para_buscar.append(n)

    if not nomes_para_buscar:
        return cache

    lote_tamanho = 75
    for i in range(0, len(nomes_para_buscar), lote_tamanho):
        lote = nomes_para_buscar[i:i + lote_tamanho]

        # Para cartas dupla face (ex: Malakir Rebirth // Malakir Mire), envia a face frontal para garantir match na collection API
        identificadores = []
        for n in lote:
            n_query = n.split("//")[0].strip() if "//" in n else n
            identificadores.append({"name": n_query})

        payload = json.dumps({"identifiers": identificadores}).encode("utf-8")
        url = f"{SCRYFALL_API}/cards/collection"

        sucesso = False
        for tentativa in range(3):
            try:
                req = urllib.request.Request(url, data=payload, headers=headers)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    if resp.status == 200:
                        res_json = json.loads(resp.read().decode("utf-8"))
                        for carta_raw in res_json.get("data", []):
                            info = extrair_dados_carta(carta_raw, carta_raw.get("name", ""))
                            nome_scry_limpo = limpar_nome_carta(info["name"])
                            cache[nome_scry_limpo] = info
                            # Também armazena a face frontal se for DFC
                            if "//" in info["name"]:
                                face_front = limpar_nome_carta(info["name"].split("//")[0])
                                cache[face_front] = info

                        # Mapeia os nomes solicitados no lote
                        for n_solicitado in lote:
                            n_sol_limpo = limpar_nome_carta(n_solicitado)
                            if n_sol_limpo not in cache:
                                for carta_raw in res_json.get("data", []):
                                    c_name_limpo = limpar_nome_carta(carta_raw.get("name", ""))
                                    if n_sol_limpo == c_name_limpo or n_sol_limpo in c_name_limpo or c_name_limpo in n_sol_limpo:
                                        cache[n_sol_limpo] = extrair_dados_carta(carta_raw, n_solicitado)
                                        break
                        sucesso = True
                        time.sleep(0.12)
                        break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    retry_wait = int(e.headers.get("Retry-After", 2))
                    time.sleep(max(retry_wait, 2))
                else:
                    time.sleep(0.5)
            except Exception:
                time.sleep(0.5)

        if not sucesso:
            # Fallback pontual caso a requisição em lote falhe
            for n_carta in lote:
                buscar_carta_scryfall(n_carta, cache)

    return cache


def buscar_carta_scryfall(nome_carta, cache):
    """Busca dados completos da carta na API Scryfall com fallback seguro e tratamento de rate-limit."""
    nome_limpo = limpar_nome_carta(nome_carta)
    if not nome_limpo:
        return _carta_desconhecida(nome_carta)

    if nome_limpo in cache and cache[nome_limpo].get("type_line") != "Desconhecido":
        return cache[nome_limpo]

    # Se for dupla face, tenta buscar pela face frontal
    if "//" in nome_limpo:
        face1 = limpar_nome_carta(nome_limpo.split("//")[0])
        if face1 in cache and cache[face1].get("type_line") != "Desconhecido":
            return cache[face1]

    headers = {"User-Agent": "CommanderDeckAnalyzer/3.0", "Accept": "application/json"}

    # Tentativas com backoff automático em caso de 429
    for tentativa in range(3):
        # 1. Busca exata
        url_exact = f"{SCRYFALL_API}/cards/named?exact={urllib.parse.quote(nome_limpo)}"
        try:
            req = urllib.request.Request(url_exact, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    dados = json.loads(resp.read().decode("utf-8"))
                    carta_info = extrair_dados_carta(dados, nome_limpo)
                    cache[nome_limpo] = carta_info
                    time.sleep(0.08)
                    return carta_info
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait_t = int(e.headers.get("Retry-After", 2))
                time.sleep(max(wait_t, 2))
                continue
            elif e.code == 404:
                pass
        except Exception:
            pass

        # 2. Busca difusa (fuzzy)
        try:
            nome_fuzzy = nome_limpo.split("//")[0].strip() if "//" in nome_limpo else nome_limpo
            url_fuzzy = f"{SCRYFALL_API}/cards/named?fuzzy={urllib.parse.quote(nome_fuzzy)}"
            req = urllib.request.Request(url_fuzzy, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    dados = json.loads(resp.read().decode("utf-8"))
                    carta_info = extrair_dados_carta(dados, nome_limpo)
                    cache[nome_limpo] = carta_info
                    time.sleep(0.08)
                    return carta_info
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait_t = int(e.headers.get("Retry-After", 2))
                time.sleep(max(wait_t, 2))
                continue
            elif e.code == 404:
                break
        except Exception:
            pass

    return _carta_desconhecida(nome_limpo)


def _carta_desconhecida(nome_limpo: str) -> dict:
    return {
        "name": nome_limpo.title(),
        "mana_cost": "",
        "cmc": 0.0,
        "type_line": "Desconhecido",
        "oracle_text": "",
        "colors": [],
        "color_identity": [],
        "power": None,
        "toughness": None,
        "image_uri": ""
    }


# ==============================================================================
# 2. PARSER INTELIGENTE DE DECKLIST (MOXFIELD, ARENA, COCKATRICE, ETC.)
# ==============================================================================

def carregar_decklist(caminho_arquivo, cache=None):
    """Lê a decklist separando Mainboard, Sideboard e identificando o Comandante com precisão cirúrgica."""
    if cache is None:
        cache = carregar_cache()

    cartas_main = []
    cartas_side = []
    comandante_declarado = None
    secao_atual = "deck"

    linhas_com_espacamento = []
    with open(caminho_arquivo, "r", encoding="utf-8", errors="ignore") as f:
        linhas_com_espacamento = [l.strip() for l in f]

    # Verifica se a última linha não vazia foi separada por linha em branco (comum para comandantes isolados)
    ultima_linha_isolada = False
    idx_ultima_nao_vazia = -1
    for i in reversed(range(len(linhas_com_espacamento))):
        if linhas_com_espacamento[i]:
            idx_ultima_nao_vazia = i
            break

    if idx_ultima_nao_vazia > 0 and linhas_com_espacamento[idx_ultima_nao_vazia - 1] == "":
        ultima_linha_isolada = True

    for idx, linha_str in enumerate(linhas_com_espacamento):
        if not linha_str:
            continue

        low = linha_str.lower()
        if low.startswith(("// commander", "commander:", "[commander]")):
            secao_atual = "commander"
            continue
        elif low.startswith(("// sideboard", "sideboard:", "[sideboard]", "// maybeboard", "maybeboard:")):
            secao_atual = "sideboard"
            continue
        elif low.startswith(("// deck", "deck:", "[deck]", "// main", "main:", "[main]")):
            secao_atual = "deck"
            continue
        elif linha_str.startswith("//"):
            continue

        match = re.match(r"^(\d+)[xX]?\s+(.+)$", linha_str)
        if match:
            qtd = int(match.group(1))
            nome = match.group(2).strip()
        else:
            qtd = 1
            nome = linha_str

        nome = re.sub(r"\s*\*.*?\*", "", nome)
        nome = re.sub(r"\s*#.*$", "", nome).strip()

        secao_item = secao_atual
        if idx == idx_ultima_nao_vazia and ultima_linha_isolada and secao_atual != "commander":
            secao_item = "candidato_final"

        if secao_item == "commander":
            if not comandante_declarado:
                comandante_declarado = nome
            cartas_main.append({"quantidade": qtd, "nome": nome, "secao": "commander"})
        elif secao_item == "sideboard":
            cartas_side.append({"quantidade": qtd, "nome": nome, "secao": "sideboard"})
        elif secao_item == "candidato_final":
            cartas_main.append({"quantidade": qtd, "nome": nome, "secao": "candidato_final"})
        else:
            cartas_main.append({"quantidade": qtd, "nome": nome, "secao": "deck"})

    comandante = comandante_declarado
    total_main = sum(c["quantidade"] for c in cartas_main)

    # 1. Se a última carta estava isolada no final (ex: Inspirit ou Braids)
    if not comandante and cartas_main and cartas_main[-1].get("secao") == "candidato_final":
        cand = cartas_main[-1]
        dados_cand = buscar_carta_scryfall(cand["nome"], cache)
        tl = dados_cand.get("type_line", "").lower()
        if "legendary" in tl:
            comandante = cand["nome"]
            cand["secao"] = "commander"

    # 2. Se o Comandante foi parar no Sideboard (ex: exportação MTG Arena)
    if not comandante and cartas_side:
        for idx in reversed(range(len(cartas_side))):
            cand = cartas_side[idx]
            dados_cand = buscar_carta_scryfall(cand["nome"], cache)
            tl = dados_cand.get("type_line", "").lower()
            if "legendary" in tl and (total_main == 99 or len(cartas_side) == 1):
                comandante = cand["nome"]
                cand["secao"] = "commander"
                cartas_main.append(cand)
                cartas_side.pop(idx)
                break

    # 3. Se a primeira carta do arquivo é Lendária (ex: Ob Nixilis, Abdel Adrian)
    if not comandante and cartas_main:
        primeira = cartas_main[0]
        dados_primeira = buscar_carta_scryfall(primeira["nome"], cache)
        if "legendary" in dados_primeira.get("type_line", "").lower():
            comandante = primeira["nome"]
            primeira["secao"] = "commander"

    # 4. Fallback: Procura qualquer carta Lendária no main deck
    if not comandante:
        for c in cartas_main:
            dados_c = buscar_carta_scryfall(c["nome"], cache)
            if "legendary" in dados_c.get("type_line", "").lower():
                comandante = c["nome"]
                c["secao"] = "commander"
                break

    if not comandante and cartas_main:
        comandante = cartas_main[0]["nome"]

    return cartas_main, comandante, cartas_side


# ==============================================================================
# 3. MATEMÁTICA HIPERGEOMÉTRICA (CONSISTÊNCIA DE ABERTURA)
# ==============================================================================

def calcular_probabilidade_hipergeometrica(N, K, n, k_min):
    """Calcula P(X >= k_min) em uma distribuição hipergeométrica."""
    if N <= 0 or K < 0 or n <= 0 or k_min < 0:
        return 0.0
    if k_min > n or k_min > K:
        return 0.0

    total_combinacoes = math.comb(N, n)
    if total_combinacoes == 0:
        return 0.0

    prob = 0.0
    for k in range(k_min, min(n, K) + 1):
        favoraveis = math.comb(K, k) * math.comb(N - K, n - k)
        prob += favoraveis / total_combinacoes
    return min(max(prob, 0.0), 1.0)


# ==============================================================================
# 4. EXTRAÇÃO DE ATÉ 5 PALAVRAS-CHAVE E CLASSIFICAÇÃO DE PAPEL
# ==============================================================================

def extrair_palavras_chave(dados):
    """Extrai até 5 palavras-chave estratégicas e mecânicas da carta."""
    tl = dados.get("type_line", "").lower()
    o = dados.get("oracle_text", "").lower()
    cmc = dados.get("cmc", 0.0)
    nome = dados.get("name", "")

    tags = []

    # 1. Efeitos funcionais de alto impacto (prioridade máxima)
    if "you win the game" in o: tags.append("Wincon-Alternativa")
    if "take an extra turn" in o: tags.append("Turnos-Extras")
    if "charge counter" in o: tags.append("Charge-Counters")
    if "proliferate" in o: tags.append("Proliferação")
    if "station" in o: tags.append("Station-Tripulação")
    if "become" in o and ("4/4" in o or "flying" in o): tags.append("Alpha-Strike")
    if "deals x damage to any target" in o or "where x is the number of" in o: tags.append("Burn-Direto")
    if "create.*?treasure" in o or "treasure token" in o: tags.append("Tesouro")
    if "sacrifice" in o: tags.append("Sacrifício")
    if "dies" in o or "leaves the battlefield" in o: tags.append("Death-Trigger")
    if "return.*?graveyard" in o or "from your graveyard" in o: tags.append("Recursão")
    if "add " in o and ("mana" in o or "{" in o): tags.append("Rampa-Mana")
    if "destroy" in o or "exile" in o: tags.append("Remoção")
    if "counter target" in o: tags.append("Anulação")
    if "draw" in o: tags.append("Compra-Cartas")
    if "search your library for a card" in o: tags.append("Tutor")
    if "hexproof" in o or "indestructible" in o or "ward" in o: tags.append("Proteção")
    if "can't be blocked" in o or "flying" in o: tags.append("Evasão")

    # 2. Tipos de cartas estruturais
    if "creature" in tl: tags.append("Criatura")
    elif "artifact" in tl: tags.append("Artefato")
    elif "enchantment" in tl: tags.append("Encantamento")
    elif "instant" in tl: tags.append("Instantânea")
    elif "sorcery" in tl: tags.append("Feitiço")
    elif "land" in tl: tags.append("Terreno")

    # 3. Timing de Curva
    if cmc <= 1 and "land" not in tl: tags.append("Drop-T1")
    elif cmc == 2 and "land" not in tl: tags.append("Drop-T2")
    elif cmc >= 6 and "land" not in tl: tags.append("Bomba-LateGame")

    # Remove duplicados mantendo a ordem e limita a 5
    resultado = []
    for t in tags:
        if t not in resultado:
            resultado.append(t)
        if len(resultado) == 5:
            break

    return resultado


def definir_papel_temporal_comandante(dados_comandante):
    """Classifica o Comandante em: Iniciador de Motor, Payoff após Construção, ou Peça de Combo."""
    if not dados_comandante:
        return "Comandante Padrão", "Turno 3-4", "Desenvolver conforme disponibilidade de mana."

    cmc = dados_comandante.get("cmc", 3.0)
    oracle = dados_comandante.get("oracle_text", "").lower()
    nome = dados_comandante.get("name", "").lower()

    if "braids" in nome:
        papel = "Iniciador de Motor & Atrito (Engine Starter)"
        timing = "Turno 3 (ou T2 com rampa explosiva)"
        descricao = "Deve entrar o quanto antes, desde que haja um permanente descartável (artefato/encantamento) pronto para ser sacrificado no mesmo turno na Etapa Final."
    elif "inspirit" in nome:
        papel = "Payoff de Contadores & Blindagem de Frota (Station Payoff)"
        timing = "Turno 3 (com alvo de carga prévio) a Turno 4"
        descricao = "Exige que você já tenha pelo menos um artefato útil no campo nos turnos 1-2 para receber os 2 contadores de carga na sua primeira fase de combate."
    elif "ob nixilis" in nome:
        papel = "Motor de Impulso & Crescimento Agressivo (Damage Engine)"
        timing = "Turno 3-4 (após estabelecer fontes de pings de 1 de dano)"
        descricao = "Quer entrar quando fontes de 1 de dano já estiverem no campo para começar a exilar cartas do topo imediatamente sem se expor desprotegido."
    elif "win the game" in oracle or "take an extra turn" in oracle or cmc >= 6:
        papel = "Peça de Combo / Finalizador (Late Game Finisher)"
        timing = f"Turno {int(cmc)} ou superior"
        descricao = "Deve entrar protegido quando a mesa já estiver sob controle ou pronta para o turno letal."
    else:
        papel = "Desenvolvimento de Motor / Payoff"
        timing = f"Turno {max(2, int(cmc))}"
        descricao = "Entra na curva para estabilizar a presença de mesa e ditar o ritmo."

    return papel, timing, descricao


def definir_timing_carta(dados, dados_comandante):
    """Determina quando a carta realmente QUER ser jogada durante a partida."""
    tl = dados.get("type_line", "").lower()
    o = dados.get("oracle_text", "").lower()
    cmc = dados.get("cmc", 0.0)
    nome = dados.get("name", "")

    if "land" in tl:
        return "Terreno - Jogado no início de cada turno para progressão de mana."

    # Rampa proativa T1-T2
    if cmc <= 2 and ("add " in o or "search your library for a (basic )?land" in o or "treasure" in o or "mana" in o) and not re.search(r"destroy|counter target", o):
        return "Desenvolvimento Proativo Inicial (Turnos 1 a 2) - Quer ser jogada antes do Comandante para acelerar sua chegada."

    # Fodder / Peças de Setup T1-T2
    if cmc <= 2 and ("charge counter" in o or "when.*?dies" in o or "enters" in o or nome in ["Coretapper", "Energy Chamber", "Mishra's Bauble", "Ichor Wellspring", "Gravecrawler", "Shambling Ghast"]):
        return "Fundação & Setup Proativo (Turnos 1 a 2) - Deve estar em campo antes do Comandante descer para fornecer combustível imediato."

    # Remoções e Interações Reativas (mesmo de CMC 1-2)
    if any(k in o for k in ["destroy target", "exile target", "counter target", "gets -", "deal damage to target"]):
        return "Interação Reativa Situacional (Turnos 2 a 6+) - NÃO é jogada on-curve no T1/T2 sem alvos críticos; deve guardar mana aberta para responder a ameaças dos oponentes."

    # Proteções
    if any(k in o for k in ["hexproof", "indestructible", "ward", "counter target"]):
        return "Proteção de Janela Crítica (Turnos 3+) - Mantida na mão com mana aberta para blindar o Comandante ou salvar peças de combo."

    # Motores de Mid Game
    if 3 <= cmc <= 5:
        return "Desenvolvimento de Motor e Atrito (Turnos 3 a 5) - Consolidação de presença após a descida do Comandante."

    # Wincons e Bombas de Late Game
    if cmc >= 6 or any(k in o for k in ["you win the game", "extra turn", "become 4/4", "return all artifact"]):
        return "Fechamento / Linha de Vitória (Turnos 5 a 7+) - Executada quando a mesa estiver estabilizada ou protegida para selar a partida."

    return f"Jogada de Curva Flexível (CMC {cmc:.0f})"


def e_terreno_utilitario(dados: dict) -> bool:
    """Verifica se um terreno é utilitário (possui efeitos além de gerar mana pura ou fixação)."""
    tl = dados.get("type_line", "").lower()
    if "land" not in tl:
        return False

    nome = dados.get("name", "")
    nome_low = nome.lower()
    oracle = dados.get("oracle_text", "").lower()

    # Terrenos básicos nunca são utilitários
    if "basic land" in tl or nome_low in [
        "plains", "island", "swamp", "mountain", "forest", "wastes",
        "snow-covered plains", "snow-covered island", "snow-covered swamp",
        "snow-covered mountain", "snow-covered forest"
    ]:
        return False

    # Terrenos utilitários consagrados
    utilitarios_conhecidos = [
        "high market", "phyrexian tower", "bojuka bog", "cabal coffers", "cabal stronghold",
        "urza's saga", "reliquary tower", "strip mine", "wasteland", "ghost quarter",
        "demolition field", "field of the dead", "scavenger grounds", "war room",
        "castle locthwain", "castle ardenvale", "castle embereth", "castle garenbrig", "castle vantress",
        "takenuma, abandoned mire", "eiganjo, seat of the empire", "sokenzan, crucible of defiance",
        "boseiju, who endures", "otawara, soaring city", "geier reach sanitarium", "mikokoro, center of the sea",
        "buried ruin", "academy ruins", "volrath's stronghold", "vault of the archangel", "westvale abbey",
        "rogue's passage", "kessig wolf run", "blast zone", "arcane lighthouse", "inventors' fair",
        "the mycosynth gardens", "plaza of heroes", "arena of glory", "shifting woodland", "karn's bastion",
        "sunhome, fortress of the legion", "slayers' stronghold", "alchemist's refuge", "grim backwoods",
        "spinerock knoll", "windbrisk heights", "mosswort bridge", "howltooth hollow", "shelldock isle"
    ]
    if any(u in nome_low for u in utilitarios_conhecidos):
        return True

    # Padrões de habilidades utilitárias ativas no texto Oracle:
    padroes_utilitarios = [
        r"sacrifice (?:a|another|a creature|a permanent).*?:",
        r"create (?:a|\d+|x).*?token",
        r"draw a card",
        r"exile target.*?graveyard",
        r"destroy target",
        r"target creature gets",
        r"return target.*?graveyard",
        r"search your library for an? (?:artifact|creature|enchantment)",
        r"you have no maximum hand size",
        r"scry \d+|surveil \d+",
        r"damage to (?:any target|each opponent)",
        r"proliferate"
    ]

    for padrao in padroes_utilitarios:
        if re.search(padrao, oracle):
            return True

    return False


def classificar_carta_avancada(dados, comandante_dados=None):
    """Identifica múltiplos papéis estratégicos, mecânicos e condições de vitória."""
    tl = dados.get("type_line", "").lower()
    oracle = dados.get("oracle_text", "").lower()
    cmc = dados.get("cmc", 0.0)
    nome = dados.get("name", "")

    papeis = set()

    if "land" in tl:
        papeis.add("Terreno")
        if "//" in tl and not tl.strip().startswith("land"):
            papeis.add("Terreno Modal (MDFC)")
            # Continua para classificar também os efeitos da face frontal mágica
        else:
            if e_terreno_utilitario(dados):
                papeis.add("Terreno Utilitário")
            else:
                papeis.add("Terreno de Fixação / Mana")
            return papeis

    padroes_ramp_trad = [
        r"\badd\s*\{(?:c|[wubrg])\}",
        r"\bsearch your library for a (?:basic )?land card.*?onto the battlefield\b",
        r"\bsearch your library for (?:up to )?(?:two )?(?:basic )?land cards\b",
        r"\badd one mana of any color\b",
        r"\badd\s*\{"
    ]
    if ("artifact" in tl or "sorcery" in tl or "instant" in tl or "enchantment" in tl) and any(re.search(rg, oracle) for rg in padroes_ramp_trad):
        if not re.search(r"treasure", oracle) and not re.search(r"additional cost.*?sacrifice", oracle) and "lander" not in oracle:
            papeis.add("Ramp Tradicional")

    # Mana Dorks (criaturas que geram mana)
    if "creature" in tl and any(re.search(rg, oracle) for rg in [r"\badd\s*\{(?:c|[wubrg])\}", r"\badd one mana\b", r"\{t\}: add "]):
        papeis.add("Ramp Tradicional (Mana Dork)")

    # Pedras de Mana Consagradas
    if "artifact" in tl and (
        any(x in nome.lower() for x in ["sol ring", "arcane signet", "signet", "talisman", "fellwar stone", "mind stone", "thought vessel", "everflowing chalice", "chromatic lantern", "gilded lotus", "commander's sphere"])
    ):
        papeis.add("Ramp Tradicional (Pedra de Mana)")

    padroes_treasure = [
        r"\bcreate (?:a|\d+|x) treasure token",
        r"\bwhen (?:this creature|this permanent|~) dies.*?create.*?treasure\b",
        r"\bwhen (?:this creature|this permanent|~) enters.*?create.*?treasure\b",
        r"\bsacrifice.*?create.*?treasure\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_treasure):
        papeis.add("Ramp de Sinergia (Tesouro)")

    padroes_sac_burst = [
        r"\bsacrifice (?:this|another|two).*?:.*?add\b",
        r"\bwhenever.*?dies.*?add\b",
        r"\badd\s*\{b\}\{b\}\{b\}\b",
        r"\badd\s*\{c\}\{c\}\b",
        r"\badd\s*\{b\}\{b\}\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_sac_burst) or nome in ["Dark Ritual", "Blood Pet", "Priest of Forgotten Gods", "Pawn of Ulamog", "Dockside Extortionist", "Cabal Ritual", "Culling the Weak"]:
        papeis.add("Mana de Sacrifício / Ritual")

    if re.search(r"\bspells? (?:you cast )?cost\s*\{\d+\}\s*less\b", oracle) or "bontu's monument" in nome.lower() or "mechanaut" in nome.lower():
        papeis.add("Redução de Custo de Mana")
    if "artifact" in tl and cmc <= 2 and re.search(r"\bsearch your library for a basic land card\b", oracle):
        papeis.add("Fixação / Busca em Artefato")

    motores_charge_reais = [
        "astral cornucopia", "everflowing chalice", "coretapper", "surge node",
        "energy chamber", "magistrate's scepter", "titan forge", "lux cannon",
        "golem foundry", "darksteel reactor", "chimeric mass", "otherworld atlas",
        "pyramid of the pantheon", "eternity vessel"
    ]
    if any(m in nome.lower() for m in motores_charge_reais) or (
        "charge counter" in oracle and ("proliferate" in oracle or "each charge counter" in oracle or "for each charge counter" in oracle)
    ):
        papeis.add("Motor de Contadores de Carga (Charge Counters)")

    if "proliferate" in oracle:
        papeis.add("Motor de Proliferação")
    if "station" in oracle:
        papeis.add("Mecânica de Station / Tripulação")

    padroes_sac_livre = [
        r"\bsacrifice (?:a|another|two) (?:creature|artifact|permanent)s?:\b",
        r"\bsacrifice another creature or artifact:\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_sac_livre) or nome.lower() in [
        "viscera seer", "warren soultrader", "yahenni, undying partisan", "umbral collar zealot",
        "spawning pit", "carrion feeder", "goblin bombardment", "ashnod's altar", "phyrexian altar", "altar of dementia"
    ]:
        papeis.add("Sac Outlet (Livre)")

    padroes_sac_ativado = [
        r"\{[wubrg0-9ct, ]+\}.*?sacrifice (?:a|another).*?:\b",
        r"\{t\}.*?sacrifice (?:a|another).*?:\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_sac_ativado) or nome in ["Dockside Chef", "Priest of Forgotten Gods", "Ayara, First of Locthwain", "Valgavoth's Faithful", "Stirge"]:
        papeis.add("Sac Outlet (Ativado)")

    if re.search(r"\bcreate (?:a|\d+|x) (?:.*? )?token\b", oracle) or "spawning pit" in nome.lower():
        papeis.add("Criador de Fichas / Tokens")

    padroes_recorrente = [
        r"\bcast this card from your graveyard\b",
        r"\breturn this card from your graveyard\b",
        r"\breturn it from your graveyard to the battlefield\b",
        r"\bwhenever a land enters the battlefield.*?return\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_recorrente) or nome in ["Gravecrawler", "Reassembling Skeleton", "Bloodghast", "Cult Conscript", "Clattering Augur"]:
        papeis.add("Fodder Recorrente (Cemitério)")

    padroes_spawns = [
        r"\bwhen (?:this creature|this permanent|~) dies.*?create\b",
        r"\bwhenever (?:a|another) (?:nontoken )?creature you control dies.*?create\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_spawns) or nome in ["Doomed Dissenter", "Carrier Thrall", "Infestation Sage", "Gleaming Barrier", "Marionette Apprentice", "Ghoulish Procession", "Nightmare Shepherd"]:
        papeis.add("Fodder com Spawns / Tokens na Morte")

    if "artifact" in tl and cmc <= 2:
        if re.search(r"\bwhen.*?enters or is put into a graveyard\b", oracle) or re.search(r"\bsacrifice this artifact:\b", oracle) or nome in ["Ichor Wellspring", "Mycosynth Wellspring", "Prized Statue", "Mephitic Draught", "Mishra's Bauble", "Fountainport Bell", "Traveler's Amulet", "World Map"]:
            papeis.add("Fodder de Artefato Descartável")

    if "enchantment" in tl and cmc <= 3:
        if "aura" in tl or "saga" in tl or "case" in tl or re.search(r"\bwhen.*?dies\b", oracle) or nome in ["Case of the Stashed Skeleton", "Kaya's Ghostform", "Vat of Rebirth", "Bastion of Remembrance", "Momentum Breaker"]:
            papeis.add("Fodder de Encantamento de Baixo Custo")

    padroes_aristocrats = [
        r"\bwhenever (?:this creature or )?another creature.*?dies.*?(?:opponent|player) loses \d+ life\b",
        r"\bwhenever (?:this creature or )?another creature.*?dies.*?deals \d+ damage\b",
        r"\bwhenever a token you control leaves the battlefield.*?(?:opponent|player) loses \d+ life\b",
        r"\bwhenever (?:another )?(?:black )?creature enters.*?(?:opponent|player) loses \d+ life\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_aristocrats) or nome in ["Blood Artist", "Zulaport Cutthroat", "Marionette Apprentice", "Ayara, First of Locthwain", "Bastion of Remembrance", "Falkenrath Noble", "Vengeful Bloodwitch", "Susurian Voidborn", "Nadier's Nightblade"]:
        papeis.add("Payoff de Morte / Drenagem (Aristocrats)")

    padroes_edicto = [
        r"\beach other player sacrifices\b",
        r"\beach opponent sacrifices\b",
        r"\btarget player sacrifices\b",
        r"\btarget opponent sacrifices\b",
        r"\beach player sacrifices a nontoken creature\b"
    ]
    if any(re.search(rg, oracle) for rg in padroes_edicto) or nome in ["Grave Pact", "Dictate of Erebos", "Butcher of Malakir", "Accursed Marauder", "Priest of Forgotten Gods", "Sothera, the Supervoid"]:
        papeis.add("Controle por Sacrifício (Éditos Contínuos)")

    # Compra & Vantagem de Recursos
    if re.search(r"\bdraw(s)? (?:a|\d+|two|three|x) card", oracle) or re.search(r"\binvestigate\b", oracle):
        if re.search(r"\bsacrifice\b", oracle) or re.search(r"\bdies\b", oracle):
            papeis.add("Compra por Sacrifício / Gatilho")
        else:
            papeis.add("Compra de Cartas Tradicional")

    if re.search(r"\bexile the top (?:card|\d+ cards).*?you may (?:play|cast)\b", oracle) or re.search(r"exile.*?top of.*?library.*?without paying (?:its|their) mana cost", oracle) or "cast any number of spells from among" in oracle or nome in ["Etali, Primal Conqueror", "Etali, Primal Storm"]:
        papeis.add("Vantagem de Cartas (Impulso)")

    # Recursão / Cemitério
    if re.search(r"\breturn target.*card from your graveyard\b", oracle) or re.search(r"\bfrom your graveyard to the battlefield\b", oracle) or re.search(r"\bmill \d+\b", oracle) or "retrace" in oracle or re.search(r"cast nonland.*?from your graveyard", oracle) or nome in ["Victimize", "Unearth", "Vat of Rebirth", "Emergency Weld", "Reanimate", "Animate Dead", "Dread Return", "Six"]:
        papeis.add("Recursão de Cemitério")

    # Tutores & Seleção
    if re.search(r"\bsearch your library for a (?:card|creature|instant|sorcery|artifact|enchantment|legendary)\b", oracle) and "basic land" not in oracle:
        papeis.add("Tutor / Busca no Grimório")
    elif re.search(r"\bsurveil \d+\b", oracle) or re.search(r"\bscry \d+\b", oracle) or re.search(r"\blook at the top\b", oracle):
        papeis.add("Tutor / Seleção de Topo")

    # Remoção Pontual
    if any(re.search(rg, oracle) for rg in [r"\bdestroy target\b", r"\bexile target\b", r"\bdeals? \d+ damage to (?:target|any target)\b", r"target creature.*?gets -\d+/-\d+", r"return target.*?to (?:its owner's )?hand"]):
        papeis.add("Remoção Pontual")

    # Remoção Global (Board Wipe)
    if any(re.search(rg, oracle) for rg in [r"\bdestroy all\b", r"\bexile all\b", r"\beach creature gets -\d+/-\d+", r"each player sacrifices all"]) or nome.lower() in [
        "blasphemous act", "toxic deluge", "farewell", "cyclonic rift", "wrath of god", "damnation", "vanquish the horde", "supreme verdict"
    ]:
        papeis.add("Remoção Global (Board Wipe)")

    # Proteção & Anulação (Counterspells)
    if re.search(r"\bcounter target (?:spell|noncreature|creature|instant|sorcery)\b", oracle) or "counter target" in oracle:
        papeis.add("Proteção / Anulação (Counterspell)")

    if any(re.search(rg, oracle) for rg in [r"\bhexproof\b", r"\bindestructible\b", r"\bphase out\b", r"\bward\b", r"protection from", r"prevent all damage", r"when (?:this|that|target) creature dies, return it to the battlefield"]) or any(k in nome.lower() for k in ["malakir rebirth", "not dead after all", "feign death", "supernatural stamina"]):
        papeis.add("Proteção / Salvaguarda")

    # LINHAS DE VITÓRIA
    if re.search(r"\byou win the game\b", oracle) or nome in ["Darksteel Reactor", "Approach of the Second Sun", "Thassa's Oracle", "Helix Pinnacle", "Mechanized Production", "Revel in Riches"]:
        papeis.add("Wincon: Condição de Vitória Alternativa")

    if re.search(r"\btake an extra turn\b", oracle) or nome in ["Magistrate's Scepter", "Time Sieve"]:
        papeis.add("Wincon: Loop de Turnos Extras")

    if (re.search(r"\bartifacts? you control become\b", oracle) and re.search(r"4/4|5/5|flying", oracle)) or nome in ["Cyberdrive Awakener", "Craterhoof Behemoth", "Moonshaker Cavalry", "Akroma's Will"]:
        papeis.add("Wincon: Alpha Strike / Overrun em Massa")

    if (re.search(r"\bcan't be blocked\b", oracle) and (re.search(r"counter", oracle) or re.search(r"ward", oracle))) or (re.search(r"charge counter", oracle) and re.search(r"trample|indestructible", oracle) and "equipment" in tl):
        papeis.add("Wincon: Finalizador Voltron / Beater Inbloqueável")

    if re.search(r"\bdeals x damage to any target\b", oracle) or (re.search(r"damage to each opponent", oracle) and re.search(r"artifact", oracle)) or re.search(r"deals damage equal to that creature's power", oracle) or re.search(r"whenever (?:another )?creature.*?enters.*?deals damage", oracle) or nome in ["Alibou, Ancient Witness", "Aetherflux Reservoir", "Purphoros, God of the Forge", "Terror of the Peaks", "Warstorm Surge", "Pandemonium", "Impact Tremors"]:
        papeis.add("Wincon: Dano / Burn Direto em Massa")

    if (re.search(r"\breturn all artifact cards from your graveyard\b", oracle) and re.search(r"haste", oracle)) or nome in ["Wake the Past", "Living Death", "Rise of the Dark Realms"]:
        papeis.add("Wincon: Reanimação em Massa com Haste")

    if re.search(r"\bdestroy target permanent\b", oracle) and "charge counter" in oracle:
        papeis.add("Wincon: Lock de Destruição Permanente")

    if "Bolas's Citadel" in nome or "Gray Merchant" in nome or re.search(r"\beach opponent loses x life\b", oracle):
        papeis.add("Wincon: Drenagem de Vida em Massa")

    return papeis


def determinar_funcao_macro(papeis: set, dados: dict, comandante_dados: dict = None) -> str:
    """Classifica a carta em sua categoria funcional canônica de Commander (EDH)."""
    nome = dados.get("name", "")
    tl = dados.get("type_line", "").lower()

    # 1. Comandante
    if comandante_dados and nome.lower() == comandante_dados.get("name", "").lower():
        return "👑 Comandante"

    # 2. Terrenos
    if "land" in tl:
        if "//" in tl and not tl.strip().startswith("land") and (papeis - {"Terreno", "Terreno Modal (MDFC)", "Terreno de Fixação / Mana"}):
            # MDFC com face frontal mágica: deixa seguir para o papel de ação da mágica
            pass
        elif e_terreno_utilitario(dados):
            return "🏞️ Terreno Utilitário"
        else:
            return "🌍 Terreno de Mana / Fixação"

    # 3. Condições de Vitória (Wincons)
    if any("wincon" in p.lower() for p in papeis):
        return "🏆 Condição de Vitória (Wincon)"

    # 4. Remoção Global
    if any("remoção global" in p.lower() or "board wipe" in p.lower() for p in papeis):
        return "💥 Remoção Global (Wipe)"

    # 5. Remoção Pontual
    if any("remoção pontual" in p.lower() for p in papeis):
        return "🎯 Remoção Pontual"

    # 6. Proteção & Interação
    if any("proteção" in p.lower() or "anulação" in p.lower() or "salvaguarda" in p.lower() for p in papeis):
        return "🛡️ Proteção & Interação"

    # 7. Tutores & Seleção
    if any("tutor" in p.lower() or "busca no grimório" in p.lower() for p in papeis):
        return "🔍 Tutor & Seleção"

    # 8. Compra & Vantagem de Recursos
    if any("compra" in p.lower() or "cantrip" in p.lower() or "card advantage" in p.lower() or "impulso" in p.lower() for p in papeis):
        return "🃏 Compra & Vantagem"

    # 9. Rampa & Aceleração
    if any("ramp" in p.lower() or "ritual" in p.lower() or "redução de custo" in p.lower() or "tesouro" in p.lower() or "aceleração" in p.lower() for p in papeis):
        return "⚡ Rampa & Aceleração"

    # 10. Recursão & Cemitério
    if any("recursão" in p.lower() or "reanimação" in p.lower() for p in papeis):
        return "♻️ Recursão & Cemitério"

    # 11. Motores & Peças Centrais de Sinergia
    if any(any(m in p.lower() for m in ["outlet", "sacrifício", "aristocrats", "fodder", "ficha", "token", "contador", "prolifera", "station", "édito"]) for p in papeis):
        return "⚙️ Motor & Sinergia"

    # 12. Demais Criaturas e Permanentes
    if "creature" in tl:
        return "⚔️ Criatura & Combate"
    elif "instant" in tl or "sorcery" in tl:
        return "📜 Mágica de Suporte"
    elif "artifact" in tl or "enchantment" in tl:
        return "🔮 Permanente Utilitária"
    elif "planeswalker" in tl:
        return "🧙 Planeswalker"

    return "⚙️ Suporte Sinergético"


def determinar_papel_principal(papeis: set, dados: dict, comandante_dados: dict = None, tema_deck: str = None) -> str:
    """Seleciona o papel mais representativo e estratégico da carta no contexto do deck."""
    tl = dados.get("type_line", "").lower()
    nome = dados.get("name", "")
    oracle = dados.get("oracle_text", "").lower()

    # 1. Se for o Comandante
    if comandante_dados and nome.lower() == comandante_dados.get("name", "").lower():
        return "Comandante & Motor Central"

    # 2. Terrenos
    if "land" in tl:
        if "//" in tl and not tl.strip().startswith("land") and (papeis - {"Terreno", "Terreno Modal (MDFC)", "Terreno de Fixação / Mana"}):
            # Se for MDFC modal com efeito de mágica, prioriza a função da mágica
            pass
        elif e_terreno_utilitario(dados):
            return "Terreno Utilitário"
        else:
            return "Terreno de Fixação / Mana"

    # 3. Casos específicos consagrados
    if nome.lower() == "spawning pit":
        return "Sac Outlet (Livre) / Fichas"

    # 4. Ordem de relevância tática decrescente
    hierarquia = [
        ("Wincon:", "Wincon / Finalizador"),
        ("Sac Outlet (Livre)", "Sac Outlet (Livre)"),
        ("Sac Outlet (Ativado)", "Sac Outlet (Ativado)"),
        ("Payoff de Morte / Drenagem", "Payoff de Morte (Aristocrats)"),
        ("Criador de Fichas / Tokens", "Criador de Fichas"),
        ("Fodder com Spawns", "Fodder / Criador de Fichas"),
        ("Fodder Recorrente", "Fodder Recorrente (Cemitério)"),
        ("Tutor / Busca no Grimório", "Tutor / Busca no Grimório"),
        ("Tutor / Seleção", "Tutor / Seleção de Topo"),
        ("Remoção Global", "Remoção Global (Board Wipe)"),
        ("Remoção Pontual", "Remoção Pontual"),
        ("Proteção / Anulação", "Proteção / Anulação (Counter)"),
        ("Proteção / Salvaguarda", "Proteção / Salvaguarda"),
        ("Compra por Sacrifício", "Compra por Sacrifício"),
        ("Compra de Cartas Tradicional", "Compra / Card Advantage"),
        ("Vantagem de Cartas (Impulso)", "Card Advantage (Impulso)"),
        ("Recursão de Cemitério", "Recursão de Cemitério"),
        ("Mana de Sacrifício / Ritual", "Ritual / Mana Burst"),
        ("Ramp de Sinergia (Tesouro)", "Aceleração por Tesouros"),
        ("Ramp Tradicional (Pedra", "Pedra de Mana"),
        ("Ramp Tradicional (Mana Dork", "Mana Dork (Criatura)"),
        ("Ramp Tradicional", "Aceleração / Rampa"),
        ("Redução de Custo", "Redução de Custo de Mana"),
        ("Controle por Sacrifício", "Controle / Éditos Contínuos"),
        ("Motor de Contadores de Carga", "Motor de Contadores"),
        ("Motor de Proliferação", "Motor de Proliferação"),
        ("Mecânica de Station", "Tripulação / Station"),
        ("Fodder de Artefato Descartável", "Fodder Descartável"),
        ("Fodder de Encantamento", "Fodder de Encantamento"),
    ]

    for chave_busca, rotulo in hierarquia:
        for p in papeis:
            if chave_busca.lower() in p.lower():
                return rotulo

    # 5. Se não tem tag de papel específico, classifica por tipo e função funcional
    if "creature" in tl:
        if any(w in oracle for w in ["enters the battlefield", "dies", "sacrifice", "create", "draw a card"]):
            return "Criatura de Valor / Gatilho"
        return "Criatura de Combate / Agressor"
    elif "instant" in tl or "sorcery" in tl:
        if "draw" in oracle or "look at" in oracle or "scry" in oracle or "surveil" in oracle:
            return "Cantrip / Filtro de Mão"
        return "Mágica de Interação / Efeito"
    elif "artifact" in tl:
        return "Artefato Utilitário"
    elif "enchantment" in tl:
        return "Encantamento de Suporte"
    elif "planeswalker" in tl:
        return "Planeswalker de Valor"

    return "Suporte Sinergético"


# ==============================================================================
# 5. GERADOR DO ARQUIVO COMPANHEIRO COM TODAS AS CARTAS DETALHADAS
# ==============================================================================

def salvar_arquivo_detalhes_cartas(cartas_processadas, comandante_nome, dados_comandante, caminho_origem, pasta_destino):
    """Cria o arquivo detalhado com todas as cartas do deck em detalhe (conforme o fluxograma)."""
    pasta_destino.mkdir(parents=True, exist_ok=True)
    nome_base = Path(caminho_origem).stem
    arquivo_detalhes = pasta_destino / f"cartas_detalhadas_{nome_base}.txt"

    linhas = []
    linhas.append("=" * 80)
    linhas.append(f"ARQUIVO DETALHADO DE TODAS AS CARTAS DO DECK: {Path(caminho_origem).name}")
    linhas.append("=" * 80)
    linhas.append(f"Comandante: {comandante_nome} ({dados_comandante.get('mana_cost', '') if dados_comandante else ''})")
    linhas.append(f"Tipo      : {dados_comandante.get('type_line', '') if dados_comandante else ''}")
    linhas.append(f"Total     : {sum(c['quantidade'] for c in cartas_processadas)} cartas")
    linhas.append("=" * 80 + "\n")

    for idx, c in enumerate(cartas_processadas, 1):
        nome = c["nome"]
        d = c["dados"]
        mc = d.get("mana_cost", "0")
        cmc = d.get("cmc", 0.0)
        tl = d.get("type_line", "")
        oracle = d.get("oracle_text", "Sem texto de regras.")
        papeis = list(c["papeis"])
        tags = c.get("palavras_chave", [])
        timing = c.get("timing", "")

        linhas.append(f"[{idx:03d}] {nome.upper()}")
        linhas.append(f" • Quantidade    : {c['quantidade']}")
        linhas.append(f" • Custo de Mana : {mc if mc else '{0}'} (CMC: {cmc:.1f})")
        linhas.append(f" • Linha de Tipo : {tl}")
        linhas.append(f" • Palavras-Chave: {', '.join(tags)}")
        linhas.append(f" • Papéis Táticos: {', '.join(papeis)}")
        linhas.append(f" • Timing de Jogo: {timing}")
        linhas.append(" • Texto Oracle  :")
        for lin_or in oracle.split("\n"):
            linhas.append(f"   {lin_or}")
        linhas.append("-" * 80)

    with open(arquivo_detalhes, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")

    return arquivo_detalhes


# ==============================================================================
# 6. ANÁLISE DE FASES DO JOGO (SEQUENCIAMENTO TURNO A TURNO)
# ==============================================================================

def analisar_fases_do_jogo(cartas_processadas, dados_comandante):
    """Avalia o sequenciamento, ritmo e timing das jogadas por faixas de turnos."""
    total_deck = sum(c["quantidade"] for c in cartas_processadas)
    terrenos = sum(c["quantidade"] for c in cartas_processadas if "Terreno" in c["papeis"])
    nao_terrenos = total_deck - terrenos

    cmc_0 = sum(c["quantidade"] for c in cartas_processadas if c["cmc"] == 0 and "Terreno" not in c["papeis"])
    cmc_1 = sum(c["quantidade"] for c in cartas_processadas if c["cmc"] == 1 and "Terreno" not in c["papeis"])
    cmc_2 = sum(c["quantidade"] for c in cartas_processadas if c["cmc"] == 2 and "Terreno" not in c["papeis"])
    cmc_3 = sum(c["quantidade"] for c in cartas_processadas if c["cmc"] == 3 and "Terreno" not in c["papeis"])
    cmc_4_5 = sum(c["quantidade"] for c in cartas_processadas if c["cmc"] in [4, 5] and "Terreno" not in c["papeis"])
    cmc_6_plus = sum(c["quantidade"] for c in cartas_processadas if c["cmc"] >= 6 and "Terreno" not in c["papeis"])

    drops_early = cmc_0 + cmc_1 + cmc_2
    pct_early_magicas = (drops_early / nao_terrenos) * 100 if nao_terrenos > 0 else 0
    pct_early_deck = (drops_early / total_deck) * 100 if total_deck > 0 else 0

    prob_terrenos_2 = calcular_probabilidade_hipergeometrica(total_deck, terrenos, 7, 2)
    prob_t1_play = calcular_probabilidade_hipergeometrica(total_deck, cmc_1, 7, 1)
    prob_2_plays_early = calcular_probabilidade_hipergeometrica(total_deck, drops_early, 7, 2)

    papeis_rampa_validos = {"Ramp Tradicional", "Ramp de Sinergia (Tesouro)", "Mana de Sacrifício / Ritual", "Redução de Custo de Mana", "Fixação / Busca em Artefato"}
    ramp_early = [c["nome"] for c in cartas_processadas if "Terreno" not in c["papeis"] and c["cmc"] <= 2 and any(p in papeis_rampa_validos for p in c["papeis"])]
    fodder_early = [c["nome"] for c in cartas_processadas if "Terreno" not in c["papeis"] and c["cmc"] <= 2 and any("Fodder" in p or "Charge" in p for p in c["papeis"])]
    interacao_early = [c["nome"] for c in cartas_processadas if "Terreno" not in c["papeis"] and c["cmc"] <= 2 and any("Remoção" in p or "Tutor" in p or "Proteção" in p for p in c["papeis"])]

    cmc_cmd = int(dados_comandante.get("cmc", 3.0)) if dados_comandante else 3
    tem_aceleracao_agressiva = len(ramp_early) >= 6
    turno_chegada_cmd = max(1, cmc_cmd - 1) if tem_aceleracao_agressiva and cmc_cmd > 2 else cmc_cmd

    prontidao_fodder = len(fodder_early) >= 10 or len(ramp_early) >= 8

    wincons = []
    for c in cartas_processadas:
        for p in c["papeis"]:
            if p.startswith("Wincon:"):
                wincons.append((c["nome"], p.replace("Wincon: ", "")))

    recursa_wipes = [c["nome"] for c in cartas_processadas if "Terreno" not in c["papeis"] and ("Recursão de Cemitério" in c["papeis"] or "Fodder Recorrente (Cemitério)" in c["papeis"] or "Reanimação" in str(c["papeis"]))]

    return {
        "early": {
            "total_drops": drops_early,
            "pct_magicas": pct_early_magicas,
            "pct_deck": pct_early_deck,
            "cmc_0": cmc_0,
            "cmc_1": cmc_1,
            "cmc_2": cmc_2,
            "prob_2_terrenos": prob_terrenos_2,
            "prob_t1": prob_t1_play,
            "prob_2_early": prob_2_plays_early,
            "ramp_early": ramp_early,
            "fodder_early": fodder_early,
            "interacao_early": interacao_early
        },
        "mid": {
            "cmc_cmd": cmc_cmd,
            "turno_projetado": turno_chegada_cmd,
            "prontidao_fodder": prontidao_fodder,
            "drops_cmc_3": cmc_3,
            "drops_cmc_4_5": cmc_4_5
        },
        "late": {
            "drops_cmc_6_plus": cmc_6_plus,
            "wincons": wincons,
            "resiliencia_recursao": recursa_wipes
        }
    }


# ==============================================================================
# 7. MATRIZ DE SINERGIA COM O COMANDANTE
# ==============================================================================

def analisar_sinergia_comandante(cartas_processadas, comandante_nome, dados_comandante):
    """Analisa a mecânica específica do Comandante e como o baralho orbita em torno dela."""
    cmd_nome_lower = (comandante_nome or "").lower()
    cmd_oracle = (dados_comandante.get("oracle_text", "") if dados_comandante else "").lower()

    papel_cmd, timing_cmd, desc_cmd = definir_papel_temporal_comandante(dados_comandante)

    sinergia_info = {
        "nome": comandante_nome,
        "papel_temporal": papel_cmd,
        "timing_entrada": timing_cmd,
        "descricao_estrategica": desc_cmd,
        "arquetipo": "Não identificado",
        "detalhes": [],
        "pontos_fortes": [],
        "plano_pilotagem": [],
        "alertas": []
    }

    # Caso 1: Inspirit, Flagship Vessel
    if "inspirit" in cmd_nome_lower:
        sinergia_info["arquetipo"] = "Station de Contadores de Carga, Blindagem de Frota e Alpha Strike de Artefatos"

        motores_carga = [c["nome"] for c in cartas_processadas if "Motor de Contadores de Carga (Charge Counters)" in c["papeis"]]
        proliferacao = [c["nome"] for c in cartas_processadas if "Motor de Proliferação" in c["papeis"]]
        pilotos_station = [c["nome"] for c in cartas_processadas if "creature" in c["type_line"].lower() and c["cmc"] <= 4]
        artefatos_totais = [c["nome"] for c in cartas_processadas if "artifact" in c["type_line"].lower()]

        sinergia_info["detalhes"] = [
            ("Artefatos Totais no Baralho", len(artefatos_totais), artefatos_totais[:6]),
            ("Motores de Contadores de Carga", len(motores_carga), motores_carga[:6]),
            ("Motores de Proliferação", len(proliferacao), proliferacao[:6]),
            ("Criaturas Aptas para Tripular (Station)", len(pilotos_station), pilotos_station[:6])
        ]

        sinergia_info["pontos_fortes"].append(
            "Crescimento Exponencial de Contadores: Inspirit injeta 2 charge counters no início de cada combate em outro artefato alvo. "
            "Isso transforma artefatos como Astral Cornucopia, Magistrate's Scepter, Lux Cannon e Darksteel Reactor em ameaças avassaladoras em tempo recorde."
        )
        sinergia_info["pontos_fortes"].append(
            "Blindagem Absoluta com 8+ Contadores: Ao atingir o limiar de Station 8+, Inspirit se torna uma criatura 8/8 Voadora e concede "
            "Hexproof + Indestrutível a TODOS os outros artefatos que você controla, travando as respostas dos oponentes."
        )

        sinergia_info["plano_pilotagem"] = [
            "Turnos 1 e 2 (Preparação do Hangar): Estabeleça fontes de carga baratas (Surge Node, Coretapper, Energy Chamber) ou pedras de mana (Sol Ring, Arcane Signet, Chalice).",
            "Turno 3 (Lançamento da Nave Capitânia): Convoque Inspirit ({U}{R}{W}). Na fase de combate do mesmo turno, deposite 2 charge counters no artefato mais valioso.",
            "Turnos 4 e 5 (Stationing & Blindagem): Vire suas criaturas para carregar o Inspirit até 8 contadores. Uma vez no limiar 8+, sua mesa inteira de artefatos ganha Hexproof e Indestrutível.",
            "Turnos 6+ (Execução das Linhas de Vitória): Vença com turnos extras infinitos (Magistrate's Scepter), 20 contadores no Darksteel Reactor, ou um Alpha Strike aéreo com Cyberdrive Awakener / Alibou."
        ]

    # Caso 2: Braids, Arisen Nightmare
    elif "braids" in cmd_nome_lower and "nightmare" in cmd_nome_lower:
        sinergia_info["arquetipo"] = "Aristocrats de Sacrifício Assimétrico & Motor de Compra no Command Zone"

        fodder_criaturas = [c["nome"] for c in cartas_processadas if any("Fodder" in p and "Criatura" in p or "Recorrente" in p or "Spawns" in p for p in c["papeis"])]
        fodder_artefatos = [c["nome"] for c in cartas_processadas if "Fodder de Artefato Descartável" in c["papeis"]]
        fodder_encantamentos = [c["nome"] for c in cartas_processadas if "Fodder de Encantamento de Baixo Custo" in c["papeis"]]
        geradores_tesouro = [c["nome"] for c in cartas_processadas if "Ramp de Sinergia (Tesouro)" in c["papeis"]]
        payoffs_dreno = [c["nome"] for c in cartas_processadas if "Payoff de Morte / Drenagem (Aristocrats)" in c["papeis"]]
        motores_edicto = [c["nome"] for c in cartas_processadas if "Controle por Sacrifício (Éditos Contínuos)" in c["papeis"]]

        sinergia_info["detalhes"] = [
            ("Criaturas Fodder / Recorrentes", len(fodder_criaturas), fodder_criaturas[:6]),
            ("Artefatos Descartáveis (Wellsprings/Baubles)", len(fodder_artefatos), fodder_artefatos[:6]),
            ("Encantamentos Descartáveis (Casos/Sagas/Auras)", len(fodder_encantamentos), fodder_encantamentos[:6]),
            ("Fontes de Tokens de Tesouro (Combustível Flexível)", len(geradores_tesouro), geradores_tesouro[:6]),
            ("Payoffs de Morte & Drenagem (Aristocrats)", len(payoffs_dreno), payoffs_dreno[:6]),
            ("Motores de Éditos / Punição Simétrica", len(motores_edicto), motores_edicto[:6])
        ]

        sinergia_info["pontos_fortes"].append(
            "Assimetria Absoluta de Tipos: O deck possui alta densidade de artefatos e encantamentos descartáveis. "
            "Na maioria das mesas de Commander, os oponentes NÃO possuem artefatos ou encantamentos descartáveis nos turnos 3-4, "
            "garantindo que o gatilho de Braids no End Step resulte em compra de até 3 cartas extras e 6 de dano relógio a cada turno!"
        )
        sinergia_info["pontos_fortes"].append(
            "Economia Orgânica de Mana: O deck não perde tempo com pedras de mana estáticas lentas; "
            "toda a aceleração é baseada em sacrifício e tesouros (Shambling Ghast, Prized Statue, Warren Soultrader, Dark Ritual), "
            "gerando rampa enquanto abastece a própria Braids."
        )

        sinergia_info["plano_pilotagem"] = [
            "Turnos 1 e 2: Baixar combustível descartável (Gravecrawler, Shambling Ghast, Mishra's Bauble, Ichor Wellspring).",
            "Turno 3: Descer Braids ({1}{B}{B}) e sacrificar uma permanente de tipo difícil de espelhar (artefato/encantamento) no End Step para comprar 3 cartas imediatas.",
            "Turnos 4 e 5: Estabelecer drenos de Aristocrats (Blood Artist, Marionette) e travar a mesa com Grave Pact / Dictate of Erebos.",
            "Turnos 6+: Finalizar a mesa com Gray Merchant de alta devoção, Bolas's Citadel ou loops com Warren Soultrader."
        ]

    # Caso 3: Ob Nixilis, Captive Kingpin
    elif "ob nixilis" in cmd_nome_lower and "kingpin" in cmd_nome_lower:
        sinergia_info["arquetipo"] = "Pings Contínuos de 1 de Dano, Impulso de Topo e Marcadores +1/+1"
        pingers = [c["nome"] for c in cartas_processadas if re.search(r"deals? 1 damage", c["dados"].get("oracle_text", "").lower()) or re.search(r"loses? 1 life", c["dados"].get("oracle_text", "").lower())]
        sinergia_info["detalhes"] = [("Fontes de 1 de Dano / Pings Repetidos", len(pingers), pingers[:8])]
        sinergia_info["pontos_fortes"].append(f"Alta Densidade de Pings: {len(pingers)} fontes disparam o gatilho de Ob Nixilis instantaneamente.")

    # Caso 4: Zurgo (Helmsmasher, Bellstriker, or Zurgo and Ojutai)
    elif "zurgo" in cmd_nome_lower:
        sinergia_info["arquetipo"] = "Agressão de Combate com Sacrifício de Fichas, Dash & Aristocrats"
        sac_outlets = [c["nome"] for c in cartas_processadas if any("Outlet" in p or "Sacrifício" in p for p in c["papeis"])]
        criadores_fichas = [c["nome"] for c in cartas_processadas if any("Fodder" in p or "Token" in p or "Ficha" in p for p in c["papeis"])]
        drenadores = [c["nome"] for c in cartas_processadas if any("Aristocrats" in p or "Drenagem" in p for p in c["papeis"])]
        sinergia_info["detalhes"] = [
            ("Motores de Sacrifício (Sac Outlets)", len(sac_outlets), sac_outlets[:6]),
            ("Criadores de Fichas / Combustível", len(criadores_fichas), criadores_fichas[:6]),
            ("Payoffs de Dreno & Morte (Aristocrats)", len(drenadores), drenadores[:6])
        ]
        sinergia_info["pontos_fortes"].append(
            "Pressão Agressiva & Ciclo de Combustível: O baralho utiliza geradores e motores de sacrifício como Spawning Pit, Goblin Bombardment "
            "e Viscera Seer para transformar cada criatura e ficha gerada em compras de cartas, dano direto e controle de mesa."
        )
        sinergia_info["plano_pilotagem"] = [
            "Turnos 1 e 2: Estabeleça aceleradores de mana e motores de sacrifício de custo baixo (Spawning Pit, Viscera Seer, Goblin Bombardment).",
            "Turnos 3 e 4: Entre com o Comandante para impor pressão no combate e iniciar a geração de fichas e gatilhos de ataque.",
            "Turnos 5+: Feche o jogo com drenos cumulativos de Aristocrats (Blood Artist, Marionette Apprentice) ou dano explosivo de combate."
        ]

    # Caso Geral
    else:
        # Detecção inteligente do arquétipo com base no texto do Comandante
        if any(w in cmd_oracle for w in ["sacrifice", "dies", "death trigger"]):
            arquetipo_detectado = "Motores de Sacrifício, Fodder & Aristocrats"
        elif any(w in cmd_oracle for w in ["token", "create "]):
            arquetipo_detectado = "Geração de Fichas, Enxame & Buffs de Mesa"
        elif any(w in cmd_oracle for w in ["+1/+1 counter", "proliferate"]):
            arquetipo_detectado = "Marcadores +1/+1, Proliferação & Crescimento"
        elif any(w in cmd_oracle for w in ["graveyard", "return", "reanimate"]):
            arquetipo_detectado = "Recursão de Cemitério, Reanimação & Atrito"
        elif any(w in cmd_oracle for w in ["artifact", "artifacts"]):
            arquetipo_detectado = "Engenharia de Artefatos, Metalcraft & Sinergias"
        elif any(w in cmd_oracle for w in ["draw a card", "whenever you cast an instant"]):
            arquetipo_detectado = "Spellslinger, Vantagem de Cartas & Controle"
        elif "equipment" in cmd_oracle or "aura" in cmd_oracle:
            arquetipo_detectado = "Voltron / Equipamentos & Agressão Direta"
        else:
            arquetipo_detectado = "Midrange Sinergético & Vantagem no Campo"

        sinergia_info["arquetipo"] = arquetipo_detectado
        cartas_sinergicas = []
        palavras_chave_cmd = set(re.findall(r"\b[a-z]{4,}\b", cmd_oracle)) - {"card", "target", "your", "with", "this", "from", "onto", "battlefield", "their"}
        for c in cartas_processadas:
            o_c = c["dados"].get("oracle_text", "").lower()
            if any(pk in o_c for pk in palavras_chave_cmd if len(pk) >= 5):
                cartas_sinergicas.append(c["nome"])
        sinergia_info["detalhes"] = [("Cartas com Sinergia Direta com o Comandante", len(cartas_sinergicas), cartas_sinergicas[:8])]

    sinergia_info = sintetizar_resumo_pilotagem_e_metas(sinergia_info, cartas_processadas, comandante_nome, dados_comandante)
    return sinergia_info


def sintetizar_resumo_pilotagem_e_metas(sinergia_info: dict, cartas_processadas: list = None, comandante_nome: str = None, dados_comandante: dict = None) -> dict:
    """
    Sintetiza um resumo objetivo e cirúrgico da postura de pilotagem do deck e das metas para vencer:
    - Como o usuário deve se comportar ao pilotar (postura geral e turno a turno).
    - O que o usuário deve buscar no deck para ganhar (condições de vitória e metas de campo).
    Pode ser chamado com 4 argumentos ou passando diretamente o dicionário de resultado da análise.
    """
    retornar_dict_formatado = False
    if cartas_processadas is None and isinstance(sinergia_info, dict) and "cartas_processadas" in sinergia_info:
        res = sinergia_info
        sinergia_info = res.get("sinergia_comandante", {})
        cartas_processadas = res.get("cartas_processadas", [])
        comandante_nome = res.get("comandante")
        dados_comandante = res.get("dados_comandante", {})
        retornar_dict_formatado = True
    elif cartas_processadas is None:
        cartas_processadas = []

    cmd_nome = comandante_nome or "Comandante"
    arq = sinergia_info.get("arquetipo", "Estratégia Geral")
    cmd_cmc = int(dados_comandante.get("cmc", 3.0)) if dados_comandante else 3

    # Identifica wincons e cartas chave
    wincons_presentes = []
    for c in cartas_processadas:
        for p in c.get("papeis", set()):
            if p.startswith("Wincon:"):
                wincons_presentes.append((c["nome"], p.replace("Wincon: ", "").strip()))

    # Se já tiver plano de pilotagem customizado no comandante
    plano_existente = sinergia_info.get("plano_pilotagem", [])

    # 1. Postura Geral
    if "aristocrats" in arq.lower() or "sacrifício" in arq.lower():
        postura_geral = (
            "Postura de Motor Oculto (Stealth Engine): Não se exponha como a principal ameaça da mesa nos turnos iniciais. "
            "Desenvolva seu fluxo de sacrifício e geração de tokens discretamente, guardando respostas e ativando gatilhos de dreno nos turnos dos oponentes."
        )
    elif "spellslinger" in arq.lower() or "controle" in arq.lower():
        postura_geral = (
            "Postura Reativa & Paciente: Priorize manter mana aberta nos turnos dos oponentes para interagir e anular jogadas críticas. "
            "Acumule cartas na mão e só entre com o Comandante com backup de proteção."
        )
    elif "voltron" in arq.lower() or "combate" in arq.lower() or "agressão" in arq.lower():
        postura_geral = (
            "Postura Agressiva de Tempo: Pressione oponentes de controle e combos lentos desde os primeiros turnos. "
            "Elimine a maior ameaça da mesa antes que ela consiga estabilizar a manabase."
        )
    elif "contadores" in arq.lower() or "artefatos" in arq.lower() or "station" in arq.lower():
        postura_geral = (
            "Postura de Engenharia Cumulativa: Concentre-se em estabelecer peças que acumulam valor a cada rodada. "
            "Proteja seus motores chave até atingir o ponto de virada (blindagem com 8+ contadores ou mesa letal de artefatos)."
        )
    else:
        postura_geral = (
            "Postura de Valor Midrange: Desenvolva mana no early game, estabeleça presença de campo sem overextend contra board wipes, "
            "e acumule recursos sustentáveis antes de transicionar para as jogadas letais."
        )

    # 2. Comportamento Turno a Turno
    if plano_existente and len(plano_existente) >= 3:
        early_desc = plano_existente[0]
        mid_desc = plano_existente[1] if len(plano_existente) > 1 else ""
        late_desc = plano_existente[-1] if len(plano_existente) > 2 else ""
    else:
        early_desc = (
            f"Turnos 1 a 3 (Setup & Aceleração): Busque uma mão com pelo menos 2 a 3 terrenos e 1 fonte de rampa rápida. "
            f"Posicione suas pedras de mana, dorks ou permanentes baratas para preparar a descida de {cmd_nome} no timing exato."
        )
        mid_desc = (
            f"Turnos 4 a 6 (Comandante & Engrenagem): Conjure {cmd_nome} (CMC {cmd_cmc}) e conecte suas peças de motor de vantagem/compra. "
            f"Mantenha mana disponível para remoções pontuais ou proteções contra ameaças diretas."
        )
        late_desc = (
            "Turnos 7+ (Execução & Fechamento): Transicione sua postura de desenvolvimento para a vitória definitiva. "
            "Feche o jogo com seus finalizadores principais antes que os oponentes acumulem respostas."
        )

    # 3. O que Buscar para Ganhar
    metas_vitoria = []
    if wincons_presentes:
        nomes_win = [f"{w[0]} ({w[1]})" for w in wincons_presentes[:3]]
        metas_vitoria.append(f"Localizar ou tutorar suas Wincons Centrais: {', '.join(nomes_win)}.")

    if "aristocrats" in arq.lower() or "sacrifício" in arq.lower():
        metas_vitoria.append("Reunir a 'Tríade de Aristocrats': 1 Sac Outlet confiável + 1 Payoff de Drenagem de vida + 1 Gerador contínuo de fichas/criaturas recorrentes.")
        metas_vitoria.append("Drenar o total de 120 pontos de vida da mesa de forma simultânea ou punir wipes dos adversários.")
    elif "station" in arq.lower() or "contadores" in arq.lower():
        metas_vitoria.append("Atingir o limiar de Station 8+ para blindar a mesa inteira com Hexproof e Indestrutível.")
        metas_vitoria.append("Multiplicar contadores de carga em peças letais (Darksteel Reactor, Magistrate's Scepter ou Cyberdrive Awakener).")
    elif "voltron" in arq.lower():
        metas_vitoria.append("Equipar evasão inbloqueável e proteção (botas/auras) em seu Comandante para causar 21 de dano letal por jogador.")
    else:
        metas_vitoria.append("Construir superioridade assimétrica de recursos através de vantagem contínua de cartas e mana.")
        metas_vitoria.append("Executar um Alpha Strike avassalador ou loop sinérgico definitivo.")

    resumo_dict = {
        "postura_geral": postura_geral,
        "turno_a_turno": f"• {early_desc}\n• {mid_desc}\n• {late_desc}",
        "metas_vitoria": "\n".join([f"• {m}" for m in metas_vitoria]),
        "early_game": early_desc,
        "mid_game": mid_desc,
        "late_game": late_desc,
        "o_que_buscar_para_ganhar": metas_vitoria
    }

    sinergia_info["resumo_pilotagem"] = resumo_dict

    if not sinergia_info.get("plano_pilotagem"):
        sinergia_info["plano_pilotagem"] = [early_desc, mid_desc, late_desc]

    if retornar_dict_formatado:
        return resumo_dict
    return sinergia_info


# ==============================================================================
# 8. DIAGNÓSTICO DE BRACKET & NÍVEL DE PODER
# ==============================================================================

def avaliar_bracket_e_potencia(metricas, cartas_processadas=None, dados_comandante=None):
    """
    Avalia o enquadramento do deck no sistema oficial de Brackets do Commander (1 a 4).
    Analisa Fast Mana Tier 0, Tutores Universais, Interação Gratuita (Free Spells),
    Combos Compactos de cEDH, Densidade de Sinergia e Manabase.
    """
    cmc_medio = metricas.get("cmc_medio", 3.0)
    pct_early = metricas.get("fases", {}).get("early", {}).get("pct_deck", 30.0)

    FAST_TIER0 = {
        "mana crypt", "mox diamond", "chrome mox", "mox opal", "lotus petal",
        "lion's eye diamond", "mana vault", "grim monolith", "jeweled lotus"
    }
    TUTORES_TIER0 = {
        "demonic tutor", "vampiric tutor", "imperial seal", "mystical tutor",
        "enlightened tutor", "worldly tutor", "gamble", "tainted pact",
        "demonic consultation", "entomb", "lim-dûl's vault", "spellseeker"
    }
    FREE_SPELLS = {
        "force of will", "force of negation", "fierce guardianship", "pact of negation",
        "deflecting swat", "mental misstep", "mindbreak trap", "flusterstorm",
        "deadly rollick", "snuff out", "submerge", "slaughter pact"
    }
    CEDH_COMBOS = {
        "thassa's oracle", "underworld breach", "food chain", "hermit druid",
        "doomsday", "protean hulk", "ad nauseam", "peer into the abyss"
    }
    STAX_PIECES = {
        "drannith magistrate", "opposition agent", "dauthi voidwalker",
        "orcish bowmasters", "rhystic study", "mystic remora", "esper sentinel",
        "smothering tithe", "grand abolisher", "trinisphere", "blood moon"
    }

    tier0_mana_encontradas = []
    tutores_encontrados = []
    free_spells_encontradas = []
    combos_encontrados = []
    stax_encontrados = []
    taplands = 0
    untap_duals = 0

    if cartas_processadas:
        for c in cartas_processadas:
            n = c["nome"].lower()
            oracle = c.get("dados", {}).get("oracle_text", "").lower()
            tl = c.get("dados", {}).get("type_line", "").lower()

            if n in FAST_TIER0:
                tier0_mana_encontradas.append(c["nome"])
            if n in TUTORES_TIER0:
                tutores_encontrados.append(c["nome"])
            if n in FREE_SPELLS:
                free_spells_encontradas.append(c["nome"])
            if n in CEDH_COMBOS:
                combos_encontrados.append(c["nome"])
            if n in STAX_PIECES:
                stax_encontrados.append(c["nome"])

            if "land" in tl:
                if "enters the battlefield tapped" in oracle and "unless" not in oracle:
                    taplands += c["quantidade"]
                elif any(d in n for d in ["tomb", "pool", "crypt", "grave", "shrine", "foundry", "garden", "delta", "strand", "tarn", "mire", "foothills", "heath", "catacombs", "mesa", "rainforest"]):
                    untap_duals += c["quantidade"]

    # Pontuação ponderada
    pontos_cedh = 0
    if len(tier0_mana_encontradas) >= 2:
        pontos_cedh += 3.5
    elif len(tier0_mana_encontradas) >= 1:
        pontos_cedh += 1.5

    if len(tutores_encontrados) >= 3:
        pontos_cedh += 3.0
    elif len(tutores_encontrados) >= 1:
        pontos_cedh += 1.5

    if len(free_spells_encontradas) >= 2:
        pontos_cedh += 3.0
    elif len(free_spells_encontradas) >= 1:
        pontos_cedh += 1.5

    if len(combos_encontrados) >= 1:
        pontos_cedh += 3.0

    if len(stax_encontrados) >= 3:
        pontos_cedh += 2.0

    justificativa = []

    # BRACKET 4 (cEDH / Máxima Potência)
    if pontos_cedh >= 7.0 or (len(combos_encontrados) >= 1 and len(tutores_encontrados) >= 2 and cmc_medio <= 2.2):
        bracket = 4
        titulo = "Bracket 4 - cEDH / Potência Máxima"
        turno_vitoria = "Turnos 2 a 4"
        justificativa.append(f"Alta densidade competitiva: Presença de peças de Tier 0 ({len(tier0_mana_encontradas)} fast mana, {len(tutores_encontrados)} tutores irrestritos, {len(free_spells_encontradas)} free spells).")
        justificativa.append(f"Curva de mana hipercompacta (CMC Médio: {cmc_medio:.2f}) voltada para fechar partidas e criar locks precoces.")
        if combos_encontrados:
            justificativa.append(f"Linhas de vitória de cEDH: {', '.join(combos_encontrados)}.")

    # BRACKET 3 (High-Power / Otimizado)
    elif cmc_medio <= 2.85 and (pct_early >= 35 or len(tutores_encontrados) >= 1 or untap_duals >= 2 or pontos_cedh >= 1.5):
        bracket = 3
        titulo = "Bracket 3 - High-Power / Otimizado"
        turno_vitoria = "Turnos 5 a 7"
        justificativa.append(f"Estrutura Otimizada (CMC Médio: {cmc_medio:.2f}) com {pct_early:.1f}% do deck ativo e jogável nos turnos 1 e 2.")
        justificativa.append(f"Janela projetada de vitória/fechamento: {turno_vitoria}.")
        if tutores_encontrados:
            justificativa.append(f"Tutores e seleção consistente: {', '.join(tutores_encontrados)}.")
        if tier0_mana_encontradas:
            justificativa.append(f"Aceleração rápida presente: {', '.join(tier0_mana_encontradas)}.")
        justificativa.append("Deck de alta octanagem. Não se enquadra em Bracket 4 (cEDH) apenas pela ausência do pacote completo de fast mana Tier 0 e free counterspells irrestritos.")

    # BRACKET 2 (Core Commander / Upgraded Precon)
    elif cmc_medio <= 3.45 or pct_early >= 25:
        bracket = 2
        titulo = "Bracket 2 - Core Commander / Precon Otimizado"
        turno_vitoria = "Turnos 7 a 9"
        justificativa.append(f"Curva de mana equilibrada de Commander (CMC Médio: {cmc_medio:.2f}).")
        justificativa.append(f"Janela projetada de fechamento: {turno_vitoria}.")
        justificativa.append("Plano de jogo focado em sinergia de mesa e valor progressivo, sem combos ultrarrápidos ou fast mana opressiva.")
        if taplands >= 3:
            justificativa.append(f"Manabase contém terrenos virados ({taplands} taplands), moderando o ritmo de explosão inicial.")

    # BRACKET 1 (Casual Temático / Battlecruiser)
    else:
        bracket = 1
        titulo = "Bracket 1 - Casual Temático / Battlecruiser"
        turno_vitoria = "Turnos 9 a 11+"
        justificativa.append(f"Curva de mana elevada (CMC Médio: {cmc_medio:.2f}), típica de jogos Battlecruiser.")
        justificativa.append(f"Janela projetada de fechamento: {turno_vitoria}.")
        justificativa.append("Foco primordial em jogadas temáticas e permanentes de alto custo no Late Game.")

    return {
        "bracket": bracket,
        "titulo": titulo,
        "turno_vitoria": turno_vitoria,
        "justificativa": justificativa,
        "fast_mana_detectada": tier0_mana_encontradas,
        "tutores_detectados": tutores_encontrados,
        "free_spells_detectadas": free_spells_encontradas,
        "combos_detectados": combos_encontrados,
        "stax_detectado": stax_encontrados,
        "taplands_qtd": taplands
    }


# ==============================================================================
# 9. MÓDULO DE INTELIGÊNCIA ARTIFICIAL (GEMINI 3.8 FLASH)
# ==============================================================================

def carregar_chave_ia():
    """Recupera a chave de API do Gemini a partir dos arquivos de configuração locais ou variáveis de ambiente."""
    for caminho_cfg in [CONFIG_IA_FILE, CONFIG_IA_ALT]:
        if caminho_cfg.exists():
            try:
                with open(caminho_cfg, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                    chaves = dados.get("gemini_api_keys", [])
                    if chaves and chaves[0]:
                        return chaves[0]
            except Exception:
                pass

    for var in ["GEMINI_API_KEY", "GOOGLE_API_KEY"]:
        if os.environ.get(var):
            return os.environ.get(var)

    return None


def consultar_ia_otimizacao(resultado, nome_arquivo_origem=None, callback_status=None):
    """Executa a consultoria estratégica de pilotagem, cortes e upgrades com o Orquestrador Multi-IA."""

    cmd = resultado["comandante"] or "Não especificado"
    dados_cmd = resultado["dados_comandante"] or {}
    cost_cmd = dados_cmd.get("mana_cost", "")
    tl_cmd = dados_cmd.get("type_line", "")
    oracle_cmd = dados_cmd.get("oracle_text", "")
    cmc_medio = resultado["cmc_medio"]
    bracket_titulo = resultado["bracket"]["titulo"]
    turno_vitoria = resultado["bracket"]["turno_vitoria"]

    lista_wincons = [f"{nome} ({motivo})" for nome, motivo in resultado["fases"]["late"]["wincons"]]
    exemplos_cartas = [f"{c['nome']} ({c['cmc']:.0f} mana - Tags: {', '.join(c.get('palavras_chave', [])[:3])})" for c in resultado["cartas_processadas"][:45]]

    info_orcamento = ""
    if resultado.get("orcamento"):
        orc = resultado["orcamento"]
        top_str = ", ".join([f"{c['nome']} (Médio R$ {c['medio']:.2f})" for c in orc["top_caras"][:6]])
        info_orcamento = f"""- Orçamento de Mercado (LigaMagic Brasil):
  * Total Mínimo Estimado: R$ {orc['total_menor']:.2f} | Total Médio: R$ {orc['total_medio']:.2f}
  * Cartas Mais Valiosas: {top_str}
  * Diretriz Orçamentária: Apresente recomendações de upgrades separadas por:
    (1) Peças competitivas ideais para Bracket 4.
    (2) Alternativas 'Budget' acessíveis (baixo custo em R$) com efeito substituto análogo."""

    prompt = f"""
Você é um dos maiores especialistas mundiais em Magic: The Gathering, focado no formato Commander (EDH) e no sistema oficial de Brackets de Poder (1 a 4).

DADOS DO DECK ANALISADO:
- Arquivo: {nome_arquivo_origem or 'Deck Commander'}
- Comandante: {cmd} {cost_cmd} ({tl_cmd})
- Texto Oracle do Comandante: {oracle_cmd}
- Papel Estratégico no Tempo: {resultado['sinergia_comandante']['papel_temporal']}
- Janela Ideal de Entrada: {resultado['sinergia_comandante']['timing_entrada']}
- CMC Médio (sem terrenos): {cmc_medio:.2f}
- Enquadramento Atual: {bracket_titulo} (Turno estimado de vitória: {turno_vitoria})
- Total de Cartas: {resultado['total_cartas']} (Terrenos: {resultado['terrenos']} | Mágicas: {resultado['nao_terrenos']})
- Linhas de Vitória Identificadas no Deck:
  {', '.join(lista_wincons) if lista_wincons else 'Nenhuma óbvia detectada deterministicamente'}
{info_orcamento}
- Amostra de Mágicas do Deck:
  {', '.join(exemplos_cartas)}

SUA MISSÃO COMO CONSULTOR ESTRATÉGICO (SIGA EXATAMENTE A ÁRVORE DE DECISÃO DO FLUXOGRAMA):

1. ANÁLISE DE TIMING E QUANDO AS CARTAS REALMENTE QUEREM SER JOGADAS
Explique o sequenciamento prático: diferencie claramente jogadas proativas que QUEREM ser jogadas na curva nos turnos 1-3 para colocar o comandante/motor no chão, de jogadas reativas (como remoções de CMC 2) que devem guardar mana aberta para responder a ameaças. Em que momento exato o comandante deve entrar?

2. CONEXÃO DAS PEÇAS E LINHAS DE VITÓRIA (WIN CONDITIONS)
Descreva detalhadamente como as principais cartas do deck se conectam para fechar o jogo. Explique os combos, sinergias ocultas ou sequências letais disponíveis nesta lista.

3. AUDITORIA PEÇA POR PEÇA & SISTEMA DE RECOMENDAÇÕES (SEGUINDO O FLUXOGRAMA):
A) CARTAS CORE (MAIOR IMPORTÂNCIA):
   - Aponte de 3 a 5 cartas pilares indispensáveis nesta lista.
   - RECOMENDE CARTAS PARECIDAS QUE NÃO ESTÃO NA LISTA (para aumentar a redundância do plano central).

B) CARTAS COM IMPORTÂNCIA, MAS RECONHECIDAMENTE FRACAS / SUBÓTIMAS:
   - Aponte cartas que cumprem um papel necessário, mas de forma ineficiente ou lenta.
   - Investigue se há algum motivo plausível para ela estar no deck. Se sim, VERIFIQUE SE EXISTE OPÇÃO MAIS OTIMIZADA QUE NÃO ESTEJA NO DECK e recomende o substituto.

C) CARTAS DE IMPORTÂNCIA MÍNIMA OU CARTAS QUE NÃO SÃO BOAS PARA O DECK:
   - Identifique cartas sobressalentes (dead weight).
   - Investigue se pode haver alguma sinergia oculta. Se não encontrar: RECOMENDE TIRAR (cortes sugeridos).

4. UPGRADES ESTRATÉGICOS POR BRACKET & ORÇAMENTO:
- O que colocar para solidificar o deck no BRACKET 3 (High-Power Otimizado)? Sugira cartas com ótimo custo-benefício.
- O que seria necessário para sentar em uma mesa de BRACKET 4 (cEDH / Máxima Potência)? Quais tutores, fast mana (ex: Mox Opal, Mana Crypt) e respostas livres de mana (ex: Fierce Guardianship, Force of Will, Deflecting Swat, Silence) são fundamentais para responder e vencer no ritmo do Bracket 4?
- SUGESTÕES ORÇAMENTÁRIAS (BUDGET): Alternativas acessíveis financeiramente para jogadores que buscam alta eficiência sem gastar fortunas.

Responda em português, com tom profissional, direto e profundo.
"""

    try:
        import gerenciador_ia
        texto_ia, modelo_usado = gerenciador_ia.gerar_conteudo_ia(
            prompt,
            descricao_acao="consultoria estratégica de Commander",
            callback_status=callback_status
        )
        return f"\n{'='*70}\n   CONSULTORIA ESTRATÉGICA & OTIMIZAÇÃO VIA IA (MODELO: {modelo_usado})\n{'='*70}\n\n{texto_ia}"
    except Exception as e:
        return f"\n[Aviso] Falha na consultoria de IA:\n{e}"


def aprimorar_deck_com_ia(resultado: dict, dados_tematicos: dict = None, cfg_ia: dict = None, callback_status=None):
    """
    Executa a consultoria estratégica de IA unificada para aprimorar:
    1. Arquétipo refinado e descrição tática completa (Early, Mid, Wincons).
    2. Avaliação de Bracket e justificativa de alto nível.
    3. Reclassificação contextual de cartas no plano do comandante.
    4. Sinergias adicionais para enriquecer a experiência do app.
    """
    import gerenciador_ia

    cmd = resultado["comandante"] or "Não especificado"
    dados_cmd = resultado["dados_comandante"] or {}
    cost_cmd = dados_cmd.get("mana_cost", "")
    tl_cmd = dados_cmd.get("type_line", "")
    oracle_cmd = dados_cmd.get("oracle_text", "")
    cmc_medio = resultado["cmc_medio"]
    bracket_info = resultado["bracket"]

    amostra_cartas = []
    for c in resultado["cartas_processadas"]:
        amostra_cartas.append(f"- {c['quantidade']}x {c['nome']} (CMC: {c['cmc']:.0f}, Papel: {c.get('papel_principal', 'Suporte')})")
    
    lista_cartas_str = "\n".join(amostra_cartas[:85])

    prompt = f"""
Você é o maior especialista e estrategista mundial de Magic: The Gathering Commander (EDH).
Sua missão é fornecer um DOSSIÊ ESTRATÉGICO COMPLETO, PROFUNDO E MINUCIOSO para o deck abaixo.
IMPORTANTE: Sempre cite nominalmente as cartas oficiais do deck (ex: Sol Ring, Skullclamp, Blood Artist, Spawning Pit) para que o sistema interativo exiba a foto delas ao passar o mouse.

DADOS DO COMANDANTE & DECK:
- Comandante: {cmd} {cost_cmd} ({tl_cmd})
- Texto Oracle: {oracle_cmd}
- CMC Médio: {cmc_medio:.2f}
- Bracket Preliminar: {bracket_info['titulo']} (Janela: {bracket_info['turno_vitoria']})

CARTAS DA LISTA DO DECK:
{lista_cartas_str}

ESTRUTURE SEU DOSSIÊ RIGOROSAMENTE NAS 6 SEÇÕES ABAIXO, USANDO OS CABEÇALHOS EXATOS:

### 1. FILOSOFIA & IDENTIDADE ESTRATÉGICA DO DECK
[Defina o arquétipo e a mentalidade do jogador ao pilotar este deck. Explique se a postura é proativa, reativa, atrito ou motor oculto, e qual a vantagem fundamental que o deck explora contra 3 oponentes.]

### 2. GUIA DE MULLIGAN & DECISÕES DE ABERTURA
[Quais cartas de CMC 1-2 você PRECISA ver na mão de 7 para mantê-la? Cite cartas específicas da lista que justificam um KEEP confiável e quais combinações de mãos exigem MULLIGAN imediato.]

### 3. SEQUENCIAMENTO DE PILOTAGEM TURNO A TURNO
- Early Game (Turnos 1 a 3): [Quais cartas jogar em cada turno, desenvolvimento de mana, rampa e posicionamento de combustível sem atrair o foco dos oponentes. Quando o comandante deve descer?]
- Mid Game (Turnos 4 a 6): [Como engrenar o motor de vantagem, conectar sinergias e gerar valor exponencial com o comandante. Como pilotar com mana aberta para respostas e remoções.]
- End Game (Turnos 7+): [O momento da virada: como fechar as contas de vida e punir tentativas de board wipes ou contra-ataques.]

### 4. LINHAS DE VITÓRIA DETALHADAS & COMBOS
[Explique passo a passo as rotas exatas para vencer a partida com as cartas presentes nesta lista. Se houver combos infinitos, loops de sacrifício, Overruns de fichas ou drenos cumulativos de 120 de vida, descreva a sequência precisa de ativações e gatilhos citando cada carta envolvida.]

### 5. VULNERABILIDADES & COMO PROTEGER O MOTOR
[Quais são as fraquezas mortais deste baralho (ex: wipes no cemitério, remoções de artefatos, interrupção do comandante)? Quais cartas da lista você deve guardar como salvaguarda e qual o plano de contingência caso o comandante seja removido múltiplas vezes?]

### 6. SINERGIAS SECRETAS & RECLASSIFICAÇÃO CONTEXTUAL
[Aponte de 4 a 8 interações de alto impacto entre cartas específicas da lista que um jogador desatento poderia não enxergar. Formato: Carta A + Carta B: Explicação do efeito multiplicador.]
"""
    if callback_status:
        callback_status("Enviando dados do deck para IA (Gemini / Provedores)...")

    texto_ia, modelo_usado = gerenciador_ia.gerar_conteudo_ia(
        prompt,
        cfg_ia=cfg_ia,
        descricao_acao="Aprimoramento Estratégico do Deck",
        callback_status=callback_status
    )
    return {
        "texto_completo": texto_ia,
        "modelo_usado": modelo_usado
    }


def cotar_orcamento_deck(cartas_processadas, callback_progresso=None):
    """Obtém cotações na LigaMagic para as cartas do deck."""
    if not buscar_preco_ligamagic:
        return None
    cache_liga = carregar_cache_liga() if carregar_cache_liga else {}
    total_menor = 0.0
    total_medio = 0.0
    itens = []
    total_itens = len(cartas_processadas)

    for idx, c in enumerate(cartas_processadas, 1):
        nome = c["nome"]
        qtd = c["quantidade"]
        if callback_progresso:
            callback_progresso(idx, total_itens, nome)
        info = buscar_preco_ligamagic(nome, cache_liga, delay_segundos=0.3)
        if info.get("encontrado") and not info.get("sem_estoque"):
            menor_u = float(info.get("menor", 0.0) or 0.0)
            medio_u = float(info.get("medio", 0.0) or 0.0)
            total_menor += menor_u * qtd
            total_medio += medio_u * qtd
            itens.append({
                "nome": nome,
                "quantidade": qtd,
                "menor": menor_u,
                "medio": medio_u,
                "sub_medio": medio_u * qtd
            })
    itens.sort(key=lambda x: x["medio"], reverse=True)
    return {
        "total_menor": total_menor,
        "total_medio": total_medio,
        "top_caras": itens[:15],
        "total_cotadas": len(itens)
    }


# ==============================================================================
# 10. MOTOR PRINCIPAL DE ANÁLISE
# ==============================================================================

def analisar_deck(cartas_raw, comandante_nome, cotar_precos=False, callback_progresso=None):
    """Executa a análise tática, sequencial e quantitativa completa."""
    cache = carregar_cache()
    cartas_processadas = []

    print(f"Consultando dados de {len(cartas_raw)} cartas no Scryfall / Cache...")

    # Pré-carregamento em lote de alta performance via Scryfall Collection API
    todos_nomes = [item["nome"] for item in cartas_raw if item.get("nome")]
    if comandante_nome:
        todos_nomes.append(comandante_nome)
    buscar_cartas_lote_scryfall(todos_nomes, cache)
    salvar_cache(cache)

    dados_comandante = buscar_carta_scryfall(comandante_nome, cache) if comandante_nome else None

    for item in cartas_raw:
        dados = buscar_carta_scryfall(item["nome"], cache)
        papeis = classificar_carta_avancada(dados, dados_comandante)
        palavras_chave = extrair_palavras_chave(dados)
        timing = definir_timing_carta(dados, dados_comandante)
        papel_principal = determinar_papel_principal(papeis, dados, dados_comandante)
        funcao_macro = determinar_funcao_macro(papeis, dados, dados_comandante)

        cartas_processadas.append({
            "quantidade": item["quantidade"],
            "nome": dados.get("name", item["nome"]),
            "cmc": dados.get("cmc", 0.0),
            "mana_cost": dados.get("mana_cost", ""),
            "type_line": dados.get("type_line", ""),
            "dados": dados,
            "papeis": papeis,
            "papel_principal": papel_principal,
            "funcao_macro": funcao_macro,
            "palavras_chave": palavras_chave,
            "timing": timing,
            "secao": item.get("secao", "deck")
        })

    salvar_cache(cache)

    total_cartas = sum(c["quantidade"] for c in cartas_processadas)
    terrenos = sum(c["quantidade"] for c in cartas_processadas if "Terreno" in c["papeis"])
    nao_terrenos = total_cartas - terrenos
    soma_cmc_nao_terreno = sum(c["cmc"] * c["quantidade"] for c in cartas_processadas if "Terreno" not in c["papeis"])
    cmc_medio = (soma_cmc_nao_terreno / nao_terrenos) if nao_terrenos > 0 else 0.0

    curva_cmc = Counter()
    for c in cartas_processadas:
        if "Terreno" not in c["papeis"]:
            cmc_int = int(c["cmc"])
            chave = cmc_int if cmc_int < 7 else "7+"
            curva_cmc[chave] += c["quantidade"]

    tipos_contagem = Counter()
    for c in cartas_processadas:
        tl = c["type_line"].lower()
        qtd = c["quantidade"]
        if "land" in tl: tipos_contagem["Terrenos"] += qtd
        if "creature" in tl: tipos_contagem["Criaturas"] += qtd
        if "artifact" in tl: tipos_contagem["Artefatos"] += qtd
        if "enchantment" in tl: tipos_contagem["Encantamentos"] += qtd
        if "instant" in tl: tipos_contagem["Mágicas Instantâneas"] += qtd
        if "sorcery" in tl: tipos_contagem["Feitiços"] += qtd
        if "planeswalker" in tl: tipos_contagem["Planeswalkers"] += qtd
        if "battle" in tl: tipos_contagem["Batalhas"] += qtd

    pips_cores = Counter()
    for c in cartas_processadas:
        mc = c["mana_cost"]
        qtd = c["quantidade"]
        for cor in ["W", "U", "B", "R", "G", "C"]:
            pips_cores[cor] += mc.count(f"{{{cor}}}") * qtd

    totais_papeis = Counter()
    for c in cartas_processadas:
        for p in c["papeis"]:
            totais_papeis[p] += c["quantidade"]

    totais_funcoes = Counter()
    for c in cartas_processadas:
        totais_funcoes[c["funcao_macro"]] += c["quantidade"]

    fases = analisar_fases_do_jogo(cartas_processadas, dados_comandante)
    sinergia_cmd = analisar_sinergia_comandante(cartas_processadas, comandante_nome, dados_comandante)

    metricas_bracket = {
        "cmc_medio": cmc_medio,
        "fases": fases,
        "totais_papeis": totais_papeis,
        "sinergia_comandante": sinergia_cmd
    }
    bracket_info = avaliar_bracket_e_potencia(metricas_bracket, cartas_processadas, dados_comandante)

    orcamento = None
    if cotar_precos:
        print("\nConsultando preços atualizados na LigaMagic (R$)...")
        orcamento = cotar_orcamento_deck(cartas_processadas, callback_progresso)

    return {
        "comandante": comandante_nome,
        "dados_comandante": dados_comandante,
        "total_cartas": total_cartas,
        "terrenos": terrenos,
        "nao_terrenos": nao_terrenos,
        "cmc_medio": cmc_medio,
        "curva_cmc": curva_cmc,
        "tipos": tipos_contagem,
        "pips_cores": pips_cores,
        "totais_papeis": totais_papeis,
        "totais_funcoes": totais_funcoes,
        "fases": fases,
        "sinergia_comandante": sinergia_cmd,
        "bracket": bracket_info,
        "cartas_processadas": cartas_processadas,
        "orcamento": orcamento
    }


# ==============================================================================
# 11. FORMATAÇÃO DO RELATÓRIO ESTRATÉGICO
# ==============================================================================

def formatar_relatorio(resultado, nome_arquivo_origem=None):
    """Gera um relatório minucioso, tático e visualmente estruturado."""
    linhas = []
    div_dupla = "=" * 70

    linhas.append(div_dupla)
    linhas.append("       RELATÓRIO ESTRATÉGICO DE COMMANDER (ANÁLISE AVANÇADA)       ")
    linhas.append(div_dupla)

    if nome_arquivo_origem:
        linhas.append(f"Arquivo de Origem: {nome_arquivo_origem}")

    cmd = resultado["comandante"] or "Não especificado"
    dados_cmd = resultado["dados_comandante"]
    cost_cmd = dados_cmd.get("mana_cost", "") if dados_cmd else ""
    tl_cmd = dados_cmd.get("type_line", "") if dados_cmd else ""

    linhas.append(f"Comandante       : {cmd} {cost_cmd} ({tl_cmd})")
    linhas.append(f"Total no Deck    : {resultado['total_cartas']}/100 cartas (Terrenos: {resultado['terrenos']} | Mágicas: {resultado['nao_terrenos']})")

    if resultado['total_cartas'] == 100:
        linhas.append("Validação Regra  : [OK] Lista completa de 100 cartas do formato Commander.")
    else:
        diff = 100 - resultado['total_cartas']
        linhas.append(f"Validação Regra  : [ATENÇÃO] O deck possui {resultado['total_cartas']} cartas (Diferença: {abs(diff)}).")

    # --- 1. CLASSIFICAÇÃO DE NÍVEL DE PODER & BRACKET ---
    linhas.append("\n" + div_dupla)
    linhas.append(f"   CLASSIFICAÇÃO DE NÍVEL DE PODER: {resultado['bracket']['titulo'].upper()}")
    linhas.append(div_dupla)
    for just in resultado["bracket"]["justificativa"]:
        linhas.append(f" • {just}")

    # --- 2. LINHAS DE VITÓRIA IDENTIFICADAS ---
    linhas.append("\n" + div_dupla)
    linhas.append("   LINHAS DE VITÓRIA & FECHAMENTO DO JOGO (WIN CONDITIONS)")
    linhas.append(div_dupla)

    wincons = resultado["fases"]["late"]["wincons"]
    if wincons:
        for carta, tipo in wincons:
            linhas.append(f" ★ [{tipo.upper()}] {carta}")
    else:
        linhas.append(" ⚠ Nenhuma condição de vitória com fechamento abrupto identificada deterministicamente.")
        linhas.append("   O deck pode depender de dano incremental ou de combate prolongado.")

    # --- 3. SEQUENCIAMENTO TURNO A TURNO ---
    linhas.append("\n" + div_dupla)
    linhas.append("   SEQUENCIAMENTO TURNO A TURNO (GAME PHASES & TEMPO CURVE)")
    linhas.append(div_dupla)

    early = resultado["fases"]["early"]
    linhas.append("\n[FASE 1: TURNOS 1 E 2 - SETUP E FUNDAÇÃO]")
    linhas.append(f" • Densidade de Abertura : {early['total_drops']} mágicas de CMC <= 2 ({early['pct_magicas']:.1f}% das mágicas | {early['pct_deck']:.1f}% do deck)")
    linhas.append(f" • Distribuição Inicial  : CMC 0: {early['cmc_0']} | CMC 1: {early['cmc_1']} | CMC 2: {early['cmc_2']}")
    linhas.append(f" • Consistência na Mão Inicial (7 cartas):")
    linhas.append(f"    - Probabilidade de ter 2+ Terrenos     : {early['prob_2_terrenos']*100:5.1f}%")
    linhas.append(f"    - Probabilidade de jogada no Turno 1   : {early['prob_t1']*100:5.1f}%")
    linhas.append(f"    - Probabilidade de 2+ jogadas T1/T2    : {early['prob_2_early']*100:5.1f}% [HIPERCONSISTENTE]" if early['prob_2_early'] >= 0.9 else f"    - Probabilidade de 2+ jogadas T1/T2    : {early['prob_2_early']*100:5.1f}%")
    linhas.append(f" • Aceleração / Rampa Inicial : {len(early['ramp_early'])} cartas ({', '.join(early['ramp_early'][:5])}...)")
    linhas.append(f" • Combustível / Motores Iniciais: {len(early['fodder_early'])} cartas ({', '.join(early['fodder_early'][:5])}...)")

    mid = resultado["fases"]["mid"]
    linhas.append("\n[FASE 2: TURNOS 3 A 5 - DESENVOLVIMENTO DO MOTOR & COMANDANTE]")
    linhas.append(f" • Papel no Tempo do Comandante    : {resultado['sinergia_comandante']['papel_temporal']}")
    linhas.append(f" • Janela de Entrada Recomendada    : {resultado['sinergia_comandante']['timing_entrada']}")
    status_pronto = "[PRONTA] Mesa abastecida com combustível para ativação imediata no mesmo turno!" if mid['prontidao_fodder'] else "[LENTA] Pode faltar combustível para ativação imediata."
    linhas.append(f" • Status de Prontidão da Mesa      : {status_pronto}")
    linhas.append(f" • Curva de Médio Alcance (CMC 3-5) : {mid['drops_cmc_3'] + mid['drops_cmc_4_5']} cartas (CMC 3: {mid['drops_cmc_3']} | CMC 4-5: {mid['drops_cmc_4_5']})")

    late = resultado["fases"]["late"]
    linhas.append("\n[FASE 3: TURNOS 6+ - FECHAMENTO, ATRIÇÃO E RESILIÊNCIA]")
    linhas.append(f" • Resiliência contra Remoção / Wipes: {len(late['resiliencia_recursao'])} peças de recursão/retorno do cemitério")
    if late['resiliencia_recursao']:
        linhas.append(f"   Peças-chave: {', '.join(list(dict.fromkeys(late['resiliencia_recursao']))[:6])}")

    # --- 4. MATRIZ DE SINERGIA & MANUAL DE PILOTAGEM ---
    linhas.append("\n" + div_dupla)
    linhas.append(f"   MATRIZ DE SINERGIA COM O COMANDANTE: {cmd}")
    linhas.append(div_dupla)
    sin_cmd = resultado["sinergia_comandante"]
    linhas.append(f"Arquétipo Central: {sin_cmd['arquetipo']}\n")

    for rotulo, qtd, exemplos in sin_cmd["detalhes"]:
        ex_str = f"({', '.join(exemplos[:4])}...)" if exemplos else ""
        linhas.append(f" • {rotulo:<48}: {qtd:2d} cartas {ex_str}")

    if sin_cmd["pontos_fortes"]:
        linhas.append("\n[DIAGNÓSTICO ESTRATÉGICO DE SINERGIA]")
        for pf in sin_cmd["pontos_fortes"]:
            linhas.append(f" ★ {pf}")

    if sin_cmd["plano_pilotagem"]:
        linhas.append("\n[MANUAL DE PILOTAGEM]")
        for passo in sin_cmd["plano_pilotagem"]:
            linhas.append(f" ➔ {passo}")

    # --- 5. ECONOMIA DE RECURSOS ---
    linhas.append("\n" + div_dupla)
    linhas.append("   DESCONSTRUÇÃO TÁTICA E ECONOMIA DE RECURSOS")
    linhas.append(div_dupla)

    ramp_trad = resultado["totais_papeis"].get("Ramp Tradicional", 0)
    ramp_sin = resultado["totais_papeis"].get("Ramp de Sinergia (Tesouro)", 0)
    mana_burst = resultado["totais_papeis"].get("Mana de Sacrifício / Ritual", 0)
    red_custo = resultado["totais_papeis"].get("Redução de Custo de Mana", 0)
    fix_art = resultado["totais_papeis"].get("Fixação / Busca em Artefato", 0)
    total_aceleracao = ramp_trad + ramp_sin + mana_burst + red_custo + fix_art

    linhas.append(f" • Aceleração Total no Deck       : {total_aceleracao} fontes ativas")
    linhas.append(f"   - Ramp Tradicional (Pedras)    : {ramp_trad:2d}")
    linhas.append(f"   - Ramp de Sinergia (Tesouros)  : {ramp_sin:2d}")
    linhas.append(f"   - Mana de Sacrifício & Rituais : {mana_burst:2d}")
    linhas.append(f"   - Redução de Custo / Fixação   : {red_custo + fix_art:2d}")

    # --- 6. ESTATÍSTICAS E GRÁFICOS ASCII ---
    linhas.append("\n" + div_dupla)
    linhas.append("   CURVA DE MANA & DISTRIBUIÇÃO ESTATÍSTICA")
    linhas.append(div_dupla)
    linhas.append(f"CMC Médio (sem terrenos): {resultado['cmc_medio']:.2f}")

    chaves_cmc = [0, 1, 2, 3, 4, 5, 6, "7+"]
    max_qtd = max([resultado["curva_cmc"][k] for k in chaves_cmc] or [1])
    for k in chaves_cmc:
        qtd = resultado["curva_cmc"][k]
        barra = "#" * int((qtd / max(max_qtd, 1)) * 32)
        linhas.append(f" CMC {str(k):<2} | {qtd:2d} | {barra}")

    linhas.append("\n--- COMPOSIÇÃO POR TIPOS ---")
    for tipo, qtd in sorted(resultado["tipos"].items(), key=lambda x: x[1], reverse=True):
        pct = (qtd / resultado["total_cartas"]) * 100 if resultado["total_cartas"] > 0 else 0
        linhas.append(f" {tipo:<22}: {qtd:2d} ({pct:4.1f}%)")

    if resultado.get("orcamento"):
        orc = resultado["orcamento"]
        linhas.append("\n" + div_dupla)
        linhas.append("   AVALIAÇÃO ORÇAMENTÁRIA LIGAMAGIC (COTAÇÃO EM REAIS)")
        linhas.append(div_dupla)
        linhas.append(f" • Investimento Mínimo Estimado (versões mais baratas): R$ {orc['total_menor']:>10.2f}")
        linhas.append(f" • Preço Médio de Mercado Total                       : R$ {orc['total_medio']:>10.2f}")
        linhas.append(f" • Total de Cartas Cotadas                            : {orc['total_cotadas']}")
        if orc["top_caras"]:
            linhas.append("\n Top 10 Cartas Mais Caras do Deck:")
            for i, item in enumerate(orc["top_caras"][:10], 1):
                linhas.append(f"   {i:2d}. {item['quantidade']}x {item['nome']:<36} | Médio: R$ {item['medio']:>7.2f} | Menor: R$ {item['menor']:>7.2f}")

    linhas.append(div_dupla)
    return "\n".join(linhas)


def imprimir_relatorio(resultado, nome_arquivo_origem=None):
    print("\n" + formatar_relatorio(resultado, nome_arquivo_origem) + "\n")


# ==============================================================================
# 12. INTERFACE INTERATIVA E SALVAMENTO AUTOMÁTICO
# ==============================================================================

def selecionar_deck(pasta_exemplos):
    """Lê a pasta de exemplos e solicita interativamente qual deck analisar."""
    if not pasta_exemplos.exists() or not pasta_exemplos.is_dir():
        print(f"[Erro] A pasta '{pasta_exemplos}' não foi encontrada.")
        return None

    arquivos = sorted([
        f for f in pasta_exemplos.iterdir()
        if f.is_file() and f.suffix.lower() in [".txt", ".dec"]
    ])

    if not arquivos:
        print(f"[Aviso] Nenhum arquivo de deck (.txt / .dec) foi encontrado em '{pasta_exemplos}'.")
        return None

    print("\n" + "=" * 60)
    print("        DECKLISTS DISPONÍVEIS NA PASTA EXEMPLOS        ")
    print("=" * 60)
    for idx, arq in enumerate(arquivos, 1):
        print(f"  [{idx}] {arq.name}")
    print("=" * 60)

    while True:
        try:
            escolha = input(f"\nQual deck você deseja analisar? (1 a {len(arquivos)}): ").strip()
            if not escolha:
                continue
            if escolha.isdigit():
                num = int(escolha)
                if 1 <= num <= len(arquivos):
                    return arquivos[num - 1]
            print(f"Opção inválida. Digite um número entre 1 e {len(arquivos)}.")
        except (KeyboardInterrupt, EOFError):
            print("\nOperação cancelada pelo usuário.")
            sys.exit(0)


def salvar_relatorio(texto_relatorio, caminho_origem, pasta_destino):
    """Salva o relatório completo em formato de texto na pasta 'decks analisados'."""
    pasta_destino.mkdir(parents=True, exist_ok=True)
    nome_base = Path(caminho_origem).stem
    nome_saida = f"analise_{nome_base}.txt" if not nome_base.startswith("analise_") else f"{nome_base}.txt"
    arquivo_saida = pasta_destino / nome_saida
    with open(arquivo_saida, "w", encoding="utf-8") as f:
        f.write(texto_relatorio + "\n")
    return arquivo_saida


def main():
    parser = argparse.ArgumentParser(
        description="Analisador Estratégico Avançado de Decks Commander (MTG / EDH)"
    )
    parser.add_argument("arquivo", nargs="?", help="Caminho do arquivo .txt ou .dec com a decklist (opcional)")
    parser.add_argument("--comandante", "-c", help="Nome do comandante (opcional se já constar no arquivo)")
    parser.add_argument("--ia", action="store_true", help="Aciona automaticamente a consultoria de IA (Gemini 3.8 Flash)")
    parser.add_argument("--no-ia", action="store_true", help="Desativa a consultoria de IA")
    parser.add_argument("--precos", action="store_true", help="Aciona a cotação de preços em R$ na LigaMagic")
    parser.add_argument("--no-precos", action="store_true", help="Desativa a cotação de preços da LigaMagic")
    args = parser.parse_args()

    pasta_exemplos = PASTA_EXEMPLOS
    pasta_saida = PASTA_ANALISADOS

    caminho = None
    if args.arquivo:
        caminho = Path(args.arquivo)
        if not caminho.exists():
            print(f"[Erro] Arquivo especificado não encontrado: {caminho}")
            return
    else:
        caminho = selecionar_deck(pasta_exemplos)
        if not caminho:
            return

    cartas, cmd, side = carregar_decklist(caminho)
    if args.comandante:
        cmd = args.comandante

    # Decisão de cotação de preços LigaMagic
    rodar_precos = False
    if args.precos:
        rodar_precos = True
    elif args.no_precos:
        rodar_precos = False
    else:
        try:
            resp = input("Deseja incluir a cotação de preços na LigaMagic (R$)? [S/N] (padrão: S): ").strip().lower()
            if resp in ["", "s", "sim", "y", "yes"]:
                rodar_precos = True
        except (KeyboardInterrupt, EOFError):
            rodar_precos = False

    print(f"\nIniciando análise profunda do deck: {caminho.name}")
    if cmd:
        print(f"Comandante identificado: {cmd}")

    resultado = analisar_deck(cartas, cmd, cotar_precos=rodar_precos)

    # 1. Gera o Arquivo Detalhado com Todas as Cartas (Paralelogramo do Fluxograma)
    arquivo_detalhado = salvar_arquivo_detalhes_cartas(
        resultado["cartas_processadas"],
        resultado["comandante"],
        resultado["dados_comandante"],
        caminho,
        pasta_saida
    )
    print(f"[Sucesso] Arquivo detalhado de todas as cartas salvo em: {arquivo_detalhado}")

    # 2. Formata e exibe o Relatório Estratégico
    relatorio = formatar_relatorio(resultado, nome_arquivo_origem=caminho.name)
    print("\n" + relatorio + "\n")

    # 3. Decisão de acionar a consultoria de IA (Gemini 3.8 Flash)
    rodar_ia = False
    if args.ia:
        rodar_ia = True
    elif args.no_ia:
        rodar_ia = False
    else:
        try:
            resp = input("Deseja gerar a consultoria estratégica de otimização e upgrades com a IA (Gemini 3.8 Flash)? [S/N] (padrão: S): ").strip().lower()
            if resp in ["", "s", "sim", "y", "yes"]:
                rodar_ia = True
        except (KeyboardInterrupt, EOFError):
            rodar_ia = False

    if rodar_ia:
        print("\nConsultando o Google Gemini 3.8 Flash para análise estratégica e upgrades...")
        parecer_ia = consultar_ia_otimizacao(resultado, nome_arquivo_origem=caminho.name)
        print(parecer_ia + "\n")
        relatorio += "\n\n" + parecer_ia

    # 4. Salva o relatório principal consolidado
    arquivo_salvo = salvar_relatorio(relatorio, caminho, pasta_saida)
    print(f"[Sucesso] Relatório estratégico completo salvo em: {arquivo_salvo}")


if __name__ == "__main__":
    main()
