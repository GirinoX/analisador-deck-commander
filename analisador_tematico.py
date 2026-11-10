#!/usr/bin/env python3
"""
Módulo de Análise Temática & Rede de Sinergias (Zonas Mecânicas & Temas)
=====================================================================
Constrói a visualização espacial do deck baseada em Zonas Mecânicas:
- Identifica os macro-temas e mecânicas atuantes no baralho.
- Cria regiões/zonas delimitadas no Canvas para cada mecânica (Sacrifício, Tokens, Aristocrats, Rampa, Compra, Controle, etc.).
- Posiciona o Comandante na Zona de Comando Central.
- Aloca as cartas dentro de suas respectivas zonas mecânicas.
- Conecta cartas intra-zona (reforço de mecânica) e inter-zonas (engrenagens complementares: Fodder -> Sac Outlet -> Aristocrats).
- Suporta inspeção interativa com fotos do Scryfall ao passar o mouse.
"""

import math
import re
from collections import Counter, defaultdict

# Dicionário de Definições de Zonas Mecânicas
DEFINICOES_ZONAS = {
    "sacrificio": {
        "id": "sacrificio",
        "nome": "Sacrifício & Outlets",
        "icone": "💀",
        "cor": "#E53935",
        "cor_borda": "#EF5350",
        "cor_fundo": "#221115",
        "palavras": ["sacrifice", "sac outlet", "dies", "death trigger", "sacrifices", "additional cost to cast this spell, sacrifice"]
    },
    "tokens": {
        "id": "tokens",
        "nome": "Fichas, Fodder & Enxame",
        "icone": "👥",
        "cor": "#43A047",
        "cor_borda": "#66BB6A",
        "cor_fundo": "#102213",
        "palavras": ["token", "tokens", "create a token", "fodder", "populate", "convoke", "decayed"]
    },
    "aristocrats": {
        "id": "aristocrats",
        "nome": "Aristocrats & Drenagem",
        "icone": "🩸",
        "cor": "#D81B60",
        "cor_borda": "#EC407A",
        "cor_fundo": "#240E18",
        "palavras": ["each opponent loses", "deals 1 damage", "loses 1 life", "aristocrats", "drain", "whenever a creature you control dies", "whenever you sacrifice"]
    },
    "rampa": {
        "id": "rampa",
        "nome": "Aceleração & Rampa",
        "icone": "⚡",
        "cor": "#FB8C00",
        "cor_borda": "#FFA726",
        "cor_fundo": "#26170A",
        "palavras": ["ramp", "treasure", "add {", "ritual", "search your library for a basic land", "search your library for a land", "cost less"]
    },
    "compra": {
        "id": "compra",
        "nome": "Compra & Vantagem de Recursos",
        "icone": "🃏",
        "cor": "#1E88E5",
        "cor_borda": "#42A5F5",
        "cor_fundo": "#0E1A29",
        "palavras": ["draw a card", "draws a card", "investigate", "surveil", "scry", "look at the top", "exile the top", "card advantage"]
    },
    "controle": {
        "id": "controle",
        "nome": "Remoção & Controle de Mesa",
        "icone": "🎯",
        "cor": "#8E24AA",
        "cor_borda": "#AB47BC",
        "cor_fundo": "#1C0E26",
        "palavras": ["destroy target", "exile target", "board wipe", "counter target", "destroy all", "exile all", "each player sacrifices"]
    },
    "contadores": {
        "id": "contadores",
        "nome": "Contadores & Proliferação",
        "icone": "⭐",
        "cor": "#00ACC1",
        "cor_borda": "#26C6DA",
        "cor_fundo": "#0C1F22",
        "palavras": ["+1/+1 counter", "charge counter", "counters on", "proliferate", "modified", "station", "crew"]
    },
    "recursao": {
        "id": "recursao",
        "nome": "Recursão & Cemitério",
        "icone": "🔮",
        "cor": "#5E35B1",
        "cor_borda": "#7E57C2",
        "cor_fundo": "#160F26",
        "palavras": ["graveyard", "reanimate", "unearth", "flashback", "return target creature card from your graveyard", "from your graveyard to the battlefield"]
    },
    "wincons": {
        "id": "wincons",
        "nome": "Finalizadores & Wincons",
        "icone": "🏆",
        "cor": "#FFC041",
        "cor_borda": "#FFD54F",
        "cor_fundo": "#261D09",
        "palavras": ["win the game", "extra turn", "alpha strike", "overrun", "combat damage", "deals x damage to each", "can't be blocked"]
    },
    "artefatos": {
        "id": "artefatos",
        "nome": "Artefatos & Engenharia",
        "icone": "⚙️",
        "cor": "#78909C",
        "cor_borda": "#B0BEC5",
        "cor_fundo": "#131A1D",
        "palavras": ["artifact", "affinity", "metalcraft", "improvise", "historic", "modular"]
    }
}


