#!/usr/bin/env python3
"""
Gerenciador de Imagens das Cartas do Scryfall com Cache Local
=============================================================
Baixa e armazena em cache imagens das cartas de Magic para exibição em Tkinter:
- Armazena em 'cache_imagens/' para nunca baixar duas vezes a mesma carta.
- Redimensiona com Pillow (PIL) com alta qualidade (LANCZOS).
- Suporte a download em background thread para interface nunca engasgar.
"""

import os
import sys
import re
import urllib.request
import threading
from pathlib import Path
from PIL import Image, ImageTk

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

PASTA_CACHE_IMAGENS = get_base_dir() / "cache_imagens"
PASTA_CACHE_IMAGENS.mkdir(parents=True, exist_ok=True)

# Cache em memória para objetos PhotoImage
_CACHE_MEMORIA = {}
_BAIXANDO_AGORA = set()

def sanitizar_nome_arquivo(nome: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", nome).lower().strip("_")
    return f"{slug}.jpg"

def obter_imagem_carta_tk(nome_carta: str, image_url: str, tamanho: tuple = (210, 293), callback_quando_pronto=None):
    """
    Retorna ImageTk.PhotoImage da carta.
    Se já estiver em cache, retorna imediatamente.
    Se precisar baixar, inicia thread de download e avisa via callback_quando_pronto.
    """
    chave_cache = (nome_carta.lower(), tamanho)
    if chave_cache in _CACHE_MEMORIA:
        return _CACHE_MEMORIA[chave_cache]

    arquivo_local = PASTA_CACHE_IMAGENS / sanitizar_nome_arquivo(nome_carta)

    if arquivo_local.exists() and arquivo_local.stat().st_size > 1000:
        try:
            im = Image.open(arquivo_local)
            im_resized = im.resize(tamanho, Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(im_resized)
            _CACHE_MEMORIA[chave_cache] = photo
            return photo
        except Exception:
            pass

    # Se não temos a imagem e não temos URL, retorna imagem padrão (placeholder)
    if not image_url:
        return _criar_placeholder(tamanho)

    # Inicia download em background
    if nome_carta not in _BAIXANDO_AGORA:
        _BAIXANDO_AGORA.add(nome_carta)

        def _download_task():
            try:
                headers = {'User-Agent': 'CommanderAnalyzer/2.0'}
                req = urllib.request.Request(image_url, headers=headers)
                with urllib.request.urlopen(req, timeout=12) as resp:
                    conteudo = resp.read()
                with open(arquivo_local, "wb") as f:
                    f.write(conteudo)

                # Carrega no cache
                im = Image.open(arquivo_local)
                im_resized = im.resize(tamanho, Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(im_resized)
                _CACHE_MEMORIA[chave_cache] = photo

                if callback_quando_pronto:
                    callback_quando_pronto(photo)
            except Exception:
                pass
            finally:
                _BAIXANDO_AGORA.discard(nome_carta)

        threading.Thread(target=_download_task, daemon=True).start()

    return _criar_placeholder(tamanho)


def _criar_placeholder(tamanho: tuple):
    im = Image.new("RGB", tamanho, color="#2B1D42")
    photo = ImageTk.PhotoImage(im)
    return photo

