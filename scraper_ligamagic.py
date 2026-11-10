#!/usr/bin/env python3
"""
Scraper de Preços da LigaMagic para Cartas de Magic: The Gathering
===================================================================
Extrai cotações em Reais (R$) diretamente da LigaMagic (Menor, Médio e Maior).
Funcionalidades:
- Suporte a consultas unitárias e listas completas de decks (100 cartas).
- Cache local inteligente em 'cache_precos_liga.json' (decks já cacheados rodam instantaneamente).
- Taxa de requisição segura (0.8s delay) com requests.Session e reaproveitamento de conexão.
- Tratamento cuidadoso de timeouts e retentativas para evitar bloqueios ou falsos negativos.
- Identificação precisa de valores normais vs foils/promos especiais.
- Exportação de relatório financeiro completo em 'decks analisados/cotacao_ligamagic_<nome>.txt'.
"""

import os
import sys
import re
import json
import time
import argparse
import urllib.parse
from pathlib import Path
from datetime import datetime

import requests

# Assegura saída em UTF-8 no terminal Windows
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

DIRETORIO_ATUAL = get_base_dir()
PASTA_EXEMPLOS = DIRETORIO_ATUAL / "exemplos"
PASTA_ANALISADOS = DIRETORIO_ATUAL / "decks analisados"
CACHE_FILE = DIRETORIO_ATUAL / "cache_precos_liga.json"

# Sessão HTTP global para reaproveitamento de conexões TCP/TLS
_SESSION = requests.Session()
_SESSION.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7'
})

# ==============================================================================
# 1. GERENCIAMENTO DE CACHE
# ==============================================================================

def carregar_cache() -> dict:
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def salvar_cache(cache: dict):
    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Aviso ao salvar cache: {e}")

# ==============================================================================
# 2. MOTOR DE EXTRAÇÃO DA LIGAMAGIC
# ==============================================================================