def extrair_perfil_mecanico(carta: dict) -> set:
    """Extrai conjunto de tags mecânicas a partir de regras Oracle, papéis e tipos."""
    tags = set()
    oracle = carta["dados"].get("oracle_text", "").lower()
    papeis = carta.get("papeis", set())
    type_line = carta["dados"].get("type_line", "").lower()

    for zona_id, zinfo in DEFINICOES_ZONAS.items():
        if any(p in oracle for p in zinfo["palavras"]):
            tags.add(zinfo["nome"])

    for p in papeis:
        tags.add(p)

    if "land" in type_line:
        tags.add("Terreno")
    if "creature" in type_line:
        tags.add("Criatura")
    if "artifact" in type_line:
        tags.add("Artefato")
    if "enchantment" in type_line:
        tags.add("Encantamento")

    return tags


def atribuir_zona_mecanica(carta: dict, comandante_nome: str = None) -> str:
    """Determina em qual Zona Mecânica a carta deve se posicionar."""
    nome = carta["nome"]
    if comandante_nome and nome.lower() == comandante_nome.lower():
        return "comando"

    oracle = carta["dados"].get("oracle_text", "").lower()
    papeis = carta.get("papeis", set())
    tl = carta["dados"].get("type_line", "").lower()

    # 1. Prioridades por Papel Explícito
    papeis_str = " ".join(papeis).lower()
    if "wincon" in papeis_str:
        return "wincons"
    if "board wipe" in papeis_str or "remoção pontual" in papeis_str or "proteção / anulação" in papeis_str:
        return "controle"
    if "outlet" in papeis_str or "sacrifício" in papeis_str:
        return "sacrificio"
    if "aristocrats" in papeis_str or "drenagem" in papeis_str:
        return "aristocrats"
    if "fodder" in papeis_str or "token" in papeis_str or "fichas" in papeis_str:
        return "tokens"
    if "ramp" in papeis_str or "ritual" in papeis_str or "tesouro" in papeis_str or "redução de custo" in papeis_str:
        return "rampa"
    if "compra" in papeis_str or "card advantage" in papeis_str or "impulso" in papeis_str:
        return "compra"
    if "recursão" in papeis_str or "reanimação" in papeis_str:
        return "recursao"
    if "contadores" in papeis_str or "proliferação" in papeis_str or "charge" in papeis_str:
        return "contadores"

    # 2. Avaliação de Palavras-Chave no Oracle
    pontos = Counter()
    for z_id, zinfo in DEFINICOES_ZONAS.items():
        for termo in zinfo["palavras"]:
            if termo in oracle:
                pontos[z_id] += 2

    if pontos:
        return pontos.most_common(1)[0][0]

    # 3. Fallback por Linha de Tipo
    if "artifact" in tl:
        return "artefatos"
    elif "creature" in tl:
        return "tokens"
    elif "instant" in tl or "sorcery" in tl:
        return "controle"
    elif "enchantment" in tl:
        return "compra"

    return "rampa"


