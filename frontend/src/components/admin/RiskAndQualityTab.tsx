import React, { useEffect, useState } from 'react';
import { CheckCircle2, Info, ShieldAlert, ShieldCheck } from 'lucide-react';
import { apiFetch, formatSeverityLabel } from '../../lib/api';

export const RiskAndQualityTab: React.FC = () => {
  const [risks, setRisks] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch('/api/risks')
      .then(setRisks)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const sevBadge = (sev: string) => {
    const s = (sev || '').toLowerCase();
    if (s === 'critica') return 'bg-red-100 text-red-800 border-red-200';
    if (s === 'alta') return 'bg-amber-100 text-amber-900 border-amber-200';
    if (s === 'media') return 'bg-purple-100 text-otto-purple border-purple-200';
    return 'bg-slate-100 text-slate-700 border-slate-200';
  };

  if (loading && !risks) {
    return (
      <div className="p-8 text-center text-xs text-slate-500">
        Carregando indicadores da Central de Riscos Operacionais...
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Header Explanation Banner */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-otto-purpleLight text-otto-purple flex items-center justify-center shrink-0">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-sm font-extrabold text-slate-900">
              Central de Riscos Operacionais e Proteção Financeira
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Monitoramento das regras de acesso, titularidade por área e integridade de comprovantes antes de qualquer envio.
            </p>
          </div>
        </div>
        <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 text-xs font-bold">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          Zero envios indevidos registrados
        </div>
      </div>

      {/* Risk Cards Grid */}
      {risks && (
        <div className="grid md:grid-cols-2 gap-4">
          {(risks.categories || []).map((c: any) => (
            <div
              key={c.codigo}
              className="bg-white p-5 rounded-2xl border border-slate-200 flex flex-col justify-between space-y-3"
            >
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <h4 className="font-bold text-sm text-slate-900 leading-snug">{c.categoria}</h4>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase border shrink-0 ${sevBadge(
                      c.gravidade
                    )}`}
                  >
                    Prioridade {formatSeverityLabel(c.gravidade)}
                  </span>
                </div>

                <div className="flex flex-wrap items-baseline justify-between gap-2 pt-1">
                  <div>
                    <span className="text-2xl font-extrabold text-otto-purple">
                      {c.quantidade.toLocaleString('pt-BR')}
                    </span>
                    {c.unidade && <span className="text-xs text-slate-500 ml-1.5">{c.unidade}</span>}
                  </div>
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {c.status}
                  </span>
                </div>
              </div>

              <div className="space-y-2 border-t border-slate-100 pt-3 text-xs">
                {c.motivo && (
                  <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 text-slate-700 leading-relaxed">
                    <span className="font-bold text-slate-900 inline-flex items-center gap-1 mr-1">
                      <Info className="w-3.5 h-3.5 text-otto-purple inline" />
                      Motivo da regra:
                    </span>
                    {c.motivo}
                  </div>
                )}
                <p className="text-slate-600 leading-relaxed">
                  <strong className="text-slate-800">Ação do OTTO AI:</strong> {c.tratamento}
                </p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
