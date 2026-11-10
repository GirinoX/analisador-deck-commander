#!/usr/bin/env python3
"""
Commander Deck Analyzer & LigaMagic Pricer • Edição Neo-Brutalist 2.0
=====================================================================
Interface Gráfica Completa, Visual e Interativa:
1. Header Roxo (#563D80) com tipografia Rockwell Condensed apenas em títulos grandes.
2. Elementos secundários, botões e labels em Bahnschrift SemiBold / SemiLight.
3. Importação direta por Link do Moxfield (API v3).
4. Visualização Gráfica do Deck (não terminal) com Imagens Oficiais do Scryfall.
5. Análise de IA Fragmentada com botões modulares e painéis dedicados.
6. Editor de Deck com Histórico de Mudanças, Comparativo de Evolução e Salvar/Abrir Projetos.
7. Mapa de Calor Interativo de Sinergias (Grafo de Afinidade Core vs Periferia) e Análise Temática.
8. Cotação em Reais (R$) na LigaMagic com badges coloridos.
9. Orquestrador Multi-IA com cascata de contingência e fallback de tokens.
"""

import os
import sys
import json
import time
import re
import math
import threading
import webbrowser
from pathlib import Path
from tkinter import (
    Tk, StringVar, BooleanVar, messagebox, filedialog,
    Frame, Label, Button, Entry, Checkbutton, Canvas, Text, Toplevel
)
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from PIL import Image, ImageTk

# ==============================================================================
# RESOLUÇÃO DE DIRETÓRIOS E MÓDULOS
# ==============================================================================

def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR = get_base_dir()
PASTA_EXEMPLOS = BASE_DIR / "exemplos"
PASTA_ANALISADOS = BASE_DIR / "decks analisados"
PASTA_PROJETOS = BASE_DIR / "projetos_analise"
CONFIG_IA_FILE = BASE_DIR / "config_ia.json"
CACHE_CARTAS = BASE_DIR / "cache_cartas.json"
CACHE_LIGA = BASE_DIR / "cache_precos_liga.json"

PASTA_EXEMPLOS.mkdir(parents=True, exist_ok=True)
PASTA_ANALISADOS.mkdir(parents=True, exist_ok=True)
PASTA_PROJETOS.mkdir(parents=True, exist_ok=True)

# Módulos do Sistema
import analisador_deck
import scraper_ligamagic
import gerenciador_ia
import moxfield_importer
import analisador_tematico
import gerenciador_imagens


# ==============================================================================
# PALETA DE CORES E TIPOGRAFIA
# ==============================================================================

PALETA = {
    "roxo": "#563D80",          # Roxo institucional principal
    "roxo_escuro": "#382358",   # Roxo sombra / hover
    "amarelo": "#FFC041",       # Amarelo mostarda vibrante
    "amarelo_hover": "#E5A82E", # Amarelo ativo
    "preto": "#000000",         # Preto puro
    "branco": "#FFFFFF",        # Branco puro
    "fundo": "#F4F3F7",         # Cinza editorial suave
    "cinza_borda": "#D5D3DC",   # Cinza separador
    "cinza_texto": "#555260",   # Texto secundário
    "card_escuro": "#1C142B",   # Card escuro para código
    "verde": "#2E7D32",         # Verde de aprovação
    "vermelho": "#C62828",      # Vermelho de corte
    "laranja": "#E65100",       # Laranja de destaque tático
}

# Tipografia: Rockwell Condensed apenas em títulos grandes!
FONTE_TITULO_CAPA = ("Rockwell Condensed", 24, "bold")
FONTE_TITULO_MEDIO = ("Rockwell Condensed", 18, "bold")

# Bahnschrift em todos os outros elementos da interface
FONTE_SECAO = ("Bahnschrift SemiBold", 12)
FONTE_BOTAO = ("Bahnschrift SemiBold", 10)
FONTE_BOTAO_GRANDE = ("Bahnschrift SemiBold", 11, "bold")
FONTE_DESTAQUE = ("Bahnschrift SemiBold", 10)
FONTE_CORRIDO = ("Bahnschrift", 10)
FONTE_CORRIDO_LIGHT = ("Bahnschrift SemiLight", 9)
FONTE_CORRIDO_BOLD = ("Bahnschrift SemiBold", 9)
FONTE_CODIGO = ("Consolas", 10)


def criar_card_sombra(parent, bg_color=PALETA["branco"], shadow_color=PALETA["preto"], offset_x=4, offset_y=4, border_width=2):
    """Gera um frame no estilo Neo-Brutalist com sombra sólida projetada."""
    container = Frame(parent, bg=shadow_color, bd=0)
    inner = Frame(container, bg=bg_color, bd=border_width, relief="solid", highlightthickness=0)
    inner.pack(padx=(0, offset_x), pady=(0, offset_y), fill="both", expand=True)
    return container, inner


class TooltipFotoCarta:
    """
    Tooltip flutuante ultra-rápido que exibe a foto oficial do Scryfall com moldura Neo-Brutalist
    ao passar o cursor do mouse sobre o nome de qualquer carta.
    """
    def __init__(self, root: Tk):
        self.root = root
        self.janela = None
        self.lbl_nome = None
        self.lbl_img = None
        self.carta_atual = None
        self.foto_tk = None

    def mostrar(self, event, nome_carta: str, image_url: str = ""):
        if not nome_carta or not nome_carta.strip():
            return

        nome_limpo = nome_carta.strip()

        if self.janela and self.janela.winfo_exists() and self.carta_atual == nome_limpo:
            self.mover(event)
            return

        self.carta_atual = nome_limpo

        if not self.janela or not self.janela.winfo_exists():
            self.janela = Toplevel(self.root)
            self.janela.wm_overrideredirect(True)
            self.janela.attributes("-topmost", True)
            self.janela.configure(bg="#000000")

            inner = Frame(self.janela, bg="#1C142B", bd=2, relief="solid")
            inner.pack(padx=2, pady=2, fill="both", expand=True)

            self.lbl_nome = Label(
                inner, text="", font=("Bahnschrift SemiBold", 9, "bold"),
                fg="#FFC041", bg="#1C142B"
            )
            self.lbl_nome.pack(padx=6, pady=(4, 2))

            self.lbl_img = Label(inner, bg="#110C1B")
            self.lbl_img.pack(padx=6, pady=(0, 6))

        self.lbl_nome.config(text=nome_limpo.upper()[:28])

        def _quando_baixar(foto):
            if self.janela and self.janela.winfo_exists() and self.carta_atual == nome_limpo:
                self.foto_tk = foto
                self.lbl_img.config(image=foto)

        tamanho_preview = (180, 251)
        self.foto_tk = gerenciador_imagens.obter_imagem_carta_tk(
            nome_limpo,
            image_url,
            tamanho=tamanho_preview,
            callback_quando_pronto=_quando_baixar
        )
        self.lbl_img.config(image=self.foto_tk)

        self.janela.deiconify()
        self.mover(event)

    def mover(self, event):
        if not self.janela or not self.janela.winfo_exists():
            return
        x = event.x_root + 18
        y = event.y_root - 120

        tela_w = self.root.winfo_screenwidth()
        tela_h = self.root.winfo_screenheight()

        if x + 205 > tela_w:
            x = event.x_root - 215
        if y + 295 > tela_h:
            y = max(10, tela_h - 305)
        if y < 10:
            y = 10

        self.janela.geometry(f"+{x}+{y}")

    def esconder(self):
        if self.janela and self.janela.winfo_exists():
            self.janela.withdraw()
            self.carta_atual = None


