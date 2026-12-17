/* ==========================================================================
   LOREM COMMANDER — LÓGICA INTERATIVA DOS WIREFRAMES
   Dados reais baseados no deck analisado pelo motor original (Ob Nixilis)
   ========================================================================== */

const DECK_EXEMPLO_TXT = `// Commander
1 Ob Nixilis, Captive Kingpin

// Mainboard (amostra representativa do deck de 100 cartas)
1 Dockside Extortionist
1 Sheoldred, the Apocalypse
1 Orcish Bowmasters
1 Agatha's Soul Cauldron
1 Jeska's Will
1 Deflecting Swat
1 Bolas's Citadel
1 All Will Be One
1 Mayhem Devil
1 Blood Artist
1 Zulaport Cutthroat
1 Marionette Apprentice
1 Syr Konrad, the Grim
1 Gray Merchant of Asphodel
1 Deadly Dispute
1 Faithless Looting
1 Sol Ring
1 Arcane Signet
1 Whip of Erebos
1 Temple of Malice
1 Rakdos Guildgate`;

let DECK_DATA = {
  nome: "Ob Nixilis — Rakdos Pings & Sacrifício",
  comandante: "Ob Nixilis, Captive Kingpin",
  custo: "{2}{B}{R}",
  cores: ["B", "R"],
  arquetipo: "Pings & Sacrifício",
  economiaPotencialBRL: 640,
  banidas: ["Dockside Extortionist"],
  totalCartas: 100,
  terrenos: 35,
  magicas: 65,
  cmcMedio: 2.55,
  precoEstimadoBRL: 1480,
  bracketDetectado: 3,
  turnoVitoria: "6–7 turnos",
  bracketNomes: {
    1: "Bracket 1 · Exibição (Casual Temático)",
    2: "Bracket 2 · Núcleo (Precon / Mesa Casual)",
    3: "Bracket 3 · Aprimorado (Synergy / High-Power)",
    4: "Bracket 4 · Otimizado (Sem trava de Game Changers)",
    5: "Bracket 5 · cEDH (Competitivo Máximo)"
  },
  evidenciasBracket: [
    "2 Game Changers ativos (Jeska's Will, Orcish Bowmasters)",
    "1 combo de 2 cartas (Ob Nixilis + All Will Be One)",
    "Curva enxuta (CMC médio 2,55 · 37% jogável até T2)",
    "1 carta banida detectada: Dockside Extortionist (corte obrigatório)"
  ],
  papeis: [
    { nome: "Rampa / Aceleração", qtd: 13, meta: "10–13", ok: true },
    { nome: "Compra / Vantagem", qtd: 11, meta: "10–12", ok: true },
    { nome: "Remoção Pontual", qtd: 10, meta: "8–12", ok: true },
    { nome: "Remoções em Massa (Wipes)", qtd: 0, meta: "2–4", ok: false },
    { nome: "Recursão de Cemitério", qtd: 2, meta: "3–5", ok: false },
    { nome: "Finalizadores / Wincons", qtd: 6, meta: "4–6", ok: true }
  ],
  mana: {
    curva: [
      { label: "CMC 1", qtd: 10 },
      { label: "CMC 2", qtd: 27 },
      { label: "CMC 3", qtd: 19 },
      { label: "CMC 4", qtd: 5 },
      { label: "CMC 5", qtd: 2 },
      { label: "CMC 6", qtd: 1 },
      { label: "7+", qtd: 1 }
    ],
    pips: [
      { cor: "Preto (B)", pips: 42, pctPips: 60, pctFontes: 54, hex: "#2D2A32", nota: "Faltam ~2 fontes pretas rápidas nas lands." },
      { cor: "Vermelho (R)", pips: 28, pctPips: 40, pctFontes: 46, hex: "#D94E34", nota: "Cobertura vermelha confortável (acima da demanda)." }
    ],
    hipergeometrica: [
      { label: "2+ Terrenos na mão inicial (7 cartas)", valor: "77,6%" },
      { label: "Jogada garantida no Turno 1", valor: "53,3%" },
      { label: "2+ jogadas nos Turnos 1 e 2", valor: "80,8%" }
    ],
    ramp: [
      "Ramp Tradicional (Pedras): 8 (Sol Ring, Arcane Signet, Rakdos Signet...)",
      "Ramp de Sinergia (Tesouros): 3 (Shambling Ghast, Warren Soultrader...)",
      "Mana de Sacrifício & Rituais: 2 (Dark Ritual, Priest of Forgotten Gods)"
    ],
    landsSugeridas: [
      { nome: "Shadowblood Ridge", precoBRL: 4.5, motivo: "Filtra B e R sem entrar virada a partir do Turno 2." },
      { nome: "Smoldering Marsh", precoBRL: 6.0, motivo: "Dual com tipos básicos; entra desvirada com 2+ básicas." },
      { nome: "Foreboding Ruins", precoBRL: 3.5, motivo: "Substitui tapland pura mantendo as duas cores." }
    ]
  },
  // Os 4 níveis com rótulos funcionais e respeitosos (sem chamar cartas amadas de "lixo")
  tiers: {
    nucleo: {
      id: "nucleo",
      label: "Núcleo do Deck",
      sub: "Sem melhorias necessárias",
      badgeClass: "badge-good"
    },
    upgrade: {
      id: "upgrade",
      label: "Funciona, mas tem upgrade",
      sub: "Bom no mesmo bracket, dá para lapidar",
      badgeClass: "badge-mid"
    },
    trocar: {
      id: "trocar",
      label: "Trocar (mesma função)",
      sub: "Faz o papel, mas há opção mais eficiente",
      badgeClass: "badge-warn"
    },
    corte: {
      id: "corte",
      label: "Fora do plano / Corte",
      sub: "Baixa sinergia ou banida — melhor tirar",
      badgeClass: "badge-cut"
    }
  },
  cartas: [
    {
      id: "ob-all-will",
      nome: "All Will Be One",
      cmc: 5,
      papel: "Finalizador / Combo",
      tier: "nucleo",
      nota: 96,
      criterios: { papel: 29, sinergia: 30, mana: 22, bracket: 15 },
      precoBRL: 68,
      economiaBRL: 0,
      diagnostico: "Combo direto com Ob Nixilis: qualquer 1 de dano fecha o loop de marcadores +1/+1 e dano.",
      acaoSugerida: "Manter no núcleo. Sem substituição recomendada."
    },
    {
      id: "mayhem-devil",
      nome: "Mayhem Devil",
      cmc: 3,
      papel: "Sinergia / Ping",
      tier: "nucleo",
      nota: 95,
      criterios: { papel: 28, sinergia: 30, mana: 23, bracket: 14 },
      precoBRL: 9,
      economiaBRL: 0,
      diagnostico: "Motor principal do deck: cada sacrifício na mesa gera exatamente 1 de dano e dispara o comandante.",
      acaoSugerida: "Peça insubstituível de baixo custo."
    },
    {
      id: "blood-artist",
      nome: "Blood Artist",
      cmc: 2,
      papel: "Dreno / Payoff",
      tier: "nucleo",
      nota: 91,
      criterios: { papel: 27, sinergia: 28, mana: 23, bracket: 13 },
      precoBRL: 14,
      economiaBRL: 0,
      diagnostico: "Pings de 1 de dano no oponente a cada criatura morta, alimentando Ob Nixilis mesmo em bloqueios.",
      acaoSugerida: "Manter."
    },
    {
      id: "sol-ring",
      nome: "Sol Ring",
      cmc: 1,
      papel: "Rampa",
      tier: "nucleo",
      nota: 94,
      criterios: { papel: 30, sinergia: 24, mana: 25, bracket: 15 },
      precoBRL: 8,
      economiaBRL: 0,
      diagnostico: "Aceleração padrão do formato; coloca o comandante em campo no Turno 2.",
      acaoSugerida: "Manter."
    },
    {
      id: "sheoldred",
      nome: "Sheoldred, the Apocalypse",
      cmc: 4,
      papel: "Punição / Vida",
      tier: "nucleo",
      nota: 88,
      criterios: { papel: 25, sinergia: 27, mana: 22, bracket: 14 },
      precoBRL: 390,
      economiaBRL: 342,
      diagnostico: "Muito forte, mas atenção: perde 2 de vida (e não 1) na compra, então NÃO dispara Ob Nixilis.",
      acaoSugerida: "Se quiser economizar R$ 342, Razorkin Needlehead (R$ 48) causa exatamente 1 de dano e dispara o comandante."
    },
    {
      id: "orcish-bowmasters",
      nome: "Orcish Bowmasters",
      cmc: 2,
      papel: "Ping / Game Changer",
      tier: "nucleo",
      nota: 93,
      criterios: { papel: 28, sinergia: 30, mana: 24, bracket: 11 },
      precoBRL: 210,
      economiaBRL: 198,
      diagnostico: "Game Changer de altíssima sinergia (1 de dano por compra). Puxa o deck para Bracket 3.",
      acaoSugerida: "Troca budget possível: Scytheclaw Raptor / Kediss ou Fate Unraveler (reduz bracket se tirar GCs)."
    },
    {
      id: "agatha-cauldron",
      nome: "Agatha's Soul Cauldron",
      cmc: 2,
      papel: "Recursão / Valor",
      tier: "nucleo",
      nota: 86,
      criterios: { papel: 25, sinergia: 26, mana: 22, bracket: 13 },
      precoBRL: 165,
      economiaBRL: 153,
      diagnostico: "Aproveita os marcadores +1/+1 do comandante e dá utilidade de cemitério.",
      acaoSugerida: "Versão budget funcional: Unlicensed Hearse (R$ 12) mantém hate de cemitério sem perder ritmo."
    },
    {
      id: "deflecting-swat",
      nome: "Deflecting Swat",
      cmc: 3,
      papel: "Proteção",
      tier: "nucleo",
      nota: 90,
      criterios: { papel: 28, sinergia: 24, mana: 25, bracket: 13 },
      precoBRL: 195,
      economiaBRL: 185,
      diagnostico: "Protege Ob Nixilis com custo 0 enquanto ele está na mesa.",
      acaoSugerida: "Alternativa budget: Bolt Bend (R$ 10) custa {R} com o comandante em campo."
    },
    {
      id: "zulaport",
      nome: "Zulaport Cutthroat",
      cmc: 2,
      papel: "Dreno / Payoff",
      tier: "nucleo",
      nota: 85,
      criterios: { papel: 25, sinergia: 26, mana: 22, bracket: 12 },
      precoBRL: 7,
      economiaBRL: 0,
      diagnostico: "Redundância barata para dreno coletivo de 1 de vida por morte.",
      acaoSugerida: "Manter."
    },
    {
      id: "deadly-dispute",
      nome: "Deadly Dispute",
      cmc: 2,
      papel: "Compra / Sacrifício",
      tier: "nucleo",
      nota: 89,
      criterios: { papel: 28, sinergia: 27, mana: 22, bracket: 12 },
      precoBRL: 6,
      economiaBRL: 0,
      diagnostico: "Compra 2 cartas e gera Tesouro sacrificando fodder ou ficha.",
      acaoSugerida: "Manter."
    },
    {
      id: "faithless-looting",
      nome: "Faithless Looting",
      cmc: 1,
      papel: "Seleção de Mão",
      tier: "upgrade",
      nota: 74,
      criterios: { papel: 21, sinergia: 20, mana: 22, bracket: 11 },
      precoBRL: 3,
      economiaBRL: 0,
      diagnostico: "Boa seleção T1, mas gera desvantagem de cartas (-1 na mão) sem grande payoff de cemitério no deck.",
      acaoSugerida: "Upgrade no mesmo bracket: Night's Whisper (R$ 6) ou Deadly Dispute extra."
    },
    {
      id: "rakdos-signet",
      nome: "Rakdos Signet",
      cmc: 2,
      papel: "Rampa",
      tier: "upgrade",
      nota: 76,
      criterios: { papel: 24, sinergia: 18, mana: 21, bracket: 13 },
      precoBRL: 5,
      economiaBRL: 0,
      diagnostico: "Funciona bem, mas exige {1} aberto para filtrar cores no turno em que entra.",
      acaoSugerida: "Upgrade limpo: Talisman of Indulgence (R$ 12) gera mana imediatamente e o dano de 1 não atrapalha."
    },
    {
      id: "whip-of-erebos",
      nome: "Whip of Erebos",
      cmc: 4,
      papel: "Recursão / Vida",
      tier: "upgrade",
      nota: 66,
      criterios: { papel: 20, sinergia: 17, mana: 17, bracket: 12 },
      precoBRL: 22,
      economiaBRL: 14,
      diagnostico: "CMC 4 pesado para reanimar só por 1 turno e exilar o alvo; poucas criaturas grandes para aproveitar.",
      acaoSugerida: "Upgrade direto: Unearth (R$ 4) ou Phyrexian Reclamation (R$ 18) para reciclar peças baratas."
    },
    {
      id: "gray-merchant",
      nome: "Gray Merchant of Asphodel",
      cmc: 5,
      papel: "Finalizador",
      tier: "trocar",
      nota: 55,
      criterios: { papel: 18, sinergia: 15, mana: 12, bracket: 10 },
      precoBRL: 4,
      economiaBRL: 0,
      diagnostico: "Devoção a preto do deck é moderada e CMC 5 compete com o pico de jogo; drena um valor único em vez de 1 de dano repetido.",
      acaoSugerida: "Trocar na mesma função: Coruscation Mage ou Syr Konrad / Impact Tremors mantém pings contínuos."
    },
    {
      id: "rakdos-guildgate",
      nome: "Rakdos Guildgate",
      cmc: 0,
      papel: "Terreno",
      tier: "trocar",
      nota: 44,
      criterios: { papel: 16, sinergia: 8, mana: 10, bracket: 10 },
      precoBRL: 0.5,
      economiaBRL: 0,
      diagnostico: "Entra sempre virada sem nenhum benefício adicional, atrasando Ob Nixilis do Turno 3 para o 4.",
      acaoSugerida: "Trocar por Smoldering Marsh (R$ 6) ou Shadowblood Ridge (R$ 4,50)."
    },
    {
      id: "temple-of-malice",
      nome: "Temple of Malice",
      cmc: 0,
      papel: "Terreno",
      tier: "trocar",
      nota: 51,
      criterios: { papel: 18, sinergia: 10, mana: 12, bracket: 11 },
      precoBRL: 2,
      economiaBRL: 0,
      diagnostico: "Scry 1 ajuda pouco frente ao atraso de entrar sempre virada num deck de CMC 2,55.",
      acaoSugerida: "Trocar por Foreboding Ruins (R$ 3,50) ou Dragonskull Summit (R$ 9)."
    },
    {
      id: "diabolic-tutor",
      nome: "Diabolic Tutor",
      cmc: 4,
      papel: "Tutor",
      tier: "corte",
      nota: 34,
      criterios: { papel: 14, sinergia: 8, mana: 6, bracket: 6 },
      precoBRL: 2,
      economiaBRL: 0,
      diagnostico: "CMC 4 em feitiço trava o turno inteiro em um deck de curva rápida (Bracket 3).",
      acaoSugerida: "Cortar e abrir espaço para Wipe (Toxic Deluge / Blasphemous Act) que está zerada no deck."
    },
    {
      id: "dockside",
      nome: "Dockside Extortionist",
      cmc: 2,
      papel: "BANIDA",
      tier: "corte",
      nota: 0,
      criterios: { papel: 0, sinergia: 0, mana: 0, bracket: 0 },
      precoBRL: 0,
      economiaBRL: 0,
      diagnostico: "CARTA BANIDA no formato Commander desde set/2024. O deck está ilegal para jogo até a troca.",
      acaoSugerida: "Corte obrigatório: substituir por Warren Soultrader (R$ 38) ou Impulsive Pilferer (R$ 2)."
    }
  ],
  trocasBudget: {
    sem_perda: [
      {
        id: "sw-dockside",
        sai: "Dockside Extortionist",
        saiPreco: 0,
        entra: "Impulsive Pilferer",
        entraPreco: 2,
        forca: "Troca Obrigatória (Banida)",
        forcaClass: "badge-cut",
        bracketInfo: "Torna o deck legal",
        motivo: "Remove carta banida mantendo geração de Tesouro com corpo sacrificável de CMC 1.",
        checked: true
      },
      {
        id: "sw-swat",
        sai: "Deflecting Swat",
        saiPreco: 195,
        entra: "Bolt Bend",
        entraPreco: 10,
        forca: "Quase igual (custa {R})",
        forcaClass: "badge-good",
        bracketInfo: "Mantém Bracket 3",
        motivo: "Com Ob Nixilis (poder 4) em campo, Bolt Bend custa apenas {R} e redireciona remoções.",
        checked: true
      },
      {
        id: "sw-sheoldred",
        sai: "Sheoldred, the Apocalypse",
        saiPreco: 390,
        entra: "Razorkin Needlehead",
        entraPreco: 48,
        forca: "Melhor sinergia c/ Cmd",
        forcaClass: "badge-good",
        bracketInfo: "Mantém Bracket 3",
        motivo: "Sheoldred causa perda de 2 vidas (não dispara Ob Nixilis). Razorkin causa 1 de dano e ativa o gatilho.",
        checked: true
      }
    ],
    equilibrado: [
      {
        id: "sw-cauldron",
        sai: "Agatha's Soul Cauldron",
        saiPreco: 165,
        entra: "Unlicensed Hearse",
        entraPreco: 12,
        forca: "Pequena perda de valor",
        forcaClass: "badge-warn",
        bracketInfo: "Mantém Bracket 3",
        motivo: "Mantém controle de cemitério em custo 2 com economia expressiva de R$ 153.",
        checked: true
      }
    ],
    maxima: [
      {
        id: "sw-bowmasters",
        sai: "Orcish Bowmasters",
        saiPreco: 210,
        entra: "Fate Unraveler",
        entraPreco: 5,
        forca: "Perda moderada (CMC 2→4)",
        forcaClass: "badge-warn",
        bracketInfo: "Reduz 1 Game Changer",
        motivo: "Preserva punição por compra com 1 de dano, economiza R$ 205 e reduz a contagem de Game Changers.",
        checked: false
      }
    ]
  },
  trocasUpgrade: [
    {
      id: "up-dockside",
      sai: "Dockside Extortionist",
      saiPreco: 0,
      entra: "Warren Soultrader",
      entraPreco: 38,
      forca: "Legal + Sac Outlet",
      forcaClass: "badge-good",
      bracketInfo: "Mantém Bracket 3",
      motivo: "Substitui a banida com um sac outlet livre que gera Tesouros e alimenta Blood Artist.",
      checked: true
    },
    {
      id: "up-tutor",
      sai: "Diabolic Tutor",
      saiPreco: 2,
      entra: "Blasphemous Act",
      entraPreco: 14,
      forca: "Preenche gap (0 Wipes)",
      forcaClass: "badge-good",
      bracketInfo: "Mantém Bracket 3",
      motivo: "O deck tem 0 remoções em massa. Corta tutor lento de CMC 4 por uma wipe eficiente de {R}.",
      checked: true
    },
    {
      id: "up-signet",
      sai: "Rakdos Signet",
      saiPreco: 5,
      entra: "Talisman of Indulgence",
      entraPreco: 12,
      forca: "+Ritmo Turno 2",
      forcaClass: "badge-good",
      bracketInfo: "Mantém Bracket 3",
      motivo: "Gera mana imediatamente ao entrar em jogo sem travar {1} para ativação.",
      checked: true
    },
    {
      id: "up-gate",
      sai: "Rakdos Guildgate",
      saiPreco: 0.5,
      entra: "Shadowblood Ridge",
      entraPreco: 4.5,
      forca: "Elimina tapland pura",
      forcaClass: "badge-good",
      bracketInfo: "Mantém Bracket 3",
      motivo: "Melhora consistência da curva T2/T3 sem aumentar o bracket.",
      checked: true
    }
  ],
  trocasSubirBracket: [
    {
      id: "sb-tutor",
      sai: "Diabolic Tutor",
      saiPreco: 2,
      entra: "Demonic Tutor",
      entraPreco: 215,
      forca: "Game Changer / Staple Top",
      forcaClass: "badge-warn",
      bracketInfo: "Sobe / Pressiona Bracket (+GC)",
      motivo: "Troca tutor de CMC 4 por tutor incondicional de CMC 2 (Game Changer).",
      checked: true
    }
  ]
};

