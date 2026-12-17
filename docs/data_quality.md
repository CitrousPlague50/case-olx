# Relatório de Qualidade dos Dados — OTTO AI

> **Nota:** Todos os indicadores abaixo foram medidos dinamicamente durante o processamento real da base `base_candidato`.

## 1. Resumo de Volume e Origens Analisadas

| Indicador | Valor Medido |
|---|---:|
| Arquivos XML analisados | 100 |
| Arquivos TXT analisados | 50 |
| Arquivos Excel (`.xlsx`) analisados | 25 |
| **Total de arquivos de comprovantes** | **175** |
| Abas de dados Excel processadas | 49 |
| Abas auxiliares Excel ignoradas (`aux`) | 9 |
| Centros de custo cadastrados | 54 |
| Fornecedores cadastrados | 1805 |
| Solicitantes cadastrados | 24 |
| **Total de registros de pagamento encontrados** | **150.009** |
| Registros normalizados persistidos | 149.941 |
| Registros válidos e utilizáveis | 146.267 |
| Registros normalizados com dados críticos inválidos/incompletos | 3.674 |
| Registros irrecuperáveis segregados em quarentena | 68 |
| Pagamentos únicos canônicos (após deduplicação e resolução de 2ª via) | 144.460 |
| Cópias duplicadas da mesma via identificadas | 1.341 |
| Primeiras vias substituídas por 2ª via mais recente | 500 |

## 2. Tabela Consolidada de Defeitos, Tratamentos e Recuperação

