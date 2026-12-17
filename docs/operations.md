# Operação, Fila Humana, SLA e Governança — OTTO AI

## 1. Fluxo Operacional e Aprovação Humana

O OTTO AI separa rigorosamente duas camadas:
1. **Decisão Determinística do Motor (`decisao_ia`):** `enviar`, `pedir_informacao` ou `escalar` — preservada de forma imutável no registro da solicitação.
2. **Estado Operacional Humano (`status_operacional`):**
   - `aguardando_aprovacao` (quando `OTTO_REQUIRE_HUMAN_APPROVAL=true` para envios elegíveis);
   - `aprovado`;
   - `rejeitado`;
   - `escalado`;
   - `aguardando_informacao`;
   - `concluido`.

**Invariante de Segurança:** um administrador ou analista pode aprovar ou rejeitar operacionalmente solicitações elegíveis, mas **jamais pode aprovar (`HTTP 403`) um caso cuja verificação determinística de autorização seja inválida** (ex.: área diferente da proprietária do centro de custo ou acesso fora de RH/Finanças à folha `CC-RH-02`).

---

## 2. Separação entre Métricas Medidas e Estimativas de Impacto

### Métricas Medidas (calculadas sobre os dados reais)
- Total de solicitações recebidas por período, canal (`CSV`, `Slack`, `E-mail`), área e fornecedor;
- Quantidade e percentual real de decisões `enviar`, `pedir_informacao` e `escalar`;
- Principais motivos reais de escalonamento e vetores de risco;
- Latência média medida de processamento por solicitação no motor determinístico.

### Estimativa de Horas Potencialmente Economizadas
Como a base histórica não possui o timestamp de encerramento humano anterior, o impacto em horas é calculado como estimativa transparente com premissa editável pelo gestor:

$$\text{Horas economizadas} = \frac{\text{Solicitações automatizadas} \times \text{Tempo médio manual por solicitação (min)}}{60}$$

Na base processada completa (8.000 pedidos, sendo **3.932** solicitações com decisão `enviar`: 97 no gabarito + 3.835 nas predições), adotando a premissa padrão configurável de **5,0 minutos/solicitação**, a estimativa potencial é de **327,67 horas** liberadas da busca manual repetitiva (exibida sempre acompanhada da premissa utilizada).

---

## 3. Simulador de Políticas e Feedback Curado

- **Simulador de Políticas (`Finance Admin`):** permite testar cenários (outra área, `CC-RH-02`, múltiplos pagamentos, 2ª via, ausência de comprovante) sem alterar a política ativa. Mudanças nos parâmetros operacionais permitidos geram nova versão auditada (`v1.0.x`).
- **Feedback Humano:** analistas registram se uma decisão foi correta ou incorreta, categoria do erro e sugestão de melhoria na tabela `feedback_entries` para curadoria periódica, sem auto-atualização cega das regras.