// ==========================================================================
// ESTADO DA INTERFACE DO WIREFRAME
// ==========================================================================
const state = {
  screen: "entrada",
  viewport: "desktop",
  showNotes: true,
  inputTab: "colar",
  deckTexto: DECK_EXEMPLO_TXT,
  deckUrl: "https://www.moxfield.com/decks/j-0aJlxuOUm9FnKRvJcfZw",
  exemplos: [],
  selectedExemplo: "",
  carregando: false,
  motorConectado: false,
  bracketOverride: null,
  notaFiltro: "todos", // todos | nucleo | upgrade | trocar | corte
  apenasEconomia: false,
  ordenacao: "nota_desc",
  buscaCarta: "",
  trocaModo: "budget", // budget | upgrade | subir_bracket
  degrauBudget: "equilibrado", // sem_perda | equilibrado | maxima
  selectedCardId: null,
  drawerSubModo: "mesmo_bracket",
  drawerSubCache: {}
};

const IS_HTTP = window.location.protocol.startsWith("http");

// ==========================================================================
// HELPERS
// ==========================================================================
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function formatBRL(v) {
  return "R$ " + Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
}

function ligaLink(nome) {
  return "https://www.ligamagic.com.br/?view=cards/card&card=" + encodeURIComponent(nome);
}

