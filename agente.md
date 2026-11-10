# 🎨 IDENTIDADE VISUAL PADRÃO — FELIPE VISMARA (NEO-BRUTALIST EDITORIAL 2.0)

> **REGRA GLOBAL OBRIGATÓRIA PARA AGENTES E PROJETOS:**
> Todos os projetos, interfaces gráficas (Tkinter, Web/HTML/CSS, React, Dashboards, Relatórios Visuais) deste workspace que **não** tiverem um pedido explícito de identidade visual própria **DEVEM obrigatoriamente adotar a Identidade Visual Pessoal de Felipe Vismara** especificada abaixo.

---

## 1. Paleta de Cores Oficial

| Token | Hex | Aplicação Obrigatória |
| :--- | :---: | :--- |
| **`roxo` (Primária)** | `#563D80` | Header institucional principal, barras de título de tabelas, botões secundários, destaques de marca. |
| **`roxo_escuro` (Hover/Sombra)** | `#382358` | Estado hover de elementos roxos, bordas profundas. |
| **`amarelo` (Acento / CTA)** | `#FFC041` | Botões de ação principal (CTAs), badges de destaque, subtítulos sobre fundo roxo, sombras de destaque no header. |
| **`amarelo_hover`** | `#E5A82E` | Estado hover/ativo de botões amarelos. |
| **`preto` (Estrutura)** | `#000000` | Bordas sólidas (`2px solid #000000`), textos de alto contraste sobre amarelo/branco e **sombras projetadas duras** (`4px 4px 0px #000000`). |
| **`branco` (Superfície)** | `#FFFFFF` | Fundo interno de cards, tabelas, inputs e containers principais. |
| **`fundo` (Canvas Geral)** | `#F4F3F7` | Cor de fundo geral da janela/página (cinza-lavanda editorial suave). |
| **`cinza_borda`** | `#D5D3DC` | Linhas divisórias internas de tabelas e separadores sutis. |
| **`cinza_texto`** | `#555260` | Textos secundários, legendas e metadados. |
| **`card_escuro`** | `#1C142B` | Blocos de código, previews de texto denso, tooltips e terminais embutidos. |
| **`verde` (Aprovação / GO)** | `#2E7D32` | Badges de sucesso, decisão `GO`, metas atingidas. |
| **`vermelho` (Corte / NO-GO)** | `#C62828` | Badges de bloqueio, decisão `NO-GO`, alertas de erro. |
| **`laranja` (Atenção / Ponte)** | `#E65100` | Alertas táticos, `GO (Vaga Ponte)`, `GO c/ Ressalvas`, avisos de gap. |

---

## 2. Tipografia Oficial

1. **Títulos Grandes (Headers, Capas e Títulos de Seção Principais):**
   - **Fonte:** `'Rockwell Condensed', 'Rockwell', 'Impact', serif`
   - **Regra:** Usar **apenas** em títulos grandes (`H1`, títulos de cabeçalho e banners), sempre em **negrito (`bold`)** e preferencialmente em `UPPERCASE` com leve espaçamento (`letter-spacing: 0.5px`).
2. **Interface, Subtítulos, Botões, Badges, Tabelas e Texto Corrido:**
   - **Fonte:** `'Bahnschrift', 'Segoe UI', system-ui, sans-serif`
   - **Pesos:**
     - `Bahnschrift SemiBold` (600/700) para botões, cabeçalhos de tabela, labels e destaques.
     - `Bahnschrift` (400) para texto corrido.
     - `Bahnschrift SemiLight` (300) para legendas e descrições auxiliares.
3. **Código, Logs, Valores Técnicos e IDs:**
   - **Fonte:** `'Consolas', monospace`

---

## 3. Arquitetura de Componentes (Neo-Brutalist 2.0)

1. **Header Institucional Roxo (`#563D80`):**
   - Faixa superior em `#563D80` com borda inferior preta sólida (`3px solid #000000`).
   - Lado esquerdo: Título principal em `Rockwell Condensed` branco (`#FFFFFF`), acompanhado abaixo por um **Badge Amarelo (`#FFC041`)** com borda preta (`1px solid #000000`) e subtítulo em `Bahnschrift SemiBold` amarelo (`#FFC041`).
   - Lado direito: Card/Badge informativo branco (`#FFFFFF`) com borda preta e **sombra sólida amarela (`3px 3px 0px #FFC041`)**.
2. **Cards e Containers com Sombra Projetada Sólida:**
   - Todo card ou tabela principal deve ter fundo `#FFFFFF`, borda sólida preta (`2px solid #000000`), cantos retos ou levemente estruturados (`border-radius: 0px` a `4px`) e **sombra sólida sem desfoque (`box-shadow: 4px 4px 0px #000000`)**.
3. **Botões Neo-Brutalist:**
   - **Primário (CTA):** Fundo `#FFC041`, texto `#000000`, fonte `Bahnschrift SemiBold` em caixa alta, borda `2px solid #000000`, sombra `3px 3px 0px #000000`. No `:hover`, muda para `#E5A82E` e no `:active` desloca `transform: translate(2px, 2px)` reduzindo a sombra para `1px 1px 0px #000000`.
   - **Secundário:** Fundo `#563D80`, texto `#FFFFFF`, borda `2px solid #000000`, sombra `3px 3px 0px #000000`.
