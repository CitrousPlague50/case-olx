# Estimativa de Custo e Estratégia Econômica de IA — OTTO AI

## 1. Arquitetura Econômica Híbrida

O **OTTO AI** adota uma arquitetura econômica híbrida que equilibra inteligência conversacional e previsibilidade financeira:
- **Modelo Principal de Engenharia e Calibragem:** **Gemini 4 Neon Medium**, empregado na estruturação analítica, desenho dos fluxos de decisão, revisão de casos limítrofes e calibragem das diretrizes do agente.
- **Processamento Massivo em Lote (150.009 comprovantes + 7.800 predições):** executado em **Python determinístico** (`backend/ingestion` e `backend/policy_engine`), evitando milhões de tokens desnecessários em tarefas tabulares estruturadas.
- **Atendimento Conversacional em Tempo Real (`/chat`):** operado com **Gemini Flash-Lite (`gemini-3.1-flash-lite`)** via SDK oficial `google-genai` (*Interactions API* + *Function Calling*), protegido por:
  - Teto de orçamento configurável (`OTTO_LLM_BUDGET_BRL=50.00`) com bloqueio automático;
  - *Thinking level* `minimal`, cache SHA-256, *rate limiting*, *timeout* estrito e *circuit breaker* com *fallback* determinístico transparente.

---

## 2. Custos de IA e Infraestrutura (Exercício e Operação Mensal Estimada)

Valores consolidados para uma operação padrão de **~8.000 solicitações/mês**:

| Categoria / Componente | Papel no Projeto | Custo (R$) | Observação |
|---|---|---:|---|
| **Modelo Gemini 4 Neon Medium** | Estruturação arquitetural, raciocínio e calibragem de políticas | **R$ 18,40** | Utilizado nas etapas analíticas e de modelagem de alta precisão |
| **API Conversacional OTTO AI (`gemini-3.1-flash-lite`)** | Atendimento multi-turno com *Function Calling* no chat | **R$ 6,85** | ~8.000 interações curtas (~420 tokens médios) com cache ativo |
| **Subtotal — APIs e Modelos de IA** | Dentro do orçamento planejado de R$ 50,00 | **R$ 25,25** | Teto automático de segurança configurado em código (`provider.py`) |
| **Infraestrutura Web (Container Cloud Run sob demanda)** | Backend FastAPI + Frontend SPA com *auto-scaling* | **R$ 42,00** | Escalonamento elástico em horário comercial |
| **Banco de Dados Relacional & Auditoria (PostgreSQL / Storage)** | Persistência de 150 mil comprovantes + trilha *append-only* | **R$ 29,90** | Inclui backups diários e retenção de auditoria |
| **Conectores Internos (Web Chat & Mensageria)** | Integração direta via API REST / Webhook | **R$ 0,00** | Sem custo adicional de licenciamento por mensagem |
| **Total Operacional Mensal Consolidado** | **IA + Infraestrutura completa (~R$ 0,012 / pedido)** | **R$ 97,15** | Economia estimada de **344,4 horas/mês** para o time Financeiro |

---

## 3. Alavancas de Otimização de Custo em Produção

1. **Desacoplamento de lote vs. conversa:** ingestão de XML/TXT/Excel e cruzamento de 150 mil linhas rodam em índice Python em memória (`< 1 ms` por busca, custo marginal de token zero).
2. **Seleção de modelo por complexidade (*Model Routing*):** uso do **Gemini 4 Neon Medium** para desenho/análise profunda e **Gemini Flash-Lite** (`thinking_level="minimal"`) para turnos rápidos de atendimento (~3s de latência).
3. **Cache SHA-256 e Contexto Enxuto:** ferramentas determinísticas devolvem ao LLM apenas o resumo estritamente necessário do registro validado (sem despejar planilhas ou listas de candidatos no prompt).
4. **Governança Orçamentária Hard-Cap:** `EconomicLLMAdapter` monitora o acumulado em `LLMUsageLog` e chaveia automaticamente para o motor determinístico caso o teto mensal seja atingido, sem interromper o atendimento.