function showToast(msg) {
  const el = $("#wfToast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => { el.hidden = true; }, 2600);
}

function escHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderThumb(url, nome, cls = "card-thumb-sm") {
  if (url) {
    return `<img class="${cls}" src="${escHtml(url)}" alt="${escHtml(nome)}" loading="lazy" />`;
  }
  return `<div class="${cls} card-thumb-ph">MTG</div>`;
}

function getActiveSwaps() {
  if (state.trocaModo === "upgrade") return DECK_DATA.trocasUpgrade || [];
  if (state.trocaModo === "subir_bracket") return DECK_DATA.trocasSubirBracket || [];
  const list = [...(DECK_DATA.trocasBudget.sem_perda || [])];
  if (state.degrauBudget === "equilibrado" || state.degrauBudget === "maxima") {
    list.push(...(DECK_DATA.trocasBudget.equilibrado || []));
  }
  if (state.degrauBudget === "maxima") {
    list.push(...(DECK_DATA.trocasBudget.maxima || []));
  }
  return list;
}

// ==========================================================================
// RENDERIZAÇÃO DE TELAS
// ==========================================================================
function setScreen(screenName) {
  state.screen = screenName;
  $$(".wf-tab, .subnav-link, .mob-nav-btn").forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.screen === screenName);
  });
  const countChip = $(".count-chip");
  if (countChip) countChip.textContent = String(DECK_DATA.cartas.length);
  $("#appDeckCrumb").textContent =
    screenName === "entrada"
      ? (state.motorConectado ? "Motor Python conectado · Sem login obrigatório" : "Novo deck · Sem login obrigatório")
      : `${DECK_DATA.comandante} · ${DECK_DATA.totalCartas}/100 cartas`;
  renderScreen();
}

function renderScreen() {
  const container = $("#appContent");
  switch (state.screen) {
    case "entrada":
      container.innerHTML = renderEntrada();
      bindEntrada();
      break;
    case "visao-geral":
      container.innerHTML = renderVisaoGeral();
      bindVisaoGeral();
      break;
    case "notas":
      container.innerHTML = renderNotas();
      bindNotas();
      break;
    case "trocas":
      container.innerHTML = renderTrocas();
      bindTrocas();
      break;
    case "mana":
      container.innerHTML = renderMana();
      break;
    case "pos-mvp":
      container.innerHTML = renderPosMvp();
      bindPosMvp();
      break;
  }
}

// TELA 1: ENTRADA
function renderEntrada() {
  return `
    <div class="product-note">
      <strong>Nota de Produto (Pesquisa):</strong> Importação por texto é a via primária garantida (Moxfield/LigaMagic bloqueiam bots com 403). Sem login antes da primeira análise.
    </div>

    <div class="section-head">
      <div>
        <h1>Analise seu deck de Commander em R$</h1>
        <p class="section-sub">Bracket oficial (1 a 5), curva de mana, notas carta a carta e trocas budget em segundos.</p>
      </div>
    </div>

    <div class="grid-2">
      <section class="wf-card">
        <div class="input-tabs" role="tablist">
          <button class="pill-tab ${state.inputTab === "colar" ? "is-active" : ""}" data-it="colar">Colar Lista</button>
          <button class="pill-tab ${state.inputTab === "link" ? "is-active" : ""}" data-it="link">Link do Deck</button>
          <button class="pill-tab ${state.inputTab === "arquivo" ? "is-active" : ""}" data-it="arquivo">Importar .txt / Digitar</button>
        </div>

        ${state.inputTab === "colar" ? `
          <label class="field-label" for="deckInputArea">Cole sua lista (Moxfield, Archidekt, LigaMagic ou MTGO)</label>
          <textarea id="deckInputArea" class="wf-textarea" rows="10" placeholder="1 Ob Nixilis, Captive Kingpin&#10;1 Sol Ring&#10;...">${state.deckTexto}</textarea>
        ` : state.inputTab === "link" ? `
          <label class="field-label" for="deckUrlInput">URL pública do deck (Moxfield / Archidekt / LigaMagic)</label>
          <input id="deckUrlInput" class="wf-input" type="url" placeholder="https://www.moxfield.com/decks/..." value="${state.deckUrl}" />
          <div class="alert-banner alert-info" style="margin-top: 10px; margin-bottom: 0;">
            <span style="font-size:12px;"><strong>Fallback automático:</strong> Se o site de origem bloquear a leitura automática (Cloudflare 403), você pode colar o texto exportado em 1 clique.</span>
          </div>
        ` : `
          <label class="field-label" for="deckFileInput">Selecione um arquivo .txt ou digite carta por carta</label>
          <input id="deckFileInput" class="wf-input" type="file" accept=".txt" />
          <textarea id="deckInputArea" class="wf-textarea" rows="7" style="margin-top:10px;">${state.deckTexto}</textarea>
        `}

        <div class="entrada-actions">
          ${state.exemplos.length > 0 ? `
            <select id="exemploSelect" class="wf-input" style="width:auto; max-width:240px; padding:7px 10px; font-size:12.5px;">
              ${state.exemplos.map((ex) => `<option value="${ex.id}" ${ex.id === state.selectedExemplo ? "selected" : ""}>Exemplo: ${ex.nome}</option>`).join("")}
            </select>
          ` : `
            <button class="btn-secondary" id="btnLoadExample">Carregar Exemplo (Ob Nixilis)</button>
          `}
          <button class="btn-primary" id="btnRunAnalysis" ${state.carregando ? "disabled" : ""}>
            ${state.carregando ? "Analisando tese, sinergias e 100 cartas (IA + Scryfall)..." : "Analisar Deck Grátis →"}
          </button>
        </div>
      </section>

      <aside class="wf-card wf-card-mint">
        <div class="wf-card-title">O que você recebe na análise do MVP</div>
        <ul class="promises-list">
          <li><span class="dot">01.</span><span><strong>Preço estimado em R$:</strong> cálculo transparente em reais (Scryfall × PTAX) + links diretos na LigaMagic.</span></li>
          <li><span class="dot">02.</span><span><strong>Bracket (1 a 5) com evidências:</strong> Game Changers, combos de 2 cartas e velocidade do deck, com opção de ajuste manual.</span></li>
          <li><span class="dot">03.</span><span><strong>Análise de Mana e Cores:</strong> proporção exata de pips vs. fontes nas lands e chance hipergeométrica de mão inicial.</span></li>
          <li><span class="dot">04.</span><span><strong>Todas as cartas ordenadas por nota:</strong> 4 níveis claros do que manter, melhorar, substituir ou cortar.</span></li>
          <li><span class="dot">05.</span><span><strong>Budget &amp; Upgrades no Bracket:</strong> trocas que economizam reais ou otimizam sem mudar o nível da sua mesa.</span></li>
        </ul>
      </aside>
    </div>
  `;
}

