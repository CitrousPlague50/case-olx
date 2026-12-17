import React, { useEffect, useState } from 'react';
import { Download, FileSpreadsheet, FileText, Lock, Search, Users } from 'lucide-react';
import { apiDownloadBlob, apiFetch, AuthUser } from '../../lib/api';

const REPORT_TYPES = [
  { id: 'solicitacoes', title: 'Solicitações e Decisões', desc: 'Listagem filtrável das solicitações processadas com protocolo e justificativa.' },
  { id: 'produtividade', title: 'SLA, Produtividade e Impacto', desc: 'Métricas medidas do motor vs estimativa transparente de horas economizadas.' },
  { id: 'qualidade_dados', title: 'Qualidade dos Dados', desc: 'Defeitos medidos por origem (XML, TXT, Excel), tratamento e recuperação.' },
  { id: 'riscos', title: 'Central de Riscos Operacionais', desc: '10 vetores de risco, severidade, contenção e bloqueios de permissão.' },
  { id: 'auditoria', title: 'Trilha de Auditoria Append-Only', desc: 'Histórico imutável separando decisão da IA e intervenção humana.' },
  { id: 'avaliacao', title: 'Indicadores de Precisão e Assertividade', desc: 'Acurácia, precisão, recall, F1 e controle de zero falsos envios.' },
  { id: 'custos_ia', title: 'Ferramentas e Custos de IA', desc: 'Execução econômica, orçamento R$ 50,00 e registro formal de modelos.' },
];