class AppCommanderGUI:
    def __init__(self, root: Tk):
        self.root = root
        self.root.title("Commander Deck Analyzer • Identidade Visual & Multi-IA")
        self.root.geometry("1240x870")
        self.root.minsize(1050, 720)
        self.root.configure(bg=PALETA["fundo"])

        # Estado Principal
        self.caminho_deck_atual = None
        self.resultado_analise = None
        self.dados_tematicos = None
        self.em_execucao = False
        self.aba_ativa = 1
        self.todas_cartas_tree = []
        self.estrategia_ia_detalhada = None

        # Tooltip Global com Foto Oficial
        self.tooltip_foto = TooltipFotoCarta(self.root)

        # Variáveis Reativas
        self.caminho_deck_var = StringVar()
        self.moxfield_url_var = StringVar()
        self.comandante_override_var = StringVar()
        self.chk_precos_var = BooleanVar(value=True)
        self.status_var = StringVar(value="SISTEMA PRONTO PARA ANÁLISE")
        self.busca_carta_var = StringVar()
        self.ent_nova_carta_var = StringVar()
        self.ent_nova_qtd_var = StringVar(value="1")
        self.filtro_funcao_var = StringVar(value="TODAS AS FUNÇÕES")
        self.url_carta_atual = None
        self.carta_selecionada_nome = None

        # Histórico de Mudanças do Deck
        self.historico_versoes = []
        self.versao_anterior_metricas = None

        # Variáveis Multi-IA
        self.cfg_ia = gerenciador_ia.carregar_config_ia()
        self.gemini_keys_var = StringVar(value=",".join(self.cfg_ia.get("gemini_api_keys", [])))
        self.groq_key_var = StringVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("groq", {}).get("api_key", ""))
        self.groq_ativo_var = BooleanVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("groq", {}).get("ativo", False))
        self.openrouter_key_var = StringVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("openrouter", {}).get("api_key", ""))
        self.openrouter_ativo_var = BooleanVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("openrouter", {}).get("ativo", False))
        self.deepseek_key_var = StringVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("deepseek", {}).get("api_key", ""))
        self.deepseek_ativo_var = BooleanVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("deepseek", {}).get("ativo", False))
        self.openai_key_var = StringVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("openai", {}).get("api_key", ""))
        self.openai_ativo_var = BooleanVar(value=self.cfg_ia.get("provedores_secundarios", {}).get("openai", {}).get("ativo", False))

        self.construir_interface_principal()
        self.atualizar_lista_exemplos()
        self.trocar_aba(1)

    # ==========================================================================
    # 1. CABEÇALHO ROXO INSTITUCIONAL & NAVEGAÇÃO
    # ==========================================================================
    def construir_interface_principal(self):
        # Header Roxo (#563D80) sobre fundo Branco
        header_container = Frame(self.root, bg=PALETA["branco"], height=88)
        header_container.pack(fill="x", side="top", padx=0, pady=0)

        header = Frame(header_container, bg=PALETA["roxo"], bd=0)
        header.pack(fill="both", expand=True, padx=0, pady=(0, 2))

        # Lado Esquerdo: Título Rockwell e Subtítulo Bahnschrift
        lado_esq = Frame(header, bg=PALETA["roxo"])
        lado_esq.pack(side="left", fill="both", expand=True, padx=24, pady=12)

        lbl_logo = Label(
            lado_esq, text="COMMANDER DECK ANALYZER",
            font=FONTE_TITULO_CAPA, fg=PALETA["branco"], bg=PALETA["roxo"]
        )
        lbl_logo.pack(anchor="w")

        linha_sub = Frame(lado_esq, bg=PALETA["roxo"])
        linha_sub.pack(anchor="w", pady=(2, 0))

        # Badge Amarelo
        Label(
            linha_sub, text=" EDIÇÃO 2.0 ", font=("Bahnschrift SemiBold", 8),
            bg=PALETA["amarelo"], fg=PALETA["preto"], bd=1, relief="solid"
        ).pack(side="left", padx=(0, 8))

        Label(
            linha_sub,
            text="ANÁLISE ESTRATÉGICA • INFOGRÁFICOS • MAPA DE SINERGIAS • LIGAMAGIC • CENTRAL MULTI-IA",
            font=("Bahnschrift SemiBold", 9), fg=PALETA["amarelo"], bg=PALETA["roxo"]
        ).pack(side="left")

        # Lado Direito: Status Multi-IA em Badge Neo-Brutalist
        lado_dir = Frame(header, bg=PALETA["roxo"], width=300)
        lado_dir.pack(side="right", fill="y", padx=16, pady=10)

        s_badge, c_badge = criar_card_sombra(
            lado_dir, bg_color=PALETA["branco"], shadow_color=PALETA["amarelo"],
            offset_x=3, offset_y=3, border_width=1
        )
        s_badge.pack(side="right")

        Label(c_badge, text="ORQUESTRADOR MULTI-IA", font=("Bahnschrift SemiBold", 10),
              fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=10, pady=(4, 0))

        Label(c_badge, text="Gemini • Groq • OpenRouter • DeepSeek", font=FONTE_CORRIDO_LIGHT,
              fg=PALETA["preto"], bg=PALETA["branco"]).pack(anchor="w", padx=10, pady=(0, 4))

        # Barra de Navegação de Abas (Fundo Branco Institucional)
        nav = Frame(self.root, bg=PALETA["branco"], height=44)
        nav.pack(fill="x", side="top", padx=0, pady=(0, 4))

        self.btn_aba1 = Button(
            nav, text="  🃏  1. DECKLIST & PILOTAGEM  ", font=FONTE_BOTAO,
            bg=PALETA["amarelo"], fg=PALETA["preto"], relief="solid", bd=2, cursor="hand2", padx=10, pady=5,
            command=lambda: self.trocar_aba(1)
        )
        self.btn_aba1.pack(side="left", padx=(10, 3), pady=4)

        self.btn_aba2 = Button(
            nav, text="  🧠  2. ESTRATÉGIA DETALHADA & IA  ", font=FONTE_BOTAO,
            bg=PALETA["roxo"], fg=PALETA["branco"], relief="solid", bd=1, cursor="hand2", padx=10, pady=5,
            command=lambda: self.trocar_aba(2)
        )
        self.btn_aba2.pack(side="left", padx=3, pady=4)

        self.btn_aba3 = Button(
            nav, text="  🕸️  3. MAPA DE SINERGIAS  ", font=FONTE_BOTAO,
            bg=PALETA["roxo"], fg=PALETA["branco"], relief="solid", bd=1, cursor="hand2", padx=10, pady=5,
            command=lambda: self.trocar_aba(3)
        )
        self.btn_aba3.pack(side="left", padx=3, pady=4)

        self.btn_aba4 = Button(
            nav, text="  📊  4. INFOGRÁFICOS & MANA  ", font=FONTE_BOTAO,
            bg=PALETA["roxo"], fg=PALETA["branco"], relief="solid", bd=1, cursor="hand2", padx=10, pady=5,
            command=lambda: self.trocar_aba(4)
        )
        self.btn_aba4.pack(side="left", padx=3, pady=4)

        self.btn_aba5 = Button(
            nav, text="  💰  5. COTAÇÃO LIGAMAGIC  ", font=FONTE_BOTAO,
            bg=PALETA["roxo"], fg=PALETA["branco"], relief="solid", bd=1, cursor="hand2", padx=10, pady=5,
            command=lambda: self.trocar_aba(5)
        )
        self.btn_aba5.pack(side="left", padx=3, pady=4)

        self.btn_aba6 = Button(
            nav, text="  📝  6. EDITOR & HISTÓRICO  ", font=FONTE_BOTAO,
            bg=PALETA["roxo"], fg=PALETA["branco"], relief="solid", bd=1, cursor="hand2", padx=10, pady=5,
            command=lambda: self.trocar_aba(6)
        )
        self.btn_aba6.pack(side="left", padx=3, pady=4)

        self.btn_aba7 = Button(
            nav, text="  ⚙️  7. CENTRAL MULTI-IA  ", font=FONTE_BOTAO,
            bg=PALETA["roxo"], fg=PALETA["branco"], relief="solid", bd=1, cursor="hand2", padx=10, pady=5,
            command=lambda: self.trocar_aba(7)
        )
        self.btn_aba7.pack(side="left", padx=3, pady=4)

        # Conteúdo das Abas
        self.container_conteudo = Frame(self.root, bg=PALETA["fundo"])
        self.container_conteudo.pack(fill="both", expand=True, padx=14, pady=8)

        self.frame_aba1 = Frame(self.container_conteudo, bg=PALETA["fundo"])
        self.frame_aba2 = Frame(self.container_conteudo, bg=PALETA["fundo"])
        self.frame_aba3 = Frame(self.container_conteudo, bg=PALETA["fundo"])
        self.frame_aba4 = Frame(self.container_conteudo, bg=PALETA["fundo"])
        self.frame_aba5 = Frame(self.container_conteudo, bg=PALETA["fundo"])
        self.frame_aba6 = Frame(self.container_conteudo, bg=PALETA["fundo"])
        self.frame_aba7 = Frame(self.container_conteudo, bg=PALETA["fundo"])

        self.construir_aba1_deck_e_analise()
        self.construir_aba2_estrategia_detalhada_ia()
        self.construir_aba3_mapa_calor()
        self.construir_aba4_infograficos()
        self.construir_aba5_ligamagic()
        self.construir_aba6_editor_historico()
        self.construir_aba7_multi_ia()

    def trocar_aba(self, numero: int):
        self.aba_ativa = numero
        for f in [self.frame_aba1, self.frame_aba2, self.frame_aba3, self.frame_aba4, self.frame_aba5, self.frame_aba6, self.frame_aba7]:
            f.pack_forget()

        botoes = [
            (self.btn_aba1, 1), (self.btn_aba2, 2), (self.btn_aba3, 3),
            (self.btn_aba4, 4), (self.btn_aba5, 5), (self.btn_aba6, 6), (self.btn_aba7, 7)
        ]
        for btn, n in botoes:
            if n == numero:
                btn.config(bg=PALETA["amarelo"], fg=PALETA["preto"], font=("Bahnschrift SemiBold", 10, "bold"), bd=2)
            else:
                btn.config(bg=PALETA["roxo"], fg=PALETA["branco"], font=("Bahnschrift SemiBold", 10), bd=1)

        frames = {
            1: self.frame_aba1, 2: self.frame_aba2, 3: self.frame_aba3,
            4: self.frame_aba4, 5: self.frame_aba5, 6: self.frame_aba6, 7: self.frame_aba7
        }
        frames[numero].pack(fill="both", expand=True)

    # ==========================================================================
    # ABA 1: DECKLIST VISUAL, IMAGENS SCRYFALL & IA FRAGMENTADA
    # ==========================================================================
    def construir_aba1_deck_e_analise(self):
        # 1. Barra de Ingestão de Deck (Moxfield Link + Arquivo Local)
        s_ingest, c_ingest = criar_card_sombra(
            self.frame_aba1, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_ingest.pack(fill="x", padx=4, pady=(2, 6))

        # Linha Moxfield Link
        l_mox = Frame(c_ingest, bg=PALETA["branco"])
        l_mox.pack(fill="x", padx=12, pady=(8, 4))

        Label(l_mox, text="LINK MOXFIELD:", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left", padx=(0, 6))
        ent_mox = Entry(l_mox, textvariable=self.moxfield_url_var, font=FONTE_DESTAQUE,
                        bg=PALETA["fundo"], fg=PALETA["preto"], bd=2, relief="solid", width=45)
        ent_mox.pack(side="left", padx=4)

        Button(
            l_mox, text="⚡ IMPORTAR DO MOXFIELD", font=FONTE_BOTAO,
            bg=PALETA["amarelo"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2",
            padx=10, pady=2, command=self.importar_moxfield_thread
        ).pack(side="left", padx=6)

        Label(l_mox, text="OU SELECIONAR ARQUIVO:", font=FONTE_CORRIDO_BOLD, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(side="left", padx=(16, 6))

        self.combo_decks = ttk.Combobox(l_mox, width=28, font=FONTE_DESTAQUE)
        self.combo_decks.pack(side="left", padx=4)
        self.combo_decks.bind("<<ComboboxSelected>>", self.ao_selecionar_combo_deck)

        Button(
            l_mox, text="📂 PROCURAR...", font=FONTE_BOTAO,
            bg=PALETA["branco"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2",
            padx=8, pady=2, command=self.procurar_arquivo_deck
        ).pack(side="left", padx=4)

        # Linha Botão de Análise e Opções
        l_act = Frame(c_ingest, bg=PALETA["branco"])
        l_act.pack(fill="x", padx=12, pady=(2, 8))

        Label(l_act, text="COMANDANTE:", font=FONTE_BOTAO, fg=PALETA["preto"], bg=PALETA["branco"]).pack(side="left", padx=(0, 4))
        Entry(l_act, textvariable=self.comandante_override_var, font=FONTE_DESTAQUE,
              bg=PALETA["fundo"], fg=PALETA["preto"], bd=1, relief="solid", width=22).pack(side="left", padx=(0, 12))

        Checkbutton(
            l_act, text="Cotação LigaMagic (R$)", variable=self.chk_precos_var,
            font=FONTE_CORRIDO_BOLD, fg=PALETA["roxo"], bg=PALETA["branco"],
            selectcolor=PALETA["amarelo"], activebackground=PALETA["branco"]
        ).pack(side="left", padx=6)

        # Botão Principal Executar Análise
        b_s, b_i = criar_card_sombra(
            l_act, bg_color=PALETA["amarelo"], shadow_color=PALETA["preto"],
            offset_x=3, offset_y=3, border_width=2
        )
        b_s.pack(side="right", padx=4)

        self.btn_iniciar_analise = Button(
            b_i, text=" ▶  RODAR ANÁLISE PRÉVIA E TÁTICA  ", font=FONTE_BOTAO_GRANDE,
            bg=PALETA["amarelo"], fg=PALETA["preto"], activebackground=PALETA["amarelo_hover"],
            relief="flat", cursor="hand2", padx=14, pady=3, bd=0, command=self.iniciar_analise_thread
        )
        self.btn_iniciar_analise.pack()

        # 2. Status e Progresso
        f_st = Frame(self.frame_aba1, bg=PALETA["fundo"])
        f_st.pack(fill="x", padx=4, pady=(0, 4))

        self.progress_bar = ttk.Progressbar(f_st, mode="determinate")
        self.progress_bar.pack(fill="x", side="top", pady=(0, 2))

        Label(f_st, textvariable=self.status_var, font=FONTE_CORRIDO_BOLD, fg=PALETA["roxo"], bg=PALETA["fundo"]).pack(anchor="w")

        # 3. Painel Central Dividido: Visualização do Deck (Esquerda) e Métricas + IA (Direita)
        painel_central = Frame(self.frame_aba1, bg=PALETA["fundo"])
        painel_central.pack(fill="both", expand=True, padx=4, pady=2)

        # LADO ESQUERDO: Decklist Gráfica e Preview de Imagem Scryfall
        lado_deck = Frame(painel_central, bg=PALETA["fundo"], width=680)
        lado_deck.pack(side="left", fill="both", expand=True, padx=(0, 6))

        s_deck_card, c_deck_card = criar_card_sombra(
            lado_deck, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_deck_card.pack(fill="both", expand=True)

        l_deck_tit = Frame(c_deck_card, bg=PALETA["branco"])
        l_deck_tit.pack(fill="x", padx=12, pady=(10, 4))
        Label(l_deck_tit, text="CARTAS DO DECK (VISUALIZAÇÃO GRÁFICA)", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left")

        # Filtro de Função Estrutural
        l_filtro = Frame(l_deck_tit, bg=PALETA["branco"])
        l_filtro.pack(side="right")
        Label(l_filtro, text="FUNÇÃO:", font=FONTE_CORRIDO_BOLD, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(side="left", padx=4)
        opcoes_funcoes = [
            "TODAS AS FUNÇÕES",
            "👑 Comandante",
            "⚡ Rampa & Aceleração",
            "🃏 Compra & Vantagem",
            "🎯 Remoção Pontual",
            "💥 Remoção Global (Wipe)",
            "🛡️ Proteção & Interação",
            "🔍 Tutor & Seleção",
            "♻️ Recursão & Cemitério",
            "⚙️ Motor & Sinergia",
            "🏆 Condição de Vitória (Wincon)",
            "⚔️ Criatura & Combate",
            "🔮 Permanente Utilitária",
            "📜 Mágica de Suporte",
            "🌍 Terreno de Mana / Fixação",
            "🏞️ Terreno Utilitário",
        ]
        self.combo_filtro_funcao = ttk.Combobox(
            l_filtro, textvariable=self.filtro_funcao_var, values=opcoes_funcoes,
            state="readonly", width=24, font=("Bahnschrift", 9)
        )
        self.combo_filtro_funcao.pack(side="left")
        self.combo_filtro_funcao.bind("<<ComboboxSelected>>", self.ao_filtrar_funcao_deck)

        # Treeview do Deck com Coluna de Função Estrutural
        cols = ("qtd", "nome", "tipo", "cmc", "funcao", "papel", "preco")
        self.tree_deck = ttk.Treeview(c_deck_card, columns=cols, show="headings", height=14)
        self.tree_deck.heading("qtd", text="QTD")
        self.tree_deck.heading("nome", text="CARTA")
        self.tree_deck.heading("tipo", text="TIPO")
        self.tree_deck.heading("cmc", text="CMC")
        self.tree_deck.heading("funcao", text="FUNÇÃO NO DECK")
        self.tree_deck.heading("papel", text="PAPEL DETALHADO")
        self.tree_deck.heading("preco", text="PREÇO (R$)")

        self.tree_deck.column("qtd", width=38, anchor="center")
        self.tree_deck.column("nome", width=200, anchor="w")
        self.tree_deck.column("tipo", width=110, anchor="w")
        self.tree_deck.column("cmc", width=42, anchor="center")
        self.tree_deck.column("funcao", width=160, anchor="w")
        self.tree_deck.column("papel", width=150, anchor="w")
        self.tree_deck.column("preco", width=95, anchor="e")

        self.tree_deck.bind("<<TreeviewSelect>>", self.ao_selecionar_carta_deck)

        scr_tree = ttk.Scrollbar(c_deck_card, orient="vertical", command=self.tree_deck.yview)
        self.tree_deck.configure(yscrollcommand=scr_tree.set)

        self.tree_deck.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=(0, 10))
        scr_tree.pack(side="right", fill="y", padx=(0, 12), pady=(0, 10))

        # LADO DIREITO: Preview da Imagem Scryfall e Resumo de Pilotagem & Metas
        lado_detalhes = Frame(painel_central, bg=PALETA["fundo"], width=460)
        lado_detalhes.pack(side="right", fill="both", expand=False, padx=(6, 0))

        # Card da Imagem Scryfall
        s_img, c_img = criar_card_sombra(
            lado_detalhes, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_img.pack(fill="x", pady=(0, 6))

        Label(c_img, text="PRÉ-VISUALIZAÇÃO DA CARTA (SCRYFALL)", font=FONTE_BOTAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(padx=10, pady=(6, 3))

        self.lbl_card_image = Label(c_img, bg="#2B1D42", width=210, height=293)
        self.lbl_card_image.pack(padx=10, pady=2)

        self.lbl_card_info = Label(
            c_img, text="Selecione uma carta ao lado para visualizar a arte oficial, regras e preço.",
            font=FONTE_CORRIDO_BOLD, fg=PALETA["preto"], bg=PALETA["branco"], justify="center", wraplength=260
        )
        self.lbl_card_info.pack(padx=10, pady=(3, 6))

        # Card de Resumo de Pilotagem & Metas de Vitória (Aba 1)
        s_sintese, c_sintese = criar_card_sombra(
            lado_detalhes, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_sintese.pack(fill="both", expand=True)

        l_head_sin = Frame(c_sintese, bg=PALETA["branco"])
        l_head_sin.pack(fill="x", padx=12, pady=(8, 2))

        Label(l_head_sin, text="⚡ GUIA RÁPIDO DE PILOTAGEM & METAS", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left")
        self.lbl_badge_ia_status = Label(
            l_head_sin, text="[ ANÁLISE PRÉVIA ]", font=("Bahnschrift SemiBold", 8),
            fg=PALETA["roxo"], bg=PALETA["fundo"], padx=6, pady=2, bd=1, relief="solid"
        )
        self.lbl_badge_ia_status.pack(side="right")

        # Linha de Arquétipo e Bracket
        l_info_top = Frame(c_sintese, bg=PALETA["branco"])
        l_info_top.pack(fill="x", padx=12, pady=(1, 3))

        self.lbl_arquetipo_deck = Label(
            l_info_top, text="ARQUÉTIPO: Carregue um deck...",
            font=("Bahnschrift SemiBold", 10), fg=PALETA["roxo"], bg=PALETA["branco"], anchor="w"
        )
        self.lbl_arquetipo_deck.pack(fill="x", pady=1)

        self.lbl_bracket_badge = Label(
            l_info_top, text="NÍVEL: Aguardando análise...",
            font=("Bahnschrift", 9), fg=PALETA["preto"], bg=PALETA["fundo"],
            bd=1, relief="solid", padx=6, pady=2, anchor="w"
        )
        self.lbl_bracket_badge.pack(fill="x", pady=2)

        # Seção 1: Como se comportar ao pilotar
        Label(c_sintese, text="🎯 COMO SE COMPORTAR AO PILOTAR:", font=FONTE_BOTAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=12, pady=(3, 1))

        f_postura = Frame(c_sintese, bg=PALETA["branco"])
        f_postura.pack(fill="x", padx=12, pady=(0, 3))
        self.txt_pilotagem_postura = Text(
            f_postura, font=FONTE_CORRIDO, bg=PALETA["fundo"], fg=PALETA["preto"],
            bd=1, relief="solid", wrap="word", height=4
        )
        self.txt_pilotagem_postura.pack(fill="x")
        self.txt_pilotagem_postura.insert("1.0", "Carregue o deck e execute a análise para obter as diretrizes táticas de postura e turnos.")

        # Seção 2: O que buscar para ganhar
        Label(c_sintese, text="🏆 O QUE BUSCAR PARA GANHAR:", font=FONTE_BOTAO, fg=PALETA["laranja"], bg=PALETA["branco"]).pack(anchor="w", padx=12, pady=(2, 1))

        f_metas = Frame(c_sintese, bg=PALETA["branco"])
        f_metas.pack(fill="x", padx=12, pady=(0, 4))
        self.txt_pilotagem_metas = Text(
            f_metas, font=FONTE_CORRIDO, bg=PALETA["fundo"], fg=PALETA["preto"],
            bd=1, relief="solid", wrap="word", height=4
        )
        self.txt_pilotagem_metas.pack(fill="x")
        self.txt_pilotagem_metas.insert("1.0", "Aguardando análise para identificar condições de vitória e planos de finalização.")

        # Botão de Navegação Direta para a Página 2 (Estratégia Detalhada & IA)
        b_p2_s, b_p2_i = criar_card_sombra(
            c_sintese, bg_color=PALETA["amarelo"], shadow_color=PALETA["preto"],
            offset_x=3, offset_y=3, border_width=2
        )
        b_p2_s.pack(fill="x", padx=12, pady=(4, 6))

        Button(
            b_p2_i, text=" 👉  VER ESTRATÉGIA DETALHADA & CONSULTAR IA (PÁG 2) ➔ ", font=FONTE_BOTAO_GRANDE,
            bg=PALETA["amarelo"], fg=PALETA["preto"], activebackground=PALETA["amarelo_hover"],
            relief="flat", cursor="hand2", padx=8, pady=4, bd=0, command=lambda: self.trocar_aba(2)
        ).pack(fill="both")

    def ao_filtrar_funcao_deck(self, event=None):
        filtro = self.filtro_funcao_var.get()
        for item in self.tree_deck.get_children():
            self.tree_deck.delete(item)

        for valores in self.todas_cartas_tree:
            # valores: (qtd, nome, tipo, cmc, funcao, papel, preco)
            if (
                filtro == "TODAS AS FUNÇÕES"
                or valores[4] == filtro
                or filtro in valores[4]
                or valores[4] in filtro
            ):
                self.tree_deck.insert("", "end", values=valores)

        if self.tree_deck.get_children():
            self.tree_deck.selection_set(self.tree_deck.get_children()[0])
            self.ao_selecionar_carta_deck()

    # ==========================================================================
    # ABA 2: ESTRATÉGIA DETALHADA, QUESTIONAMENTO & AUDITORIA VIA IA
    # ==========================================================================
    def construir_aba2_estrategia_detalhada_ia(self):
        corpo = Frame(self.frame_aba2, bg=PALETA["fundo"])
        corpo.pack(fill="both", expand=True, padx=4, pady=4)

        # Card Superior: Questionamento e Disparo de IA
        s_ia_top, c_ia_top = criar_card_sombra(
            corpo, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_ia_top.pack(fill="x", pady=(0, 6))

        l_head_ia = Frame(c_ia_top, bg=PALETA["branco"])
        l_head_ia.pack(fill="x", padx=14, pady=(8, 4))

        Label(l_head_ia, text="🧠 AUDITORIA TÁTICA & ESTRATÉGIA MINUCIOSA VIA IA", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left")
        self.lbl_badge_ia_aba2 = Label(
            l_head_ia, text="[ AGUARDANDO SOLICITAÇÃO ]", font=("Bahnschrift SemiBold", 9),
            fg=PALETA["roxo"], bg=PALETA["fundo"], padx=8, pady=2, bd=1, relief="solid"
        )
        self.lbl_badge_ia_aba2.pack(side="right")

        # Texto de Questionamento / Explicação
        l_desc_ia = Frame(c_ia_top, bg=PALETA["branco"])
        l_desc_ia.pack(fill="x", padx=14, pady=(2, 6))
        Label(
            l_desc_ia,
            text="Deseja aprofundar sua estratégia com Inteligência Artificial?\n"
                 "Nossa esteira multi-IA (Gemini, Groq, OpenRouter, DeepSeek) analisa curva, combos, sinergias ocultas, planos turno a turno\n"
                 "e propõe melhorias cirúrgicas. Passe o cursor sobre qualquer carta mencionada no texto para ver sua arte oficial!",
            font=FONTE_CORRIDO, fg=PALETA["preto"], bg=PALETA["branco"], justify="left"
        ).pack(side="left")

        # Linha de Ações: Botão Disparar IA, Botão Copiar, Botão Ir para Central Multi-IA
        l_btns_ia = Frame(c_ia_top, bg=PALETA["branco"])
        l_btns_ia.pack(fill="x", padx=14, pady=(4, 10))

        b_ia_s, b_ia_i = criar_card_sombra(
            l_btns_ia, bg_color=PALETA["amarelo"], shadow_color=PALETA["preto"],
            offset_x=3, offset_y=3, border_width=2
        )
        b_ia_s.pack(side="left", padx=(0, 8))

        self.btn_aprimorar_ia = Button(
            b_ia_i, text=" ✨  GERAR / APRIMORAR ESTRATÉGIA COM IA  ", font=FONTE_BOTAO_GRANDE,
            bg=PALETA["amarelo"], fg=PALETA["preto"], activebackground=PALETA["amarelo_hover"],
            relief="flat", cursor="hand2", padx=14, pady=4, bd=0, command=self.executar_aprimorar_ia_thread
        )
        self.btn_aprimorar_ia.pack()

        Button(
            l_btns_ia, text="📋 COPIAR ESTRATÉGIA", font=FONTE_BOTAO,
            bg=PALETA["branco"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2",
            padx=10, pady=3, command=self.copiar_estrategia_aba2
        ).pack(side="left", padx=4)

        Button(
            l_btns_ia, text="⚙️ CONFIGURAR MODELOS & PROVEDORES (ABA 7)", font=FONTE_BOTAO,
            bg=PALETA["branco"], fg=PALETA["roxo"], bd=2, relief="solid", cursor="hand2",
            padx=10, pady=3, command=lambda: self.trocar_aba(7)
        ).pack(side="right")

        # Card Principal: Texto Diagramado com Hover de Cartas
        s_txt_dossie, c_txt_dossie = criar_card_sombra(
            corpo, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_txt_dossie.pack(fill="both", expand=True)

        l_txt_head = Frame(c_txt_dossie, bg=PALETA["branco"])
        l_txt_head.pack(fill="x", padx=14, pady=(8, 4))
        Label(l_txt_head, text="DOSSIÊ ESTRATÉGICO INTEGRADO", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left")
        Label(l_txt_head, text="💡 Dica: Passe o mouse sobre os nomes destacados em roxo para ver a carta oficial",
              font=FONTE_CORRIDO_BOLD, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(side="right")

        self.txt_estrategia_detalhada = ScrolledText(
            c_txt_dossie, wrap="word", bg="#FAF8FD", fg=PALETA["preto"],
            font=("Bahnschrift", 10), padx=16, pady=14, relief="solid", bd=1
        )
        self.txt_estrategia_detalhada.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        self._configurar_tags_dossie()

        msg_inicial = (
            "Carregue um deck e clique em 'RODAR ANÁLISE PRÉVIA' para gerar a base tática inicial.\n\n"
            "Em seguida, clique no botão amarelo 'GERAR / APRIMORAR ESTRATÉGIA COM IA' acima para obter um dossiê ultra-detalhado "
            "com análise de turnos, combos, mulligans ideais e recomendações de troca.\n\n"
            "Todas as cartas citadas no texto terão pré-visualização instantânea da arte do Scryfall ao passar o mouse!"
        )
        self.txt_estrategia_detalhada.insert("1.0", msg_inicial)

    def _configurar_tags_dossie(self):
        tw = self.txt_estrategia_detalhada
        tw.tag_configure("h1", font=("Rockwell", 13, "bold"), foreground=PALETA["roxo"], spacing1=12, spacing3=4)
        tw.tag_configure("h2", font=("Rockwell", 11, "bold"), foreground="#3A2359", spacing1=8, spacing3=2)
        tw.tag_configure("bullet", font=("Bahnschrift SemiBold", 10), foreground="#1A1A1A", lmargin1=12, lmargin2=24)
        tw.tag_configure("destaque", font=("Bahnschrift SemiBold", 10, "bold"), foreground=PALETA["laranja"])
        tw.tag_configure("carta_link", font=("Bahnschrift SemiBold", 10, "bold"), foreground="#563D80", underline=True, background="#EFE8F8")
        tw.tag_configure("normal", font=("Bahnschrift", 10), foreground="#252525")

    def renderizar_estrategia_diagramada(self, texto: str):
        tw = self.txt_estrategia_detalhada
        tw.config(state="normal")
        tw.delete("1.0", "end")

        linhas = texto.splitlines()
        for linha in linhas:
            l_strip = linha.strip()
            if not l_strip:
                tw.insert("end", "\n")
                continue

            if l_strip.startswith("### "):
                tw.insert("end", l_strip[4:].upper() + "\n", ("h1",))
            elif l_strip.startswith("## "):
                tw.insert("end", l_strip[3:].upper() + "\n", ("h1",))
            elif l_strip.startswith("# "):
                tw.insert("end", l_strip[2:].upper() + "\n", ("h1",))
            elif l_strip.startswith("**") and l_strip.endswith("**") and len(l_strip) > 4:
                tw.insert("end", l_strip.strip("*") + "\n", ("h2",))
            elif l_strip.startswith(("- ", "* ", "• ")):
                tw.insert("end", "  • " + l_strip[2:] + "\n", ("bullet",))
            else:
                tw.insert("end", linha + "\n", ("normal",))

        self._vincular_hover_cartas_texto()

    def _vincular_hover_cartas_texto(self):
        if not self.resultado_analise:
            return
        tw = self.txt_estrategia_detalhada

        cartas_map = {}
        c_cache = analisador_deck.carregar_cache()

        cmd = self.resultado_analise.get("comandante")
        if cmd:
            cmd_info = c_cache.get(cmd.lower(), {})
            cartas_map[cmd] = cmd_info.get("image_uri", "")

        for c in self.resultado_analise.get("cartas_processadas", []):
            nome = c["nome"]
            img_uri = c["dados"].get("image_uri") or c_cache.get(nome.lower(), {}).get("image_uri", "")
            cartas_map[nome] = img_uri

        nomes_ordenados = sorted(cartas_map.keys(), key=lambda x: len(x), reverse=True)

        for nome in nomes_ordenados:
            if len(nome) < 3:
                continue
            img_url = cartas_map[nome]
            tag_name = f"hover_c_{abs(hash(nome))}"

            tw.tag_configure(tag_name, font=("Bahnschrift SemiBold", 10, "bold"), foreground="#563D80", underline=True, background="#EFE8F8")

            start_pos = "1.0"
            while True:
                pos = tw.search(nome, start_pos, stopindex="end", nocase=True)
                if not pos:
                    break
                end_pos = f"{pos}+{len(nome)}c"
                tw.tag_add(tag_name, pos, end_pos)
                tw.tag_add("carta_link", pos, end_pos)
                start_pos = end_pos

            tw.tag_bind(tag_name, "<Enter>", lambda e, n=nome, u=img_url: self._ao_entrar_hover_carta(e, n, u))
            tw.tag_bind(tag_name, "<Motion>", lambda e: self.tooltip_foto.mover(e))
            tw.tag_bind(tag_name, "<Leave>", lambda e: self._ao_sair_hover_carta(e))
            tw.tag_bind(tag_name, "<Button-1>", lambda e, n=nome: self._ao_clicar_carta_texto(n))

    def _ao_entrar_hover_carta(self, event, nome: str, img_url: str):
        self.txt_estrategia_detalhada.config(cursor="hand2")
        self.tooltip_foto.mostrar(event, nome, img_url)

    def _ao_sair_hover_carta(self, event=None):
        self.txt_estrategia_detalhada.config(cursor="")
        self.tooltip_foto.esconder()

    def _ao_clicar_carta_texto(self, nome: str):
        for item_id in self.tree_deck.get_children():
            if self.tree_deck.item(item_id)["values"][1].lower() == nome.lower():
                self.tree_deck.selection_set(item_id)
                self.ao_selecionar_carta_deck()
                break

    def copiar_estrategia_aba2(self):
        t = self.txt_estrategia_detalhada.get("1.0", "end").strip()
        if t:
            self.root.clipboard_clear()
            self.root.clipboard_append(t)
            messagebox.showinfo("Copiado", "Dossiê estratégico copiado para a área de transferência!")

    # ==========================================================================
    # ABA 4: INFOGRÁFICOS INTERATIVOS DE MANA, RAMPA & CURVA
    # ==========================================================================
    def construir_aba4_infograficos(self):
        corpo = Frame(self.frame_aba4, bg=PALETA["fundo"])
        corpo.pack(fill="both", expand=True, padx=4, pady=4)

        # 1. Card Superior: Curva de Mana (Histograma Interativo)
        s_curva, c_curva = criar_card_sombra(
            corpo, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_curva.pack(fill="x", pady=(0, 6))

        l_curva_head = Frame(c_curva, bg=PALETA["branco"])
        l_curva_head.pack(fill="x", padx=14, pady=(8, 4))
        Label(l_curva_head, text="HISTOGRAMA DA CURVA DE MANA (CMC)", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left")
        self.lbl_metricas_curva = Label(
            l_curva_head, text="CMC Médio: - | CMC Não-Terrenos: - | Early Plays (CMC 1-2): -",
            font=FONTE_CORRIDO_BOLD, fg=PALETA["cinza_texto"], bg=PALETA["branco"]
        )
        self.lbl_metricas_curva.pack(side="right")

        f_curva_canvas = Frame(c_curva, bg=PALETA["branco"])
        f_curva_canvas.pack(fill="x", padx=14, pady=(0, 10))

        self.canvas_curva = Canvas(f_curva_canvas, bg="#110C1B", height=155, bd=0, highlightthickness=0)
        self.canvas_curva.pack(fill="x", expand=True)

        # 2. Painel Inferior: Fontes de Mana & Rampa (Esq) e Tipos & Pips de Cores (Dir)
        f_inferior = Frame(corpo, bg=PALETA["fundo"])
        f_inferior.pack(fill="both", expand=True)

        # Lado Esquerdo: Fontes de Mana & Aceleração
        s_mana, c_mana = criar_card_sombra(
            f_inferior, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_mana.pack(side="left", fill="both", expand=True, padx=(0, 4))

        Label(c_mana, text="RELAÇÃO DE FONTES DE MANA & ACELERAÇÃO", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(10, 4))

        self.lbl_resumo_mana = Label(
            c_mana, text="Total de Fontes de Mana (Terrenos + Ramps): - / 100",
            font=("Bahnschrift SemiBold", 10), fg=PALETA["preto"], bg=PALETA["branco"], anchor="w"
        )
        self.lbl_resumo_mana.pack(fill="x", padx=14, pady=2)

        self.frame_barras_mana = Frame(c_mana, bg=PALETA["branco"])
        self.frame_barras_mana.pack(fill="both", expand=True, padx=14, pady=6)

        # Lado Direito: Distribuição de Tipos e Cores
        s_tipos, c_tipos = criar_card_sombra(
            f_inferior, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_tipos.pack(side="right", fill="both", expand=True, padx=(4, 0))

        Label(c_tipos, text="COMPOSIÇÃO DE TIPOS & SÍMBOLOS DE COR", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(10, 4))

        self.frame_barras_tipos = Frame(c_tipos, bg=PALETA["branco"])
        self.frame_barras_tipos.pack(fill="both", expand=True, padx=14, pady=6)

    # ==========================================================================
    # ABA 3: MAPA DE CALOR INTERATIVO DE SINERGIAS & ANÁLISE TEMÁTICA
    # ==========================================================================
    def construir_aba3_mapa_calor(self):
        corpo = Frame(self.frame_aba3, bg=PALETA["fundo"])
        corpo.pack(fill="both", expand=True, padx=4, pady=4)

        # Canvas Interativo da Rede (Lado Esquerdo)
        s_mapa, c_mapa = criar_card_sombra(
            corpo, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_mapa.pack(side="left", fill="both", expand=True, padx=(0, 6))

        l_top = Frame(c_mapa, bg=PALETA["branco"])
        l_top.pack(fill="x", padx=14, pady=8)

        Label(l_top, text="REDE DE CONECTIVIDADE & MAPA DE CALOR DO DECK", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left")
        Label(l_top, text="● Centro/Dourado: Core  |  ● Borda/Escuro: Periféricas (Apenas Terrenos Utilitários)",
              font=FONTE_CORRIDO_BOLD, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(side="right")

        self.canvas_mapa = Canvas(c_mapa, bg="#110C1B", bd=0, highlightthickness=0)
        self.canvas_mapa.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.canvas_mapa.bind("<Button-1>", self.ao_clicar_no_canvas)

        # Lado Direito: Diagnóstico Temático e Cartas Core vs Cortes
        lado_info = Frame(corpo, bg=PALETA["fundo"], width=420)
        lado_info.pack(side="right", fill="both", expand=False, padx=(6, 0))

        s_temas, c_temas = criar_card_sombra(
            lado_info, bg_color=PALETA["branco"], shadow_color=PALETA["preto"],
            offset_x=4, offset_y=4, border_width=2
        )
        s_temas.pack(fill="both", expand=True)

        Label(c_temas, text="DIAGNÓSTICO TEMÁTICO DO DECK", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(12, 6))

        self.lbl_tema_principal = Label(
            c_temas, text="Tema Principal: Aguardando análise...",
            font=("Bahnschrift SemiBold", 11), fg=PALETA["preto"], bg=PALETA["branco"]
        )
        self.lbl_tema_principal.pack(anchor="w", padx=14, pady=2)

        self.frame_barras_temas = Frame(c_temas, bg=PALETA["branco"])
        self.frame_barras_temas.pack(fill="x", padx=14, pady=6)

        Label(c_temas, text="TOP 5 CARTAS MAIS CONECTADAS (CORE):", font=FONTE_BOTAO, fg=PALETA["verde"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(10, 2))
        self.lbl_top_core = Label(c_temas, text="-", font=FONTE_CORRIDO, fg=PALETA["preto"], bg=PALETA["branco"], justify="left")
        self.lbl_top_core.pack(anchor="w", padx=14, pady=(0, 8))

        Label(c_temas, text="TOP 5 CARTAS MAIS ISOLADAS (CANDIDATAS A CORTE):", font=FONTE_BOTAO, fg=PALETA["vermelho"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(6, 2))
        self.lbl_top_cortes = Label(c_temas, text="-", font=FONTE_CORRIDO, fg=PALETA["preto"], bg=PALETA["branco"], justify="left")
        self.lbl_top_cortes.pack(anchor="w", padx=14, pady=(0, 10))

        # Detalhe do Nó Clicado
        self.lbl_no_clicado = Label(
            c_temas, text="Clique em qualquer nó do mapa para inspecionar seus vínculos.",
            font=FONTE_CORRIDO_BOLD, fg=PALETA["roxo"], bg=PALETA["fundo"], bd=1, relief="solid", padx=8, pady=8
        )
        self.lbl_no_clicado.pack(fill="x", padx=14, pady=10)

    # ==========================================================================
    # ABA 5: COTAÇÃO LIGAMAGIC DEDICADA
    # ==========================================================================
    def construir_aba5_ligamagic(self):
        corpo = Frame(self.frame_aba5, bg=PALETA["fundo"])
        corpo.pack(fill="both", expand=True, padx=4, pady=4)

        # Card Busca Avulsa
        s_av, c_av = criar_card_sombra(corpo, bg_color=PALETA["branco"], shadow_color=PALETA["preto"], offset_x=4, offset_y=4, border_width=2)
        s_av.pack(fill="x", pady=(0, 8))

        Label(c_av, text="COTAÇÃO DE CARTA INDIVIDUAL (LIGAMAGIC)", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(10, 4))

        l_b = Frame(c_av, bg=PALETA["branco"])
        l_b.pack(fill="x", padx=14, pady=(0, 10))

        Entry(l_b, textvariable=self.busca_carta_var, font=FONTE_DESTAQUE, bg=PALETA["fundo"], fg=PALETA["preto"], bd=2, relief="solid", width=36).pack(side="left", padx=4)
        Button(l_b, text="🔍 BUSCAR PREÇO", font=FONTE_BOTAO, bg=PALETA["amarelo"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=10, pady=2, command=self.consultar_carta_avulsa_thread).pack(side="left", padx=6)

        self.lbl_res_liga = Label(c_av, text="Digite uma carta e clique em buscar para visualizar valores da LigaMagic.", font=FONTE_CORRIDO_BOLD, fg=PALETA["cinza_texto"], bg=PALETA["fundo"], padx=10, pady=8, bd=1, relief="solid")
        self.lbl_res_liga.pack(fill="x", padx=14, pady=(0, 10))

        # Card Deck Completo
        s_tb, c_tb = criar_card_sombra(corpo, bg_color=PALETA["branco"], shadow_color=PALETA["preto"], offset_x=4, offset_y=4, border_width=2)
        s_tb.pack(fill="both", expand=True)

        l_tb_top = Frame(c_tb, bg=PALETA["branco"])
        l_tb_top.pack(fill="x", padx=14, pady=8)
        Label(l_tb_top, text="TABELA ORÇAMENTÁRIA DO DECK ATUAL", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left")
        Button(l_tb_top, text="💰 COTAR DECK INTEIRO NA LIGAMAGIC", font=FONTE_BOTAO, bg=PALETA["amarelo"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=10, pady=2, command=self.cotar_deck_dedicado_thread).pack(side="right")

        cols = ("qtd", "nome", "menor", "medio", "subtotal")
        self.tree_precos = ttk.Treeview(c_tb, columns=cols, show="headings", height=14)
        for c_id, h in zip(cols, ["QTD", "CARTA", "MENOR (R$)", "MÉDIO (R$)", "SUBTOTAL (R$)"]):
            self.tree_precos.heading(c_id, text=h)
        self.tree_precos.column("qtd", width=50, anchor="center")
        self.tree_precos.column("nome", width=360, anchor="w")
        self.tree_precos.column("menor", width=130, anchor="e")
        self.tree_precos.column("medio", width=130, anchor="e")
        self.tree_precos.column("subtotal", width=150, anchor="e")

        scr = ttk.Scrollbar(c_tb, orient="vertical", command=self.tree_precos.yview)
        self.tree_precos.configure(yscrollcommand=scr.set)
        self.tree_precos.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=(0, 10))
        scr.pack(side="right", fill="y", padx=(0, 14), pady=(0, 10))

    # ==========================================================================
    # ABA 6: EDITOR DE DECK & HISTÓRICO DE MUDANÇAS
    # ==========================================================================
    def construir_aba6_editor_historico(self):
        corpo = Frame(self.frame_aba6, bg=PALETA["fundo"])
        corpo.pack(fill="both", expand=True, padx=4, pady=4)

        # Lado Esquerdo: Editor de Adição e Remoção de Cartas
        lado_ed = Frame(corpo, bg=PALETA["fundo"], width=560)
        lado_ed.pack(side="left", fill="both", expand=True, padx=(0, 6))

        s_ed, c_ed = criar_card_sombra(lado_ed, bg_color=PALETA["branco"], shadow_color=PALETA["preto"], offset_x=4, offset_y=4, border_width=2)
        s_ed.pack(fill="both", expand=True)

        Label(c_ed, text="EDITOR DE CARTAS & EXPERIMENTAÇÃO", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(10, 4))
        Label(c_ed, text="Adicione ou remova cartas para ver instantaneamente o impacto no CMC, Bracket e Orçamento:",
              font=FONTE_CORRIDO_LIGHT, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(0, 8))

        l_add = Frame(c_ed, bg=PALETA["branco"])
        l_add.pack(fill="x", padx=14, pady=4)

        self.ent_nova_carta_var = StringVar()
        self.ent_nova_qtd_var = StringVar(value="1")

        Label(l_add, text="QTD:", font=FONTE_BOTAO, fg=PALETA["preto"], bg=PALETA["branco"]).pack(side="left")
        Entry(l_add, textvariable=self.ent_nova_qtd_var, font=FONTE_DESTAQUE, width=4, bd=2, relief="solid").pack(side="left", padx=4)

        Label(l_add, text="NOME:", font=FONTE_BOTAO, fg=PALETA["preto"], bg=PALETA["branco"]).pack(side="left", padx=(8, 2))
        Entry(l_add, textvariable=self.ent_nova_carta_var, font=FONTE_DESTAQUE, width=28, bd=2, relief="solid").pack(side="left", padx=4)

        Button(l_add, text="➕ ADICIONAR", font=FONTE_BOTAO, bg=PALETA["amarelo"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=8, pady=2, command=self.adicionar_carta_ao_deck).pack(side="left", padx=6)
        Button(l_add, text="➖ REMOVER SELECIONADA", font=FONTE_BOTAO, bg=PALETA["branco"], fg=PALETA["vermelho"], bd=2, relief="solid", cursor="hand2", padx=8, pady=2, command=self.remover_carta_do_deck).pack(side="left", padx=4)

        # Botão Recalcular & Comparar
        b_rec, b_rec_i = criar_card_sombra(c_ed, bg_color=PALETA["roxo"], shadow_color=PALETA["preto"], offset_x=3, offset_y=3, border_width=2)
        b_rec.pack(fill="x", padx=14, pady=10)

        Button(
            b_rec_i, text=" 🔄  RECALCULAR ANÁLISE & REGISTRAR NO HISTÓRICO DE MUDANÇAS  ",
            font=FONTE_BOTAO_GRANDE, bg=PALETA["roxo"], fg=PALETA["branco"],
            activebackground=PALETA["roxo_escuro"], relief="flat", cursor="hand2", bd=0, pady=6,
            command=self.recalcular_e_comparar_mudancas
        ).pack(fill="x")

        # Barra Salvar / Abrir Projeto
        l_proj = Frame(c_ed, bg=PALETA["branco"])
        l_proj.pack(fill="x", padx=14, pady=(4, 10))

        Button(l_proj, text="💾 SALVAR PROJETO (.json)", font=FONTE_BOTAO, bg=PALETA["branco"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=10, pady=3, command=self.salvar_projeto_analise).pack(side="left", padx=4)
        Button(l_proj, text="📂 ABRIR PROJETO SALVO", font=FONTE_BOTAO, bg=PALETA["branco"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=10, pady=3, command=self.abrir_projeto_analise).pack(side="left", padx=4)

        # Lado Direito: Histórico de Versões e Changelog
        lado_hist = Frame(corpo, bg=PALETA["fundo"], width=520)
        lado_hist.pack(side="right", fill="both", expand=True, padx=(6, 0))

        s_h, c_h = criar_card_sombra(lado_hist, bg_color=PALETA["branco"], shadow_color=PALETA["preto"], offset_x=4, offset_y=4, border_width=2)
        s_h.pack(fill="both", expand=True)

        Label(c_h, text="HISTÓRICO DE MUDANÇAS & COMPARAÇÃO DE EVOLUÇÃO", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=14, pady=(10, 4))

        self.txt_historico = ScrolledText(
            c_h, wrap="word", bg=PALETA["card_escuro"], fg="#F4F4F8",
            insertbackground=PALETA["amarelo"], font=FONTE_CODIGO, padx=12, pady=12, relief="flat"
        )
        self.txt_historico.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    # ==========================================================================
    # ABA 7: CENTRAL MULTI-IA
    # ==========================================================================
    def construir_aba7_multi_ia(self):
        corpo = Frame(self.frame_aba7, bg=PALETA["fundo"])
        corpo.pack(fill="both", expand=True, padx=4, pady=4)

        s_ia_cfg, c_ia_cfg = criar_card_sombra(corpo, bg_color=PALETA["branco"], shadow_color=PALETA["preto"], offset_x=4, offset_y=4, border_width=2)
        s_ia_cfg.pack(fill="both", expand=True)

        Label(c_ia_cfg, text="ORQUESTRADOR MULTI-IA • CONFIGURAÇÃO E CASCATA DE TOKENS", font=FONTE_SECAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", padx=16, pady=(14, 4))
        Label(c_ia_cfg,
              text="O sistema alterna automaticamente de modelo e de provedor caso um limite de tokens (erro 429) seja atingido.\n"
                   "Configure suas chaves abaixo para garantir disponibilidade 100% contínua:",
              font=FONTE_CORRIDO, fg=PALETA["cinza_texto"], bg=PALETA["branco"], justify="left").pack(anchor="w", padx=16, pady=(0, 10))

        # Gemini
        lg = Frame(c_ia_cfg, bg=PALETA["branco"])
        lg.pack(fill="x", padx=16, pady=4)
        Label(lg, text="GOOGLE GEMINI (Chaves separadas por vírgula):", font=FONTE_BOTAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="left", padx=(0, 6))
        Entry(lg, textvariable=self.gemini_keys_var, font=FONTE_DESTAQUE, bg=PALETA["fundo"], fg=PALETA["preto"], bd=1, relief="solid", width=58).pack(side="left", fill="x", expand=True)

        # Provedores Secundários
        provs = [
            ("GROQ (Llama 3.3 70B)", self.groq_key_var, self.groq_ativo_var),
            ("OPENROUTER (Llama 3.3 70B Free)", self.openrouter_key_var, self.openrouter_ativo_var),
            ("DEEPSEEK (DeepSeek Chat)", self.deepseek_key_var, self.deepseek_ativo_var),
            ("OPENAI (GPT-4o Mini)", self.openai_key_var, self.openai_ativo_var),
        ]

        for nome, var_k, var_at in provs:
            lp = Frame(c_ia_cfg, bg=PALETA["branco"])
            lp.pack(fill="x", padx=16, pady=3)
            Checkbutton(lp, text=nome, variable=var_at, font=FONTE_CORRIDO_BOLD, fg=PALETA["preto"], bg=PALETA["branco"], selectcolor=PALETA["amarelo"], width=28, anchor="w").pack(side="left")
            Label(lp, text="KEY:", font=FONTE_BOTAO, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(side="left", padx=4)
            Entry(lp, textvariable=var_k, font=FONTE_DESTAQUE, bg=PALETA["fundo"], fg=PALETA["preto"], bd=1, relief="solid", width=46).pack(side="left", fill="x", expand=True)

        l_b_ia = Frame(c_ia_cfg, bg=PALETA["branco"])
        l_b_ia.pack(fill="x", padx=16, pady=16)

        Button(l_b_ia, text="💾 SALVAR TODAS AS CONFIGURAÇÕES", font=FONTE_BOTAO_GRANDE, bg=PALETA["amarelo"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=14, pady=4, command=self.salvar_todas_configuracoes_ia).pack(side="left", padx=4)
        Button(l_b_ia, text="⚡ TESTAR CASCATA DE FALLBACK", font=FONTE_BOTAO_GRANDE, bg=PALETA["roxo"], fg=PALETA["branco"], bd=2, relief="solid", cursor="hand2", padx=14, pady=4, command=self.testar_cascata_ia_thread).pack(side="left", padx=8)

    # ==========================================================================
    # MÉTODOS DE AÇÃO: IMPORTAÇÃO MOXFIELD & EXECUÇÃO DE ANÁLISE
    # ==========================================================================
    def importar_moxfield_thread(self):
        link = self.moxfield_url_var.get().strip()
        if not link:
            messagebox.showinfo("Aviso", "Insira o link de um deck do Moxfield.")
            return

        self.set_status("Conectando à API do Moxfield e baixando deck...")

        def _task():
            try:
                res = moxfield_importer.importar_deck_moxfield(link, PASTA_EXEMPLOS)
                self.root.after(0, lambda: self._pos_importacao_moxfield(res))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Erro no Moxfield", str(e)))
                self.root.after(0, lambda: self.set_status(f"Falha ao importar do Moxfield: {e}"))

        threading.Thread(target=_task, daemon=True).start()

    def _pos_importacao_moxfield(self, res: dict):
        self.atualizar_lista_exemplos()
        nome_arq = res["arquivo_salvo"].name
        self.combo_decks.set(nome_arq)
        self.caminho_deck_var.set(str(res["arquivo_salvo"]))
        self.set_status(f"Deck '{res['nome']}' ({res['total_cartas']} cartas) importado com sucesso!")
        messagebox.showinfo("Sucesso", f"Deck '{res['nome']}' importado do Moxfield!\n{res['total_cartas']} cartas carregadas.")
        # Inicia análise automaticamente
        self.iniciar_analise_thread()

    def atualizar_lista_exemplos(self):
        decks = [f.name for f in sorted(PASTA_EXEMPLOS.glob("*.txt"))]
        self.combo_decks["values"] = decks
        if decks and (not self.combo_decks.get() or self.combo_decks.get() not in decks):
            self.combo_decks.set(decks[0])
            self.caminho_deck_var.set(str(PASTA_EXEMPLOS / decks[0]))

    def ao_selecionar_combo_deck(self, event=None):
        n = self.combo_decks.get()
        if n:
            self.caminho_deck_var.set(str(PASTA_EXEMPLOS / n))

    def procurar_arquivo_deck(self):
        c = filedialog.askopenfilename(
            title="Selecionar Deck", initialdir=str(PASTA_EXEMPLOS),
            filetypes=[("Listas MTG", "*.txt *.dec"), ("Todos", "*.*")]
        )
        if c:
            self.caminho_deck_var.set(c)
            self.combo_decks.set(Path(c).name)

    def set_status(self, t: str):
        self.status_var.set(t)
        self.root.update_idletasks()

    def iniciar_analise_thread(self):
        if self.em_execucao:
            return
        c = self.caminho_deck_var.get()
        if not c or not Path(c).exists():
            messagebox.showerror("Erro", "Selecione um arquivo de deck válido.")
            return

        self.em_execucao = True
        self.btn_iniciar_analise.config(state="disabled", text="⏳ ANALISANDO...")
        self.progress_bar["value"] = 10
        self.set_status("Iniciando esteira tática...")

        threading.Thread(target=self._executar_analise, args=(Path(c),), daemon=True).start()

    def _executar_analise(self, caminho_deck: Path):
        try:
            cmd_override = self.comandante_override_var.get().strip() or None
            cartas, cmd_auto, side = analisador_deck.carregar_decklist(caminho_deck)
            cmd = cmd_override or cmd_auto

            cotar = self.chk_precos_var.get()

            def cb_precos(at, tot, nome):
                pct = 20 + int((at / tot) * 40)
                self.root.after(0, lambda: self.progress_bar.configure(value=pct))
                self.root.after(0, lambda: self.set_status(f"LigaMagic ({at}/{tot}): {nome}"))

            res = analisador_deck.analisar_deck(cartas, cmd, cotar_precos=cotar, callback_progresso=cb_precos if cotar else None)
            self.resultado_analise = res

            # Análise Temática & Mapa de Sinergias
            tematico = analisador_tematico.analisar_tematica_e_grafo(res["cartas_processadas"], res["comandante"])
            self.dados_tematicos = tematico

            self.root.after(0, lambda: self.progress_bar.configure(value=90))
            self.root.after(0, lambda: self._atualizar_ui_pos_analise(res, tematico, caminho_deck))

        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Erro na Análise", str(e)))
            self.root.after(0, lambda: self.set_status(f"Erro: {e}"))
        finally:
            self.em_execucao = False
            self.root.after(0, lambda: self.btn_iniciar_analise.config(state="normal", text=" ▶  RODAR ANÁLISE PRÉVIA E TÁTICA  "))

    def _atualizar_ui_pos_analise(self, res: dict, tematico: dict, caminho_deck: Path):
        # 1. Popula Coleção Geral de Cartas com Função Macro e Papel Detalhado
        self.todas_cartas_tree = []
        c_cache = scraper_ligamagic.carregar_cache()

        for c in res["cartas_processadas"]:
            funcao = c.get("funcao_macro") or analisador_deck.determinar_funcao_macro(c.get("dados", {}), c.get("papeis", set()))
            papel = c.get("papel_principal") or (list(c["papeis"])[0] if c["papeis"] else "Suporte")
            preco_str = "-"
            p_info = c_cache.get(c["nome"].lower())
            if p_info and p_info.get("encontrado"):
                preco_str = f"R$ {p_info.get('medio', 0.0):.2f}"

            tipo_curto = c["type_line"].split("—")[0].strip() if "—" in c["type_line"] else c["type_line"]
            self.todas_cartas_tree.append((
                f"{c['quantidade']}x",
                c["nome"],
                tipo_curto,
                f"{c['cmc']:.0f}",
                funcao,
                papel,
                preco_str
            ))

        # Aplica filtro atual da Treeview (padrão: "TODAS AS FUNÇÕES")
        self.ao_filtrar_funcao_deck()

        # 2. Atualiza Card de Resumo de Pilotagem & Metas na Aba 1
        arq = res.get("sinergia_comandante", {}).get("arquetipo", "Arquétipo Geral")
        self.lbl_arquetipo_deck.config(text=f"ARQUÉTIPO: {arq}")

        brk = res.get("bracket", {})
        self.lbl_bracket_badge.config(
            text=f"{brk.get('titulo', 'Bracket Não Definido')} • Janela: {brk.get('turno_vitoria', '-')}"
        )

        resumo_pil = analisador_deck.sintetizar_resumo_pilotagem_e_metas(res)

        self.txt_pilotagem_postura.delete("1.0", "end")
        self.txt_pilotagem_postura.insert("1.0", f"{resumo_pil['postura_geral']}\n\n{resumo_pil['turno_a_turno']}")

        self.txt_pilotagem_metas.delete("1.0", "end")
        self.txt_pilotagem_metas.insert("1.0", resumo_pil["metas_vitoria"])
        self.lbl_badge_ia_status.config(text="[ ANÁLISE PRÉVIA ]", fg=PALETA["roxo"])

        # 3. Popula Dossiê Tático Inicial Diagramado na Aba 2
        justs = "\n".join([f"• {j}" for j in brk.get("justificativa", [])])
        totais_func = res.get("totais_funcoes", {})
        func_linhas = "\n".join([f"• {f_nome}: {f_qtd} cartas" for f_nome, f_qtd in totais_func.items() if f_qtd > 0])
        plano_pts = res.get("sinergia_comandante", {}).get("plano_pilotagem", [])
        plano_str = "\n".join([f"• {p}" for p in plano_pts]) if plano_pts else "Desenvolva o campo no early game e ative o motor do comandante."

        dossie_inicial = f"""### 1. IDENTIDADE ESTRATÉGICA & ARQUÉTIPO
• Comandante: {res.get('comandante', 'Não especificado')}
• Arquétipo Principal: {arq}
• Classificação de Potência: {brk.get('titulo', 'Commander Casual')} (Janela de Vitória: {brk.get('turno_vitoria', '-')})

### 2. DIRETRIZES GERAIS DE PILOTAGEM & POSTURA
{resumo_pil['postura_geral']}

{resumo_pil['turno_a_turno']}

### 3. CONDIÇÕES DE VITÓRIA & METAS CHAVE
{resumo_pil['metas_vitoria']}

### 4. DISTRIBUIÇÃO ESTRUTURAL DAS FUNÇÕES NO DECK
{func_linhas}

### 5. PLANO ESPECÍFICO DO COMANDANTE
{plano_str}

### 6. DIAGNÓSTICO OFICIAL DE BRACKET
{justs}

### 7. AUDITORIA AVANÇADA VIA IA
Clique no botão '✨ GERAR / APRIMORAR ESTRATÉGIA COM IA' acima para auditar sinergias ocultas, planos de mulligan e recomendações pontuais de substituição de cartas!"""

        self.renderizar_estrategia_diagramada(dossie_inicial)
        self.lbl_badge_ia_aba2.config(text="[ PRÉ-ANÁLISE CARREGADA ]", fg=PALETA["roxo"])

        # 4. Desenha Infográficos Interativos na Aba 4
        self._desenhar_infograficos(res)

        # 5. Atualiza Mapa de Sinergias por Zonas Mecânicas no Canvas da Aba 3
        self.renderizar_mapa_no_canvas(tematico)

        # 6. Atualiza Diagnóstico Temático na Aba 3
        self.lbl_tema_principal.config(text=f"Tema Central: {tematico.get('tema_principal', 'Estratégia Geral')}")

        for w in self.frame_barras_temas.winfo_children():
            w.destroy()

        for t_nome, t_qtd in tematico.get("sub_tematicas", []):
            lf = Frame(self.frame_barras_temas, bg=PALETA["branco"])
            lf.pack(fill="x", pady=2)
            Label(lf, text=f"• {t_nome}:", font=FONTE_CORRIDO_BOLD, fg=PALETA["preto"], bg=PALETA["branco"]).pack(side="left")
            Label(lf, text=f"{t_qtd} cartas", font=FONTE_CORRIDO_LIGHT, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(side="right")

        top_c_nomes = [f"★ {c['nome']} ({c['core_score']:.0f}% afinidade)" for c in tematico.get("top_core", [])[:5]]
        self.lbl_top_core.config(text="\n".join(top_c_nomes) if top_c_nomes else "-")

        top_p_nomes = [f"✂ {c['nome']} ({c['core_score']:.0f}% afinidade)" for c in tematico.get("top_perifericas", [])[:5]]
        self.lbl_top_cortes.config(text="\n".join(top_p_nomes) if top_p_nomes else "-")

        self.progress_bar["value"] = 100
        self.set_status(f"Análise concluída! {res['total_cartas']} cartas mapeadas com sucesso.")

    def ao_selecionar_carta_deck(self, event=None):
        sel = self.tree_deck.selection()
        if not sel:
            return
        item = self.tree_deck.item(sel[0])
        nome = item["values"][1]
        self.carta_selecionada_nome = nome

        # Busca dados e imagem
        c_cache = analisador_deck.carregar_cache()
        dados = c_cache.get(nome.lower(), {})
        img_url = dados.get("image_uri", "")

        photo = gerenciador_imagens.obter_imagem_carta_tk(
            nome, img_url, tamanho=(210, 293),
            callback_quando_pronto=lambda ph: self.lbl_card_image.config(image=ph)
        )
        self.lbl_card_image.config(image=photo)
        self.lbl_card_image.image = photo

        oracle = dados.get("oracle_text", "Sem texto de regras.")
        custo = dados.get("mana_cost", "{0}")
        self.lbl_card_info.config(text=f"{nome} {custo}\n{oracle[:140]}...")

    # ==========================================================================
    # INFOGRÁFICOS INTERATIVOS DA ABA 2
    # ==========================================================================
    def _desenhar_infograficos(self, res: dict):
        if not res:
            return

        cartas = res.get("cartas_processadas", [])
        spells = [c for c in cartas if "land" not in c.get("type_line", "").lower()]
        total_spells_count = sum(c.get("quantidade", 1) for c in spells)
        total_cmc_spells = sum(c.get("cmc", 0.0) * c.get("quantidade", 1) for c in spells)
        cmc_spells_avg = (total_cmc_spells / total_spells_count) if total_spells_count > 0 else 0.0
        early_plays = sum(c.get("quantidade", 1) for c in spells if 1 <= c.get("cmc", 0) <= 2)
        tot_deck = max(res.get("total_cartas", 1), 1)
        pct_early = (early_plays / tot_deck) * 100

        self.lbl_metricas_curva.config(
            text=f"CMC Médio: {res.get('cmc_medio', 0.0):.2f} | CMC Sem Terrenos: {cmc_spells_avg:.2f} | Early Spells (CMC 1-2): {early_plays} ({pct_early:.0f}%)"
        )

        # 1. Canvas Curva de Mana
        self.canvas_curva.delete("all")
        w = self.canvas_curva.winfo_width()
        if w <= 10:
            w = 800
        h = self.canvas_curva.winfo_height()
        if h <= 10:
            h = 155

        counts = {i: 0 for i in range(8)}
        for c in spells:
            cmc_val = int(c.get("cmc", 0))
            bucket = min(max(cmc_val, 0), 7)
            counts[bucket] += c.get("quantidade", 1)

        max_c = max(max(counts.values(), default=1), 1)

        margin_l = 45
        margin_r = 30
        margin_t = 26
        margin_b = 30
        avail_w = max(w - margin_l - margin_r, 100)
        avail_h = max(h - margin_t - margin_b, 50)
        slot_w = avail_w / 8.0
        bar_w = max(min(slot_w * 0.65, 45), 14)

        y_base = h - margin_b
        y_mid = y_base - (avail_h * 0.5)
        y_top = y_base - avail_h

        # Linhas de grade sutis
        self.canvas_curva.create_line(margin_l - 10, y_mid, w - margin_r, y_mid, fill="#231935", dash=(2, 4))
        self.canvas_curva.create_line(margin_l - 10, y_top, w - margin_r, y_top, fill="#231935", dash=(2, 4))
        self.canvas_curva.create_line(margin_l - 10, y_base, w - margin_r, y_base, fill="#453366", width=1)

        self.canvas_curva.create_text(margin_l - 16, y_base, text="0", fill="#7E7B92", font=("Bahnschrift", 8))
        self.canvas_curva.create_text(margin_l - 16, y_top, text=str(max_c), fill="#7E7B92", font=("Bahnschrift", 8))
        self.canvas_curva.create_text(margin_l - 22, (y_base + y_top) / 2, text="QTD", fill="#563D80", font=("Bahnschrift Bold", 7))

        for i in range(8):
            val = counts[i]
            cx = margin_l + i * slot_w + (slot_w / 2.0)
            x0 = cx - (bar_w / 2.0)
            x1 = cx + (bar_w / 2.0)
            bar_h = (val / max_c) * avail_h if max_c > 0 else 0
            y0 = y_base - bar_h

            # Pista de fundo
            self.canvas_curva.create_rectangle(x0, y_top, x1, y_base, fill="#1B132B", outline="")

            if val > 0:
                self.canvas_curva.create_rectangle(x0, y0, x1, y_base, fill="#563D80", outline="#7B58B8")
                self.canvas_curva.create_rectangle(x0, y0, x1, min(y0 + 3, y_base), fill="#FFC041", outline="")
                self.canvas_curva.create_text(cx, y0 - 8, text=str(val), fill="#FFC041", font=("Bahnschrift Bold", 9))
            else:
                self.canvas_curva.create_text(cx, y_base - 10, text="0", fill="#564D66", font=("Bahnschrift", 8))

            lbl_cmc = f"{i}+" if i == 7 else str(i)
            self.canvas_curva.create_text(cx, y_base + 14, text=lbl_cmc, fill="#FFFFFF", font=("Bahnschrift Bold", 9))

        # 2. Fontes de Mana & Rampa
        for child in self.frame_barras_mana.winfo_children():
            child.destroy()

        tot_terrenos = res.get("terrenos", 0)
        terrenos_util = sum(c.get("quantidade", 1) for c in cartas if analisador_deck.e_terreno_utilitario(c.get("dados", {})))
        terrenos_basicos_fixing = max(0, tot_terrenos - terrenos_util)

        rampas_rapidas = sum(c.get("quantidade", 1) for c in cartas if "Ramp Tradicional" in c.get("papeis", set()) and c.get("cmc", 0) <= 2)
        rampas_sinergia = sum(c.get("quantidade", 1) for c in cartas if any(p in c.get("papeis", set()) for p in ["Ramp de Sinergia (Tesouro)", "Mana de Sacrifício / Ritual", "Redução de Custo de Mana"]))
        rampas_altas = sum(c.get("quantidade", 1) for c in cartas if "Ramp Tradicional" in c.get("papeis", set()) and c.get("cmc", 0) > 2)
        tot_rampas = rampas_rapidas + rampas_sinergia + rampas_altas
        tot_fontes = tot_terrenos + tot_rampas

        self.lbl_resumo_mana.config(
            text=f"Total de Fontes de Mana: {tot_fontes} / 100 ({tot_terrenos} Terrenos + {tot_rampas} Acelerações/Ramps)"
        )

        itens_mana = [
            ("Terrenos Básicos & Color Fixing", terrenos_basicos_fixing, "Sugerido: 28-32", "#3B295A", 36),
            ("Terrenos Utilitários (Efeito Ativo)", terrenos_util, "Sugerido: 4-8", "#7B58B8", 12),
            ("Rampa Veloz (CMC ≤ 2 / Dorks / Pedras)", rampas_rapidas, "Sugerido: 8-12", "#FFC041", 15),
            ("Aceleração Sinergia (Tesouros/Rituais/Redução)", rampas_sinergia, "Motor do Deck", "#E0A124", 15),
            ("Rampa Pesada (CMC 3+)", rampas_altas, "Sugerido: ≤ 2", "#8E6FB8", 10),
        ]

        for rotulo, val, meta, cor_b, max_escala in itens_mana:
            row = Frame(self.frame_barras_mana, bg=PALETA["branco"])
            row.pack(fill="x", pady=3)

            Label(row, text=rotulo, font=FONTE_CORRIDO_BOLD, fg=PALETA["preto"], bg=PALETA["branco"], width=30, anchor="w").pack(side="left")

            bar_container = Frame(row, bg="#EDE9F3", height=14, width=150, bd=1, relief="solid")
            bar_container.pack(side="left", padx=8)
            bar_container.pack_propagate(False)

            pct_largura = min(val / float(max_escala), 1.0) if max_escala > 0 else 0
            w_fill = max(int(pct_largura * 148), 2) if val > 0 else 0
            if w_fill > 0:
                Frame(bar_container, bg=cor_b, width=w_fill, height=14).pack(side="left")

            Label(row, text=f"{val} cartas", font=FONTE_CORRIDO_BOLD, fg=cor_b, bg=PALETA["branco"], width=8, anchor="e").pack(side="left")
            Label(row, text=f"({meta})", font=FONTE_CORRIDO_LIGHT, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(side="left", padx=6)

        # 3. Composição de Tipos e Cores
        for child in self.frame_barras_tipos.winfo_children():
            child.destroy()

        Label(self.frame_barras_tipos, text="DISTRIBUIÇÃO DE TIPOS:", font=FONTE_BOTAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", pady=(0, 2))

        tipos_dict = res.get("tipos", {})
        ordem_tipos = ["Criaturas", "Mágicas Instantâneas", "Feitiços", "Artefatos", "Encantamentos", "Planeswalkers", "Terrenos", "Batalhas"]

        f_tipos_grid = Frame(self.frame_barras_tipos, bg=PALETA["branco"])
        f_tipos_grid.pack(fill="x", pady=(0, 8))

        tot_cartas = max(res.get("total_cartas", 1), 1)
        for t_nome in ordem_tipos:
            qtd = tipos_dict.get(t_nome, 0)
            if qtd > 0:
                pct = (qtd / tot_cartas) * 100
                r = Frame(f_tipos_grid, bg=PALETA["branco"])
                r.pack(fill="x", pady=1)
                Label(r, text=f"• {t_nome}:", font=FONTE_CORRIDO_BOLD, fg=PALETA["preto"], bg=PALETA["branco"], width=18, anchor="w").pack(side="left")

                b_c = Frame(r, bg="#EDE9F3", height=12, width=130, bd=1, relief="solid")
                b_c.pack(side="left", padx=6)
                b_c.pack_propagate(False)
                w_f = max(int((pct / 50.0) * 128), 2)
                Frame(b_c, bg=PALETA["roxo"], width=min(w_f, 128), height=12).pack(side="left")

                Label(r, text=f"{qtd} ({pct:.0f}%)", font=FONTE_CORRIDO_LIGHT, fg=PALETA["cinza_texto"], bg=PALETA["branco"]).pack(side="left")

        Label(self.frame_barras_tipos, text="SÍMBOLOS DE MANA (PIPS REQUERIDOS):", font=FONTE_BOTAO, fg=PALETA["roxo"], bg=PALETA["branco"]).pack(anchor="w", pady=(4, 2))

        pips_dict = res.get("pips_cores", {})
        f_pips = Frame(self.frame_barras_tipos, bg=PALETA["branco"])
        f_pips.pack(fill="x", pady=2)

        cores_cfg = [
            ("W", "Branco", "#C5B358", "#000000"),
            ("U", "Azul", "#0E68AB", "#FFFFFF"),
            ("B", "Preto", "#231A36", "#FFFFFF"),
            ("R", "Vermelho", "#D3202A", "#FFFFFF"),
            ("G", "Verde", "#00733E", "#FFFFFF"),
            ("C", "Incolor", "#8E8D9B", "#FFFFFF"),
        ]

        total_pips = sum(pips_dict.values())
        for sigla, nome_cor, cor_bg, cor_fg in cores_cfg:
            q = pips_dict.get(sigla, 0)
            if q > 0 or total_pips == 0:
                pct_pip = (q / total_pips * 100) if total_pips > 0 else 0
                card_pip = Frame(f_pips, bg=cor_bg, bd=1, relief="solid", padx=6, pady=3)
                card_pip.pack(side="left", padx=3)
                Label(card_pip, text=f"{{{sigla}}} {q}", font=FONTE_CORRIDO_BOLD, fg=cor_fg, bg=cor_bg).pack()
                Label(card_pip, text=f"{pct_pip:.0f}%", font=("Bahnschrift", 7), fg=cor_fg, bg=cor_bg).pack()

    # ==========================================================================
    # RENDERIZAÇÃO DO MAPA DE SINERGIAS POR ZONAS MECÂNICAS NO CANVAS
    # ==========================================================================
    def renderizar_mapa_no_canvas(self, tematico: dict):
        self.canvas_mapa.delete("all")
        if not tematico or not tematico.get("nos"):
            w = self.canvas_mapa.winfo_width() or 800
            h = self.canvas_mapa.winfo_height() or 550
            self.canvas_mapa.create_text(
                w / 2, h / 2,
                text="Execute a análise de um deck para renderizar o mapa de zonas mecânicas e sinergias.",
                fill="#A69EB3", font=("Bahnschrift", 11)
            )
            return

        w = self.canvas_mapa.winfo_width() or 860
        h = self.canvas_mapa.winfo_height() or 600

        # 1. Desenha as Zonas Mecânicas como Boxes Delimitadas
        zonas = tematico.get("zonas", [])
        for z in zonas:
            bbox = z.get("bbox")
            if not bbox:
                continue
            x0, y0, x1, y1 = bbox
            cor_fundo = z.get("cor_fundo", "#1D162B")
            cor_borda = z.get("cor_borda", "#7B58B8")
            nome_z = z.get("nome", "Zona")
            icone_z = z.get("icone", "📦")
            tot_z = z.get("total_cartas", 0)

            # Retângulo da Zona
            self.canvas_mapa.create_rectangle(
                x0, y0, x1, y1,
                fill=cor_fundo, outline=cor_borda, width=2
            )

            # Barra de Título Superior da Zona
            h_topo = 22
            self.canvas_mapa.create_rectangle(
                x0, y0, x1, min(y0 + h_topo, y1),
                fill=cor_borda, outline=""
            )
            cor_txt_topo = PALETA["preto"] if cor_borda in [PALETA["amarelo"], "#FFD54F", "#00F5D4", "#FFBE0B", "#F72585"] else PALETA["branco"]
            self.canvas_mapa.create_text(
                x0 + 8, y0 + (h_topo / 2),
                text=f"{icone_z} {nome_z.upper()} ({tot_z})",
                anchor="w", fill=cor_txt_topo, font=("Bahnschrift SemiBold", 8, "bold")
            )

        nos = tematico["nos"]

        # 2. Desenha Linhas de Sinergia (Diferenciando Intra-Zona vs Inter-Zona)
        conexoes = tematico.get("conexoes", [])
        for cx in conexoes:
            i, j = cx.get("idx1", 0), cx.get("idx2", 0)
            if i < len(nos) and j < len(nos):
                n1, n2 = nos[i], nos[j]
                forca = cx.get("forca", 2.0)
                is_inter = cx.get("is_interzona", False)

                if is_inter:
                    # Conexão entre diferentes mecânicas (ponte / combo do deck)
                    cor_l = PALETA["amarelo"] if forca >= 5.0 else "#B588FF"
                    larg = 2 if forca >= 5.0 else 1
                else:
                    # Conexão interna da mecânica
                    cor_l = "#3D2B5E" if forca < 4.0 else "#7B58B8"
                    larg = 1

                self.canvas_mapa.create_line(n1["x"], n1["y"], n2["x"], n2["y"], fill=cor_l, width=larg)

        # 3. Desenha os Nós das Cartas e Vincula Eventos de Hover Scryfall
        for n in nos:
            x, y, r = n["x"], n["y"], n["raio_no"]
            cor = n["cor"]
            tag_no = f"no_{n['idx']}"
            nome = n["nome"]
            img_uri = n.get("image_uri", "")

            # Círculo do Nó
            self.canvas_mapa.create_oval(
                x - r, y - r, x + r, y + r,
                fill=cor, outline=PALETA["preto"], width=2,
                tags=(tag_no, "no_geral")
            )

            # Rótulo de texto para nós de destaque
            if n["categoria"] in ["Comandante", "Core"]:
                txt_label = f"👑 {nome[:15]}" if n["categoria"] == "Comandante" else nome[:13]
                self.canvas_mapa.create_text(
                    x, y + r + 7, text=txt_label,
                    fill="#FFFFFF", font=("Bahnschrift SemiBold", 8),
                    tags=(tag_no,)
                )

            # Bindings do Tooltip com Foto Oficial do Scryfall
            self.canvas_mapa.tag_bind(tag_no, "<Enter>", lambda e, n_nome=nome, u=img_uri: self._ao_entrar_hover_canvas(e, n_nome, u))
            self.canvas_mapa.tag_bind(tag_no, "<Motion>", lambda e: self.tooltip_foto.mover(e))
            self.canvas_mapa.tag_bind(tag_no, "<Leave>", lambda e: self._ao_sair_hover_canvas())
            self.canvas_mapa.tag_bind(tag_no, "<Button-1>", lambda e, idx=n["idx"]: self._ao_clicar_no_canvas_idx(idx))

    def _ao_entrar_hover_canvas(self, event, nome: str, img_url: str):
        self.canvas_mapa.config(cursor="hand2")
        self.tooltip_foto.mostrar(event, nome, img_url)

    def _ao_sair_hover_canvas(self):
        self.canvas_mapa.config(cursor="")
        self.tooltip_foto.esconder()

    def _ao_clicar_no_canvas_idx(self, idx: int):
        if not self.dados_tematicos or idx >= len(self.dados_tematicos.get("nos", [])):
            return
        no = self.dados_tematicos["nos"][idx]
        self.lbl_no_clicado.config(
            text=f"Carta: {no['nome']} | Zona: {no.get('zona_nome', '-')} | Categoria: {no['categoria']} | Afinidade: {no['core_score']:.1f}%"
        )
        # Seleciona na treeview da Aba 1
        for item_id in self.tree_deck.get_children():
            if self.tree_deck.item(item_id)["values"][1].lower() == no["nome"].lower():
                self.tree_deck.selection_set(item_id)
                self.ao_selecionar_carta_deck()
                break

    def ao_clicar_no_canvas(self, event):
        item = self.canvas_mapa.find_closest(event.x, event.y)
        if not item or not self.dados_tematicos:
            return
        tags = self.canvas_mapa.gettags(item[0])
        for t in tags:
            if t.startswith("no_") and t != "no_geral":
                try:
                    idx = int(t.split("_")[1])
                    self._ao_clicar_no_canvas_idx(idx)
                except Exception:
                    pass
                break

    # ==========================================================================
    # CONSULTORIA ESTRATÉGICA UNIFICADA VIA IA (APRIMORAMENTO NO APP)
    # ==========================================================================
    def executar_aprimorar_ia_thread(self):
        if not self.resultado_analise:
            messagebox.showinfo("Aviso", "Execute a análise prévia do deck primeiro.")
            return

        self.btn_aprimorar_ia.config(state="disabled", text=" ⏳  APRIMORANDO VIA IA... ")
        self.set_status("Iniciando auditoria estratégica com IA...")

        def _task():
            try:
                res_ia = analisador_deck.aprimorar_deck_com_ia(
                    self.resultado_analise,
                    dados_tematicos=self.dados_tematicos,
                    cfg_ia=self.cfg_ia,
                    callback_status=lambda m: self.root.after(0, lambda: self.set_status(m))
                )
                self.root.after(0, lambda: self._pos_aprimoramento_ia(res_ia))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Erro na IA", f"Falha na consultoria de IA:\n{e}"))
                self.root.after(0, lambda: self.set_status(f"Erro na IA: {e}"))
            finally:
                self.root.after(0, lambda: self.btn_aprimorar_ia.config(state="normal", text=" ✨  APRIMORAR VIA IA  "))

        threading.Thread(target=_task, daemon=True).start()

    def _pos_aprimoramento_ia(self, res_ia: dict):
        texto = res_ia.get("texto_completo", "")
        modelo = res_ia.get("modelo_usado", "IA")

        # 1. Renderiza o Dossiê Tático Diagramado na Aba 2 com Hover de Fotos
        self.renderizar_estrategia_diagramada(texto)
        self.lbl_badge_ia_aba2.config(
            text=f"[ ✓ AUDITADO VIA {modelo} ]",
            fg=PALETA["roxo"]
        )

        # 2. Atualiza badge de status na Aba 1
        self.lbl_badge_ia_status.config(
            text=f"[ ✓ IA: {modelo} ]",
            fg=PALETA["roxo"]
        )

        # 3. Extrai arquétipo refinado se houver
        match_arq = re.search(r"### 1\. ARQUÉTIPO[^\n]*\n+([^\n#]+)", texto)
        if match_arq:
            arq_nome = match_arq.group(1).strip().strip("[]*")
            if arq_nome:
                self.lbl_arquetipo_deck.config(text=f"ARQUÉTIPO: {arq_nome}")

        # 4. Extrai bracket refinado se houver
        match_brk = re.search(r"### 3\. AVALIAÇÃO REFINADA DE BRACKET[^\n]*\n+([^\n#]+)", texto)
        if match_brk:
            brk_linha = match_brk.group(1).strip().strip("[]*")
            if "bracket" in brk_linha.lower():
                self.lbl_bracket_badge.config(text=brk_linha[:60])

        # 5. Reclassificação contextual de cartas no Treeview e Coleção
        match_sec4 = re.search(r"### 4\. RECLASSIFICAÇÃO[^\n]*\n([\s\S]*?)(?:###|$)", texto)
        if match_sec4:
            bloco_reclass = match_sec4.group(1)
            for linha in bloco_reclass.splitlines():
                linha_limpa = linha.strip().lstrip("-*• ")
                if ":" in linha_limpa:
                    nome_c, resto = linha_limpa.split(":", 1)
                    nome_c = nome_c.strip()
                    papel_novo = resto.split("(")[0].split("-")[0].strip()
                    for item_id in self.tree_deck.get_children():
                        val = self.tree_deck.item(item_id)["values"]
                        if val[1].lower() == nome_c.lower():
                            novos_vals = list(val)
                            novos_vals[5] = papel_novo[:35]
                            self.tree_deck.item(item_id, values=novos_vals)
                    # Atualiza também na coleção para persistir nos filtros
                    for idx_t, t_val in enumerate(self.todas_cartas_tree):
                        if t_val[1].lower() == nome_c.lower():
                            lista_t = list(t_val)
                            lista_t[5] = papel_novo[:35]
                            self.todas_cartas_tree[idx_t] = tuple(lista_t)

        self.set_status(f"Dossiê tático aprimorado com sucesso usando {modelo}!")
        self.trocar_aba(2)
        messagebox.showinfo("Aprimoramento Concluído", f"A auditoria de IA foi concluída com sucesso pelo modelo {modelo}!\nO Dossiê Estratégico com fotos das cartas está pronto na Página 2.")

    def _exibir_modal_ia(self, titulo: str, texto: str, modelo: str):
        modal = Toplevel(self.root)
        modal.title(f"{titulo} • {modelo}")
        modal.geometry("780x600")
        modal.configure(bg=PALETA["fundo"])

        f_top = Frame(modal, bg=PALETA["roxo"])
        f_top.pack(fill="x")
        Label(f_top, text=titulo.upper(), font=FONTE_SECAO, fg=PALETA["branco"], bg=PALETA["roxo"]).pack(side="left", padx=16, pady=10)
        Label(f_top, text=f"MODELO: {modelo}", font=FONTE_CORRIDO_BOLD, fg=PALETA["amarelo"], bg=PALETA["roxo"]).pack(side="right", padx=16)

        txt = ScrolledText(modal, wrap="word", bg=PALETA["card_escuro"], fg="#F4F4F8", font=FONTE_CODIGO, padx=14, pady=14, relief="flat")
        txt.pack(fill="both", expand=True, padx=12, pady=10)
        txt.insert("1.0", texto)

        f_bot = Frame(modal, bg=PALETA["fundo"])
        f_bot.pack(fill="x", padx=12, pady=(0, 10))

        Button(f_bot, text="📋 COPIAR RESPOSTA", font=FONTE_BOTAO, bg=PALETA["amarelo"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=12, pady=4,
               command=lambda: [modal.clipboard_clear(), modal.clipboard_append(texto), messagebox.showinfo("Copiado", "Texto copiado!")]).pack(side="left")

        Button(f_bot, text="FECHAR", font=FONTE_BOTAO, bg=PALETA["branco"], fg=PALETA["preto"], bd=2, relief="solid", cursor="hand2", padx=12, pady=4, command=modal.destroy).pack(side="right")

    # ==========================================================================
    # EDITOR DE DECK & HISTÓRICO DE MUDANÇAS (ABA 4)
    # ==========================================================================
    def adicionar_carta_ao_deck(self):
        if not self.resultado_analise:
            messagebox.showinfo("Aviso", "Analise um deck primeiro antes de editar.")
            return

        nome = self.ent_nova_carta_var.get().strip()
        qtd_s = self.ent_nova_qtd_var.get().strip()
        if not nome or not qtd_s.isdigit():
            messagebox.showerror("Erro", "Informe o nome da carta e uma quantidade válida.")
            return

        qtd = int(qtd_s)
        # Adiciona à lista
        c_cache = analisador_deck.carregar_cache()
        dados = analisador_deck.buscar_carta_scryfall(nome, c_cache)
        analisador_deck.salvar_cache(c_cache)

        papeis = analisador_deck.classificar_carta_avancada(dados)
        self.resultado_analise["cartas_processadas"].append({
            "quantidade": qtd,
            "nome": dados.get("name", nome),
            "cmc": dados.get("cmc", 0.0),
            "mana_cost": dados.get("mana_cost", ""),
            "type_line": dados.get("type_line", ""),
            "dados": dados,
            "papeis": papeis,
            "palavras_chave": analisador_deck.extrair_palavras_chave(dados),
            "timing": analisador_deck.definir_timing_carta(dados)
        })

        self.txt_historico.insert("1.0", f"[+] Adicionada: {qtd}x {dados.get('name', nome)} (CMC {dados.get('cmc', 0)})\n")
        messagebox.showinfo("Adicionado", f"Carta '{dados.get('name', nome)}' adicionada à lista!")
        self.ent_nova_carta_var.set("")

    def remover_carta_do_deck(self):
        if not self.resultado_analise:
            return
        if not self.carta_selecionada_nome:
            messagebox.showinfo("Aviso", "Selecione uma carta na aba '1. DECK' primeiro.")
            return

        nome_rem = self.carta_selecionada_nome
        antes = len(self.resultado_analise["cartas_processadas"])
        self.resultado_analise["cartas_processadas"] = [c for c in self.resultado_analise["cartas_processadas"] if c["nome"].lower() != nome_rem.lower()]
        depois = len(self.resultado_analise["cartas_processadas"])

        if antes != depois:
            self.txt_historico.insert("1.0", f"[-] Removida: {nome_rem}\n")
            messagebox.showinfo("Removida", f"Carta '{nome_rem}' removida da lista!")

    def recalcular_e_comparar_mudancas(self):
        if not self.resultado_analise:
            return

        # Guarda versão antiga
        ant_cmc = self.resultado_analise["cmc_medio"]
        ant_bracket = self.resultado_analise["bracket"]["titulo"]

        # Recalcula cartas
        cartas_raw = [{"quantidade": c["quantidade"], "nome": c["nome"]} for c in self.resultado_analise["cartas_processadas"]]
        cmd = self.resultado_analise["comandante"]

        novo_res = analisador_deck.analisar_deck(cartas_raw, cmd, cotar_precos=self.chk_precos_var.get())
        novo_tematico = analisador_tematico.analisar_tematica_e_grafo(novo_res["cartas_processadas"], cmd)

        self.resultado_analise = novo_res
        self.dados_tematicos = novo_tematico
        self._atualizar_ui_pos_analise(novo_res, novo_tematico, Path("deck_editado.txt"))

        delta_cmc = novo_res["cmc_medio"] - ant_cmc
        relato_comp = (
            f"\n{'='*50}\n"
            f"🔄 RECALCULADO EM {time.strftime('%H:%M:%S')}\n"
            f"• CMC Médio: {ant_cmc:.2f} ➔ {novo_res['cmc_medio']:.2f} (Δ {delta_cmc:+.2f})\n"
            f"• Bracket  : {ant_bracket} ➔ {novo_res['bracket']['titulo']}\n"
            f"• Total de Cartas: {novo_res['total_cartas']}\n"
            f"{'='*50}\n\n"
        )
        self.txt_historico.insert("1.0", relato_comp)
        messagebox.showinfo("Recalculado", f"Deck recalculado!\nCMC anterior: {ant_cmc:.2f} ➔ Novo CMC: {novo_res['cmc_medio']:.2f}")

    def salvar_projeto_analise(self):
        if not self.resultado_analise:
            messagebox.showinfo("Aviso", "Analise um deck primeiro.")
            return

        c = filedialog.asksaveasfilename(
            title="Salvar Projeto", initialdir=str(PASTA_PROJETOS),
            defaultextension=".json", filetypes=[("JSON Projeto", "*.json")]
        )
        if c:
            dados = {
                "comandante": self.resultado_analise["comandante"],
                "cmc_medio": self.resultado_analise["cmc_medio"],
                "bracket": self.resultado_analise["bracket"],
                "cartas": [{"quantidade": x["quantidade"], "nome": x["nome"]} for x in self.resultado_analise["cartas_processadas"]],
                "historico": self.txt_historico.get("1.0", tk.END)
            }
            with open(c, "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False, indent=2)
            messagebox.showinfo("Salvo", f"Projeto salvo em:\n{c}")

    def abrir_projeto_analise(self):
        c = filedialog.askopenfilename(
            title="Abrir Projeto", initialdir=str(PASTA_PROJETOS),
            filetypes=[("JSON Projeto", "*.json")]
        )
        if c:
            with open(c, "r", encoding="utf-8") as f:
                dados = json.load(f)
            cartas = dados.get("cartas", [])
            cmd = dados.get("comandante")
            self.txt_historico.delete("1.0", tk.END)
            self.txt_historico.insert("1.0", dados.get("historico", ""))

            res = analisador_deck.analisar_deck(cartas, cmd, cotar_precos=False)
            tematico = analisador_tematico.analisar_tematica_e_grafo(res["cartas_processadas"], cmd)
            self.resultado_analise = res
            self.dados_tematicos = tematico
            self._atualizar_ui_pos_analise(res, tematico, Path(c))
            messagebox.showinfo("Projeto Aberto", f"Projeto do comandante '{cmd}' carregado com sucesso!")

    # ==========================================================================
    # COTAÇÃO LIGAMAGIC E MULTI-IA
    # ==========================================================================
    def consultar_carta_avulsa_thread(self):
        n = self.busca_carta_var.get().strip()
        if not n:
            return
        self.lbl_res_liga.config(text=f"Consultando '{n}' na LigaMagic...")

        def _task():
            info = scraper_ligamagic.buscar_preco_ligamagic(n)
            self.root.after(0, lambda: self._exibir_res_liga(info))

        threading.Thread(target=_task, daemon=True).start()

    def _exibir_res_liga(self, info: dict):
        if info.get("encontrado") and not info.get("sem_estoque"):
            menor = info.get("menor", 0.0)
            medio = info.get("medio", 0.0)
            maior = info.get("maior", 0.0)
            t = f"✔ {info['nome']} | Menor: R$ {menor:.2f} | Médio: R$ {medio:.2f} | Maior: R$ {maior:.2f} ({info.get('edicoes', 0)} edições)"
            self.lbl_res_liga.config(text=t, fg=PALETA["preto"])
        else:
            self.lbl_res_liga.config(text=f"✖ '{info.get('nome')}' sem estoque cotado na LigaMagic.", fg=PALETA["roxo"])

    def cotar_deck_dedicado_thread(self):
        c = self.caminho_deck_var.get()
        if not c or not Path(c).exists():
            messagebox.showerror("Erro", "Selecione um arquivo de deck válido.")
            return

        def _task():
            rel = scraper_ligamagic.cotar_deck_completo(Path(c))
            self.root.after(0, lambda: self._preencher_tabela_precos(rel))

        threading.Thread(target=_task, daemon=True).start()

    def _preencher_tabela_precos(self, rel: dict):
        for item in self.tree_precos.get_children():
            self.tree_precos.delete(item)

        for c in rel.get("cotacoes", []):
            self.tree_precos.insert("", "end", values=(
                f"{c['quantidade']}x",
                c["nome"],
                f"R$ {c['menor_unit']:.2f}",
                f"R$ {c['medio_unit']:.2f}",
                f"R$ {c['sub_medio']:.2f}"
            ))

        messagebox.showinfo("Cotação Concluída", f"Total Mínimo: R$ {rel['total_menor_brl']:.2f}\nTotal Médio: R$ {rel['total_medio_brl']:.2f}")

    def salvar_todas_configuracoes_ia(self):
        chaves_g = [k.strip() for k in self.gemini_keys_var.get().split(",") if k.strip()]
        cfg = {
            "gemini_api_keys": chaves_g,
            "gemini_modelos_prioridade": ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"],
            "provedores_secundarios": {
                "groq": {"ativo": self.groq_ativo_var.get(), "api_key": self.groq_key_var.get().strip(), "modelo": "llama-3.3-70b-versatile", "base_url": "https://api.groq.com/openai/v1"},
                "openrouter": {"ativo": self.openrouter_ativo_var.get(), "api_key": self.openrouter_key_var.get().strip(), "modelo": "meta-llama/llama-3.3-70b-instruct:free", "base_url": "https://openrouter.ai/api/v1"},
                "deepseek": {"ativo": self.deepseek_ativo_var.get(), "api_key": self.deepseek_key_var.get().strip(), "modelo": "deepseek-chat", "base_url": "https://api.deepseek.com"},
                "openai": {"ativo": self.openai_ativo_var.get(), "api_key": self.openai_key_var.get().strip(), "modelo": "gpt-4o-mini", "base_url": "https://api.openai.com/v1"}
            }
        }
        gerenciador_ia.salvar_config_ia(cfg)
        messagebox.showinfo("Sucesso", "Configurações salvas em config_ia.json!")

    def testar_cascata_ia_thread(self):
        self.set_status("Testando cascata de IA...")

        def _task():
            try:
                res, mod = gerenciador_ia.gerar_conteudo_ia("Responda apenas: CONECTADO", "teste de contingência")
                self.root.after(0, lambda: messagebox.showinfo("Conexão OK", f"Modelo ativo:\n{mod}\nResposta: {res}"))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Falha", str(e)))

        threading.Thread(target=_task, daemon=True).start()


def main():
    root = Tk()
    app = AppCommanderGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()