function bindEntrada() {
  $$("[data-it]").forEach((b) => {
    b.addEventListener("click", () => {
      state.inputTab = b.dataset.it;
      renderScreen();
    });
  });
  const ta = $("#deckInputArea");
  if (ta) {
    ta.addEventListener("input", (e) => { state.deckTexto = e.target.value; });
  }
  const urlInp = $("#deckUrlInput");
  if (urlInp) {
    urlInp.addEventListener("input", (e) => { state.deckUrl = e.target.value; });
  }
  const fileInp = $("#deckFileInput");
  if (fileInp) {
    fileInp.addEventListener("change", (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      const reader = new FileReader();
      reader.onload = () => {
        state.deckTexto = String(reader.result || "");
        renderScreen();
        showToast(`Arquivo ${f.name} carregado.`);
      };
      reader.readAsText(f);
    });
  }
  const exSel = $("#exemploSelect");
  if (exSel) {
    exSel.addEventListener("change", (e) => {
      const ex = state.exemplos.find((x) => x.id === e.target.value);
      if (ex) {
        state.selectedExemplo = ex.id;
        state.deckTexto = ex.texto;
        state.inputTab = "colar";
        renderScreen();
        showToast(`Exemplo "${ex.nome}" carregado.`);
      }
    });
  }
  const btnLoad = $("#btnLoadExample");
  if (btnLoad) {
    btnLoad.addEventListener("click", () => {
      state.deckTexto = DECK_EXEMPLO_TXT;
      state.inputTab = "colar";
      renderScreen();
      showToast("Lista de exemplo (Ob Nixilis) carregada.");
    });
  }
  $("#btnRunAnalysis").addEventListener("click", async () => {
    if (!IS_HTTP) {
      setScreen("visao-geral");
      showToast("Modo offline (file://): exibindo exemplo embutido.");
      return;
    }

    state.carregando = true;
    renderScreen();
    try {
      if (state.inputTab === "link") {
        const respLink = await fetch("/api/importar-link", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: state.deckUrl }),
        });
        const linkData = await respLink.json();
        if (!linkData.ok) {
          state.carregando = false;
          state.inputTab = "colar";
          renderScreen();
          showToast(linkData.erro || "Não foi possível ler o link; cole a lista aqui.");
          return;
        }
        state.deckTexto = linkData.texto;
      }

      const resp = await fetch("/api/analisar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texto: state.deckTexto, bracket_override: state.bracketOverride }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Falha ao rodar análise no motor.");
      }
      DECK_DATA = await resp.json();
      state.bracketOverride = null;
      state.notaFiltro = "todos";
      state.drawerSubCache = {};
      state.carregando = false;
      setScreen("visao-geral");
      showToast(`Motor real concluiu: ${DECK_DATA.totalCartas} cartas analisadas.`);
    } catch (err) {
      state.carregando = false;
      renderScreen();
      showToast(err.message || "Erro ao conectar com o motor Python.");
    }
  });
}

// TELA 2: VISÃO GERAL
function renderVisaoGeral() {
  const bAtual = state.bracketOverride || DECK_DATA.bracketDetectado;
  const counts = { nucleo: 0, upgrade: 0, trocar: 0, corte: 0 };
  DECK_DATA.cartas.forEach((c) => { counts[c.tier] = (counts[c.tier] || 0) + 1; });
  const ecoPotencial =
    typeof DECK_DATA.economiaPotencialBRL === "number"
      ? DECK_DATA.economiaPotencialBRL
      : [...(DECK_DATA.trocasBudget.sem_perda || []), ...(DECK_DATA.trocasBudget.equilibrado || []), ...(DECK_DATA.trocasBudget.maxima || [])]
          .reduce((acc, s) => acc + Math.max(0, s.saiPreco - s.entraPreco), 0);
  const banidas = DECK_DATA.banidas || [];
  const mao2Lands = (DECK_DATA.mana.hipergeometrica?.[0]?.valor) || "—";
  const coresPips = (DECK_DATA.cores || []).map((c) => `<span class="pip pip-${c}">${c}</span>`).join("");

  return `
    <div class="product-note">
      <strong>Nota de Produto:</strong> Custo total em R$ (#1 do ranking) e Bracket (#1 em votos de topo) abrem a tela juntos. Banner vermelho alerta carta banida logo no topo.
    </div>

    <div class="deck-banner">
      <div>
        <div style="font-size:11px; color:#32C5BE; font-weight:700; letter-spacing:0.06em;">COMANDANTE · ${DECK_DATA.custo || "—"}</div>
        <h1>${DECK_DATA.comandante}
          <span class="mana-pips-inline">${coresPips}</span>
        </h1>
        <div style="font-size:12.5px; opacity:0.88; margin-top:3px;">${DECK_DATA.totalCartas}/100 cartas · ${DECK_DATA.terrenos} Terrenos · ${DECK_DATA.magicas} Mágicas · Arquétipo: ${DECK_DATA.arquetipo || "Geral"}</div>
      </div>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn-cyan" data-jump-screen="notas">Ver Cartas por Nota</button>
        <button class="btn-primary" data-jump-screen="trocas">Economizar até ${formatBRL(ecoPotencial)}</button>
      </div>
    </div>

    ${banidas.length > 0 ? `
      <div class="alert-banner alert-danger">
        <div>
          <strong>${banidas.length} Carta(s) Banida(s) no Formato:</strong> <em>${banidas.join(", ")}</em> — o deck está irregular até ser substituída.
        </div>
        <button class="btn-secondary" data-jump-screen="trocas" style="padding:5px 10px; font-size:12px;">Ver Substituição</button>
      </div>
    ` : ""}

    <div class="grid-4" style="margin-bottom:14px;">
      <div class="wf-card">
        <div class="wf-card-title">Bracket Oficial (1–5)</div>
        <div class="kpi-value">Bracket ${bAtual}</div>
        <div class="kpi-meta">${DECK_DATA.bracketNomes[bAtual]}</div>
        <div class="kpi-meta"><strong>Fechamento constante:</strong> ${DECK_DATA.turnoVitoria || "6–7 turnos"}</div>
        <div style="margin-top:10px;">
          <label class="field-label" for="bracketAdjust" style="font-size:11px;">Não é esse? Ajustar bracket-alvo:</label>
          <select id="bracketAdjust" class="wf-input" style="padding:5px 8px; font-size:12px;">
            ${[1,2,3,4,5].map((n) => `<option value="${n}" ${n === bAtual ? "selected" : ""}>Bracket ${n} ${n === DECK_DATA.bracketDetectado ? "(detectado)" : ""}</option>`).join("")}
          </select>
        </div>
      </div>

      <div class="wf-card">
        <div class="wf-card-title">Custo Estimado em R$</div>
        <div class="kpi-value">${formatBRL(DECK_DATA.precoEstimadoBRL)}</div>
        <div class="kpi-meta">Estimativa Scryfall × PTAX · <span class="badge badge-budget">Economia até ${formatBRL(ecoPotencial)}</span></div>
      </div>

      <div class="wf-card">
        <div class="wf-card-title">Saúde de Mana</div>
        <div class="kpi-value">CMC ${DECK_DATA.cmcMedio.toFixed(2).replace(".", ",")}</div>
        <div class="kpi-meta">${DECK_DATA.terrenos} Terrenos · <strong>${mao2Lands}</strong> de abrir com 2+ lands · ${DECK_DATA.mana.alerta || "Ver aba Mana"}</div>
      </div>

      <div class="wf-card">
        <div class="wf-card-title">Diagnóstico por Nota</div>
        <div class="tier-bar-list">
          <button class="tier-bar-btn" data-filter-jump="nucleo"><span>Núcleo do Deck</span><span class="badge badge-good">${counts.nucleo}</span></button>
          <button class="tier-bar-btn" data-filter-jump="upgrade"><span>Tem Upgrade</span><span class="badge badge-mid">${counts.upgrade}</span></button>
          <button class="tier-bar-btn" data-filter-jump="trocar"><span>Trocar (Função)</span><span class="badge badge-warn">${counts.trocar}</span></button>
          <button class="tier-bar-btn" data-filter-jump="corte"><span>Corte / Banida</span><span class="badge badge-cut">${counts.corte}</span></button>
        </div>
      </div>
    </div>

    <div class="grid-2">
      <section class="wf-card">
        <div class="wf-card-title">Por que Bracket ${bAtual}? (Evidências transparentes)</div>
        <ul class="promises-list">
          ${DECK_DATA.evidenciasBracket.map((ev) => `<li><span class="dot">•</span><span>${ev}</span></li>`).join("")}
        </ul>
      </section>

      <section class="wf-card">
        <div class="wf-card-title">Cobertura de Papéis no Deck (Gaps Detectados)</div>
        <div class="role-grid">
          ${DECK_DATA.papeis.map((p) => `
            <div class="role-pill-card ${p.ok ? "" : "is-gap"}">
              <div style="font-size:11px; color:var(--c-text-muted);">${p.nome}</div>
              <div style="font-size:18px; font-weight:700; color:var(--c-midnight);">${p.qtd} <span style="font-size:11px; font-weight:500;">(meta ${p.meta})</span></div>
            </div>
          `).join("")}
        </div>
      </section>
    </div>

    ${DECK_DATA.tese && DECK_DATA.tese.plano_central ? `
      <section class="wf-card wf-card-mint" style="margin-top:14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:8px;">
          <div class="wf-card-title" style="margin-bottom:0;">Tese do Deck &amp; Linhas de Vitória (Visão do Todo)</div>
          ${DECK_DATA.tese.modelo_ia ? `<span class="badge badge-neutral">Auditoria: ${escHtml(DECK_DATA.tese.modelo_ia)}</span>` : ""}
        </div>
        <p style="font-size:13px; margin-bottom:6px;"><strong>Plano Central:</strong> ${escHtml(DECK_DATA.tese.plano_central)}</p>
        ${DECK_DATA.tese.postura ? `<p style="font-size:12.5px; margin-bottom:6px;"><strong>Postura &amp; Controle:</strong> ${escHtml(DECK_DATA.tese.postura)}</p>` : ""}
        ${DECK_DATA.tese.gatilho_comandante ? `<p style="font-size:12.5px; color:var(--c-text-muted); margin-bottom:8px;"><strong>Equação do Comandante:</strong> ${escHtml(DECK_DATA.tese.gatilho_comandante)}</p>` : ""}
        <div class="grid-2">
          <div>
            <div style="font-size:11.5px; font-weight:700; color:var(--c-midnight); margin-bottom:4px;">Maneiras de Ganhar (Wincons)</div>
            <ul class="promises-list" style="margin-top:0;">
              ${(DECK_DATA.tese.linhas_vitoria || []).map((w) => `<li><span class="dot">★</span><span>${escHtml(w)}</span></li>`).join("")}
            </ul>
          </div>
          <div>
            <div style="font-size:11.5px; font-weight:700; color:var(--c-midnight); margin-bottom:4px;">Gargalos do Deck</div>
            <ul class="promises-list" style="margin-top:0;">
              ${(DECK_DATA.tese.gargalos || []).map((g) => `<li><span class="dot">!</span><span>${escHtml(g)}</span></li>`).join("")}
            </ul>
          </div>
        </div>
      </section>
    ` : ""}
  `;
}

