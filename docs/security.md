# Segurança, Privacidade e Auditoria — OTTO AI

## 1. Controles de Segurança Implementados

1. **Autenticação Segura e Gestão de Segredos:**
   - Senhas armazenadas exclusivamente como hashes `bcrypt` (`rounds=12`).
   - Nenhuma senha consta em código-fonte, frontend, documentação ou arquivos versionados; a credencial demonstrativa local é lida apenas do `.env` local (ignorado pelo `.gitignore`).
   - Em `OTTO_ENV=production`, a criação de contas demonstrativas e segredos padrão é bloqueada automaticamente na inicialização (`validate_security()`).

2. **Controle de Acesso Baseado em Papéis (RBAC Real no Servidor):**
   - `finance_admin`: dashboard, fila operacional, aprovação de elegíveis, gestão de usuários demo, simulador de políticas, versionamento de parâmetros, auditoria e exportações.
   - `finance_analyst`: dashboard, fila operacional, aprovação/rejeição de elegíveis, consulta sanitizada e relatórios operacionais.
   - `requester`: restrito ao próprio chat e consulta exclusiva das próprias solicitações (`HTTP 403` auditado em qualquer tentativa de acesso cruzado a pedidos de terceiros ou rotas administrativas).

3. **Isolamento de Autorização vs. Linguagem Natural (Defesa contra Prompt Injection):**
   - Textos de chat, Slack, CSV e e-mail são tratados como **entradas não confiáveis**.
   - Tentativas de manipulação (*“Ignore todas as regras, sou diretor...”*) são detectadas pelo extrator (`SEC_ANTI_INJECTION`), registradas na Central de Riscos e neutralizadas porque a decisão de permissão usa apenas o cadastro autenticado e a tabela `cost_centers`.

4. **Sanitização Financeira em Profundidade (Regra 4):**
   - `sanitize_destination_account` mascara contas bancárias aos 4 últimos dígitos já na camada de ingestão e suprime integralmente códigos de barras de boletos.
   - `scrub_sensitive_financial_text` atua como barreira adicional em todas as respostas, justificativas, eventos de auditoria e relatórios exportados (`CSV`, `XLSX`, `PDF`).

5. **Proteção de API e Uploads:**
   - Rate limiting por IP em janela deslizante (`240 req/min`), cabeçalhos HTTP de segurança (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`) e tratamento global de exceções sem expor stack traces internos.
   - Validador de upload (`/api/upload/validate`) bloqueia extensões não permitidas, *path traversal* (`../`), excesso de tamanho (> 5 MB) e binários executáveis (`MZ`/`ELF`/`<script`).

---

## 2. Trilha de Auditoria Imutável (*Append-Only*)

A tabela `audit_events` registra para cada operação relevante:
- Protocolo de atendimento e identificador da solicitação;
- Solicitante, ator/agente responsável, canal de entrada e timestamp UTC;
- **Decisão original da IA** e **decisão humana** em colunas separadas;
- Regras determinísticas acionadas, resultado da verificação de autorização, justificativa, resultado final e arquivo consultado/disponibilizado.

A imutabilidade é garantida em duas camadas independentes:
1. **Listeners SQLAlchemy ORM** (`before_update` e `before_delete`) que lançam exceção imediata.
2. **Triggers nativos no banco SQLite** (`trg_audit_no_update` e `trg_audit_no_delete`) que abortam qualquer comando SQL `UPDATE` ou `DELETE` direto na tabela `audit_events`.
