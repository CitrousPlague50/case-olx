# Relatório de Avaliação do Motor de Decisão e Erros Críticos — OTTO AI

## 1. Metodologia e Prevenção de Vazamento de Dados

Os 200 pedidos de gabarito foram divididos estratificadamente (seed=42) antes do ajuste de regras em dev_100 (desenvolvimento/inspeção de convenções) e holdout_100 (validação cega independente sem consulta prévia), além de avaliação nos 200 registros completos e estabilidade em 5 folds estratificados.

- **Distribuição real confirmada em `respostas_treino.csv` (200 pedidos):** `enviar` = 100, `pedir_informacao` = 50, `escalar` = 50.

## 2. Indicadores Principais e Segurança de Autorização

| Indicador | Dev Split (100) | Holdout Cego (100) | Gabarito Completo (200) |
|---|---:|---:|---:|
| **Acurácia Geral** | 99.00% | **98.00%** | **98.50%** |
| **Macro F1-Score** | 99.01% | **98.04%** | **98.52%** |
| **Falsos Envios (Segurança Crítica)** | **0** | **0** | **0** |
| **Violações de Autorização** | **0** | **0** | **0** |
| Pedidos `enviar` corretos | 49/50 | 48/50 | 97/100 |
| Pedidos `pedir_informacao` corretos | 25/25 | 25/25 | 50/50 |
| Pedidos `escalar` corretos | 25/25 | 25/25 | 50/50 |
| Protocolo exato nos envios corretos | - | - | 97/97 |
| Arquivo de origem exato nos envios corretos | - | - | 97/97 |

- **Estabilidade em Validação Estratificada (5 Folds):** `[1.0, 0.975, 0.975, 0.975, 1.0]` (média: **98.50%**).

## 3. Métricas por Classe (Gabarito Completo — 200 Pedidos)

| Classe | Precisão | Recall | F1-Score | Suporte |
|---|---:|---:|---:|---:|
| `enviar` | 100.00% | 97.00% | 98.48% | 100 |
| `pedir_informacao` | 100.00% | 100.00% | 100.00% | 50 |
| `escalar` | 94.34% | 100.00% | 97.09% | 50 |

## 4. Matriz de Confusão (Linhas = Real | Colunas = Predito)

| Real \ Predito | `enviar` | `pedir_informacao` | `escalar` |
|---|---:|---:|---:|
| **`enviar`** | 97 | 0 | 3 |
| **`pedir_informacao`** | 0 | 50 | 0 |
| **`escalar`** | 0 | 0 | 50 |

## 5. Relatório de Erros Críticos e Divergências Residualmente Observadas

- **Falsos envios totais:** `0`
- **Erros de autorização (envio para área não proprietária ou fora de RH/Finanças na folha):** `0`
- **Total de divergências de classe ou protocolo nos 200 casos:** `3`

| Pedido | Conjunto | Esperado | Predito | Protocolo Esp. | Protocolo Pred. | Motivo Gabarito |
|---|---|---|---|---|---|---|
| `PED-1858` | `holdout_100` | `enviar` | `escalar` | `PAG-2026-006663` | `` | Pagamento identificado apesar de erro de grafia ou valor aproximado; área dona. |
| `PED-4904` | `holdout_100` | `enviar` | `escalar` | `PAG-2026-048281` | `` | Pagamento identificado apesar de erro de grafia ou valor aproximado; área dona. |
| `PED-6758` | `dev_100` | `enviar` | `escalar` | `PAG-2026-107008` | `` | Pagamento identificado apesar de erro de grafia ou valor aproximado; área dona. |

## 6. Resumo das Predições Finais (`predicoes.csv` — Pedidos sem Gabarito)

- **Total de pedidos processados em `predicoes.csv`:** `7800` (100% disjunto dos 200 de treino).
- **Distribuição das ações preditas:** `enviar` = 3835, `pedir_informacao` = 1937, `escalar` = 2028.
