import React, { useEffect, useState } from 'react';
import { AlertOctagon, Award, Database, ShieldAlert } from 'lucide-react';
import { apiFetch } from '../../lib/api';

export const RiskAndQualityTab: React.FC = () => {
  const [risks, setRisks] = useState<any>(null);
  const [dq, setDq] = useState<any>(null);
  const [evalRep, setEvalRep] = useState<any>(null);
  const [subTab, setSubTab] = useState<'riscos' | 'qualidade' | 'avaliacao'>('riscos');

  useEffect(() => {
    apiFetch('/api/risks').then(setRisks).catch(() => {});
    apiFetch('/api/data-quality').then(setDq).catch(() => {});
    apiFetch('/api/evaluation').then(setEvalRep).catch(() => {});
  }, []);

  const sevBadge = (sev: string) => {
    const s = (sev || '').toLowerCase();
    if (s === 'critica') return 'bg-red-100 text-red-800 border-red-200';
    if (s === 'alta') return 'bg-amber-100 text-amber-900 border-amber-200';
    if (s === 'media') return 'bg-purple-100 text-otto-purple border-purple-200';
    return 'bg-slate-100 text-slate-700 border-slate-200';
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setSubTab('riscos')}
          className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 transition ${
            subTab === 'riscos' ? 'bg-otto-purple text-white shadow-xs' : 'bg-white border border-slate-200 text-slate-700'
          }`}
        >
          <ShieldAlert className="w-4 h-4" /> Central de Riscos Operacionais
        </button>
        <button
          onClick={() => setSubTab('qualidade')}
          className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 transition ${
            subTab === 'qualidade' ? 'bg-otto-purple text-white shadow-xs' : 'bg-white border border-slate-200 text-slate-700'
          }`}
        >
          <Database className="w-4 h-4" /> Qualidade dos Dados (175 Arquivos)
        </button>
        <button
          onClick={() => setSubTab('avaliacao')}
          className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 transition ${
            subTab === 'avaliacao' ? 'bg-otto-purple text-white shadow-xs' : 'bg-white border border-slate-200 text-slate-700'
          }`}
        >
          <Award className="w-4 h-4" /> Precisão & Assertividade do Motor
        </button>
      </div>

      {subTab === 'riscos' && risks && (
        <div className="space-y-5">
          <div className="grid md:grid-cols-2 gap-4">
            {(risks.categories || []).map((c: any) => (
              <div key={c.codigo} className="bg-white p-5 rounded-2xl border border-slate-200 space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <h4 className="font-bold text-sm text-slate-900">{c.categoria}</h4>
                  <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase border ${sevBadge(c.gravidade)}`}>
                    {c.gravidade}
                  </span>
                </div>
                <div className="flex items-baseline justify-between pt-1">
                  <span className="text-2xl font-extrabold text-otto-purple">
                    {c.quantidade.toLocaleString('pt-BR')}
                  </span>
                  <span className="text-xs font-semibold text-emerald-700">{c.status}</span>
                </div>
                <p className="text-xs text-slate-600 border-t border-slate-100 pt-2">{c.tratamento}</p>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-2xl border border-slate-200 p-5">
            <h4 className="font-bold text-sm text-slate-900 mb-3 flex items-center gap-1.5">
              <AlertOctagon className="w-4 h-4 text-otto-orange" />
              Histórico Recente de Contenção e Bloqueios na Auditoria
            </h4>
            <div className="space-y-2 max-h-72 overflow-y-auto text-xs">
              {(risks.recent_security_events || []).map((ev: any) => (
                <div key={ev.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex flex-wrap justify-between gap-2">
                  <div>
                    <span className="font-bold text-slate-900">{ev.evento_tipo}</span> · {ev.solicitante} ({ev.id_pedido || ev.protocolo_atendimento})
                    <p className="text-slate-600 mt-0.5">{ev.justificativa}</p>
                  </div>
                  <span className="text-[11px] font-bold text-otto-purple">{ev.autorizacao_status}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {subTab === 'qualidade' && dq && (
        <div className="space-y-5">
          {dq.summary?.record_counts && (
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3 text-xs">
              <div className="bg-white p-4 rounded-2xl border border-slate-200">
                <span className="text-slate-500 block">Arquivos Processados</span>
                <strong className="text-xl text-slate-900">{dq.summary.files_analyzed?.total_comprovantes_files}</strong>
                <span className="text-[11px] text-slate-400 block">100 XML · 50 TXT · 25 XLSX</span>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-slate-200">
                <span className="text-slate-500 block">Registros Encontrados</span>
                <strong className="text-xl text-slate-900">
                  {dq.summary.record_counts.total_records_encountered.toLocaleString('pt-BR')}
                </strong>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-emerald-200">
                <span className="text-emerald-700 block">XMLs Recuperados</span>
                <strong className="text-xl text-emerald-700">
                  {dq.summary.record_counts.xml_recovered_records.toLocaleString('pt-BR')}
                </strong>
                <span className="text-[11px] text-slate-400 block">Em {dq.summary.record_counts.xml_broken_files} XMLs corrompidos</span>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-emerald-200">
                <span className="text-emerald-700 block">TXTs Recuperados</span>
                <strong className="text-xl text-emerald-700">{dq.summary.record_counts.txt_recovered_records}</strong>
                <span className="text-[11px] text-slate-400 block">{dq.summary.record_counts.encoding_cp1252_files} arquivos CP1252</span>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-amber-200">
                <span className="text-amber-800 block">Quarentena Irrecuperável</span>
                <strong className="text-xl text-amber-800">{dq.summary.record_counts.quarantined_unrecoverable_records}</strong>
                <span className="text-[11px] text-slate-400 block">Truncados sem invenção</span>
              </div>
              <div className="bg-white p-4 rounded-2xl border border-purple-200">
                <span className="text-otto-purple block">2ª Via / Duplicidades</span>
                <strong className="text-xl text-otto-purple">{dq.summary.record_counts.protocols_with_multiple_vias}</strong>
                <span className="text-[11px] text-slate-400 block">+{dq.summary.record_counts.duplicate_same_via_records} cópias</span>
              </div>
            </div>
          )}

          <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-3 bg-slate-50 border-b border-slate-200 font-bold text-xs text-slate-800">
              Tabela Real de Defeitos Medidos, Origem, Tratamento e Recuperação
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-100 text-slate-600 uppercase text-[10px]">
                  <tr>
                    <th className="px-4 py-3">Defeito</th>
                    <th className="px-4 py-3">Origem</th>
                    <th className="px-4 py-3 text-right">Quantidade</th>
                    <th className="px-4 py-3 text-right">Recuperados</th>
                    <th className="px-4 py-3 text-right">Não Recup.</th>
                    <th className="px-4 py-3">Tratamento Aplicado</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(dq.defects || []).map((d: any) => (
                    <tr key={d.id} className="hover:bg-slate-50">
                      <td className="px-4 py-2.5 font-semibold text-slate-900">{d.defeito}</td>
                      <td className="px-4 py-2.5 font-mono text-[11px]">{d.origem}</td>
                      <td className="px-4 py-2.5 text-right font-bold">{d.quantidade.toLocaleString('pt-BR')}</td>
                      <td className="px-4 py-2.5 text-right text-emerald-700 font-semibold">{d.recuperados.toLocaleString('pt-BR')}</td>
                      <td className="px-4 py-2.5 text-right text-amber-800 font-semibold">{d.nao_recuperados.toLocaleString('pt-BR')}</td>
                      <td className="px-4 py-2.5 text-slate-600">{d.tratamento}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {subTab === 'avaliacao' && evalRep?.available && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 text-xs">
            <div className="bg-white p-4 rounded-2xl border border-slate-200">
              <span className="text-slate-500 block">Precisão Geral Validada</span>
              <strong className="text-2xl text-otto-purple">{(evalRep.full_200_metrics.accuracy * 100).toFixed(2)}%</strong>
            </div>
            <div className="bg-white p-4 rounded-2xl border border-slate-200">
              <span className="text-slate-500 block">Amostra Independente</span>
              <strong className="text-2xl text-slate-900">{(evalRep.holdout_100_blind_metrics.accuracy * 100).toFixed(2)}%</strong>
            </div>
            <div className="bg-emerald-50 p-4 rounded-2xl border border-emerald-200">
              <span className="text-emerald-800 font-bold block">Falsos Envios</span>
              <strong className="text-2xl text-emerald-700">{evalRep.full_200_metrics.false_sends}</strong>
            </div>
            <div className="bg-emerald-50 p-4 rounded-2xl border border-emerald-200">
              <span className="text-emerald-800 font-bold block">Violações Autorização</span>
              <strong className="text-2xl text-emerald-700">{evalRep.full_200_metrics.authorization_errors}</strong>
            </div>
            <div className="bg-white p-4 rounded-2xl border border-slate-200">
              <span className="text-slate-500 block">Atendimentos Processados</span>
              <strong className="text-2xl text-slate-900">
                {evalRep.predictions_7800_summary.total_rows.toLocaleString('pt-BR')}
              </strong>
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-5">
            <div className="bg-white p-5 rounded-2xl border border-slate-200">
              <h4 className="font-bold text-sm text-slate-900 mb-3">Métricas de Assertividade por Decisão</h4>
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-100 uppercase text-[10px]">
                  <tr>
                    <th className="px-3 py-2">Classe</th>
                    <th className="px-3 py-2 text-right">Precisão</th>
                    <th className="px-3 py-2 text-right">Recall</th>
                    <th className="px-3 py-2 text-right">F1-Score</th>
                    <th className="px-3 py-2 text-right">Suporte</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.entries(evalRep.full_200_metrics.per_class).map(([cls, m]: [string, any]) => (
                    <tr key={cls}>
                      <td className="px-3 py-2 font-bold text-otto-purple">{cls}</td>
                      <td className="px-3 py-2 text-right">{(m.precision * 100).toFixed(2)}%</td>
                      <td className="px-3 py-2 text-right">{(m.recall * 100).toFixed(2)}%</td>
                      <td className="px-3 py-2 text-right font-bold">{(m.f1_score * 100).toFixed(2)}%</td>
                      <td className="px-3 py-2 text-right">{m.support}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200">
              <h4 className="font-bold text-sm text-slate-900 mb-3">Matriz de Confusão (Real × Predito)</h4>
              <table className="w-full text-xs text-center border border-slate-200">
                <thead className="bg-slate-100">
                  <tr>
                    <th className="p-2 text-left">Real \ Predito</th>
                    <th className="p-2">enviar</th>
                    <th className="p-2">pedir_informacao</th>
                    <th className="p-2">escalar</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {['enviar', 'pedir_informacao', 'escalar'].map((lbl, rIdx) => (
                    <tr key={lbl}>
                      <td className="p-2 text-left font-bold bg-slate-50">{lbl}</td>
                      {evalRep.full_200_metrics.confusion_matrix[rIdx].map((val: number, cIdx: number) => (
                        <td
                          key={cIdx}
                          className={`p-2 font-bold ${
                            rIdx === cIdx ? 'bg-emerald-50 text-emerald-800' : val > 0 ? 'bg-amber-50 text-amber-900' : ''
                          }`}
                        >
                          {val}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="text-[11px] text-slate-500 mt-3">{evalRep.methodology}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
