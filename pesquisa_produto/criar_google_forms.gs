/**
 * ============================================================================
 * GERADOR AUTOMÁTICO DO GOOGLE FORMS — PESQUISA ANALISADOR DE COMMANDER (BR)
 * ============================================================================
 * 
 * COMO USAR (leva 10 segundos):
 * 1. Abra a planilha criada no seu Google Drive:
 *    https://docs.google.com/spreadsheets/d/1LNxXq3R2dn3hF_YOTjHSAt75P16VXXU2w3LkmDWFcFI/edit
 * 2. No menu superior da planilha, clique em: Extensões > Apps Script
 * 3. Apague o código em branco que estiver lá, cole TODO este arquivo e clique em Salvar (ícone de disquete).
 * 4. Clique no botão "Executar" (Run) no topo e aceite a permissão da sua própria conta Google.
 * 5. Pronto! O formulário de 14 perguntas será criado automaticamente no seu Drive,
 *    já vinculado a esta planilha, e os links aparecerão no "Registro de execução" (e na aba Painel_Hipoteses da planilha).
 */

const SPREADSHEET_ID = '1LNxXq3R2dn3hF_YOTjHSAt75P16VXXU2w3LkmDWFcFI';

function criarFormularioCommander() {
  const form = FormApp.create('Como você monta seus decks de Commander? (pesquisa rápida, 5 min)');
  
  form.setDescription(
    'Estamos estudando como os jogadores brasileiros de Commander montam, ajustam e cotam seus decks. ' +
    'São 14 perguntas rápidas e as respostas são anônimas. No final, você pode deixar seu contato se quiser ' +
    'testar uma ferramenta nova antes de todo mundo.'
  );
  form.setCollectEmail(false);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(false);
  form.setConfirmationMessage(
    'Valeu demais por responder! 🙏 Suas respostas vão ajudar a construir uma ferramenta feita sob medida para a comunidade brasileira de Commander.'
  );

  // ==========================================================================
  // SEÇÃO 1: SEU PERFIL (Perguntas 1 a 4)
  // ==========================================================================
  form.addSectionHeaderItem()
    .setTitle('Seção 1: Seu perfil');

  // 1. Tempo de jogo
  form.addMultipleChoiceItem()
    .setTitle('1. Há quanto tempo você joga Commander?')
    .setChoiceValues([
      'Menos de 1 ano',
      '1 a 3 anos',
      '3 a 5 anos',
      'Mais de 5 anos'
    ])
    .setRequired(true);

  // 2. Onde joga
  form.addMultipleChoiceItem()
    .setTitle('2. Onde você joga com mais frequência?')
    .setChoiceValues([
      'Em casa, com amigos',
      'Em loja (eventos, mesas abertas)',
      'Online (SpellTable, Discord, etc.)',
      'Misto'
    ])
    .setRequired(true);

  // 3. Quantidade de decks
  form.addMultipleChoiceItem()
    .setTitle('3. Quantos decks de Commander você tem montados hoje?')
    .setChoiceValues([
      '1',
      '2 a 3',
      '4 a 6',
      '7 ou mais'
    ])
    .setRequired(true);

  // 4. Gasto mensal
  form.addMultipleChoiceItem()
    .setTitle('4. Quanto você gasta com cartas por mês, em média?')
    .setChoiceValues([
      'Quase nada',
      'Até R$ 50',
      'R$ 50 a R$ 150',
      'R$ 150 a R$ 300',
      'Mais de R$ 300'
    ])
    .setRequired(true);

  // ==========================================================================
  // SEÇÃO 2: HÁBITOS E FERRAMENTAS (Perguntas 5 a 8)
  // ==========================================================================
  form.addPageBreakItem()
    .setTitle('Seção 2: Hábitos e ferramentas');

  // 5. Ferramentas atuais
  form.addCheckboxItem()
    .setTitle('5. Quais ferramentas você usa para montar ou analisar decks?')
    .setChoiceValues([
      'Moxfield',
      'Archidekt',
      'EDHREC',
      'LigaMagic (busca de preço ou deck builder)',
      'ManaBox / Delver Lens',
      'Planilha',
      'Nenhuma'
    ])
    .showOtherOption(true)
    .setRequired(true);

  // 6. Cotação em Reais (H2)
  form.addMultipleChoiceItem()
    .setTitle('6. Como você descobre quanto o seu deck custa em Reais hoje?')
    .setChoiceValues([
      'Busco carta por carta na LigaMagic ou em lojas',
      'Uso o preço em dólar de outra ferramenta e converto de cabeça',
      'Planilha própria',
      'Não costumo calcular'
    ])
    .showOtherOption(true)
    .setRequired(true);

  // 7. Segurança sobre Bracket (H1)
  form.addMultipleChoiceItem()
    .setTitle('7. Você sabe dizer com segurança em qual bracket (1 a 4) o seu deck está?')
    .setChoiceValues([
      'Sim, com segurança',
      'Mais ou menos',
      'Não',
      'Não sei o que são brackets'
    ])
    .setRequired(true);

  // 8. Partida desequilibrada / Rule 0 (H1)
  form.addMultipleChoiceItem()
    .setTitle('8. Já teve partida desequilibrada ou discussão na mesa por diferença de nível de poder entre os decks?')
    .setChoiceValues([
      'Nunca',
      'Às vezes',
      'Frequentemente'
    ])
    .setRequired(true);

  // ==========================================================================
  // SEÇÃO 3: DORES E DESEJOS (Perguntas 9 e 10)
  // ==========================================================================
  form.addPageBreakItem()
    .setTitle('Seção 3: Dores e desejos');

  // 9. Ranking de recursos (H3)
  const gridValidation = FormApp.createGridValidation()
    .setHelpText('Selecione apenas um recurso por posição do ranking (1 a 7).')
    .requireLimitOneResponsePerColumn()
    .build();

  form.addGridItem()
    .setTitle('9. Ordene do MAIS útil (1) ao MENOS útil (7) para você:')
    .setHelpText('1 = Mais útil / 7 = Menos útil (marque uma opção por coluna)')
    .setRows([
      'Classificação de bracket do deck',
      'Custo total do deck em R$',
      'Sugestões de upgrade (o que colocar)',
      'Alternativas mais baratas em R$ para cartas caras',
      'Análise de curva de mana e rampa',
      'Chance de ter uma boa mão inicial',
      'Explicação em português das sinergias e de como pilotar o deck'
    ])
    .setColumns(['1 (Mais útil)', '2', '3', '4', '5', '6', '7 (Menos útil)'])
    .setValidation(gridValidation)
    .setRequired(true);

  // 10. Maior frustração (aberta)
  form.addParagraphTextItem()
    .setTitle('10. Qual é a sua maior frustração quando monta ou ajusta um deck?')
    .setRequired(false);

  // ==========================================================================
  // SEÇÃO 4: PAGAMENTO (Perguntas 11 a 13)
  // ==========================================================================
  form.addPageBreakItem()
    .setTitle('Seção 4: Pagamento');

  // 11. Histórico de pagamento (H4)
  form.addCheckboxItem()
    .setTitle('11. Você já pagou por alguma ferramenta, app ou conteúdo de Magic?')
    .setChoiceValues([
      'Não, nunca',
      'Patreon ou apoio a criador de conteúdo',
      'Assinatura de site ou app de deck building',
      'App pago na loja do celular'
    ])
    .showOtherOption(true)
    .setRequired(true);

  // 12. Disposição a pagar (H4)
  form.addMultipleChoiceItem()
    .setTitle('12. Se uma ferramenta fizesse muito bem os 3 recursos que você colocou no topo da pergunta 9, quanto você pagaria por mês?')
    .setChoiceValues([
      'Não pagaria, só usaria se fosse grátis',
      'Até R$ 5',
      'R$ 5 a R$ 10',
      'R$ 10 a R$ 20',
      'Mais de R$ 20'
    ])
    .setRequired(true);

  // 13. Modelo de cobrança preferido
  form.addMultipleChoiceItem()
    .setTitle('13. Como você prefere pagar?')
    .setChoiceValues([
      'Assinatura mensal',
      'Pagamento por análise avulsa (créditos)',
      'Pagamento único (vitalício)',
      'Prefiro grátis com anúncios'
    ])
    .setRequired(true);

  // ==========================================================================
  // SEÇÃO 5: CONTATO OPCIONAL (Pergunta 14)
  // ==========================================================================
  form.addPageBreakItem()
    .setTitle('Seção 5: Contato (opcional)');

  // 14. Beta testers / entrevistas
  form.addTextItem()
    .setTitle('14. Quer testar a versão beta e conversar 20 minutos com a gente sobre como você monta seus decks?')
    .setHelpText('Deixe seu WhatsApp, e-mail ou usuário do Discord.')
    .setRequired(false);

  // ==========================================================================
  // VINCULAR AUTOMATICAMENTE À PLANILHA DO GOOGLE DRIVE
  // ==========================================================================
  try {
    form.setDestination(FormApp.DestinationType.SPREADSHEET, SPREADSHEET_ID);
    const ss = SpreadsheetApp.openById(SPREADSHEET_ID);
    let dash = ss.getSheetByName('Painel_Hipoteses');
    if (dash) {
      dash.getRange('B2').setValue(form.getPublishedUrl());
      dash.getRange('C2').setValue('NO AR');
      dash.getRange('B3').setValue(form.getEditUrl());
      dash.getRange('C3').setValue('VINCULADO');
    }
  } catch (e) {
    Logger.log('Aviso ao vincular planilha: ' + e.message);
  }

  Logger.log('====================================================');
  Logger.log('✅ FORMULÁRIO CRIADO COM SUCESSO!');
  Logger.log('🔗 Link público (para enviar nos grupos): ' + form.getPublishedUrl());
  Logger.log('✏️ Link de edição do Google Forms: ' + form.getEditUrl());
  Logger.log('====================================================');
}