function bindVisaoGeral() {
  $$("[data-jump-screen]").forEach((b) => {
    b.addEventListener("click", () => setScreen(b.dataset.jumpScreen));
  });
  $$("[data-filter-jump]").forEach((b) => {
    b.addEventListener("click", () => {
      state.notaFiltro = b.dataset.filterJump;
      setScreen("notas");
    });
  });
  $("#bracketAdjust").addEventListener("change", (e) => {
    state.bracketOverride = Number(e.target.value);
    renderScreen();
    showToast(`Bracket-alvo ajustado para Bracket ${state.bracketOverride}.`);
  });
}

// TELA 3: CARTAS POR NOTA
function renderNotas() {
  const tierOrder = { corte: 0, trocar: 1, upgrade: 2, nucleo: 3 };
  let lista = DECK_DATA.cartas.filter((c) => {
    if (state.notaFiltro !== "todos" && c.tier !== state.notaFiltro) return false;
    if (state.apenasEconomia && c.economiaBRL <= 0) return false;
    if (state.buscaCarta && !c.nome.toLowerCase().includes(state.buscaCarta.toLowerCase())) return false;
    return true;
  });

  lista.sort((a, b) => {
    if (state.ordenacao === "nota_asc") return a.nota - b.nota;
    if (state.ordenacao === "nota_desc") return b.nota - a.nota;
    if (state.ordenacao === "economia_desc") return b.economiaBRL - a.economiaBRL;
    if (state.ordenacao === "preco_desc") return b.precoBRL - a.precoBRL;
    if (state.ordenacao === "cmc_asc") return a.cmc - b.cmc;
    return tierOrder[a.tier] - tierOrder[b.tier];
  });

  return `
    <div class="product-note">
      <strong>Nota de Produto:</strong> Separação explícita entre <em>Nota de Encaixe (4 níveis)</em> e <em>Selo de Economia em R$</em>. Clicar em qualquer carta abre os 4 critérios objetivos da nota.
    </div>

    <div class="section-head">
      <div>
        <h2>Cartas Ordenadas por Nota no Deck</h2>
        <p class="section-sub">${DECK_DATA.cartas.length} cartas avaliadas (sem terrenos básicos) — clique em uma linha para inspecionar os critérios.</p>
      </div>
    </div>

    <div class="filter-bar">
      <div class="filter-pills">
        <button class="filter-pill ${state.notaFiltro === "todos" ? "is-active" : ""}" data-nf="todos">Todas (${DECK_DATA.cartas.length})</button>
        <button class="filter-pill ${state.notaFiltro === "nucleo" ? "is-active" : ""}" data-nf="nucleo">Núcleo do Deck</button>
        <button class="filter-pill ${state.notaFiltro === "upgrade" ? "is-active" : ""}" data-nf="upgrade">Tem Upgrade</button>
        <button class="filter-pill ${state.notaFiltro === "trocar" ? "is-active" : ""}" data-nf="trocar">Trocar (Mesma Função)</button>
        <button class="filter-pill ${state.notaFiltro === "corte" ? "is-active" : ""}" data-nf="corte">Fora do Plano / Corte</button>
      </div>

      <div class="filter-controls">
        <label style="display:inline-flex; align-items:center; gap:5px; font-size:12px; font-weight:600; cursor:pointer;">
          <input type="checkbox" id="chkEconomia" ${state.apenasEconomia ? "checked" : ""} /> Só c/ Economia R$
        </label>
        <input id="searchCardInput" class="wf-input" style="width:160px; padding:5px 9px; font-size:12px;" placeholder="Buscar carta..." value="${state.buscaCarta}" />
        <select id="sortSelect" class="wf-input" style="width:auto; padding:5px 9px; font-size:12px;">
          <option value="nota_desc" ${state.ordenacao === "nota_desc" ? "selected" : ""}>Maior Nota (Núcleo → Corte)</option>
          <option value="nota_asc" ${state.ordenacao === "nota_asc" ? "selected" : ""}>Menor Nota (Cortes primeiro)</option>
          <option value="economia_desc" ${state.ordenacao === "economia_desc" ? "selected" : ""}>Maior Economia R$</option>
          <option value="preco_desc" ${state.ordenacao === "preco_desc" ? "selected" : ""}>Maior Preço R$</option>
          <option value="cmc_asc" ${state.ordenacao === "cmc_asc" ? "selected" : ""}>Menor CMC</option>
        </select>
      </div>
    </div>

    <div class="card-table-wrap">
      <table class="card-table">
        <thead>
          <tr>
            <th>Carta</th>
            <th>Papel</th>
            <th>CMC</th>
            <th>Classificação (4 Níveis)</th>
            <th>Nota</th>
            <th>Preço Est.</th>
            <th>Selo Budget</th>
          </tr>
        </thead>
        <tbody>
          ${lista.map((c) => {
            const t = DECK_DATA.tiers[c.tier];
            const efeitoCurto = c.oracleText ? c.oracleText.replace(/\n+/g, " · ") : c.diagnostico;
            return `
              <tr class="card-row" data-card-id="${c.id}">
                <td>
                  <div class="card-cell-wrap">
                    ${renderThumb(c.imageUri, c.nome, "card-thumb-sm")}
                    <div>
                      <strong>${escHtml(c.nome)}</strong> ${c.manaCost ? `<span style="font-size:11.5px; color:var(--c-text-muted);">${escHtml(c.manaCost)}</span>` : ""}
                      <div class="card-effect-snippet" title="${escHtml(efeitoCurto)}">${escHtml(efeitoCurto)}</div>
                    </div>
                  </div>
                </td>
                <td>${escHtml(c.papel)}</td>
                <td>${c.cmc}</td>
                <td><span class="badge ${t.badgeClass}">${t.label}</span></td>
                <td><span class="score-pill">${c.nota}/100</span></td>
                <td>${c.precoBRL > 0 ? formatBRL(c.precoBRL) : "—"}</td>
                <td>${c.economiaBRL > 0 ? `<span class="badge badge-budget">Economiza ${formatBRL(c.economiaBRL)}</span>` : `<span style="color:var(--c-text-muted); font-size:12px;">—</span>`}</td>
              </tr>
            `;
          }).join("")}
        </tbody>
      </table>
    </div>

    <div class="card-list-mobile">
      ${lista.map((c) => {
        const t = DECK_DATA.tiers[c.tier];
        const efeitoCurto = c.oracleText ? c.oracleText.replace(/\n+/g, " · ") : c.diagnostico;
        return `
          <div class="card-mob-item" data-card-id="${c.id}">
            <div class="card-mob-top">
              <div class="card-cell-wrap" style="min-width:0; flex:1;">
                ${renderThumb(c.imageUri, c.nome, "card-thumb-sm")}
                <div style="min-width:0;">
                  <strong>${escHtml(c.nome)}</strong>
                  <div style="font-size:11.5px; color:var(--c-text-muted);">${escHtml(c.papel)} · CMC ${c.cmc} · ${c.precoBRL > 0 ? formatBRL(c.precoBRL) : "Banida"}</div>
                  <div class="card-effect-snippet" style="max-width:210px;">${escHtml(efeitoCurto)}</div>
                </div>
              </div>
              <span class="score-pill">${c.nota}/100</span>
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:7px;">
              <span class="badge ${t.badgeClass}">${t.label}</span>
              ${c.economiaBRL > 0 ? `<span class="badge badge-budget">Economiza ${formatBRL(c.economiaBRL)}</span>` : ""}
            </div>
          </div>
        `;
      }).join("")}
    </div>
  `;
}

function bindNotas() {
  $$("[data-nf]").forEach((b) => {
    b.addEventListener("click", () => {
      state.notaFiltro = b.dataset.nf;
      renderScreen();
    });
  });
  $("#chkEconomia").addEventListener("change", (e) => {
    state.apenasEconomia = e.target.checked;
    renderScreen();
  });
  $("#sortSelect").addEventListener("change", (e) => {
    state.ordenacao = e.target.value;
    renderScreen();
  });
  $("#searchCardInput").addEventListener("input", (e) => {
    state.buscaCarta = e.target.value;
    renderScreen();
    $("#searchCardInput").focus();
  });
  $$("[data-card-id]").forEach((el) => {
    el.addEventListener("click", () => openCardDrawer(el.dataset.cardId));
  });
}

function renderDrawerSubstitutasList(c, candidatas, loading) {
  if (loading) {
    return `<div style="padding:12px; font-size:12.5px; color:var(--c-text-muted);">Buscando substitutas reais no Scryfall para <strong>${escHtml(c.nome)}</strong>...</div>`;
  }
  if (!candidatas || candidatas.length === 0) {
    return `<div style="padding:10px; font-size:12.5px; color:var(--c-text-muted);">Nenhuma substituta encontrada neste filtro para as cores do comandante.</div>`;
  }
  return `
    <div class="sub-cand-list">
      ${candidatas.map((cand, idx) => `
        <div class="sub-cand-card">
          ${renderThumb(cand.imageUri, cand.nome, "sub-cand-img")}
          <div style="flex:1; min-width:0;">
            <div style="display:flex; justify-content:space-between; gap:6px; align-items:flex-start;">
              <div>
                <strong style="font-size:13px;">${escHtml(cand.nome)}</strong>
                ${cand.manaCost ? `<span style="font-size:11px; color:var(--c-text-muted); margin-left:4px;">${escHtml(cand.manaCost)}</span>` : ""}
              </div>
              <span class="badge badge-budget">${formatBRL(cand.precoBRL)}</span>
            </div>
            <div style="display:flex; gap:5px; flex-wrap:wrap; margin-top:4px;">
              ${cand.gameChanger ? `<span class="badge badge-warn">Game Changer</span>` : ""}
              <span class="badge badge-neutral">CMC ${cand.cmc}</span>
            </div>
            <div class="sub-cand-effect">${escHtml(cand.oracleText || cand.typeLine || cand.motivo)}</div>
            <div style="display:flex; gap:6px; align-items:center; margin-top:8px; flex-wrap:wrap;">
              <button class="btn-cyan btn-pick-sub" data-sub-idx="${idx}" style="padding:5px 10px; font-size:11.5px;">Selecionar Troca</button>
              <a class="btn-secondary" href="${ligaLink(cand.nome)}" target="_blank" rel="noopener" style="text-decoration:none; padding:4px 8px; font-size:11.5px;">LigaMagic ↗</a>
            </div>
          </div>
        </div>
      `).join("")}
    </div>
  `;
}

