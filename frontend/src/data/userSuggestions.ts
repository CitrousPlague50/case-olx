export interface UserPromptSuggestion {
  type: 'enviar' | 'pedir_informacao' | 'escalar';
  label: string;
  badge: string;
  text: string;
  followupText?: string;
  followupSupplier?: string;
  followupHint?: string;
}

export const USER_SUGGESTIONS_BY_EMAIL: Record<string, UserPromptSuggestion[]> = {
  "fabio.moraes@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Comercial",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 3.097,66 para Alvorada Comércio ME, realizado em 22/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Alvorada Representações EPP referente a janeiro de 2026?",
      "followupText": "Foi realizado em 06/01/2026, no valor exato de R$ 1.681,10.",
      "followupSupplier": "Alvorada Representações EPP",
      "followupHint": "Complemento: 06/01/2026 · R$ 1.681,10"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Folha Restrita",
      "badge": "Escala · Retorno via E-mail",
      "text": "Bom dia! Poderiam enviar o comprovante da folha de pagamento de 07/2026, no valor de R$ 1.292.830,71?"
    }
  ],
  "gustavo.reis@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Comercial",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.146,70 para Alvorada Suprimentos EPP, realizado em 24/02/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araucária Consultoria Ltda?",
      "followupText": "Foi realizado em 26/01/2026, no valor exato de R$ 55.238,89.",
      "followupSupplier": "Araucária Consultoria Ltda",
      "followupHint": "Complemento: 26/01/2026 · R$ 55.238,89"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Finanças",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 5.662,13 para Alvorada Consultoria EPP, feito em 09/01/2026?"
    }
  ],
  "isabela.nunes@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Comercial",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 2.584,97 para Araucária Suprimentos ME, realizado em 08/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araucária Tecnologia Ltda referente a janeiro de 2026?",
      "followupText": "Foi realizado em 06/01/2026, no valor exato de R$ 4.423,31.",
      "followupSupplier": "Araucária Tecnologia Ltda",
      "followupHint": "Complemento: 06/01/2026 · R$ 4.423,31"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Jurídico",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 7.452,77 para ATLANTICO MATERIAIS LTDA, feito em 15/10/2026?"
    }
  ],
  "claudia.matos@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Facilities",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.323,50 para Alvorada Engenharia Ltda, realizado em 07/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araucária Construções Ltda?",
      "followupText": "Foi realizado em 21/01/2026, no valor exato de R$ 1.475,57.",
      "followupSupplier": "Araucária Construções Ltda",
      "followupHint": "Complemento: 21/01/2026 · R$ 1.475,57"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Folha Restrita",
      "badge": "Escala · Retorno via E-mail",
      "text": "Bom dia! Poderiam enviar o comprovante da folha de pagamento de 08/2026, no valor de R$ 1.297.055,35?"
    }
  ],
  "priscila.dias@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Facilities",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 4.443,51 para Araucária Consultoria EPP, realizado em 20/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araucária Manutenção Ltda referente a janeiro de 2026?",
      "followupText": "Foi realizado em 12/01/2026, no valor exato de R$ 1.705,83.",
      "followupSupplier": "Araucária Manutenção Ltda",
      "followupHint": "Complemento: 12/01/2026 · R$ 1.705,83"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Produtos",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 1.411,60 para ATLANTICO PRODUCOES ME, feito em 15/10/2026?"
    }
  ],
  "sergio.viana@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Facilities",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 20.002,32 para Araucária Suprimentos Ltda, realizado em 20/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araújo & Bastos Serviços EPP?",
      "followupText": "Foi realizado em 18/05/2026, no valor exato de R$ 6.653,24.",
      "followupSupplier": "Araújo & Bastos Serviços EPP",
      "followupHint": "Complemento: 18/05/2026 · R$ 6.653,24"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Tech",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 13.465,71 para Alvorada Manutenção Ltda, feito em 15/01/2026?"
    }
  ],
  "leonardo.prado@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Finanças",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 5.527,37 para Alvorada Consultoria Ltda, realizado em 03/02/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Alvorada Tecnologia ME referente a janeiro de 2026?",
      "followupText": "Foi realizado em 14/01/2026, no valor exato de R$ 7.735,58.",
      "followupSupplier": "Alvorada Tecnologia ME",
      "followupHint": "Complemento: 14/01/2026 · R$ 7.735,58"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Comercial",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 84.756,98 para Araújo & Bastos Representações Ltda, feito em 22/01/2026?"
    }
  ],
  "otavio.freitas@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Finanças",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.277,10 para Araucária Engenharia EPP, realizado em 02/10/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araucária Produções ME?",
      "followupText": "Foi realizado em 04/04/2026, no valor exato de R$ 6.266,97.",
      "followupSupplier": "Araucária Produções ME",
      "followupHint": "Complemento: 04/04/2026 · R$ 6.266,97"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Facilities",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 52.914,68 para ARAUCARIA MATERIAIS LTDA, feito em 23/03/2026?"
    }
  ],
  "vanessa.lima@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Finanças",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 4.597,14 para Araucária Serviços Ltda, realizado em 03/04/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araújo & Macedo Tecnologia S.A. referente a janeiro de 2026?",
      "followupText": "Foi realizado em 20/01/2026, no valor exato de R$ 9.093,73.",
      "followupSupplier": "Araújo & Macedo Tecnologia S.A.",
      "followupHint": "Complemento: 20/01/2026 · R$ 9.093,73"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Jurídico",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 5.802,50 para ATLÂNTICO MATERIAIS LTDA, feito em 18/02/2026?"
    }
  ],
  "henrique.sales@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Jurídico",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 4.794,86 para Alvorada Sistemas S.A., realizado em 21/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Alvorada Tecnologia Ltda?",
      "followupText": "Foi realizado em 20/01/2026, no valor exato de R$ 2.513,90.",
      "followupSupplier": "Alvorada Tecnologia Ltda",
      "followupHint": "Complemento: 20/01/2026 · R$ 2.513,90"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Folha Restrita",
      "badge": "Escala · Retorno via E-mail",
      "text": "Bom dia! Poderiam enviar o comprovante da folha de pagamento de 10/2026, no valor de R$ 1.572.281,03?"
    }
  ],
  "marina.cunha@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Jurídico",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.726,92 para Alvorada Treinamentos Ltda, realizado em 06/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araucária Comércio ME referente a janeiro de 2026?",
      "followupText": "Foi realizado em 09/01/2026, no valor exato de R$ 5.569,29.",
      "followupSupplier": "Araucária Comércio ME",
      "followupHint": "Complemento: 09/01/2026 · R$ 5.569,29"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Produtos",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 5.243,50 para Alvorada Construções EPP, feito em 03/02/2026?"
    }
  ],
  "patricia.lemos@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Jurídico",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.048,34 para Araucária Manutenção ME, realizado em 21/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araucária Transportes EPP?",
      "followupText": "Foi realizado em 23/01/2026, no valor exato de R$ 4.981,19.",
      "followupSupplier": "Araucária Transportes EPP",
      "followupHint": "Complemento: 23/01/2026 · R$ 4.981,19"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Tech",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 16.813,01 para Alvorada Sistemas EPP, feito em 09/01/2026?"
    }
  ],
  "bruno.teixeira@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Marketing",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 34.763,13 para Agência Lumen Criativa Ltda, realizado em 24/09/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Alvorada Comunicação Ltda referente a janeiro de 2026?",
      "followupText": "Foi realizado em 22/01/2026, no valor exato de R$ 1.271,68.",
      "followupSupplier": "Alvorada Comunicação Ltda",
      "followupHint": "Complemento: 22/01/2026 · R$ 1.271,68"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Folha Restrita",
      "badge": "Escala · Retorno via E-mail",
      "text": "Bom dia! Poderiam enviar o comprovante da folha de pagamento de 07/2026, no valor de R$ 1.292.830,71?"
    }
  ],
  "camila.rocha@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Marketing",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 19.677,95 para Alvorada Engenharia ME, realizado em 22/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Alvorada Logística Ltda?",
      "followupText": "Foi realizado em 09/01/2026, no valor exato de R$ 6.263,64.",
      "followupSupplier": "Alvorada Logística Ltda",
      "followupHint": "Complemento: 09/01/2026 · R$ 6.263,64"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Facilities",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 7.946,75 para Araucaria Materiais Ltda, feito em 27/07/2026?"
    }
  ],
  "larissa.duarte@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Marketing",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.042,44 para Alvorada Telecom S.A., realizado em 14/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araucária Comércio Ltda referente a janeiro de 2026?",
      "followupText": "Foi realizado em 22/01/2026, no valor exato de R$ 779,92.",
      "followupSupplier": "Araucária Comércio Ltda",
      "followupHint": "Complemento: 22/01/2026 · R$ 779,92"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Finanças",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 4.109,16 para Araújo & Moura Comunicação S.A., feito em 08/01/2026?"
    }
  ],
  "elisa.campos@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Produtos",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.463,88 para Alvorada Sistemas Ltda, realizado em 14/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araucária Comunicação S.A.?",
      "followupText": "Foi realizado em 15/09/2026, no valor exato de R$ 581,40.",
      "followupSupplier": "Araucária Comunicação S.A.",
      "followupHint": "Complemento: 15/09/2026 · R$ 581,40"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Folha Restrita",
      "badge": "Escala · Retorno via E-mail",
      "text": "Bom dia! Poderiam enviar o comprovante da folha de pagamento de 08/2026, no valor de R$ 1.297.055,35?"
    }
  ],
  "murilo.antunes@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Produtos",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 7.953,80 para Araucária Gráfica Ltda, realizado em 20/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araucária Representações S.A. referente a janeiro de 2026?",
      "followupText": "Foi realizado em 15/01/2026, no valor exato de R$ 6.358,14.",
      "followupSupplier": "Araucária Representações S.A.",
      "followupHint": "Complemento: 15/01/2026 · R$ 6.358,14"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Marketing",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 5.040,43 para Araucária Construções ME, feito em 02/10/2026?"
    }
  ],
  "tatiana.gomes@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Produtos",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 16.517,19 para Araucária Tecnologia EPP, realizado em 27/08/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araújo & Barbosa Suprimentos Ltda?",
      "followupText": "Foi realizado em 21/01/2026, no valor exato de R$ 250,43.",
      "followupSupplier": "Araújo & Barbosa Suprimentos Ltda",
      "followupHint": "Complemento: 21/01/2026 · R$ 250,43"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Tech",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 2.287,97 para Araucária Construções EPP, feito em 23/04/2026?"
    }
  ],
  "diego.amaral@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área RH",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 16.531,75 para Alvorada Assessoria Ltda, realizado em 08/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Alvorada Construções ME referente a janeiro de 2026?",
      "followupText": "Foi realizado em 28/01/2026, no valor exato de R$ 3.349,98.",
      "followupSupplier": "Alvorada Construções ME",
      "followupHint": "Complemento: 28/01/2026 · R$ 3.349,98"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Marketing",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 4.053,70 para Araújo & Barbosa Sistemas ME, feito em 23/01/2026?"
    }
  ],
  "juliana.pires@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área RH",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 11.415,07 para Alvorada Consultoria S.A., realizado em 20/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Alvorada Gráfica Ltda?",
      "followupText": "Foi realizado em 22/01/2026, no valor exato de R$ 8.350,93.",
      "followupSupplier": "Alvorada Gráfica Ltda",
      "followupHint": "Complemento: 22/01/2026 · R$ 8.350,93"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Produtos",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 3.687,52 para Araújo & Bastos Soluções Ltda, feito em 26/01/2026?"
    }
  ],
  "renata.costa@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área RH",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 998,13 para Alvorada Telecom ME, realizado em 12/08/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araucária Representações Ltda referente a março de 2026?",
      "followupText": "Foi realizado em 02/03/2026, no valor exato de R$ 8.157,67.",
      "followupSupplier": "Araucária Representações Ltda",
      "followupHint": "Complemento: 02/03/2026 · R$ 8.157,67"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Tech",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 3.177,23 para Araucária Serviços EPP, feito em 26/01/2026?"
    }
  ],
  "aline.barros@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Tech",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.367,50 para Araújo & Costa Produções ME, realizado em 14/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araújo & Fontes Suprimentos Ltda?",
      "followupText": "Foi realizado em 02/02/2026, no valor exato de R$ 1.781,19.",
      "followupSupplier": "Araújo & Fontes Suprimentos Ltda",
      "followupHint": "Complemento: 02/02/2026 · R$ 1.781,19"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Folha Restrita",
      "badge": "Escala · Retorno via E-mail",
      "text": "Bom dia! Poderiam enviar o comprovante da folha de pagamento de 10/2026, no valor de R$ 1.572.281,03?"
    }
  ],
  "rafael.menezes@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Tech",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 1.866,04 para Araújo & Macedo Treinamentos Ltda, realizado em 27/08/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Bom dia! Poderiam me enviar o comprovante do pagamento para Araújo & Moura Assessoria EPP referente a janeiro de 2026?",
      "followupText": "Foi realizado em 06/01/2026, no valor exato de R$ 3.619,69.",
      "followupSupplier": "Araújo & Moura Assessoria EPP",
      "followupHint": "Complemento: 06/01/2026 · R$ 3.619,69"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Marketing",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 3.567,95 para Araújo & Bastos Engenharia Ltda, feito em 19/06/2026?"
    }
  ],
  "thiago.faria@empresa-ficticia.example": [
    {
      "type": "enviar",
      "label": "Envio Autorizado · Área Tech",
      "badge": "Envia o Comprovante",
      "text": "Olá! Preciso do comprovante do pagamento de R$ 30.350,25 para Araújo & Moura Transportes Ltda, realizado em 08/01/2026."
    },
    {
      "type": "pedir_informacao",
      "label": "Pedir Informações · Múltiplos Pagamentos",
      "badge": "Pede Data ou Valor",
      "text": "Oi! Poderiam me enviar o comprovante do pagamento realizado para Araújo & Souza Logística Ltda?",
      "followupText": "Foi realizado em 25/02/2026, no valor exato de R$ 1.188,58.",
      "followupSupplier": "Araújo & Souza Logística Ltda",
      "followupHint": "Complemento: 25/02/2026 · R$ 1.188,58"
    },
    {
      "type": "escalar",
      "label": "Escalar ao Financeiro · Centro de Custo de Produtos",
      "badge": "Escala · Retorno via E-mail",
      "text": "Olá! Podem me enviar o comprovante do pagamento de R$ 1.250,00 para Araújo & Costa Produções Ltda, feito em 14/01/2026?"
    }
  ]
};
