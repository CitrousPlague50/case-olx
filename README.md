# OTTO AI — Governança e Automação Inteligente de Comprovantes Financeiros

Aplicação corporativa e agente inteligente para triagem, validação de alçada por centro de custo e envio automatizado de comprovantes de pagamento, combinando **compreensão conversacional com Google Gemini** e **autorização 100% determinística em Python (*fail-closed*)**.

**Autor:** Gabriel Fregolente · Trainee

---

## 1. Visão Geral e Problema Resolvido

No atendimento manual tradicional, cada solicitação interna de comprovante exige que o time Financeiro leia mensagens em texto livre (Chat, Slack ou E-mail), localize o pagamento em dezenas de arquivos heterogêneos (XML, TXT e Excel), valide se o solicitante pertence à área dona do centro de custo, selecione a via mais recente, oculte dados bancários sensíveis e responda ao colaborador.

O **OTTO AI** automatiza esse fluxo com segurança em três decisões auditáveis:
- **`enviar`:** quando há correspondência única comprovada e autorização validada para a área do solicitante.
- **`pedir_informacao`:** quando faltam dados mínimos (ex.: só o fornecedor) ou há múltiplos pagamentos distintos elegíveis no período.
- **`escalar`:** quando o comprovante não existe na base, há inconsistência cadastral ou o solicitante pertence a área sem permissão para o centro de custo / folha (`CC-RH-02`).

**Princípio central de segurança:** *A IA nunca decide quem tem permissão.* O modelo conversacional conduz o diálogo natural e aciona ferramentas (*Function Calling*), enquanto toda validação de acesso, escolha de 2ª via e proteção bancária ocorre em código determinístico auditável no backend.

---

## 2. O que foi Implementado

- **Pipeline de Ingestão e Qualidade de Dados (`backend/ingestion/` & `backend/normalization/`):**
  - Parsers resilientes para **100 XMLs** (recuperando 4.996 de 5.000 registros em 10 arquivos malformados), **50 TXTs** (3 layouts: `;`, `|` e largura fixa CNAB 103 colunas, com conversão `CP1252` -> `UTF-8`) e **25 planilhas Excel** (detecção dinâmica de cabeçalhos deslocados e exclusão de abas auxiliares `aux`).
  - Segregação de registros truncados/irrecuperáveis em tabela de quarentena (`quarantine_records`), sem jamais inventar protocolos, datas ou valores.
- **Motor Determinístico das 6 Políticas (`backend/policy_engine/` & `backend/matching/`):**
  - Restrição estrita de folha (`CC-RH-02` somente para RH e Finanças), titularidade de centro de custo (com herança do `centro_custo_padrao` do fornecedor quando ausente no comprovante), distinção entre múltiplos pagamentos e múltiplas vias (seleção automática da **2ª via** mais recente), conta bancária limitada aos **4 últimos dígitos** e omissão total de códigos de barras.
- **Agente Conversacional com Google Gemini (`backend/llm/`):**
  - Integração nativa via SDK oficial `google-genai` (*Interactions API* + *Function Calling*) com suporte multi-turno, interpretação de datas/valores por extenso, consulta de histórico próprio, teto orçamentário (`R$ 50,00`), *circuit breaker* e *fallback* determinístico transparente.
- **Plataforma Web Completa (`frontend/` + `backend/main.py`):**
  - **Visão Geral** e **Chat Conversacional** para o colaborador, com emissão imediata de comprovante em PDF para solicitações autorizadas e 8 cenários reais prontos para demonstração.
  - **Autenticação JWT + bcrypt e RBAC no servidor** (`finance_admin`, `finance_analyst`, `requester`).
  - **Painel Financeiro** com *Dashboard Executivo*, *Fila & Aprovação Humana (Human-in-the-Loop)*, *Consulta Sanitizada de 143 mil+ Comprovantes*, *Central de Riscos & Qualidade de Dados*, *SLA & Economia de Tempo (`344,4 h/mês`)*, *Demonstrativo de Custos* e *Exportação Sanitizada (CSV, XLSX e PDF)* com trilha de auditoria *append-only*.
- **Predições Finais e Avaliação Estatística:**
  - **98,50% de acurácia** nos 200 pedidos de treino (**0 falsos envios** e **0 violações de autorização**) e geração integral de [`predicoes.csv`](./predicoes.csv) para os **7.800 pedidos sem gabarito**.

---

## 3. Índice Rápido dos Entregáveis e Documentação

| Item | Localização no Repositório |
|---|---|
| **Decisões de Arquitetura & Human-in-the-Loop** | [`docs/architecture.md`](docs/architecture.md) |
| **Relatório de Qualidade de Dados** | [`docs/data_quality.md`](docs/data_quality.md) e [`reports/data_quality_report.json`](reports/data_quality_report.json) |
| **Predições Finais (7.800 pedidos)** | [`predicoes.csv`](predicoes.csv) |
| **Registro de Uso de IA, Prompts e Julgamento Crítico** | [`docs/ai_usage_log.md`](docs/ai_usage_log.md) |
| **Estimativa de Custos e Otimização em Produção** | [`docs/costs.md`](docs/costs.md) e [`reports/costs_report.md`](reports/costs_report.md) |
| **Regras de Negócio, Segurança e Operação** | [`docs/business_rules.md`](docs/business_rules.md), [`docs/security.md`](docs/security.md), [`docs/operations.md`](docs/operations.md) |
| **Avaliação Estatística e Erros Críticos** | [`docs/evaluation.md`](docs/evaluation.md) e [`reports/evaluation_report.json`](reports/evaluation_report.json) |
| **Suíte de Testes Automatizados (29 testes)** | [`tests/`](tests/) |