| Defeito Identificado | Origem | Quantidade | Tratamento Aplicado | Recuperados | Não Recuperados |
|---|---|---:|---|---:|---:|
| Aba auxiliar de apoio ignorada ('aux') | EXCEL | 9 | Identificação estrutural de abas auxiliares de de-para sem colunas de pagamento. | 0 | 0 |
| Arquivo em codificação CP1252 (convertido para UTF-8) | TXT | 8003 | Detecção automática de fallback UTF-8 -> CP1252 e normalização integral para UTF-8. | 8003 | 0 |
| CNPJ ausente ou incompleto (recuperado via cadastro) | EXCEL | 1071 | Vinculação exata pela razão social normalizada no cadastro de fornecedores. | 1071 | 0 |
| CNPJ ausente ou incompleto (recuperado via cadastro) | TXT | 1008 | Vinculação exata pela razão social normalizada no cadastro de fornecedores. | 1008 | 0 |
| CNPJ ausente ou incompleto (recuperado via cadastro) | XML | 980 | Vinculação exata pela razão social normalizada no cadastro de fornecedores. | 980 | 0 |
| CNPJ ausente ou inválido sem correspondência | EXCEL | 23 | Sinalização de inconsistência cadastral na camada de risco. | 0 | 23 |
| CNPJ ausente ou inválido sem correspondência | TXT | 29 | Sinalização de inconsistência cadastral na camada de risco. | 0 | 29 |
| CNPJ ausente ou inválido sem correspondência | XML | 32 | Sinalização de inconsistência cadastral na camada de risco. | 0 | 32 |
| Cabeçalho deslocado (linhas de título acima da tabela) | EXCEL | 39 | Varredura dinâmica das primeiras 10 linhas e mapeamento semântico das 9 colunas independente da ordem. | 39 | 0 |
| Centro de custo ausente (preenchido via fornecedor padrão) | EXCEL | 854 | Aplicação determinística da Regra 2 utilizando centro_custo_padrao comprovado no cadastro. | 854 | 0 |
| Centro de custo ausente (preenchido via fornecedor padrão) | TXT | 871 | Aplicação determinística da Regra 2 utilizando centro_custo_padrao comprovado no cadastro. | 871 | 0 |
| Centro de custo ausente (preenchido via fornecedor padrão) | XML | 794 | Aplicação determinística da Regra 2 utilizando centro_custo_padrao comprovado no cadastro. | 794 | 0 |
| Centro de custo ausente sem fornecedor cadastrado | EXCEL | 13 | Mantido nulo; qualquer solicitação associada é escalada ao Financeiro (fail-closed). | 0 | 13 |
| Centro de custo ausente sem fornecedor cadastrado | TXT | 22 | Mantido nulo; qualquer solicitação associada é escalada ao Financeiro (fail-closed). | 0 | 22 |
| Centro de custo ausente sem fornecedor cadastrado | XML | 5 | Mantido nulo; qualquer solicitação associada é escalada ao Financeiro (fail-closed). | 0 | 5 |
| Centro de custo inexistente (substituído pelo padrão do fornecedor) | EXCEL | 470 | Substituição auditada pelo centro_custo_padrao do fornecedor. | 470 | 0 |
| Centro de custo inexistente (substituído pelo padrão do fornecedor) | TXT | 482 | Substituição auditada pelo centro_custo_padrao do fornecedor. | 482 | 0 |
| Centro de custo inexistente (substituído pelo padrão do fornecedor) | XML | 511 | Substituição auditada pelo centro_custo_padrao do fornecedor. | 511 | 0 |
| Centro de custo inexistente sem fallback | EXCEL | 4 | Escalonamento obrigatório ao Financeiro. | 0 | 4 |
| Centro de custo inexistente sem fallback | TXT | 4 | Escalonamento obrigatório ao Financeiro. | 0 | 4 |
| Centro de custo inexistente sem fallback | XML | 8 | Escalonamento obrigatório ao Financeiro. | 0 | 8 |
| Cópia duplicada da mesma via de pagamento | EXCEL | 688 | Deduplicação lógica por protocolo e via (is_duplicate_copy=True), mantendo rastreabilidade de todas as origens. | 688 | 0 |
| Cópia duplicada da mesma via de pagamento | TXT | 430 | Deduplicação lógica por protocolo e via (is_duplicate_copy=True), mantendo rastreabilidade de todas as origens. | 430 | 0 |
| Cópia duplicada da mesma via de pagamento | XML | 223 | Deduplicação lógica por protocolo e via (is_duplicate_copy=True), mantendo rastreabilidade de todas as origens. | 223 | 0 |
| Data fora do exercício 2026 (ano inconsistente) | EXCEL | 132 | Data preservada com flag 'data_fora_periodo_2026' para auditoria e análise de risco. | 0 | 132 |
| Data fora do exercício 2026 (ano inconsistente) | TXT | 154 | Data preservada com flag 'data_fora_periodo_2026' para auditoria e análise de risco. | 0 | 154 |
| Data fora do exercício 2026 (ano inconsistente) | XML | 169 | Data preservada com flag 'data_fora_periodo_2026' para auditoria e análise de risco. | 0 | 169 |
| Data inválida ou ausente | EXCEL | 624 | Marcação de registro como não utilizável para envio automático (fail-closed). | 0 | 624 |
| Data inválida ou ausente | TXT | 552 | Marcação de registro como não utilizável para envio automático (fail-closed). | 0 | 552 |
| Data inválida ou ausente | XML | 594 | Marcação de registro como não utilizável para envio automático (fail-closed). | 0 | 594 |
| Delimitador ';' ausente entre campos adjacentes | TXT | 93 | Separação determinística por fronteira léxica inequívoca (data/valor, valor/razão social, razão social/CNPJ). | 93 | 0 |
| Delimitador '|' duplicado (coluna vazia extra) | TXT | 68 | Remoção controlada da coluna vazia adjacente ao delimitador duplicado validando posição do protocolo. | 68 | 0 |
| Divergência de grafia/truncamento em nome de fornecedor | EXCEL | 1973 | Vinculação via CNPJ/prefixo de 40 caracteres preservando favorecido_original e fornecedor_canonico. | 1973 | 0 |
| Divergência de grafia/truncamento em nome de fornecedor | TXT | 16182 | Vinculação via CNPJ/prefixo de 40 caracteres preservando favorecido_original e fornecedor_canonico. | 16182 | 0 |
| Divergência de grafia/truncamento em nome de fornecedor | XML | 1972 | Vinculação via CNPJ/prefixo de 40 caracteres preservando favorecido_original e fornecedor_canonico. | 1972 | 0 |
| Formato de data não convencional normalizado | EXCEL | 17 | Conversão determinística para ISO-8601 (YYYY-MM-DD). | 17 | 0 |
| Formato de data não convencional normalizado | TXT | 12 | Conversão determinística para ISO-8601 (YYYY-MM-DD). | 12 | 0 |
| Formato de data não convencional normalizado | XML | 9 | Conversão determinística para ISO-8601 (YYYY-MM-DD). | 9 | 0 |
| Fornecedor não reconhecido no cadastro mestre | EXCEL | 454 | Marcação fornecedor_reconhecido=False e bloqueio de inferência de centro de custo padrão. | 0 | 454 |
| Fornecedor não reconhecido no cadastro mestre | TXT | 451 | Marcação fornecedor_reconhecido=False e bloqueio de inferência de centro de custo padrão. | 0 | 451 |
| Fornecedor não reconhecido no cadastro mestre | XML | 443 | Marcação fornecedor_reconhecido=False e bloqueio de inferência de centro de custo padrão. | 0 | 443 |
| Linha totalizadora de rodapé ignorada (TOTAL) | EXCEL | 32 | Filtro de linhas de somatório/rodapé (TOTAL) para evitar falsos registros inválidos. | 0 | 0 |
| Linha totalizadora de rodapé ignorada (TOTAL) | TXT | 16 | Filtro de linhas de somatório/rodapé (TOTAL) para evitar falsos registros inválidos. | 0 | 0 |
| Múltiplas vias do mesmo pagamento (1ª e 2ª via) | MULTI-ORIGEM | 500 | Agrupamento por protocolo e seleção automática da versão mais recente (2ª via) conforme Regra 3. | 500 | 0 |
| Protocolo de pagamento ausente | EXCEL | 297 | Sinalização em quality_flags; registro mantido para rastreabilidade sem protocolo fabricado. | 0 | 297 |
| Protocolo de pagamento ausente | TXT | 278 | Sinalização em quality_flags; registro mantido para rastreabilidade sem protocolo fabricado. | 0 | 278 |
| Protocolo de pagamento ausente | XML | 311 | Sinalização em quality_flags; registro mantido para rastreabilidade sem protocolo fabricado. | 0 | 311 |
| Protocolo inválido | TXT | 9 | Sinalização de protocolo inválido sem geração artificial de código. | 0 | 9 |
| Registro CNAB largura fixa truncado (< 103 caracteres) | TXT | 64 | Segregação em quarentena (quarantine_records) sem fabricar protocolo, forma ou via ausentes. | 0 | 64 |
| Valor monetário inválido, zerado ou negativo | EXCEL | 644 | Marcação como não utilizável (is_usable=False) impedindo associação financeira insegura. | 0 | 644 |
| Valor monetário inválido, zerado ou negativo | TXT | 667 | Marcação como não utilizável (is_usable=False) impedindo associação financeira insegura. | 0 | 667 |
| Valor monetário inválido, zerado ou negativo | XML | 620 | Marcação como não utilizável (is_usable=False) impedindo associação financeira insegura. | 0 | 620 |
| XML com erro estrutural (tags abertas, '&' literal ou truncamento EOF) | XML | 5000 | Recuperação controlada bloco a bloco (<pagamento>/<Registro>), escape de '&' literal, fechamento de tags folha e quarentena de blocos truncados sem inventar dados. | 4996 | 4 |