async function carregarSubstitutasNoDrawer(c, forceRemote = false) {
  const slot = $("#drawerSubsSlot");
  if (!slot) return;
  const modo = state.drawerSubModo;
  const cacheKey = `${c.id}::${modo}`;

  const jaBudget = c.precoBRL < 22;
  const forteECara = c.precoBRL >= 22 && (c.tier === "nucleo" || c.nota >= 78);

  // 1. Usa substitutas pré-validadas da auditoria do deck (0ms)
  const preValid = c.substitutas?.[modo];
  let candidatas = state.drawerSubCache[cacheKey] || (Array.isArray(preValid) && preValid.length > 0 ? preValid : null);

  if (!candidatas && !forceRemote) {
    if (modo !== "budget" && (c.tier === "nucleo" || forteECara)) {
      slot.innerHTML = `
        <div style="padding:10px; background:var(--st-good-bg); border:1px solid #9CD6D3; border-radius:5px; font-size:12px; color:#0B726E;">
          <strong>${forteECara ? "Carta forte e cara — recomendada manter no deck (veja a aba Budget se quiser opções mais baratas)." : "Peça do Núcleo do plano — recomendada manter no deck."}</strong>
          <div style="margin-top:6px;">
            <button class="btn-secondary" id="btnForceRedundancia" style="padding:4px 9px; font-size:11.5px;">Buscar redundância / similares mesmo assim</button>
          </div>
        </div>
      `;
      const btnF = $("#btnForceRedundancia");
      if (btnF) btnF.addEventListener("click", () => carregarSubstitutasNoDrawer(c, true));
      return;
    }
    if (modo === "budget") {
      const msgBudget = jaBudget
        ? `Carta já budget (~${formatBRL(c.precoBRL)}). Foque em melhorias nas abas Mesmo Bracket ou Subir Bracket.`
        : "Sem substituto budget equivalente que cumpra exatamente esta mesma função no plano.";
      slot.innerHTML = `<div style="padding:10px; font-size:12px; color:var(--c-text-muted);">${msgBudget}</div>`;
      return;
    }
  }

  if (!IS_HTTP && !candidatas) {
    slot.innerHTML = `<div style="padding:10px; font-size:12px; color:var(--c-text-muted);">Inicie via servidor (<code>./abrir_wireframe_mvp.sh</code>) para consultar substitutas contextuais.</div>`;
    return;
  }

  if (!candidatas) {
    slot.innerHTML = renderDrawerSubstitutasList(c, [], true);
    try {
      const resp = await fetch("/api/substitutas", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nome: c.nome,
          papel: c.papel,
          type_line: c.typeLine || "",
          cmc: c.cmc,
          preco_brl: c.precoBRL,
          cores: DECK_DATA.cores || [],
          nomes_no_deck: DECK_DATA.cartas.map((x) => x.nome),
          modo,
          oracle_text: c.oracleText || "",
          tese: DECK_DATA.tese || null,
        }),
      });
      const data = await resp.json();
      candidatas = data.candidatas || [];
      state.drawerSubCache[cacheKey] = candidatas;
    } catch (_) {
      candidatas = [];
    }
  }

  if (state.selectedCardId !== c.id) return;
  slot.innerHTML = renderDrawerSubstitutasList(c, candidatas, false);
  slot.querySelectorAll(".btn-pick-sub").forEach((btn) => {
    btn.addEventListener("click", () => {
      const cand = candidatas[Number(btn.dataset.subIdx)];
      if (!cand) return;
      const novoPar = {
        id: `manual-${c.id}-${Date.now()}`,
        sai: c.nome,
        saiPreco: c.precoBRL,
        saiImage: c.imageUri || "",
        saiEffect: c.oracleText || "",
        entra: cand.nome,
        entraPreco: cand.precoBRL,
        entraImage: cand.imageUri || "",
        entraEffect: cand.oracleText || "",
        entraManaCost: cand.manaCost || "",
        forca: cand.gameChanger ? "Game Changer (Subir Bracket)" : `Substitui ${c.papel}`,
        forcaClass: cand.gameChanger ? "badge-warn" : "badge-good",
        bracketInfo: state.drawerSubModo === "subir_bracket" ? "Pode subir Bracket" : "Mantém Bracket",
        motivo: cand.motivo,
        checked: true,
      };
      if (state.drawerSubModo === "budget") {
        DECK_DATA.trocasBudget.sem_perda = [novoPar, ...(DECK_DATA.trocasBudget.sem_perda || [])];
      } else if (state.drawerSubModo === "subir_bracket") {
        DECK_DATA.trocasSubirBracket = [novoPar, ...(DECK_DATA.trocasSubirBracket || [])];
      } else {
        DECK_DATA.trocasUpgrade = [novoPar, ...(DECK_DATA.trocasUpgrade || [])];
      }
      btn.textContent = "Troca Adicionada ✓";
      btn.disabled = true;
      showToast(`Troca adicionada: ${c.nome} → ${cand.nome}`);
    });
  });
}

function openCardDrawer(cardId) {
  const c = DECK_DATA.cartas.find((x) => x.id === cardId);
  if (!c) return;
  state.selectedCardId = cardId;
  const jaBudget = c.precoBRL < 22;
  const forteECara = c.precoBRL >= 22 && (c.tier === "nucleo" || c.nota >= 78);
  state.drawerSubModo = forteECara ? "budget" : "mesmo_bracket";
  const t = DECK_DATA.tiers[c.tier];
  $("#drawerTierLabel").textContent = `${t.label} · ${c.nota}/100 pts`;
  $("#drawerCardTitle").textContent = c.nome;
  $("#drawerBody").innerHTML = `
    <div class="drawer-card-hero">
      ${renderThumb(c.imageUri, c.nome, "drawer-card-img")}
      <div style="flex:1; min-width:0;">
        <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:5px;">
          <span class="badge ${t.badgeClass}">${t.label}</span>
          <span class="badge badge-neutral">${escHtml(c.papel)}</span>
          ${c.precoBRL > 0 ? `<span class="badge badge-budget">${formatBRL(c.precoBRL)}</span>` : ""}
        </div>
        <div style="font-size:11.5px; color:var(--c-text-muted); font-weight:600;">
          ${escHtml(c.typeLine || "")} ${c.manaCost ? `· ${escHtml(c.manaCost)}` : ""}
        </div>
        <div class="oracle-box">${escHtml(c.oracleText || c.diagnostico)}</div>
      </div>
    </div>

    <div class="wf-card">
      <div class="wf-card-title" style="margin-bottom:4px;">Possíveis Substitutos (Direto Aqui)</div>
      ${forteECara ? `<div style="font-size:11.5px; color:var(--c-text-muted); margin-bottom:6px;">Carta forte e cara — exibindo apenas opções mais baratas na mesma função (se houver).</div>` : ""}
      <div class="input-tabs" style="margin-bottom:6px;">
        ${!forteECara ? `<button class="pill-tab drawer-sub-tab ${state.drawerSubModo === "mesmo_bracket" ? "is-active" : ""}" data-dsm="mesmo_bracket" style="padding:5px 9px; font-size:11.5px;">Mesmo Bracket</button>` : ""}
        ${!jaBudget ? `<button class="pill-tab drawer-sub-tab ${state.drawerSubModo === "budget" ? "is-active" : ""}" data-dsm="budget" style="padding:5px 9px; font-size:11.5px;">Budget (Mais Barata)</button>` : ""}
        ${!forteECara ? `<button class="pill-tab drawer-sub-tab ${state.drawerSubModo === "subir_bracket" ? "is-active" : ""}" data-dsm="subir_bracket" style="padding:5px 9px; font-size:11.5px;">Subir Bracket</button>` : ""}
      </div>
      <div id="drawerSubsSlot"></div>
    </div>

    <div class="criteria-box">
      <div class="wf-card-title" style="margin-bottom:2px;">Critérios Objetivos da Nota</div>
      ${[
        { label: "Papel Funcional", val: c.criterios.papel, max: 30 },
        { label: "Sinergia c/ Comandante & Grafo", val: c.criterios.sinergia, max: 30 },
        { label: "Eficiência de Mana & Ritmo", val: c.criterios.mana, max: 25 },
        { label: "Alinhamento de Bracket", val: c.criterios.bracket, max: 15 }
      ].map((cr) => `
        <div>
          <div class="crit-head"><span>${cr.label}</span><span>${cr.val}/${cr.max}</span></div>
          <div class="ratio-track"><div class="ratio-fill" style="width:${(cr.val / cr.max) * 100}%; background:var(--c-cyan);"></div></div>
        </div>
      `).join("")}
    </div>

    <div class="wf-card">
      <div class="wf-card-title">Diagnóstico</div>
      <p style="font-size:12.5px;">${escHtml(c.diagnostico)}</p>
    </div>

    <div style="display:flex; gap:8px; flex-wrap:wrap;">
      <button class="btn-secondary" id="drawerGoSwaps" style="flex:1;">Abrir Tela de Trocas →</button>
      <a class="btn-secondary" href="${ligaLink(c.nome)}" target="_blank" rel="noopener" style="text-decoration:none;">LigaMagic ↗</a>
    </div>
  `;
  $("#cardDrawerBackdrop").hidden = false;

  $$(".drawer-sub-tab").forEach((b) => {
    b.addEventListener("click", () => {
      state.drawerSubModo = b.dataset.dsm;
      $$(".drawer-sub-tab").forEach((x) => x.classList.toggle("is-active", x === b));
      carregarSubstitutasNoDrawer(c);
    });
  });

  $("#drawerGoSwaps").addEventListener("click", () => {
    $("#cardDrawerBackdrop").hidden = true;
    state.trocaModo = state.drawerSubModo === "budget" ? "budget" : state.drawerSubModo === "subir_bracket" ? "subir_bracket" : "upgrade";
    setScreen("trocas");
  });

  carregarSubstitutasNoDrawer(c);
}

