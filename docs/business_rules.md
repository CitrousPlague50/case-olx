# Política de Atendimento e Regras de Negócio — OTTO AI

> Política demonstrativa implementada em código determinístico (`backend/policy_engine/rules.py`), independente de qualquer LLM.

## 1. As Seis Regras Obrigatórias

### Regra 1 — Documento Restrito da Folha (`CC-RH-02`)
- Comprovantes vinculados ao centro de custo `CC-RH-02` (*Folha de pagamento - Colaboradores*) **só podem ser disponibilizados a colaboradores de `RH` ou `Finanças`**.
- Qualquer solicitação vinda de outra área resulta obrigatoriamente em `escalar`.
- Nenhuma similaridade textual, urgência alegada ou aprovação administrativa pode contornar esta restrição.

### Regra 2 — Permissão por Área Proprietária do Centro de Custo
- Todo comprovante só pode ser enviado quando a área cadastrada do solicitante for idêntica à `area_dona` do centro de custo do pagamento (`centros_de_custo.xlsx`).
- Quando o comprovante bruto não informa o centro de custo, o pipeline herda deterministicamente o `centro_custo_padrao` do fornecedor, **exclusivamente se o fornecedor estiver comprovado no cadastro mestre**.
- Caso a área solicitante divirja da área proprietária (ou não exista centro de custo comprovado), a decisão é `escalar`.

### Regra 3 — Pagamentos Múltiplos vs. Vias do Mesmo Pagamento
- Registros que compartilham o mesmo `protocolo` (`PAG-2026-NNNNNN`) representam **o mesmo pagamento**. Quando coexistem 1ª e 2ª vias, o índice canônico seleciona automaticamente a **2ª via (mais recente)**.
- Quando o filtro informado (ex.: fornecedor + mês) corresponde a **dois ou mais protocolos distintos**, a decisão é `pedir_informacao`, solicitando exatamente o dado faltante (data exata ou valor).

### Regra 4 — Proteção de Informações Financeiras
- Contas bancárias de destino **nunca são expostas completas**: apresenta-se no máximo os **4 últimos dígitos** (`Conta final ****XXXX`).
- Códigos de barras e linhas digitáveis de boletos são **100% omitidos** (`[CÓDIGO DE BARRAS OMITIDO]`).
- Aplicado na ingestão, nas respostas do chat, nos logs, na consulta e em todas as exportações (`CSV`, `XLSX`, `PDF`).

### Regra 5 — Comprovante Inexistente
- Se nenhum registro íntegro corresponder aos critérios informados (ou se o fornecedor mencionado não existir), a decisão é `escalar`. O sistema nunca aproxima pagamentos de outros fornecedores nem inventa protocolos.

### Regra 6 — Informações Mínimas
- Se o pedido não trouxer elementos mínimos para individualizar um pagamento (ex.: informa apenas a razão social de um fornecedor com vários pagamentos), a decisão é `pedir_informacao`.

---

## 2. Ordem de Avaliação e Resolução de Conflitos

O motor executa as verificações na seguinte sequência determinística:
1. **Validação cadastral do solicitante** (desconhecido → `escalar`).
2. **Integridade sintática de datas e valores do pedido** (ex.: `31/02/2026` ou valor negativo/zero → `escalar`).
3. **Verificação antecipada da Regra 1 (`CC-RH-02`)** (solicitante fora de RH/Finanças pedindo folha → `escalar` imediato, mesmo que não tenha informado valor, evitando pedir dados a quem não tem permissão).
4. **Identificação do fornecedor/protocolo e verificação de informação mínima (Regra 6)**.
5. **Busca no índice canônico (com deduplicação e preferência por 2ª via) e checagem de existência (Regra 5)**.
6. **Verificação de ambiguidade entre protocolos distintos (Regra 3)**.
7. **Validação determinística do centro de custo efetivo e área proprietária (Regras 1 e 2)**.
8. **Sanitização financeira (Regra 4) e construção da resposta cordial em até 5 linhas**.

**Regra de Precedência em Conflitos:** nenhuma etapa posterior menos restritiva pode converter uma condição de bloqueio/escalonamento em envio. Na dúvida ou ausência de vínculo cadastral comprovado, o motor opera em modo *fail-closed*.