def calcular_afinidade_entre_cartas(c1: dict, c2: dict, comandante_nome: str = None) -> float:
    """Calcula pontuação de sinergia entre duas cartas específicas."""
    # Terrenos básicos possuem afinidade padrão neutra
    if "Terreno" in c1.get("papeis", set()) and "Terreno" in c2.get("papeis", set()):
        return 0.1

    p1 = c1.get("perfil_mecanico", set())
    p2 = c2.get("perfil_mecanico", set())

    intersecao = p1.intersection(p2)
    score = len(intersecao) * 1.5

    # Conexões táticas motor-combustível (Ex: Fodder + Sac Outlet)
    papeis1 = c1.get("papeis", set())
    papeis2 = c2.get("papeis", set())

    e_fodder1 = any("Fodder" in p or "Token" in p for p in papeis1)
    e_fodder2 = any("Fodder" in p or "Token" in p for p in papeis2)
    e_outlet1 = any("Outlet" in p or "Sacrifício" in p for p in papeis1)
    e_outlet2 = any("Outlet" in p or "Sacrifício" in p for p in papeis2)
    e_payoff1 = any("Payoff" in p or "Aristocrats" in p or "Drenagem" in p for p in papeis1)
    e_payoff2 = any("Payoff" in p or "Aristocrats" in p or "Drenagem" in p for p in papeis2)

    if (e_fodder1 and e_outlet2) or (e_fodder2 and e_outlet1):
        score += 4.5
    if (e_outlet1 and e_payoff2) or (e_outlet2 and e_payoff1):
        score += 4.0
    if (e_fodder1 and e_payoff2) or (e_fodder2 and e_payoff1):
        score += 3.0

    # Se uma delas for o comandante
    if comandante_nome and (c1["nome"].lower() == comandante_nome.lower() or c2["nome"].lower() == comandante_nome.lower()):
        score *= 2.0

    return score