export const ReportsAndAuditTab: React.FC<{ user: AuthUser }> = ({ user }) => {
  const [audit, setAudit] = useState<any>({ items: [], total: 0, event_types: [] });
  const [auditSearch, setAuditSearch] = useState('');
  const [auditType, setAuditType] = useState('todos');
  const [auditPage, setAuditPage] = useState(1);
  const [exportErr, setExportErr] = useState<string | null>(null);

  const [demoUsers, setDemoUsers] = useState<any[]>([]);

  const loadAudit = async () => {
    const p = new URLSearchParams({ page: String(auditPage), page_size: '20' });
    if (auditType !== 'todos') p.set('evento_tipo', auditType);
    if (auditSearch.trim()) p.set('search', auditSearch.trim());
    const res = await apiFetch(`/api/audit?${p.toString()}`);
    setAudit(res);
  };

  useEffect(() => {
    loadAudit().catch(() => {});
    if (user.role === 'finance_admin') {
      apiFetch('/api/users')
        .then((r) => setDemoUsers(r.items || []))
        .catch(() => {});
    }
  }, [auditPage, auditType]);

  const handleExport = async (reportId: string, fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExportErr(null);
    try {
      await apiDownloadBlob(`/api/reports/export?report_type=${reportId}&format=${fmt}`, `otto_ai_${reportId}.${fmt}`);
      loadAudit();
    } catch (e: any) {
      setExportErr(e.message);
    }
  };

  return (
    <div className="space-y-6">
      {/* Reports Export Grid */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 space-y-4">
        <div>
          <h3 className="text-sm font-extrabold text-slate-900">
            Central de Relatórios Executivos e Exportação Sanitizada (CSV · XLSX · PDF)
          </h3>
          <p className="text-xs text-slate-500">
            Todos os arquivos exportados passam por controle RBAC, auditoria e sanitização automática de contas e boletos.
          </p>
        </div>

        {exportErr && (
          <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{exportErr}</div>
        )}

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {REPORT_TYPES.map((rt) => (
            <div key={rt.id} className="p-4 rounded-2xl bg-slate-50 border border-slate-200 flex flex-col justify-between gap-3">
              <div>
                <h4 className="font-bold text-xs text-slate-900">{rt.title}</h4>
                <p className="text-[11px] text-slate-600 mt-1">{rt.desc}</p>
              </div>
              <div className="flex items-center gap-2 pt-1">
                <button
                  onClick={() => handleExport(rt.id, 'csv')}
                  className="flex-1 py-1.5 px-2.5 rounded-lg bg-white border border-slate-300 hover:border-otto-purple text-[11px] font-bold flex items-center justify-center gap-1"
                >
                  <Download className="w-3 h-3" /> CSV
                </button>
                <button
                  onClick={() => handleExport(rt.id, 'xlsx')}
                  className="flex-1 py-1.5 px-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-[11px] font-bold flex items-center justify-center gap-1"
                >
                  <FileSpreadsheet className="w-3 h-3" /> XLSX
                </button>
                <button
                  onClick={() => handleExport(rt.id, 'pdf')}
                  className="flex-1 py-1.5 px-2.5 rounded-lg bg-otto-purple hover:bg-otto-purpleDark text-white text-[11px] font-bold flex items-center justify-center gap-1"
                >
                  <FileText className="w-3 h-3" /> PDF
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Append-Only Audit Trail */}
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <div className="p-5 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
              <Lock className="w-4 h-4 text-otto-purple" />
              Trilha de Auditoria Imutável (Append-Only · {(audit.total || 0).toLocaleString('pt-BR')} eventos)
            </h3>
            <p className="text-xs text-slate-500">
              Protegida por triggers de banco contra UPDATE e DELETE; preserva decisão da IA e decisão humana separadamente.
            </p>
          </div>

          <div className="flex flex-wrap gap-2 text-xs">
            <select
              value={auditType}
              onChange={(e) => {
                setAuditPage(1);
                setAuditType(e.target.value);
              }}
              className="border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white"
            >
              <option value="todos">Todos os tipos de evento</option>
              {(audit.event_types || []).map((t: string) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
              <input
                value={auditSearch}
                onChange={(e) => setAuditSearch(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && (setAuditPage(1), loadAudit())}
                placeholder="Protocolo ou solicitante..."
                className="pl-8 pr-3 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100 uppercase text-[10px] text-slate-600">
              <tr>
                <th className="px-4 py-2.5">ID</th>
                <th className="px-4 py-2.5">Evento / Canal</th>
                <th className="px-4 py-2.5">Protocolo / Pedido</th>
                <th className="px-4 py-2.5">Solicitante / Ator</th>
                <th className="px-4 py-2.5">IA Original</th>
                <th className="px-4 py-2.5">Humana</th>
                <th className="px-4 py-2.5">Autorização</th>
                <th className="px-4 py-2.5">Justificativa</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(audit.items || []).map((e: any) => (
                <tr key={e.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-mono text-[11px]">{e.id}</td>
                  <td className="px-4 py-2.5">
                    <div className="font-bold text-slate-800">{e.evento_tipo}</div>
                    <div className="text-[10px] text-slate-400">{e.canal_entrada}</div>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px]">
                    {e.protocolo_atendimento}
                    {e.id_pedido ? ` (${e.id_pedido})` : ''}
                  </td>
                  <td className="px-4 py-2.5">
                    <div className="font-medium text-slate-800">{e.solicitante}</div>
                    <div className="text-[10px] text-slate-400">{e.ator_responsavel}</div>
                  </td>
                  <td className="px-4 py-2.5 font-semibold text-otto-purple">{e.decisao_ia_original || '—'}</td>
                  <td className="px-4 py-2.5 font-semibold text-emerald-700">{e.decisao_humana || '—'}</td>
                  <td className="px-4 py-2.5 text-[11px] font-bold">{e.autorizacao_status}</td>
                  <td className="px-4 py-2.5 text-slate-600 max-w-xs truncate" title={e.justificativa}>
                    {e.justificativa}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Demo Users List (Finance Admin only) */}
      {user.role === 'finance_admin' && demoUsers.length > 0 && (
        <div className="bg-white p-5 rounded-2xl border border-slate-200 space-y-3">
          <h4 className="text-xs font-extrabold uppercase text-slate-700 flex items-center gap-1.5">
            <Users className="w-4 h-4 text-otto-purple" /> Usuários e Perfis Cadastrados (RBAC Ativo)
          </h4>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
            {demoUsers.map((u) => (
              <div key={u.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                <div className="font-bold text-slate-900">{u.nome}</div>
                <div className="text-slate-500 text-[11px]">{u.email}</div>
                <div className="mt-1 text-[10px] font-semibold text-otto-purple">
                  {u.role} · Área: {u.department} · {u.badge_label}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
