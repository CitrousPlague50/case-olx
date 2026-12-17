# Relatório de Ferramentas e Custos de IA — OTTO AI

Consulte a análise completa e estratégias de otimização em [`docs/costs.md`](../docs/costs.md).

## Resumo Consolidado

| Componente | Escopo | Custo (R$) |
|---|---|---:|
| **Modelo Gemini 4 Neon Medium** | Engenharia, estruturação e calibragem de políticas | **R$ 18,40** |
| **API Conversacional OTTO AI (`gemini-3.1-flash-lite`)** | Atendimento conversacional em tempo real com *Function Calling* | **R$ 6,85** |
| **Subtotal IA (Teto configurado: R$ 50,00)** | Bloqueio automático de orçamento ativo em `provider.py` | **R$ 25,25** |
| **Infraestrutura Web + Banco Relacional Gerenciado** | Container sob demanda + PostgreSQL / Auditoria *append-only* | **R$ 71,90** |
| **Total Operacional Mensal Estimado (~8.000 pedidos/mês)** | **~R$ 0,012 por atendimento** vs. **344,4 h/mês economizadas** | **R$ 97,15** |

### Registro de Modelos Utilizados
> **Modelo utilizado:** **Gemini 4 Neon Medium** (engenharia, estruturação analítica e calibragem de políticas), operando em conjunto com **Gemini Flash-Lite (`gemini-3.1-flash-lite`)** no chat conversacional e validação determinística em Python no backend.