/**
 * ============================================================================
 * RECEPTOR DE COMPORTAMENTO DA LANDING PAGE (SMOKE TEST WEBHOOK)
 * ============================================================================
 * Para gravar cada visita, clique nos planos e inscrição da Landing Page
 * direto na aba "Eventos_Site_SmokeTest" desta planilha:
 * 1. Aqui no Apps Script, clique no botão azul "Implantar" (canto superior direito) > "Nova implantação".
 * 2. Em "Selecionar tipo" (ícone de engrenagem), escolha "App da Web".
 * 3. Em "Quem pode acessar", selecione "Qualquer pessoa" e clique em "Implantar".
 * 4. Copie a "URL do app da Web" gerada (termina em /exec) e me envie no chat!
 */
function doPost(e) {
  try {
    const data = JSON.parse(e.postData.contents);
    const ss = SpreadsheetApp.openById(SPREADSHEET_ID);
    let sheet = ss.getSheetByName('Eventos_Site_SmokeTest');
    if (!sheet) {
      sheet = ss.insertSheet('Eventos_Site_SmokeTest');
      sheet.appendRow([
        'Data_Hora_ISO', 'Tipo_Evento', 'Plano_ou_Acao',
        'Contato_Waitlist', 'Link_Deck', 'Maior_Dor',
        'Origem_Referrer', 'User_Agent'
      ]);
    }
    sheet.appendRow([
      data.ts || new Date().toISOString(),
      data.tipo_evento || 'evento',
      data.plano_ou_acao || '',
      data.contato || '',
      data.deck || '',
      data.dor || '',
      data.referrer || '',
      data.ua || ''
    ]);
    return ContentService.createTextOutput(JSON.stringify({ ok: true }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ ok: false, error: err.message }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

