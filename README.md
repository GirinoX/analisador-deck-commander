# Analisador de Deck Commander & Cotação LigaMagic (MTG / EDH)

Ferramenta profissional para análise estratégica, validação de regras, cálculo de probabilidade e cotação financeira em Reais (R$) para o formato Commander de Magic: The Gathering.

---

## Novidades desta Versão

1. **Interface Gráfica Desktop Moderna (GUI)**:
   - Aplicativo com tema escuro (Dark Theme) construído em Tkinter/TTK.
   - Navegação por abas: Analisador de Decks, Cotação LigaMagic e Configurações de IA.
   - Execução em background threads (a interface nunca trava ou congela).
   - Visualizador de relatórios com atalhos de cópia, salvamento e abertura direta da pasta de relatórios.

2. **Cotação Financeira em Reais (R$) via LigaMagic**:
   - Web scraping direto e resiliente da LigaMagic (`ligamagic.com.br`).
   - Extração de **Menor Preço**, **Preço Médio** e **Maior Preço** para cada carta.
   - Cache local inteligente (`cache_precos_liga.json`) para execuções ultrarrápidas sem requisições repetidas na rede.
   - Resumo com Custo Mínimo Total do Deck e Top 15 cartas mais caras.

3. **Consultoria Estratégica com IA (Google Gemini 3.8 Flash)**:
   - Análise profunda das cartas CORE, detecção de peças subótimas, identificação de sinergias ocultas e recomendações de cortes.
   - Sugestões de upgrades para transição de **Bracket 3 para Bracket 4 (cEDH)** e alternativas **Budget** (baixo custo em R$).

4. **Executável Standalone Único sem Console (`AnalisadorCommander.exe`)**:
   - Compilado via PyInstaller com `--onefile --noconsole`.
   - Pode ser executado com um clique no Windows, sem necessidade de abrir terminal preto ou instalar Python.

---

## Funcionalidades Estratégicas

- **Classificação de Nível de Poder & Brackets (1 a 4)**: Avalia o posicionamento estratégico do deck com base em velocidade de curva, densidade de sinergia, economia orgânica de mana e condições de vitória.
- **Sequenciamento Turno a Turno (Game Phases & Tempo)**:
  - **Early Game (Turnos 1 e 2)**: Densidade de mágicas de baixo custo (CMC <= 2), rampa inicial, peças de combustível proativo (fodder) e probabilidades hipergeométricas da mão inicial de 7 cartas.
  - **Mid Game (Turnos 3 a 5)**: Turno projetado de chegada do Comandante, prontidão da mesa e consolidação do motor.
  - **Late Game (Turnos 6+)**: Identificação de condições de vitória coletivas, loops de atrito e resiliência contra remoções em massa.
- **Desconstrução Real da Economia de Recursos**: Distingue rampa tradicional de rampa por sinergia (tesouros por morte, sacrifício por mana, rituais, reduções de custo).
- **Arquivo Companheiro de Cartas Detalhadas**: Gera automaticamente em `decks analisados/cartas_detalhadas_<nome>.txt` a ficha de todas as 100 cartas com até 5 palavras-chave, custos, papéis táticos, timing de conjuração e texto Oracle oficial.

---

## Como Executar

### 1. Pelo Executável Standalone (Recomendado para Usuários Finais)
Basta abrir o arquivo gerado:
```
dist/AnalisadorCommander.exe
```
O executável abre a interface gráfica com tema escuro diretamente na sua área de trabalho.

---

### 2. Pela Interface Gráfica via Python
```bash
python app_gui.py
```

---

### 3. Pelo Terminal (CLI Interativo)

#### Analisador de Deck:
```bash
python analisador_deck.py
```
*(Selecione interativamente o deck desejado da pasta `exemplos` ou use `python analisador_deck.py "caminho/deck.txt"`)*

#### Cotação Dedicada na LigaMagic:
```bash
python scraper_ligamagic.py
```
*(Permite cotar um deck inteiro da pasta `exemplos` ou buscar o preço de qualquer carta avulsa digitando o nome)*

---

## Estrutura de Pastas

```
analisador_de_deck_commander/
│
├── app_gui.py                # Interface Gráfica Desktop (Tkinter/TTK)
├── analisador_deck.py        # Motor principal de análise tática e IA
├── scraper_ligamagic.py      # Motor de raspagem de preços da LigaMagic
├── config_ia.json            # Chave de API do Google Gemini
├── cache_cartas.json         # Cache local do Scryfall (regras, custos, CMC)
├── cache_precos_liga.json    # Cache local de preços da LigaMagic (R$)
│
├── dist/
│   └── AnalisadorCommander.exe  # Executável único standalone (onefile, noconsole)
│
├── exemplos/                 # Decklists de teste (.txt)
└── decks analisados/         # Relatórios estratégicos, orçamentários e companheiros
```