// TELA 4: TROCAS BUDGET & UPGRADES
function renderTrocas() {
  const swaps = getActiveSwaps();
  const checked = swaps.filter((s) => s.checked);
  const deltaBRL = checked.reduce((acc, s) => acc + (s.saiPreco - s.entraPreco), 0);
  const novoPreco = Math.max(0, DECK_DATA.precoEstimadoBRL - deltaBRL);
  const sumEco = (arr) => arr.reduce((a, s) => a + Math.max(0, s.saiPreco - s.entraPreco), 0);
  const ecoSemPerda = sumEco(DECK_DATA.trocasBudget.sem_perda || []);
  const ecoEquil = ecoSemPerda + sumEco(DECK_DATA.trocasBudget.equilibrado || []);
  const ecoMax = ecoEquil + sumEco(DECK_DATA.trocasBudget.maxima || []);
  const bAtual = state.bracketOverride || DECK_DATA.bracketDetectado;

  return `
    <div class="product-note">
      <strong>Nota de Produto:</strong> Escada com trade-off explícito (Sem perda / Equilibrado / Economia máxima) + modo separado para Upgrades mantendo o mesmo Bracket.
    </div>

    <div class="section-head">
      <div>
        <h2>Trocas Sugeridas</h2>
        <p class="section-sub">Marque ou desmarque pares para simular o deck final antes de comprar.</p>
      </div>
      <div class="input-tabs" style="margin-bottom:0;">
        <button class="pill-tab ${state.trocaModo === "budget" ? "is-active" : ""}" data-tm="budget">Economizar (Budget)</button>
        <button class="pill-tab ${state.trocaModo === "upgrade" ? "is-active" : ""}" data-tm="upgrade">Otimizar (Mesmo Bracket)</button>
        <button class="pill-tab ${state.trocaModo === "subir_bracket" ? "is-active" : ""}" data-tm="subir_bracket">Subir de Bracket</button>
      </div>
    </div>

    ${state.trocaModo === "budget" ? `
      <div class="ladder-grid">
        <button class="ladder-btn ${state.degrauBudget === "sem_perda" ? "is-active" : ""}" data-deg="sem_perda">
          <div style="font-weight:700; color:var(--c-midnight);">1. Sem perda de força</div>
          <div style="font-size:12px; color:var(--c-text-muted); margin-top:2px;">Trocas diretas mantendo ritmo e sinergia · ~${formatBRL(ecoSemPerda)} de economia</div>
        </button>
        <button class="ladder-btn ${state.degrauBudget === "equilibrado" ? "is-active" : ""}" data-deg="equilibrado">
          <div style="font-weight:700; color:var(--c-midnight);">2. Equilibrado</div>
          <div style="font-size:12px; color:var(--c-text-muted); margin-top:2px;">Pequeno ajuste tático por maior economia · ~${formatBRL(ecoEquil)}</div>
        </button>
        <button class="ladder-btn ${state.degrauBudget === "maxima" ? "is-active" : ""}" data-deg="maxima">
          <div style="font-weight:700; color:var(--c-midnight);">3. Economia máxima</div>
          <div style="font-size:12px; color:var(--c-text-muted); margin-top:2px;">Inclui troca de Game Changers · ~${formatBRL(ecoMax)}</div>
        </button>
      </div>
    ` : state.trocaModo === "subir_bracket" ? `
      <div class="alert-banner alert-info">
        <span><strong>Modo Subir de Bracket:</strong> Busca cartas que tornam o plano do deck mais eficiente e aceleram a condição de vitória de forma constante (enxergando o deck como um todo — sem se limitar a staples ou Game Changers).</span>
      </div>
    ` : `
      <div class="alert-banner alert-info">
        <span><strong>Modo Otimização (Bracket ${bAtual} travado):</strong> Prioriza preencher lacunas detectadas, trocar taplands e remover cartas banidas sem adicionar Game Changers extras.</span>
      </div>
    `}

    <div>
      ${swaps.map((s) => {
        const diff = s.saiPreco - s.entraPreco;
        return `
          <div class="swap-item ${s.checked ? "" : "is-unchecked"}">
            <div style="display:flex; gap:10px; align-items:flex-start; flex:1; min-width:240px;">
              <input type="checkbox" class="swap-chk" data-swap-id="${s.id}" ${s.checked ? "checked" : ""} style="margin-top:4px; width:16px; height:16px;" />
              <div style="flex:1; min-width:0;">
                <div class="swap-pair">
                  <span class="swap-out">${escHtml(s.sai)}</span>
                  <span class="swap-arrow">→</span>
                  <span class="swap-in">${escHtml(s.entra)}</span>
                </div>
                <div class="swap-visual-row">
                  <div class="swap-mini-card">
                    ${renderThumb(s.saiImage, s.sai, "swap-thumb")}
                    <div style="min-width:0;">
                      <div style="font-size:11px; font-weight:700; color:var(--st-cut);">SAI · ${formatBRL(s.saiPreco)}</div>
                      <div class="swap-effect-mini">${escHtml(s.saiEffect || "Carta do deck atual")}</div>
                    </div>
                  </div>
                  <div class="swap-mini-card" style="border-color:var(--c-cyan);">
                    ${renderThumb(s.entraImage, s.entra, "swap-thumb")}
                    <div style="min-width:0;">
                      <div style="font-size:11px; font-weight:700; color:var(--st-good);">ENTRA · ${formatBRL(s.entraPreco)} ${s.entraManaCost ? escHtml(s.entraManaCost) : ""}</div>
                      <div class="swap-effect-mini">${escHtml(s.entraEffect || s.motivo)}</div>
                    </div>
                  </div>
                </div>
                <div style="font-size:12px; color:var(--c-text-muted); margin-top:5px;">${escHtml(s.motivo)}</div>
                <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:7px;">
                  <span class="badge ${s.forcaClass}">${escHtml(s.forca)}</span>
                  <span class="badge badge-neutral">${escHtml(s.bracketInfo)}</span>
                  <span class="badge ${diff >= 0 ? "badge-budget" : "badge-mid"}">
                    ${diff >= 0 ? `Economiza ${formatBRL(diff)}` : `Investe +${formatBRL(Math.abs(diff))}`} (${formatBRL(s.entraPreco)})
                  </span>
                </div>
              </div>
            </div>
            <a class="btn-secondary" href="${ligaLink(s.entra)}" target="_blank" rel="noopener" style="text-decoration:none; font-size:12px; padding:6px 10px;">
              Buscar na LigaMagic ↗
            </a>
          </div>
        `;
      }).join("")}
    </div>

    <div class="summary-sticky">
      <div>
        <div style="font-size:11px; color:#32C5BE; font-weight:700;">SIMULAÇÃO COM ${checked.length} TROCA(S) ATIVA(S)</div>
        <div style="font-size:17px; font-weight:700;">
          Novo Preço: ${formatBRL(novoPreco)}
          <span style="font-size:13px; font-weight:500; opacity:0.9;">
            (${deltaBRL >= 0 ? `Economia de ${formatBRL(deltaBRL)}` : `Upgrade de +${formatBRL(Math.abs(deltaBRL))}`})
          </span>
        </div>
      </div>
      <button class="btn-primary" id="btnCopyUpdated">Copiar Lista Atualizada</button>
    </div>
  `;
}

function bindTrocas() {
  $$("[data-tm]").forEach((b) => {
    b.addEventListener("click", () => {
      state.trocaModo = b.dataset.tm;
      renderScreen();
    });
  });
  $$("[data-deg]").forEach((b) => {
    b.addEventListener("click", () => {
      state.degrauBudget = b.dataset.deg;
      renderScreen();
    });
  });
  $$(".swap-chk").forEach((chk) => {
    chk.addEventListener("change", (e) => {
      const target = getActiveSwaps().find((s) => s.id === e.target.dataset.swapId);
      if (target) target.checked = e.target.checked;
      renderScreen();
    });
  });
  $("#btnCopyUpdated").addEventListener("click", () => {
    const swaps = getActiveSwaps().filter((s) => s.checked);
    let textoFinal = state.deckTexto;
    swaps.forEach((s) => {
      const escaped = s.sai.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      textoFinal = textoFinal.replace(new RegExp(escaped, "i"), s.entra);
    });
    if (navigator.clipboard) {
      navigator.clipboard.writeText(textoFinal).catch(() => {});
    }
    showToast(`Lista atualizada com ${swaps.length} troca(s) copiada!`);
  });
}