---

## 4. Organização de Pastas

```text
case_olx/
├── data/                   # Diretório de dados locais (banco SQLite gerado em execução; base bruta ignorada no Git)
├── backend/
│   ├── ingestion/          # Código de tratamento e leitura (parsers XML, TXT 3 layouts, Excel, CSV, Slack JSON e EML)
│   ├── normalization/      # Normalização de datas/valores/CNPJ e sanitização bancária (4 dígitos / sem boleto)
│   ├── matching/           # Extrator NLP determinístico e índice canônico de pagamentos (seleção de 2ª via)
│   ├── policy_engine/      # Motor determinístico das 6 políticas e construtor de respostas
│   ├── llm/                # Agente conversacional Gemini (Function Calling) + adaptador econômico com fallback
│   ├── auth/               # Autenticação JWT, hash bcrypt e RBAC por perfil/departamento
│   ├── audit/              # Trilha de auditoria imutável (append-only)
│   ├── analytics/          # KPIs operacionais, avaliação estatística e exportadores CSV/XLSX/PDF
│   ├── integrations/       # Conectores isolados de E-mail (sandbox) e Slack (em desenvolvimento)
│   └── main.py             # API REST FastAPI
├── frontend/               # Interface Web React 18 + TypeScript + Vite + Tailwind CSS
├── tests/                  # Testes automatizados Pytest (parsers, regras, segurança, agente IA e predicoes.csv)
├── reports/                # Resultados e relatórios gerados (JSON e Markdown)
├── docs/                   # Documentação arquitetural, qualidade de dados, custos e registro de uso de IA
├── predicoes.csv           # Predições validadas para os 7.800 pedidos sem gabarito
├── .env.example            # Modelo de variáveis de ambiente (sem segredos)
├── .gitignore              # Bloqueio da base_candidato, banco local e credenciais
└── requirements.txt        # Dependências Python
```

---

## 5. Como Rodar o Projeto do Zero

### 5.1. Pré-requisitos
- **Python 3.11+**
- **Node.js 18+** e `npm`

### 5.2. Posicionar a Base de Dados (`base_candidato`)
Por conformidade com as regras do desafio, **`base_candidato.zip` e a pasta `base_candidato/` não são publicados neste repositório** (bloqueados no `.gitignore`).

Extraia `base_candidato.zip` na raiz do projeto mantendo a estrutura:
```text
./base_candidato/base_candidato/
├── comprovantes/   # xml/, txt/, excel/
├── pedidos/        # pedidos.csv, slack_export.json, emails/
├── treino/         # respostas_treino.csv
└── centros_de_custo.xlsx
```
*(Ou aponte `OTTO_BASE_DATA_DIR` no seu `.env` para o diretório onde a base foi extraída).*

### 5.3. Configurar Variáveis de Ambiente (`.env`)
```powershell
Copy-Item .env.example .env
```
Edite o arquivo `.env` localmente para definir:
- `OTTO_DEMO_ADMIN_PASSWORD` e `OTTO_JWT_SECRET` (acesso local ao Painel Financeiro);
- Opcionalmente, para ativar o agente conversacional Gemini em tempo real no `/chat` (caso contrário, o chat opera automaticamente no motor determinístico local a custo zero):
  ```env
  OTTO_LLM_ENABLED=true
  OTTO_LLM_PROVIDER=gemini
  OTTO_LLM_MODEL=gemini-3.1-flash-lite
  OTTO_LLM_API_KEY=sua_chave_aqui
  ```

### 5.4. Instalar Dependências
```powershell
# Backend Python
python -m pip install -r requirements.txt

# Frontend React
cd frontend
npm install
cd ..
```

### 5.5. Processar a Base e Gerar Resultados do Zero
```powershell
# 1. Ingerir e tratar os 175 arquivos (150.009 registros) + relatório de qualidade
python -m backend.ingestion.pipeline

# 2. Avaliar os 200 pedidos de treino, popular os 8.000 pedidos no banco e gerar predicoes.csv (7.800 linhas)
python -m backend.analytics.evaluation
```

### 5.6. Executar a Aplicação Web
Em um terminal, inicie o backend FastAPI:
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Em outro terminal, inicie o frontend Vite:
```powershell
cd frontend
npm run dev
```
Acesse `http://localhost:5173` (documentação interativa da API em `http://127.0.0.1:8000/docs`).

### 5.7. Executar os Testes Automatizados
```powershell
python -m pytest tests/ -v
```

---

## 6. Escopo e O que Ficou Fora de Escopo

1. **Conector direto em Workspace Slack corporativo (`Em Desenvolvimento`):** a camada de backend Socket Mode (`app_mention` / `chat:write`) já está estruturada e testada em `backend/integrations/slack/`, permanecendo sinalizada como *Em Desenvolvimento* na interface até vinculação de credenciais administrativas de um workspace ativo.
2. **Disparo externo real de SMTP/IMAP:** o conector de e-mail opera isolado em modo *sandbox/rascunho* para impedir envios externos acidentais durante testes locais.
3. **Emissão de comprovante bancário autenticado por instituição financeira:** como os arquivos de entrada (XML, TXT e Excel) contêm registros tabulares de pagamentos (e não PDFs originais emitidos por bancos), o sistema gera um extrato interno consolidado em PDF com proteção automática de conta (4 últimos dígitos) e omissão integral de códigos de barras.
4. **Conservadorismo deliberado em grafias ambíguas:** quando há abreviação societária combinada a múltiplos desvios de grafia que impediriam vínculo unívoco seguro, o motor prioriza escalar ao Financeiro para preservar **zero falso envio**.
