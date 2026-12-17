import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Database,
  FileCheck2,
  Lock,
  MessageSquare,
  Scale,
  ShieldAlert,
  Sparkles,
  UserCheck,
  Hash,
} from 'lucide-react';

interface LandingProps {
  health: any;
  onOpenSlack: () => void;
}

export const LandingPage: React.FC<LandingProps> = ({ health, onOpenSlack }) => {
  const steps = [
    { step: '01', title: 'Solicitação', desc: 'Colaborador solicita comprovante via Chat, E-mail ou Slack.' },
    { step: '02', title: 'Interpretação', desc: 'Extração estruturada de fornecedor, data, valor e protocolo.' },
    { step: '03', title: 'Correspondência', desc: 'Busca em 150 mil registros normalizados e seleção de 2ª via.' },
    { step: '04', title: 'Permissão & Política', desc: 'Validação automática de centro de custo e acesso por área.' },
    { step: '05', title: 'Decisão Segura', desc: 'Enviar elegível, pedir informação faltante ou escalar exceção.' },
    { step: '06', title: 'Supervisão & Auditoria', desc: 'Aprovação humana configurável, sanitização e trilha append-only.' },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-white">
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-br from-white via-otto-purpleLight/50 to-white border-b border-slate-200/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 lg:py-20">
          <div className="grid lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-otto-purple/10 text-otto-purple text-xs font-bold">
                <Sparkles className="w-3.5 h-3.5" />
                Agente de Atendimento Financeiro · Governança & Segurança
              </div>

              <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-slate-900 leading-[1.12]">
                Atendimento inteligente de comprovantes com{' '}
                <span className="text-otto-purple">governança e agilidade</span>.
              </h1>

              <p className="text-base sm:text-lg text-slate-600 leading-relaxed max-w-2xl">
                O <strong>OTTO AI</strong> localiza e envia comprovantes elegíveis com segurança, solicita informações
                complementares diante de ambiguidade e encaminha exceções ao Financeiro — garantindo{' '}
                <strong>zero envio sem autorização</strong> e rastreabilidade ponta a ponta.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link
                  to="/chat"
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-otto-purple hover:bg-otto-purpleDark text-white font-bold text-sm shadow-lg shadow-otto-purple/25 transition"
                >
                  <MessageSquare className="w-4 h-4" />
                  Acessar Chat do OTTO
                  <ArrowRight className="w-4 h-4" />
                </Link>

                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-sm shadow-sm transition"
                >
                  <Lock className="w-4 h-4 text-otto-green" />
                  Área restrita · Financeiro
                </Link>

                <button
                  type="button"
                  onClick={onOpenSlack}
                  className="inline-flex items-center gap-2 px-4 py-3.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 font-semibold text-sm transition"
                >
                  <Hash className="w-4 h-4 text-otto-purple" />
                  Conversar com o OTTO no Slack
                </button>
              </div>
            </div>

            {/* Interactive Preview Card */}
            <div className="lg:col-span-5">
              <div className="bg-white rounded-2xl border border-slate-200 shadow-xl p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-otto-purple text-white flex items-center justify-center">
                      <Bot className="w-4 h-4" />
                    </div>
                    <div>
                      <p className="text-xs font-bold text-slate-900">Atendimento Automatizado OTTO AI</p>
                      <p className="text-[11px] text-slate-500">Solicitante: Aline Barros (Área Tech)</p>
                    </div>
                  </div>
                  <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                    Comprovante Liberado
                  </span>
                </div>

                <div className="bg-slate-50 rounded-xl p-3.5 text-xs text-slate-700 border border-slate-200/70">
                  “Preciso do comprovante do pagamento para <strong>Estrela Telecom Ltda</strong> em{' '}
                  <strong>28/01/2026</strong>, valor <strong>R$ 4.550,56</strong> via PIX.”
                </div>

                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="p-2.5 rounded-lg bg-otto-purpleLight/60 border border-otto-purple/15">
                    <span className="text-[10px] uppercase font-bold text-slate-500 block">Protocolo Localizado</span>
                    <span className="font-bold text-otto-purple">PAG-2026-013197</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-emerald-50/70 border border-emerald-200/70">
                    <span className="text-[10px] uppercase font-bold text-slate-500 block">Centro de Custo</span>
                    <span className="font-bold text-emerald-800">CC-TEC-08 (Tech ✓)</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <span className="text-[10px] uppercase font-bold text-slate-500 block">Origem Auditada</span>
                    <span className="font-semibold text-slate-800">Controle v3.xlsx (Jan-26)</span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-amber-50/70 border border-amber-200/70">
                    <span className="text-[10px] uppercase font-bold text-slate-500 block">Conta Destino</span>
                    <span className="font-semibold text-amber-900">Conta final ****5105</span>
                  </div>
                </div>

                <div className="pt-1 flex items-center justify-between text-[11px] text-slate-500">
                  <span>Base ativa: {(health?.counts?.payment_records ?? 149941).toLocaleString('pt-BR')} registros</span>
                  <Link to="/chat" className="text-otto-purple font-bold hover:underline">
                    Abrir Chat →
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Benefits for Finance */}
      <section className="py-16 bg-slate-50 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl mb-10">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
              Por que o OTTO AI protege e acelera o Financeiro
            </h2>
            <p className="text-sm sm:text-base text-slate-600 mt-2">
              Desenhado para eliminar buscas manuais repetitivas sem abrir mão do rigor de compliance.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-5">
            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-otto-purpleLight text-otto-purple flex items-center justify-center">
                <Scale className="w-5 h-5" />
              </div>
              <h3 className="font-bold text-slate-900">Autorização por Área</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                A IA nunca decide quem tem permissão. A titularidade de cada centro de custo e de documentos restritos é validada automaticamente no servidor.
              </p>
            </div>

            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
                <Database className="w-5 h-5" />
              </div>
              <h3 className="font-bold text-slate-900">Qualidade & Deduplicação</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Padroniza arquivos heterogêneos, corrige inconsistências estruturais e seleciona automaticamente a 2ª via mais recente quando disponível.
              </p>
            </div>

            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-amber-50 text-otto-orange flex items-center justify-center">
                <ShieldAlert className="w-5 h-5" />
              </div>
              <h3 className="font-bold text-slate-900">Proteção de Dados Bancários</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Contas bancárias exibem no máximo os 4 últimos dígitos e códigos de barras são integralmente suprimidos em telas, histórico e relatórios.
              </p>
            </div>

            <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-otto-purpleLight text-otto-purple flex items-center justify-center">
                <UserCheck className="w-5 h-5" />
              </div>
              <h3 className="font-bold text-slate-900">Supervisão Humana & RBAC</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Camada operacional separada com fila de 8.000 pedidos reais da base, aprovação humana opcional e trilha de auditoria append-only.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How it Works Flow */}
      <section className="py-16 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">Como funciona cada atendimento</h2>
            <p className="text-sm text-slate-600 mt-2">
              Fluxo auditável em 6 estágios combinando compreensão em linguagem natural com regras imutáveis.
            </p>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {steps.map((s) => (
              <div
                key={s.step}
                className="p-5 rounded-2xl border border-slate-200 bg-slate-50/60 hover:border-otto-purple/40 transition"
              >
                <span className="text-xs font-extrabold text-otto-purple bg-otto-purpleLight px-2.5 py-1 rounded-lg">
                  Etapa {s.step}
                </span>
                <h3 className="font-bold text-slate-900 mt-3">{s.title}</h3>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="mt-auto bg-slate-50 border-t border-slate-200 py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-otto-purple" />
            <span>
              <strong>OTTO AI</strong> · Governança e Automação de Comprovantes Financeiros
            </span>
          </div>
          <div className="font-semibold text-slate-700">Gabriel Fregolente · Trainee</div>
        </div>
      </footer>
    </div>
  );
};
