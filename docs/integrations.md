# Integrações Opcionais (E-mail Controlado e Slack) — OTTO AI

Ambas as integrações utilizam **exatamente o mesmo backend e o mesmo motor determinístico de decisão** do chat web, sem duplicar regras de negócio e sem interromper a operação principal quando desabilitadas.

---

## 1. Arquitetura de Integração de E-mail (Isolada e em Modo Sandbox)

### 1.1. Escopo e Isolamento
- **Destinatários monitorados permitidos** (`OTTO_EMAIL_ALLOWED_RECIPIENTS`):
  - `gabriel.fregolente+1@kolab.com.br`
  - `gabriel.fregolente@kolab.com.br`
- **Remetente de teste permitido** (`OTTO_EMAIL_ALLOWED_TEST_SENDERS`):
  - `gabrielfregolente2013@gmail.com`
- **Validação por cabeçalhos reais RFC-5322:** o serviço `backend/integrations/email/service.py` inspeciona os cabeçalhos reais `Delivered-To`, `X-Original-To`, `To`, `From` e `Message-ID`, recusando e auditando mensagens enviadas a outros destinatários ou originadas por remetentes fora da lista autorizada.
- **Particularidade técnica do alias `+1`:** endereços com *subaddressing* (`+1`) geralmente entregam mensagens na mesma caixa postal subjacente do endereço principal. Por isso, o sistema não assume caixas independentes: exige filtragem explícita pelo cabeçalho `Delivered-To`/`To` e pasta dedicada (`OTTO_EMAIL_IMAP_FOLDER=OTTO_TESTE`), mantendo o *polling* IMAP externo desabilitado por padrão (`OTTO_EMAIL_ENABLED=false`) até que o filtro server-side esteja ativo.
- **Saída em modo rascunho/sandbox (`OTTO_EMAIL_SANDBOX_OUTBOUND=true`):** nenhuma mensagem real é disparada automaticamente por SMTP no ambiente inicial.

### 1.2. Cenários de Teste Controlados Implementados
1. **Cenário 8.2 — Pagamento identificado (`Estrela Telecom Ltda`, 28/01/2026, R$ 4.550,56, PIX):**
   - Localiza `PAG-2026-013197` (`Controle de pagamentos v3.xlsx`, aba `Jan-26`, linha `477`), valida a permissão demonstrativa da área `Tech` (isolada com `is_demo_only=True` sem alterar os 24 solicitantes oficiais nem as 7.800 predições) e gera rascunho sanitizado.
2. **Cenário 8.3 — Informação insuficiente (`Estrela Telecom Ltda` sem data ou valor):**
   - Identifica múltiplos pagamentos do fornecedor e retorna `pedir_informacao` solicitando data ou valor, sem escolher arbitrariamente um registro.

---

## 2. Integração Opcional com Slack (`#otto-ai`)

- **Botão na interface:** *“Conversar com o OTTO no Slack”* consulta `/api/integrations/status` e só abre o canal `#otto-ai` quando uma URL real HTTPS está configurada em `OTTO_SLACK_CHANNEL_URL`. Sem URL configurada, exibe aviso transparente informando que a integração ainda não está habilitada.
- **Estrutura preparada (`backend/integrations/slack/service.py`):**
  - Escopos mínimos: `app_mention` e `chat:write`.
  - Compatível com *Socket Mode* para execução local sem expor webhook público, dependendo de autorização prévia do administrador do workspace.
  - Idempotência por hash do evento `(user, channel, ts)` e degradação graciosa caso a API do Slack esteja indisponível.
