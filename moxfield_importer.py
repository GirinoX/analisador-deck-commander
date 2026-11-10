#!/usr/bin/env python3
"""
Módulo de Importação de Decks do Moxfield
=========================================
Extrai listas de Commander diretamente da API v3 do Moxfield a partir de URLs:
Exemplos suportados:
- https://www.moxfield.com/decks/j-0aJlxuOUm9FnKRvJcfZw
- moxfield.com/decks/j-0aJlxuOUm9FnKRvJcfZw
- j-0aJlxuOUm9FnKRvJcfZw (ID direto)
"""

import re
import json
import urllib.request
import urllib.parse
from pathlib import Path

CABECALHOS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'application/json',
    'Accept-Language': 'en-US,en;q=0.9,pt-BR;q=0.8,pt;q=0.7'
}

def extrair_public_id(entrada: str) -> str:
    """Extrai o publicId de uma URL ou string informada pelo usuário."""
    s = entrada.strip()
    m = re.search(r"decks/([a-zA-Z0-9_\-]+)", s)
    if m:
        return m.group(1)
    # Se já for o ID puro (sem barras)
    if re.match(r"^[a-zA-Z0-9_\-]+$", s):
        return s
    return ""

def importar_deck_moxfield(link_ou_id: str, pasta_destino: Path = None) -> dict:
    """
    Busca o deck na API v3 do Moxfield e converte para estrutura padrão.
    Se pasta_destino for informada, salva um arquivo .txt formatado.
    """
    public_id = extrair_public_id(link_ou_id)
    if not public_id:
        raise ValueError(f"Não foi possível identificar o ID do Moxfield no link informado: '{link_ou_id}'")

    url_api = f"https://api2.moxfield.com/v3/decks/all/{public_id}"
    req = urllib.request.Request(url_api, headers=CABECALHOS)

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"Falha ao conectar com a API do Moxfield: {e}")

    nome_deck = dados.get("name", "Moxfield Deck").strip()
    boards = dados.get("boards", {})
    
    comandantes = []
    board_cmd = boards.get("commanders", {}).get("cards", {})
    for k, info_card in board_cmd.items():
        card_obj = info_card.get("card", {})
        nome_c = card_obj.get("name", k)
        qtd = int(info_card.get("quantity", 1))
        comandantes.append({"nome": nome_c, "quantidade": qtd})

    mainboard = []
    board_main = boards.get("mainboard", {}).get("cards", {})
    for k, info_card in board_main.items():
        card_obj = info_card.get("card", {})
        nome_c = card_obj.get("name", k)
        qtd = int(info_card.get("quantity", 1))
        mainboard.append({"nome": nome_c, "quantidade": qtd})

    # Gera conteúdo textual para salvar caso desejado
    linhas_txt = []
    if comandantes:
        linhas_txt.append("// Commander")
        for c in comandantes:
            linhas_txt.append(f"{c['quantidade']} {c['nome']}")
        linhas_txt.append("")

    linhas_txt.append("// Mainboard")
    for c in mainboard:
        linhas_txt.append(f"{c['quantidade']} {c['nome']}")

    conteudo_txt = "\n".join(linhas_txt)
    arquivo_salvo = None

    if pasta_destino:
        pasta_destino.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", nome_deck).lower().strip("_")
        nome_arquivo = f"{slug}_{public_id[:8]}.txt"
        caminho_arquivo = pasta_destino / nome_arquivo
        with open(caminho_arquivo, "w", encoding="utf-8") as f:
            f.write(conteudo_txt + "\n")
        arquivo_salvo = caminho_arquivo

    return {
        "public_id": public_id,
        "nome": nome_deck,
        "formato": dados.get("format", "commander"),
        "comandantes": comandantes,
        "mainboard": mainboard,
        "total_cartas": sum(c["quantidade"] for c in comandantes) + sum(c["quantidade"] for c in mainboard),
        "conteudo_txt": conteudo_txt,
        "arquivo_salvo": arquivo_salvo
    }

if __name__ == "__main__":
    teste_url = "https://www.moxfield.com/decks/j-0aJlxuOUm9FnKRvJcfZw"
    print("Testando importador do Moxfield...")
    try:
        res = importar_deck_moxfield(teste_url, Path("exemplos"))
        print(f"Sucesso! Deck: {res['nome']} ({res['total_cartas']} cartas)")
        print(f"Salvo em: {res['arquivo_salvo']}")
    except Exception as err:
        print("Erro:", err)