def buscar_preco_ligamagic(nome_carta: str, cache: dict = None, delay_segundos: float = 0.8) -> dict:
    """
    Busca as cotações de uma carta na LigaMagic (Menor, Médio e Maior em R$).
    Usa cache local e requests.Session para máxima performance e confiabilidade.
    """
    if cache is None:
        cache = carregar_cache()

    nome_chave = nome_carta.strip().lower()
    if nome_chave in cache:
        info_cache = dict(cache[nome_chave])
        # Só reaproveita do cache se realmente tiver dados válidos
        if info_cache.get("encontrado") and not info_cache.get("sem_estoque"):
            info_cache["do_cache"] = True
            return info_cache

    nomes_a_testar = [nome_carta.strip()]
    if " // " in nome_carta:
        nomes_a_testar.append(nome_carta.split(" // ")[0].strip())

    resultado = None
    erro_conexao = False

    for nome in nomes_a_testar:
        url = "https://www.ligamagic.com.br/?view=cards/card"
        params = {"card": nome}

        html = None
        for tentativa in range(2):
            try:
                resp = _SESSION.get(url, params=params, timeout=15)
                if resp.status_code == 200:
                    html = resp.text
                    break
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
                erro_conexao = True
                time.sleep(1.5)
            except Exception:
                break

        if not html:
            continue

        # 1. Estrutura Padrão Moderna: var cards_editions = [...]
        m_editions = re.search(r'var cards_editions\s*=\s*(\[.*?\]);', html)
        if m_editions:
            try:
                editions_data = json.loads(m_editions.group(1))
                parsed = _extrair_de_cards_editions(nome_carta, editions_data, resp.url)
                if parsed and parsed.get("encontrado") and not parsed.get("sem_estoque"):
                    resultado = parsed
                    break
                elif parsed and parsed.get("encontrado"):
                    resultado = parsed
            except Exception:
                pass

        # 2. Estrutura Clássica / Terrenos Básicos: var cardsjson = [...]
        m_cardsjson = re.search(r'var cardsjson\s*=\s*(\[.*?\]);', html)
        if m_cardsjson:
            try:
                cardsjson_data = json.loads(m_cardsjson.group(1))
                parsed = _extrair_de_cardsjson(nome_carta, cardsjson_data, resp.url)
                if parsed and parsed.get("encontrado") and not parsed.get("sem_estoque"):
                    resultado = parsed
                    break
                elif parsed and parsed.get("encontrado"):
                    resultado = parsed
            except Exception:
                pass

        if delay_segundos > 0:
            time.sleep(delay_segundos)

    if not resultado:
        resultado = {
            "nome": nome_carta,
            "encontrado": False,
            "sem_estoque": True,
            "menor": 0.0,
            "medio": 0.0,
            "menor_absoluto": 0.0,
            "maior": 0.0,
            "edicoes": 0,
            "url": f"https://www.ligamagic.com.br/?view=cards/card&card={urllib.parse.quote(nome_carta)}",
            "atualizado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        # NÃO salva no cache se foi erro transitório de conexão
        if not erro_conexao:
            cache[nome_chave] = resultado
            salvar_cache(cache)
    else:
        resultado["atualizado_em"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        resultado["do_cache"] = False
        cache[nome_chave] = resultado
        salvar_cache(cache)

    resultado["do_cache"] = False
    return resultado

def _extrair_de_cards_editions(nome_carta: str, editions: list, url: str) -> dict:
    all_menor = []
    all_medio = []
    all_maior = []
    normal_menor = []
    normal_medio = []

    for ed in editions:
        prices = ed.get('price')
        if not prices:
            continue

        price_items = []
        if isinstance(prices, list):
            price_items = [p for p in prices if isinstance(p, dict)]
        elif isinstance(prices, dict):
            # '0' representa versão normal não-foil na LigaMagic
            if '0' in prices and isinstance(prices['0'], dict):
                p0 = prices['0']
                try:
                    p = float(p0.get('p', 0))
                    m = float(p0.get('m', p))
                    if p > 0: normal_menor.append(p)
                    if m > 0: normal_medio.append(m)
                except (ValueError, TypeError):
                    pass
            price_items = [v for v in prices.values() if isinstance(v, dict)]

        for item in price_items:
            try:
                p = float(item.get('p', 0))
                m = float(item.get('m', 0))
                g = float(item.get('g', 0))
                if p > 0: all_menor.append(p)
                if m > 0: all_medio.append(m)
                if g > 0: all_maior.append(g)
            except (ValueError, TypeError):
                pass

    if not all_menor:
        return {
            "nome": nome_carta,
            "encontrado": True,
            "sem_estoque": True,
            "menor": 0.0,
            "medio": 0.0,
            "menor_absoluto": 0.0,
            "maior": 0.0,
            "edicoes": len(editions),
            "url": url
        }

    menor_abs = min(all_menor)
    medio_min = min(all_medio) if all_medio else menor_abs
    menor_norm = min(normal_menor) if normal_menor else menor_abs
    medio_norm = min(normal_medio) if normal_medio else medio_min
    maior_val = max(all_maior) if all_maior else medio_norm

    return {
        "nome": nome_carta,
        "encontrado": True,
        "sem_estoque": False,
        "menor": menor_norm,
        "medio": medio_norm,
        "menor_absoluto": menor_abs,
        "maior": maior_val,
        "edicoes": len(editions),
        "url": url
    }

def _extrair_de_cardsjson(nome_carta: str, cards_data: list, url: str) -> dict:
    all_menor = []
    all_medio = []
    all_maior = []

    for item in cards_data:
        try:
            p_a = float(item.get('p1a', item.get('precoMenor', 0)) or 0)
            p_b = float(item.get('p1b', item.get('precoMedio', 0)) or 0)
            p_c = float(item.get('p1c', item.get('precoMaior', 0)) or 0)
            if p_a > 0: all_menor.append(p_a)
            if p_b > 0: all_medio.append(p_b)
            if p_c > 0: all_maior.append(p_c)
        except (ValueError, TypeError):
            pass

    if not all_menor:
        return {
            "nome": nome_carta,
            "encontrado": True,
            "sem_estoque": True,
            "menor": 0.0,
            "medio": 0.0,
            "menor_absoluto": 0.0,
            "maior": 0.0,
            "edicoes": len(cards_data),
            "url": url
        }

    menor_val = min(all_menor)
    medio_val = min(all_medio) if all_medio else menor_val
    maior_val = max(all_maior) if all_maior else menor_val

    return {
        "nome": nome_carta,
        "encontrado": True,
        "sem_estoque": False,
        "menor": menor_val,
        "medio": medio_val,
        "menor_absoluto": menor_val,
        "maior": maior_val,
        "edicoes": len(cards_data),
        "url": url
    }

# ==============================================================================
# 3. PROCESSAMENTO DE ARQUIVOS E DECKS COMPLETOS
# ==============================================================================

def extrair_cartas_do_arquivo(caminho_arquivo: Path) -> list:
    cartas = []
    with open(caminho_arquivo, "r", encoding="utf-8", errors="ignore") as f:
        linhas = f.readlines()

    for linha in linhas:
        l = linha.strip()
        if not l or l.startswith("//") or l.startswith("#"):
            continue
        m = re.match(r"^(\d+)[xX]?\s+(.+)$", l)
        if m:
            qtd = int(m.group(1))
            nome = m.group(2).strip()
            nome = re.sub(r"\s+\([A-Za-z0-9_]+\).*$", "", nome).strip()
            cartas.append((qtd, nome))
        else:
            cartas.append((1, l))
    return cartas

def cotar_deck_completo(caminho_arquivo: Path, delay_segundos: float = 0.8) -> dict:
    cartas = extrair_cartas_do_arquivo(caminho_arquivo)
    cache = carregar_cache()

    print(f"\n Cotando deck: {caminho_arquivo.name}")
    print(f" Total de entradas: {len(cartas)} cartas")
    print("=" * 75)

    cotacoes = []
    total_menor = 0.0
    total_medio = 0.0
    total_maior = 0.0
    sem_cotacao = []

    for idx, (qtd, nome) in enumerate(cartas, 1):
        info = buscar_preco_ligamagic(nome, cache, delay_segundos)
        status_origem = " [cache]" if info.get("do_cache") else " [web]"

        if info.get("encontrado") and not info.get("sem_estoque"):
            menor_unit = info.get("menor", 0.0)
            medio_unit = info.get("medio", 0.0)
            maior_unit = info.get("maior", 0.0)

            sub_menor = menor_unit * qtd
            sub_medio = medio_unit * qtd
            sub_maior = maior_unit * qtd

            total_menor += sub_menor
            total_medio += sub_medio
            total_maior += sub_maior

            cotacoes.append({
                "quantidade": qtd,
                "nome": nome,
                "menor_unit": menor_unit,
                "medio_unit": medio_unit,
                "sub_menor": sub_menor,
                "sub_medio": sub_medio,
                "edicoes": info.get("edicoes", 0),
                "url": info.get("url", "")
            })
            print(f"[{idx:03d}/{len(cartas):03d}] {qtd}x {nome:<38} | Menor: R$ {menor_unit:>7.2f} | Médio: R$ {medio_unit:>7.2f}{status_origem}")
        else:
            sem_cotacao.append((qtd, nome))
            print(f"[{idx:03d}/{len(cartas):03d}] {qtd}x {nome:<38} | Sem estoque / Não localizado{status_origem}")

    cotacoes.sort(key=lambda x: x["medio_unit"], reverse=True)

    relatorio = {
        "deck_arquivo": caminho_arquivo.name,
        "data_cotacao": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "total_cartas_avaliadas": sum(q for q, _ in cartas),
        "total_menor_brl": total_menor,
        "total_medio_brl": total_medio,
        "total_maior_brl": total_maior,
        "cotacoes": cotacoes,
        "sem_cotacao": sem_cotacao
    }

    salvar_relatorio_orcamento(relatorio)
    return relatorio

def salvar_relatorio_orcamento(relatorio: dict):
    PASTA_ANALISADOS.mkdir(parents=True, exist_ok=True)
    nome_base = Path(relatorio["deck_arquivo"]).stem
    arquivo_saida = PASTA_ANALISADOS / f"cotacao_ligamagic_{nome_base}.txt"

    linhas = []
    linhas.append("=" * 80)
    linhas.append(f"RELATÓRIO FINANCEIRO LIGAMAGIC: {relatorio['deck_arquivo']}")
    linhas.append(f"Data da Cotação: {relatorio['data_cotacao']}")
    linhas.append("=" * 80)
    linhas.append(f"TOTAL MÍNIMO ESTIMADO (Menores preços de mercado): R$ {relatorio['total_menor_brl']:>10.2f}")
    linhas.append(f"TOTAL MÉDIO DE MERCADO                           : R$ {relatorio['total_medio_brl']:>10.2f}")
    linhas.append(f"Total de cartas cotadas                          : {len(relatorio['cotacoes'])}")
    if relatorio["sem_cotacao"]:
        linhas.append(f"Cartas sem estoque ou não localizadas            : {len(relatorio['sem_cotacao'])}")
    linhas.append("-" * 80)
    linhas.append("\nTOP 15 CARTAS MAIS CARAS DO DECK (PREÇO MÉDIO):")
    linhas.append("-" * 80)
    linhas.append(f"{'Qtd':<4} {'Carta':<42} {'Menor (R$)':>12} {'Médio (R$)':>12} {'Subtotal (R$)':>14}")
    linhas.append("-" * 80)

    for item in relatorio["cotacoes"][:15]:
        linhas.append(
            f"{item['quantidade']:<4} {item['nome']:<42} "
            f"R$ {item['menor_unit']:>9.2f} "
            f"R$ {item['medio_unit']:>9.2f} "
            f"R$ {item['sub_medio']:>11.2f}"
        )

    linhas.append("\n" + "-" * 80)
    linhas.append("TODAS AS CARTAS COTADAS (ORDENADAS POR VALOR MÉDIO):")
    linhas.append("-" * 80)
    for item in relatorio["cotacoes"]:
        linhas.append(
            f"{item['quantidade']:<4} {item['nome']:<42} "
            f"R$ {item['menor_unit']:>9.2f} "
            f"R$ {item['medio_unit']:>9.2f} "
            f"R$ {item['sub_medio']:>11.2f}"
        )

    if relatorio["sem_cotacao"]:
        linhas.append("\n" + "-" * 80)
        linhas.append("CARTAS NÃO LOCALIZADAS OU SEM ESTOQUE ATUAL:")
        linhas.append("-" * 80)
        for qtd, nome in relatorio["sem_cotacao"]:
            linhas.append(f"{qtd}x {nome}")

    linhas.append("\n" + "=" * 80)
    linhas.append("Valores coletados da LigaMagic (ligamagic.com.br). Sujeitos à alteração de mercado.")

    with open(arquivo_saida, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas))

    print(f"\n Relatório financeiro salvo com sucesso em:")
    print(f"    {arquivo_saida}")

# ==============================================================================
# 4. INTERFACE INTERATIVA E CLI
# ==============================================================================

def listar_decks_exemplos() -> list:
    if not PASTA_EXEMPLOS.exists():
        return []
    return sorted(list(PASTA_EXEMPLOS.glob("*.txt")))

def menu_interativo():
    print("=" * 70)
    print(" COTAÇÃO DE CARTAS E DECKS NA LIGAMAGIC (ligamagic.com.br)")
    print("=" * 70)
    print("1. Cotar um deck completo da pasta 'exemplos'")
    print("2. Consultar preço de uma carta avulsa")
    print("3. Limpar cache de preços")
    print("0. Sair")
    print("-" * 70)

    opcao = input("Escolha uma opção: ").strip()

    if opcao == "1":
        decks = listar_decks_exemplos()
        if not decks:
            print("\nNenhum arquivo de deck .txt encontrado na pasta 'exemplos'.")
            return

        print("\nDecks disponíveis na pasta exemplos:")
        for idx, d in enumerate(decks, 1):
            print(f" [{idx}] {d.name}")

        escolha = input(f"\nDigite o número do deck a cotar (1 a {len(decks)}): ").strip()
        try:
            num = int(escolha)
            if 1 <= num <= len(decks):
                deck_selecionado = decks[num - 1]
                rel = cotar_deck_completo(deck_selecionado)
                print("\n" + "=" * 70)
                print(f" RESUMO FINANCEIRO FINAL:")
                print(f" - Custo Mínimo (comprando as versões mais baratas): R$ {rel['total_menor_brl']:.2f}")
                print(f" - Custo Médio de Mercado                         : R$ {rel['total_medio_brl']:.2f}")
                print("=" * 70)
            else:
                print("Número inválido.")
        except ValueError:
            print("Entrada inválida.")

    elif opcao == "2":
        nome_carta = input("\nDigite o nome da carta (em inglês ou português): ").strip()
        if nome_carta:
            info = buscar_preco_ligamagic(nome_carta)
            if info.get("encontrado") and not info.get("sem_estoque"):
                print("\n" + "=" * 60)
                print(f" Carta: {info['nome']}")
                print(f" Menor Preço (Normal) : R$ {info['menor']:.2f}")
                print(f" Preço Médio (Normal) : R$ {info['medio']:.2f}")
                print(f" Menor Absoluto       : R$ {info['menor_absoluto']:.2f}")
                print(f" Maior Preço          : R$ {info['maior']:.2f}")
                print(f" Edições Registradas  : {info['edicoes']}")
                print(f" Link                 : {info['url']}")
                print("=" * 60)
            else:
                print(f"\nCarta '{nome_carta}' não encontrada ou sem estoque nas lojas.")

    elif opcao == "3":
        if CACHE_FILE.exists():
            CACHE_FILE.unlink()
            print("\nCache 'cache_precos_liga.json' apagado com sucesso.")
        else:
            print("\nO arquivo de cache já está vazio.")

    elif opcao == "0":
        print("Até logo!")
    else:
        print("Opção inválida.")

def main():
    parser = argparse.ArgumentParser(description="Scraper de Preços LigaMagic para Decks e Cartas de MTG")
    parser.add_argument("--deck", type=str, help="Caminho para o arquivo .txt do deck")
    parser.add_argument("--carta", type=str, help="Nome da carta a consultar individualmente")
    args = parser.parse_args()

    if args.deck:
        caminho = Path(args.deck)
        if not caminho.exists() and (PASTA_EXEMPLOS / args.deck).exists():
            caminho = PASTA_EXEMPLOS / args.deck
        if caminho.exists():
            cotar_deck_completo(caminho)
        else:
            print(f"Arquivo de deck não encontrado: {args.deck}")
    elif args.carta:
        info = buscar_preco_ligamagic(args.carta)
        if info.get("encontrado") and not info.get("sem_estoque"):
            print(f"{info['nome']} -> Menor: R$ {info['menor']:.2f} | Médio: R$ {info['medio']:.2f} | Maior: R$ {info['maior']:.2f}")
            print(f"Link: {info['url']}")
        else:
            print(f"Carta '{args.carta}' não encontrada ou sem estoque.")
    else:
        menu_interativo()

if __name__ == "__main__":
    main()
