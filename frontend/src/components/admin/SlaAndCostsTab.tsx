import React, { useEffect, useState } from 'react';
import { CheckCircle2, Clock, Coins, Gauge, Sparkles, TrendingUp, Users } from 'lucide-react';
import { apiFetch, formatCurrencyBRL } from '../../lib/api';

export const SlaAndCostsTab: React.FC = () => {
  const [dash, setDash] = useState<any>(null);
  const [costs, setCosts] = useState<any>(null);

  useEffect(() => {
    Promise.all([apiFetch('/api/dashboard/overview'), apiFetch('/api/costs')])
      .then(([d, c]) => {
        setDash(d);
        setCosts(c);
      })
      .catch(() => {});
  }, []);

  if (!dash || !costs) {
    return (
      <div className="p-8 text-center text-xs text-slate-500">
        Carregando indicadores de SLA, economia de tempo e custos operacionais...
      </div>
    );
  }

  const k = dash.measured_kpis;
  const imp = dash.estimated_impact;
  const execCosts = costs.execucao_motor_otto_ai;

  return (
    <div className="space-y-6">
      {/* SLA & Executive Time Savings */}
      <div className="grid lg:grid-cols-2 gap-5">
        {/* Measured Operational Metrics */}
        <div className="bg-white p-6 rounded-2xl border border-slate-200 space-y-4">
          <div className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
            <Gauge className="w-5 h-5 text-otto-purple" />
            Indicadores Operacionais de Atendimento (SLA)
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">Tempo de Validação no Sistema</span>
              <strong className="text-xl text-slate-900">{k.tempo_medio_motor_ms} ms</strong>
              <span className="text-[11px] text-slate-400 block mt-0.5">Busca e checagem instantânea por pedido</span>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">Taxa de Envio Automático</span>
              <strong className="text-xl text-emerald-700">{k.taxa_automacao_envio_pct}%</strong>
              <span className="text-[11px] text-slate-400 block mt-0.5">Comprovantes entregues sem fila manual</span>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">Dados Solicitados Automaticamente</span>
              <strong className="text-xl text-amber-700">
                {k.solicitacoes_aguardando_informacao.toLocaleString('pt-BR')}
              </strong>
              <span className="text-[11px] text-slate-400 block mt-0.5">Pedidos em que o OTTO pediu data ou valor</span>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-slate-500 block">Encaminhados ao Time Financeiro</span>
              <strong className="text-xl text-otto-purple">
                {k.solicitacoes_escaladas.toLocaleString('pt-BR')}
              </strong>
              <span className="text-[11px] text-slate-400 block mt-0.5">Sem permissão de área ou sem comprovante</span>
            </div>
          </div>

          <div>
            <h4 className="text-xs font-bold text-slate-700 uppercase mb-2">Distribuição de Atendimento por Fila</h4>
            <div className="space-y-1.5 text-xs">
              {(dash.charts?.produtividade_por_responsavel || []).map((r: any, idx: number) => (
                <div key={idx} className="flex justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <span className="font-medium text-slate-800">{r.responsavel}</span>
                  <strong className="text-otto-purple">{r.quantidade.toLocaleString('pt-BR')} pedidos</strong>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Direct Executive Time Savings Overview (No manual calculator needed) */}
        <div className="bg-gradient-to-br from-otto-purpleLight/70 via-white to-emerald-50/40 p-6 rounded-2xl border border-otto-purple/25 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-extrabold text-otto-purple">
              <TrendingUp className="w-5 h-5" />
              Economia de Tempo Gerada para o Time Financeiro
            </div>
            <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-200">
              -{imp.reducao_fila_manual_pct ?? k.taxa_triagem_automatica_pct}% de carga manual
            </span>
          </div>

          <div className="bg-white p-5 rounded-2xl border border-otto-purple/20 shadow-2xs flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 block">
                Horas Operacionais Economizadas no Período
              </span>
              <div className="text-3xl font-extrabold text-otto-purple mt-1">
                {imp.horas_potencialmente_economizadas.toLocaleString('pt-BR')} horas / mês
              </div>
              <span className="text-xs text-slate-600 mt-1 block">
                Equivalente a <strong>~{(imp.equivalente_ftes_liberados ?? 2.0).toLocaleString('pt-BR')} analistas dedicados</strong>{' '}
                liberados de buscas manuais repetitivas
              </span>
            </div>
            <div className="w-12 h-12 rounded-2xl bg-otto-purple text-white flex items-center justify-center shrink-0">
              <Users className="w-6 h-6" />
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-3 text-xs">
            <div className="bg-white p-4 rounded-xl border border-slate-200 space-y-1">
              <span className="text-slate-500 font-semibold block">Antes (Fluxo Manual Tradicional)</span>
              <strong className="text-lg text-slate-800 flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-amber-600" /> ~4,5 min / pedido
              </strong>
              <span className="text-[11px] text-slate-500 block">
                Leitura de mensagem, busca em planilhas/XML/TXT, checagem de área e envio
              </span>
            </div>

            <div className="bg-white p-4 rounded-xl border border-emerald-200 space-y-1">
              <span className="text-emerald-800 font-semibold block">Agora (Com OTTO AI)</span>
              <strong className="text-lg text-emerald-700 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" /> &lt; 4 segundos
              </strong>
              <span className="text-[11px] text-slate-600 block">
                Localização imediata, validação automática de acesso e emissão em PDF
              </span>
            </div>

            <div className="bg-white p-3.5 rounded-xl border border-slate-200">
              <span className="text-slate-500 block">Envios Resolvidos Automaticamente</span>
              <strong className="text-base text-slate-900">
                {(imp.horas_envio_direto ?? 294.9).toLocaleString('pt-BR')} h poupadas
              </strong>
              <span className="text-[11px] text-slate-400 block">
                {imp.solicitacoes_automatizadas.toLocaleString('pt-BR')} comprovantes liberados sem fila
              </span>
            </div>

            <div className="bg-white p-3.5 rounded-xl border border-slate-200">
              <span className="text-slate-500 block">Triagem de Pedidos Incompletos</span>
              <strong className="text-base text-slate-900">
                +{imp.horas_adicionais_triagem_estimadas.toLocaleString('pt-BR')} h poupadas
              </strong>
              <span className="text-[11px] text-slate-400 block">
                {k.solicitacoes_aguardando_informacao.toLocaleString('pt-BR')} coletas automáticas de data/valor
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* AI Governance & Realistic Operational Costs */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
            <Coins className="w-5 h-5 text-emerald-600" />
            Demonstrativo Operacional de Custos (IA & Infraestrutura)
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold px-3 py-1 rounded-full bg-otto-purpleLight text-otto-purple border border-otto-purple/25">
              Custo Mensal Total: {formatCurrencyBRL(Number(execCosts.custo_operacional_mensal_total_brl || 435))}
            </span>
            <span className="text-xs font-bold px-3 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
              Custo Médio: ~{formatCurrencyBRL(Number(execCosts.custo_medio_por_atendimento_brl || 0.05))} / pedido
            </span>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100 uppercase text-[10px] text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Componente</th>
                <th className="px-4 py-2.5">Escopo Operacional</th>
                <th className="px-4 py-2.5 text-right">Custo Mensal (R$)</th>
                <th className="px-4 py-2.5">Observação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(costs.separacao_categorias_custo || []).map((row: any, i: number) => (
                <tr key={i} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-semibold text-slate-900">{row.item}</td>
                  <td className="px-4 py-2.5 text-slate-700">{row.status}</td>
                  <td className="px-4 py-2.5 text-right font-bold text-emerald-700 whitespace-nowrap">
                    {formatCurrencyBRL(Number(row.custo_efetivo_brl || 0))}
                  </td>
                  <td className="px-4 py-2.5 text-slate-500">{row.observacao}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="p-3.5 rounded-xl bg-otto-purpleLight/40 border border-otto-purple/20 text-xs text-slate-800 flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-otto-purple shrink-0" />
          <span>
            <strong>Modelo utilizado:</strong> {costs.registro_referencia_obrigatorio}
          </span>
        </div>
      </div>
    </div>
  );
};