// TELA 5: ANÁLISE DE MANA
function renderMana() {
  const maxQtd = Math.max(1, ...DECK_DATA.mana.curva.map((c) => c.qtd));
  const pico = DECK_DATA.mana.curva.reduce((best, cur) => (cur.qtd > best.qtd ? cur : best), DECK_DATA.mana.curva[0]);
  return `
    <div class="product-note">
      <strong>Nota de Produto:</strong> Responde diretamente à dor #1 dos relatos abertos na pesquisa: <em>proporção de cores nas lands + indicação de lands baratas</em>, além de curva e mão inicial hipergeométrica.
    </div>

    <div class="section-head">
      <div>
        <h2>Análise de Mana, Curva e Consistência</h2>
        <p class="section-sub">Cálculo 100% determinístico (custo zero de IA) sobre ${DECK_DATA.terrenos} terrenos e ${DECK_DATA.magicas} mágicas.</p>
      </div>
    </div>

    <div class="grid-2" style="margin-bottom:14px;">
      <section class="wf-card">
        <div class="wf-card-title">Curva de Mana (CMC Médio: ${DECK_DATA.cmcMedio.toFixed(2).replace(".", ",")})</div>
        <div class="cmc-chart">
          ${DECK_DATA.mana.curva.map((c) => `
            <div class="cmc-col">
              <span class="cmc-val">${c.qtd}</span>
              <div class="cmc-bar" style="height:${Math.round((c.qtd / maxQtd) * 95)}%;"></div>
              <span class="cmc-lbl">${c.label}</span>
            </div>
          `).join("")}
        </div>
        <p style="font-size:12px; color:var(--c-text-muted); margin-top:8px;">Pico da curva em <strong>${pico.label} (${pico.qtd} cartas)</strong>.</p>
      </section>

      <section class="wf-card">
        <div class="wf-card-title">Proporção de Cores: Pips Necessários vs. Fontes nas Lands</div>
        ${DECK_DATA.mana.pips.map((p) => `
          <div class="ratio-row">
            <div style="display:flex; justify-content:space-between; font-size:12.5px; font-weight:700;">
              <span>${p.cor} — ${p.pips} pips (${p.pctPips}%)</span>
              <span>Fontes: ${p.pctFontes}%</span>
            </div>
            <div class="ratio-track">
              <div class="ratio-fill" style="width:${p.pctFontes}%; background:${p.hex};"></div>
            </div>
            <div style="font-size:11.5px; color:var(--c-text-muted); margin-top:3px;">${p.nota}</div>
          </div>
        `).join("")}
        <div class="wf-card-title" style="margin-top:12px;">Lands Baratas Recomendadas para Corrigir</div>
        ${DECK_DATA.mana.landsSugeridas.length > 0 ? DECK_DATA.mana.landsSugeridas.map((l) => `
          <div style="display:flex; justify-content:space-between; gap:8px; padding:6px 0; border-top:1px solid var(--c-border); font-size:12px;">
            <div><strong>${l.nome}</strong> — ${l.motivo}</div>
            <span class="badge badge-budget">${formatBRL(l.precoBRL)}</span>
          </div>
        `).join("") : `<p style="font-size:12px; color:var(--c-text-muted);">Nenhuma land adicional sugerida para esta combinação de cores.</p>`}
      </section>
    </div>

    <div class="grid-2">
      <section class="wf-card">
        <div class="wf-card-title">Probabilidade Hipergeométrica (Mão de 7 Cartas)</div>
        ${DECK_DATA.mana.hipergeometrica.map((h) => `
          <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 0; border-bottom:1px solid var(--c-border);">
            <span style="font-size:13px;">${h.label}</span>
            <strong style="font-size:16px; color:var(--c-cyan-text);">${h.valor}</strong>
          </div>
        `).join("")}
      </section>

      <section class="wf-card">
        <div class="wf-card-title">Composição da Aceleração</div>
        <ul class="promises-list">
          ${DECK_DATA.mana.ramp.map((r) => `<li><span class="dot">•</span><span>${r}</span></li>`).join("")}
        </ul>
      </section>
    </div>
  `;
}

// TELA 6: PÓS-MVP PREVIEW
function renderPosMvp() {
  const mesa = [
    { assento: "Assento 1 (Você)", cmd: "Ob Nixilis, Captive Kingpin", bracket: "Bracket 3", nota: "84/100", alerta: "0 Wipes no deck" },
    { assento: "Assento 2 (Amigo)", cmd: "Muldrotha, the Gravetide", bracket: "Bracket 3", nota: "82/100", alerta: "Depende 100% do cemitério" },
    { assento: "Assento 3 (Amigo)", cmd: "Krenko, Mob Boss", bracket: "Bracket 3", nota: "79/100", alerta: "Explode rápido no Turno 4–5" },
    { assento: "Assento 4 (Amigo)", cmd: "Lathril, Blade of the Elves", bracket: "Bracket 2", nota: "68/100", alerta: "Abaixo do ritmo dos outros 3" }
  ];

  const qrCells = [
    1,1,1,0,1,
    1,0,1,1,0,
    1,1,1,0,1,
    0,1,0,1,1,
    1,0,1,1,1
  ];

  return `
    <div class="alert-banner alert-info">
      <div><strong>VISÃO PÓS-MVP (NÃO ENTRA NO MVP v1):</strong> Conceito para discussão após validar o MVP com os 6 contatos.</div>
      <span class="badge badge-mid">Recurso PRO / Viral</span>
    </div>

    <div class="section-head">
      <div>
        <h2>Comparador de Mesa (4 Decks) + Pareamento</h2>
        <p class="section-sub">Analisa equilíbrio de Bracket, respostas cruzadas (counters/hate) e gera convite via QR Code.</p>
      </div>
    </div>

    <div class="grid-4" style="margin-bottom:14px;">
      ${mesa.map((m) => `
        <div class="pod-seat">
          <div style="font-size:11px; font-weight:700; color:var(--c-cyan-text);">${m.assento}</div>
          <div style="font-weight:700; font-size:14px; color:var(--c-midnight); margin:4px 0;">${m.cmd}</div>
          <div style="display:flex; gap:6px; margin-bottom:6px;">
            <span class="badge badge-mid">${m.bracket}</span>
            <span class="badge badge-neutral">${m.nota}</span>
          </div>
          <div style="font-size:12px; color:var(--c-text-muted);">${m.alerta}</div>
        </div>
      `).join("")}
    </div>

    <div class="grid-2">
      <section class="wf-card">
        <div class="wf-card-title">Diagnóstico de Equilíbrio &amp; Matchup da Mesa</div>
        <div style="font-size:22px; font-weight:700; color:var(--c-midnight); margin-bottom:6px;">Equilíbrio da Mesa: 76 / 100</div>
        <ul class="promises-list">
          <li><span class="dot">!</span><span><strong>Alerta de Counter:</strong> Assento 2 (Muldrotha) joga de cemitério e os outros 3 decks somam apenas <strong>1 hate de cemitério</strong>.</span></li>
          <li><span class="dot">!</span><span><strong>Desnível no Assento 4:</strong> Lathril está em Bracket 2 contra três Bracket 3 — sugestão de troca de deck na coleção para equilibrar.</span></li>
        </ul>
      </section>

      <section class="wf-card wf-card-mint">
        <div class="wf-card-title">Convite da Mesa (QR Code) &amp; Feedback Contextual</div>
        <div style="display:flex; gap:12px; align-items:center; margin-bottom:12px;">
          <div class="qr-wireframe" aria-hidden="true">
            ${qrCells.map((c) => `<div class="qr-cell ${c ? "on" : ""}"></div>`).join("")}
          </div>
          <div style="font-size:12.5px;">
            <strong>Escaneie para entrar na mesa</strong>
            <p style="color:var(--c-text-muted); margin-top:4px;">Os 4 jogadores leem seus decks salvos e o app sugere combinações equilibradas.</p>
          </div>
        </div>
        <label class="field-label" for="ctxFeedback">Feedback Contextual (PRO): conte sua última partida</label>
        <div style="display:flex; gap:8px;">
          <input id="ctxFeedback" class="wf-input" value="Sempre fico sem gás no Turno 5 contra decks de controle." />
          <button class="btn-cyan" id="btnSimCtx" style="white-space:nowrap;">Analisar</button>
        </div>
      </section>
    </div>
  `;
}

function bindPosMvp() {
  $("#btnSimCtx").addEventListener("click", () => {
    showToast("Prévia Pós-MVP: análise contextual acionada sobre o resumo da Camada 1.");
  });
}

// ==========================================================================
// CONTROLES GLOBAIS DO WIREFRAME
// ==========================================================================
$$(".wf-tab, .subnav-link, .mob-nav-btn, [data-go-screen]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const target = btn.dataset.screen || btn.dataset.goScreen;
    if (target) setScreen(target);
  });
});

$$(".vp-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.viewport = btn.dataset.viewport;
    $$(".vp-btn").forEach((b) => b.classList.toggle("is-active", b === btn));
    $("#wfStage").dataset.viewport = state.viewport;
  });
});

$("#toggleProductNotes").addEventListener("click", (e) => {
  state.showNotes = !state.showNotes;
  e.currentTarget.setAttribute("aria-pressed", String(state.showNotes));
  e.currentTarget.innerHTML = `Notas de Produto: <strong>${state.showNotes ? "ON" : "OFF"}</strong>`;
  $("#wfStage").dataset.showNotes = String(state.showNotes);
});

$("#closeCardDrawer").addEventListener("click", () => {
  $("#cardDrawerBackdrop").hidden = true;
});
$("#cardDrawerBackdrop").addEventListener("click", (e) => {
  if (e.target === $("#cardDrawerBackdrop")) $("#cardDrawerBackdrop").hidden = true;
});

$("#btnFeedbackQuick").addEventListener("click", () => {
  $("#feedbackModalBackdrop").hidden = false;
});
$("#closeFeedbackModal").addEventListener("click", () => {
  $("#feedbackModalBackdrop").hidden = true;
});
$("#cancelFeedbackBtn").addEventListener("click", () => {
  $("#feedbackModalBackdrop").hidden = true;
});
$("#submitFeedbackBtn").addEventListener("click", async () => {
  const score = $("#fbScore").value;
  const text = $("#fbText").value;
  $("#feedbackModalBackdrop").hidden = true;
  if (IS_HTTP) {
    try {
      await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ score, text, comandante: DECK_DATA.comandante }),
      });
      $("#fbText").value = "";
      showToast("Feedback salvo no servidor para análise da equipe.");
      return;
    } catch (_) {}
  }
  showToast("Feedback registrado (modo offline).");
});

async function inicializarApp() {
  setScreen("entrada");
  if (!IS_HTTP) return;
  try {
    const resp = await fetch("/api/exemplos");
    if (!resp.ok) return;
    const data = await resp.json();
    if (Array.isArray(data.exemplos) && data.exemplos.length > 0) {
      state.exemplos = data.exemplos;
      state.selectedExemplo = data.exemplos[0].id;
      state.deckTexto = data.exemplos[0].texto;
      state.motorConectado = true;
      if (state.screen === "entrada") setScreen("entrada");
    }
  } catch (_) {}
}

inicializarApp();
