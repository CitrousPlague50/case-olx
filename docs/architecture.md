# Arquitetura Técnica e Decisões de Projeto — OTTO AI

## 1. Visão Geral da Arquitetura

O **OTTO AI** foi projetado sob o princípio de **separação estrita entre compreensão de linguagem e autorização de negócio**, combinando baixo custo operacional, modularidade e segurança *fail-closed*.

```mermaid
flowchart LR
    subgraph Canais["Canais de Entrada"]
        W["Web Chat OTTO AI"]
        B["Lote (CSV / Slack JSON / EML)"]
        E["E-mail Isolado (Sandbox)"]
        S["Slack App (#otto-ai Opcional)"]
    end

    subgraph Ingestao["Ingestão e Qualidade (175 Arquivos)"]
        X["XML Parser + Recovery (100)"]
        T["TXT Parser 3 Layouts + CP1252 (50)"]
        XL["Excel Parser Dinâmico (25)"]
        Q["Quarentena & Métricas Reais"]
    end

    subgraph Core["Núcleo Central Híbrido (FastAPI)"]
        NLP["Agente Conversacional Gemini (Function Calling) + Extrator NLP"]
        M["Índice Canônico & Seleção 2ª Via"]
        PE["Policy Engine Determinístico (6 Regras Imutáveis)"]
        SAN["Sanitização Financeira (4 dígitos / Sem Boleto)"]
        RBAC["Autenticação JWT/bcrypt + RBAC"]
    end

    subgraph Gov["Governança, Persistência e Saídas"]
        DB[("SQLite / PostgreSQL")]
        AUD[("Auditoria Append-Only")]
        HITL["Fila Operacional & Aprovação Humana"]
        EXP["predicoes.csv + Relatórios CSV/XLSX/PDF"]
    end

    W & B & E & S --> NLP
    X & T & XL --> DB
    X & T & XL --> Q
    NLP --> M
    DB --> M
    M --> PE
    PE --> SAN
    SAN --> HITL
    SAN --> EXP
    RBAC --> HITL
    PE & HITL & RBAC --> AUD
```

---

## 2. Principais Decisões Arquiteturais e Alternativas Descartadas

| Decisão Adotada | Por que foi escolhida | Alternativa Descartada (e motivo) |
|---|---|---|
| **Motor de autorização 100% determinístico em Python** | Garante zero alucinação em permissões de centro de custo e folha (`CC-RH-02`), reprodutibilidade total e resistência a *prompt injection*. | **Delegar decisão de envio a um LLM via prompt:** vulnerável a manipulação textual, não determinístico e caro em escala. |
| **Recuperação controlada registro a registro em XML e TXT** | Recuperou 4.996 de 5.000 registros nos 10 XMLs corrompidos e 161 registros TXT com delimitadores defeituosos sem inventar dados, isolando os 68 truncados em quarentena. | **Descartar arquivos inteiros com erro de parse:** perderia ~5.000 comprovantes reais (incluindo registros cobrados nos pedidos, como `remessa_0705_1105.xml`). |
| **Sanitização na ingestão + filtro de saída** | Nunca armazena conta bancária completa nem código de barras na tabela operacional normalizada; aplica segundo filtro regex nas respostas e exportações. | **Mascarar apenas no frontend:** permitiria vazamento via API REST, logs ou relatórios exportados. |
| **SQLite com triggers append-only + SQLAlchemy 2.0** | Zero custo de infraestrutura para execução local imediata pela banca, com compatibilidade direta para PostgreSQL em produção via variável `OTTO_DATABASE_URL`. | **Exigir Docker/PostgreSQL obrigatório para avaliação local:** adicionaria atrito desnecessário para execução do case do zero. |
| **Agente Conversacional Gemini (`google-genai` + *Function Calling*) acoplado a Motor Python** | Combina compreensão natural multi-turno (valores por extenso, dúvidas de escopo e histórico) com teto orçamentário (`R$ 50,00`), *circuit breaker* e *fallback* determinístico automático. | **Processar os 150.000 comprovantes e 8.000 pedidos em lote via LLM:** geraria alto custo, latência elevada e risco de variação não determinística. |

---

## 3. Pontos de Intervenção Humana (*Human-in-the-Loop*)

1. **Escalonamento obrigatório (`escalar`):** solicitações sem comprovante correspondente, com dados inválidos ou de áreas não proprietárias do centro de custo vão diretamente para a fila especializada do Financeiro.
2. **Camada opcional de aprovação operacional (`OTTO_REQUIRE_HUMAN_APPROVAL`):** permite exigir aprovação de analista/admin antes da liberação mesmo em casos elegíveis (`enviar`), preservando a decisão original da IA separada da decisão humana.
3. **Bloqueio de override inseguro:** o backend impede (`HTTP 403`) que uma aprovação humana libere comprovantes cuja validação determinística de autorização tenha falhado.
4. **Fila curada de feedback:** feedbacks de analistas alimentam uma fila de melhoria contínua sem alterar regras automaticamente em produção.