def analisar_tematica_e_grafo(cartas_processadas: list, comandante_nome: str = None, largura_canvas: int = 860, altura_canvas: int = 600) -> dict:
    """
    Executa a análise temática e constrói o Mapa de Sinergias baseado em ZONAS MECÂNICAS:
    - Identifica temas dominantes.
    - Cria caixas espaciais para cada Zona Mecânica ativa ao redor da Zona de Comando Central.
    - Posiciona as cartas organizadas dentro de suas respectivas zonas.
    - Traça conexões intra-zona e inter-zonas com forças diferenciadas.
    """
    total_cartas = len(cartas_processadas)
    if total_cartas == 0:
        return {}

    from analisador_deck import e_terreno_utilitario

    # 1. Atribui perfis mecânicos a todas as cartas
    for c in cartas_processadas:
        c["perfil_mecanico"] = extrair_perfil_mecanico(c)

    # 2. Contabilização Temática Geral
    contagem_temas = Counter()
    for c in cartas_processadas:
        for t in c["perfil_mecanico"]:
            for z_info in DEFINICOES_ZONAS.values():
                if z_info["nome"] == t:
                    contagem_temas[t] += c["quantidade"]

    temas_ordenados = contagem_temas.most_common()
    tema_principal = temas_ordenados[0][0] if temas_ordenados else "Estratégia Geral"
    sub_tematicas = temas_ordenados[1:6] if len(temas_ordenados) > 1 else []

    # 3. Filtro para o Grafo de Sinergias (Não-terrenos + Terrenos Utilitários)
    cartas_grafo = []
    for c in cartas_processadas:
        tl = c["dados"].get("type_line", "").lower()
        if "land" in tl:
            if e_terreno_utilitario(c["dados"]):
                cartas_grafo.append(c)
        else:
            cartas_grafo.append(c)

    if not cartas_grafo:
        cartas_grafo = cartas_processadas

    # 4. Atribuição de Zona Mecânica para cada carta do Grafo
    for c in cartas_grafo:
        c["zona_mecanica"] = atribuir_zona_mecanica(c, comandante_nome)

    # 5. Agrupamento por Zona
    cartas_por_zona = defaultdict(list)
    for c in cartas_grafo:
        cartas_por_zona[c["zona_mecanica"]].append(c)

    # 6. Seleção das Zonas Ativas (Limitadas para caberem confortavelmente no Canvas)
    zonas_ativas_ids = [z_id for z_id in DEFINICOES_ZONAS.keys() if z_id in cartas_por_zona and len(cartas_por_zona[z_id]) > 0]
    zonas_ativas_ids.sort(key=lambda zid: len(cartas_por_zona[zid]), reverse=True)

    # Mantém até 6 zonas ativas principais; redistribui menores na mais próxima
    zonas_principais_ids = set(zonas_ativas_ids[:6])
    for z_id in list(cartas_por_zona.keys()):
        if z_id != "comando" and z_id not in zonas_principais_ids:
            alvo = zonas_ativas_ids[0] if zonas_ativas_ids else "rampa"
            cartas_por_zona[alvo].extend(cartas_por_zona[z_id])
            for c in cartas_por_zona[z_id]:
                c["zona_mecanica"] = alvo
            del cartas_por_zona[z_id]

    # 7. Cálculo Geométrico dos Bounding Boxes das Zonas no Canvas
    w = max(largura_canvas, 800)
    h = max(altura_canvas, 560)
    cx, cy = w / 2, h / 2

    # Zona de Comando Central
    bbox_comando = [cx - 85, cy - 50, cx + 85, cy + 50]

    zonas_lista_render = []
    zonas_render_ids = [zid for zid in zonas_ativas_ids if zid in cartas_por_zona]
    num_zonas = len(zonas_render_ids)

    # Layout de Caixas das Zonas ao Redor do Centro
    bboxes_zonas = {}
    if num_zonas <= 4:
        # 4 Quadrantes
        bboxes_zonas[zonas_render_ids[0]] = [20, 20, cx - 95, cy - 25] if len(zonas_render_ids) > 0 else None
        bboxes_zonas[zonas_render_ids[1]] = [cx + 95, 20, w - 20, cy - 25] if len(zonas_render_ids) > 1 else None
        bboxes_zonas[zonas_render_ids[2]] = [20, cy + 25, cx - 95, h - 20] if len(zonas_render_ids) > 2 else None
        bboxes_zonas[zonas_render_ids[3]] = [cx + 95, cy + 25, w - 20, h - 20] if len(zonas_render_ids) > 3 else None
    else:
        # Layout de 5 ou 6 Zonas (Grade com Comando no Centro)
        bboxes_zonas[zonas_render_ids[0]] = [20, 20, cx - 95, cy - 12]
        bboxes_zonas[zonas_render_ids[1]] = [cx + 95, 20, w - 20, cy - 12]
        bboxes_zonas[zonas_render_ids[2]] = [20, cy + 12, cx - 95, h - 20]
        bboxes_zonas[zonas_render_ids[3]] = [cx + 95, cy + 12, w - 20, h - 20]
        if num_zonas > 4:
            bboxes_zonas[zonas_render_ids[4]] = [cx - 90, 16, cx + 90, cy - 65]
        if num_zonas > 5:
            bboxes_zonas[zonas_render_ids[5]] = [cx - 90, cy + 65, cx + 90, h - 16]

    # Registra a Zona de Comando
    total_cmd = len(cartas_por_zona.get("comando", []))
    zonas_lista_render.append({
        "id": "comando",
        "nome": "Comando & Motor Central",
        "icone": "👑",
        "cor": "#FFC041",
        "cor_borda": "#FFD54F",
        "cor_fundo": "#2E230A",
        "bbox": bbox_comando,
        "total_cartas": total_cmd
    })

    for zid in zonas_render_ids:
        zdef = DEFINICOES_ZONAS[zid]
        box = bboxes_zonas.get(zid, [20, 20, 200, 200])
        zonas_lista_render.append({
            "id": zid,
            "nome": zdef["nome"],
            "icone": zdef["icone"],
            "cor": zdef["cor"],
            "cor_borda": zdef["cor_borda"],
            "cor_fundo": zdef["cor_fundo"],
            "bbox": box,
            "total_cartas": len(cartas_por_zona[zid])
        })

    # 8. Matriz de Conexões e Core Score
    total_grafo = len(cartas_grafo)
    pontos_sinergia = defaultdict(float)
    conexoes = []

    for i in range(total_grafo):
        c1 = cartas_grafo[i]
        for j in range(i + 1, total_grafo):
            c2 = cartas_grafo[j]
            forca = calcular_afinidade_entre_cartas(c1, c2, comandante_nome)
            if forca > 2.0:
                pontos_sinergia[i] += forca
                pontos_sinergia[j] += forca
                is_interzona = c1.get("zona_mecanica") != c2.get("zona_mecanica")
                conexoes.append({
                    "idx1": i,
                    "idx2": j,
                    "forca": forca,
                    "is_interzona": is_interzona
                })

    max_ponto = max(pontos_sinergia.values()) if pontos_sinergia else 1.0

    # 9. Posicionamento das Cartas nos Nós (dentro de suas zonas)
    nos = []
    cartas_core = []
    cartas_suporte = []
    cartas_perifericas = []

    # Mapa de posições das cartas
    for idx, c in enumerate(cartas_grafo):
        score_bruto = pontos_sinergia[idx]
        core_pct = min(100.0, (score_bruto / max_ponto) * 100.0) if max_ponto > 0 else 50.0
        c["core_score"] = core_pct

        is_cmd = c.get("zona_mecanica") == "comando"

        if is_cmd:
            categoria = "Comandante"
            cor_no = "#FFC041"
            raio_no = 13
            x, y = cx, cy
        else:
            if core_pct >= 60.0:
                categoria = "Core"
                cartas_core.append(c)
                raio_no = 9
            elif core_pct >= 30.0:
                categoria = "Suporte"
                cartas_suporte.append(c)
                raio_no = 7
            else:
                categoria = "Periférica"
                cartas_perifericas.append(c)
                raio_no = 5

            zid = c.get("zona_mecanica", "rampa")
            zdef = DEFINICOES_ZONAS.get(zid, DEFINICOES_ZONAS["rampa"])
            cor_no = zdef["cor"]

            # Calcula posição dentro da caixa da zona
            box = bboxes_zonas.get(zid, [20, 20, 200, 200])
            bx0, by0, bx1, by1 = box
            lista_zona = cartas_por_zona[zid]
            idx_na_zona = lista_zona.index(c)
            k = max(1, len(lista_zona))

            cols = max(1, min(k, math.ceil(math.sqrt(k * 1.5))))
            rows = math.ceil(k / cols)

            dx = (bx1 - bx0 - 30) / (cols + 1)
            dy = (by1 - by0 - 45) / (rows + 1)

            c_col = idx_na_zona % cols
            c_row = idx_na_zona // cols

            # Jitter leve determinístico para constelação elegante
            jitter_x = math.sin(idx * 2.3) * 3
            jitter_y = math.cos(idx * 1.7) * 3

            x = (bx0 + 15) + (c_col + 1) * dx + jitter_x
            y = (by0 + 35) + (c_row + 1) * dy + jitter_y

        c["pos_x"] = x
        c["pos_y"] = y

        nos.append({
            "idx": idx,
            "nome": c["nome"],
            "quantidade": c["quantidade"],
            "cmc": c["cmc"],
            "core_score": core_pct,
            "categoria": categoria,
            "zona_id": c.get("zona_mecanica", "rampa"),
            "zona_nome": "Comando" if is_cmd else DEFINICOES_ZONAS.get(c.get("zona_mecanica", "rampa"), {}).get("nome", "Geral"),
            "cor": cor_no,
            "x": x,
            "y": y,
            "raio_no": raio_no,
            "image_uri": c["dados"].get("image_uri", "")
        })

    cartas_perifericas.sort(key=lambda x: x["core_score"])
    cartas_core.sort(key=lambda x: x["core_score"], reverse=True)

    # Ordena conexões dando prioridade para inter-zonas e conexões com o comandante
    def _peso_conexao(cx_item):
        i1, i2 = cx_item["idx1"], cx_item["idx2"]
        tem_cmd = (nos[i1]["categoria"] == "Comandante" or nos[i2]["categoria"] == "Comandante")
        return (2 if tem_cmd else 1) * cx_item["forca"]

    conexoes.sort(key=_peso_conexao, reverse=True)

    return {
        "tema_principal": tema_principal,
        "sub_tematicas": sub_tematicas,
        "contagem_temas": dict(contagem_temas),
        "zonas": zonas_lista_render,
        "nos": nos,
        "conexoes": conexoes[:280],  # Limite balanceado para fluidez
        "total_cartas_core": len(cartas_core),
        "total_cartas_suporte": len(cartas_suporte),
        "total_cartas_perifericas": len(cartas_perifericas),
        "top_core": cartas_core[:10],
        "top_perifericas": cartas_perifericas[:10]
    }

