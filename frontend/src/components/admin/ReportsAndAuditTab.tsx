import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileSpreadsheet,
  FileText,
  Plus,
  Search,
  Trash2,
  Users,
  XCircle,
} from 'lucide-react';
import { apiDownloadBlob, apiFetch, AuthUser, formatRoleLabel } from '../../lib/api';

const REPORT_TYPES = [
  { id: 'solicitacoes', title: 'Solicitações e Decisões', desc: 'Listagem completa das solicitações processadas com protocolo e parecer.' },
  { id: 'produtividade', title: 'SLA, Produtividade e Impacto', desc: 'Indicadores operacionais de atendimento e economia mensal de horas.' },
  { id: 'riscos', title: 'Central de Riscos Operacionais', desc: 'Indicadores de confidencialidade, titularidade por área e proteção bancária.' },
  { id: 'auditoria', title: 'Histórico de Governança e Acessos', desc: 'Registro consolidado de atendimentos, decisões humanas e rastreabilidade.' },
  { id: 'custos_ia', title: 'Demonstrativo de Custos Operacionais', desc: 'Custos mensais estimados de IA, hospedagem em nuvem e banco de dados.' },
];

export const ReportsAndAuditTab: React.FC<{ user: AuthUser }> = ({ user }) => {
  const [history, setHistory] = useState<any>({ items: [], total: 0, aprovados: 0, negados: 0 });
  const [histDecision, setHistDecision] = useState('todos');
  const [histSearch, setHistSearch] = useState('');
  const [exportErr, setExportErr] = useState<string | null>(null);

  // Panel Users management
  const [panelUsers, setPanelUsers] = useState<any[]>([]);
  const [showAddUser, setShowAddUser] = useState(false);
  const [newName, setNewName] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newDept, setNewDept] = useState('Finanças');
  const [newRole, setNewRole] = useState<'finance_admin' | 'finance_analyst'>('finance_analyst');
  const [newPassword, setNewPassword] = useState('');
  const [userMsg, setUserMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [savingUser, setSavingUser] = useState(false);

  const loadDecisionsHistory = async () => {
    const p = new URLSearchParams();
    if (histDecision !== 'todos') p.set('decisao', histDecision);
    if (histSearch.trim()) p.set('search', histSearch.trim());
    const res = await apiFetch(`/api/governance/decisions-history?${p.toString()}`);
    setHistory(res);
  };

  const loadUsers = async () => {
    if (user.role !== 'finance_admin') return;
    const r = await apiFetch('/api/users');
    setPanelUsers(r.items || []);
  };

  useEffect(() => {
    loadDecisionsHistory().catch(() => {});
  }, [histDecision]);

  useEffect(() => {
    loadUsers().catch(() => {});
  }, [user.role]);

  const handleExport = async (reportId: string, fmt: 'csv' | 'xlsx' | 'pdf') => {
    setExportErr(null);
    try {
      await apiDownloadBlob(`/api/reports/export?report_type=${reportId}&format=${fmt}`, `otto_ai_${reportId}.${fmt}`);
    } catch (e: any) {
      setExportErr(e.message);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setUserMsg(null);
    setSavingUser(true);
    try {
      await apiFetch('/api/users', {
        method: 'POST',
        body: JSON.stringify({
          nome: newName.trim(),
          email: newEmail.trim(),
          department: newDept.trim() || 'Finanças',
          role: newRole,
          password: newPassword,
        }),
      });
      setUserMsg({ type: 'ok', text: `Acesso criado para ${newName.trim()} (${newEmail.trim()}).` });
      setNewName('');
      setNewEmail('');
      setNewDept('Finanças');
      setNewPassword('');
      setShowAddUser(false);
      await loadUsers();
    } catch (err: any) {
      setUserMsg({ type: 'err', text: err.message });
    } finally {
      setSavingUser(false);
    }
  };

  const handleDeleteUser = async (targetUser: any) => {
    setUserMsg(null);
    try {
      const res = await apiFetch(`/api/users/${targetUser.id}`, { method: 'DELETE' });
      setUserMsg({ type: 'ok', text: res.message || `Usuário ${targetUser.nome} removido.` });
      await loadUsers();
    } catch (err: any) {
      setUserMsg({ type: 'err', text: err.message });
    }
  };

  return (
    <div className="space-y-6">
      {/* Reports Export Grid */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 space-y-4">
        <div>
          <h3 className="text-sm font-extrabold text-slate-900">
            Central de Relatórios Executivos e Exportação (CSV · XLSX · PDF)
          </h3>
          <p className="text-xs text-slate-500">
            Todos os relatórios exportados aplicam proteção automática de contas bancárias e omissão de códigos de barras.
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

      {/* Finance Approvals & Denials History */}
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <div className="p-5 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
              <ClipboardCheck className="w-4 h-4 text-otto-purple" />
              Histórico de Aprovações e Negativas do Financeiro
            </h3>
            <p className="text-xs text-slate-500">
              Registro de quem analisou, aprovou ou negou solicitações encaminhadas para revisão manual da equipe financeira.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={histDecision}
              onChange={(e) => setHistDecision(e.target.value)}
              className="border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white font-medium"
            >
              <option value="todos">Todas as decisões ({history.total || 0})</option>
              <option value="aprovado">Aprovados ({history.aprovados || 0})</option>
              <option value="negado">Negados ({history.negados || 0})</option>
            </select>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
              <input
                value={histSearch}
                onChange={(e) => setHistSearch(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && loadDecisionsHistory()}
                placeholder="Buscar responsável, pedido ou área..."
                className="pl-8 pr-3 py-1.5 border border-slate-300 rounded-lg"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100 uppercase text-[10px] text-slate-600">
              <tr>
                <th className="px-4 py-3">Data / Hora</th>
                <th className="px-4 py-3">Pedido & Solicitante</th>
                <th className="px-4 py-3">Fornecedor / Centro de Custo</th>
                <th className="px-4 py-3">Decisão</th>
                <th className="px-4 py-3">Responsável</th>
                <th className="px-4 py-3">Justificativa Registrada</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(history.items || []).map((item: any) => (
                <tr key={item.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 whitespace-nowrap text-[11px] text-slate-500">{item.data_hora}</td>
                  <td className="px-4 py-3">
                    <div className="font-bold text-slate-900">{item.solicitante}</div>
                    <div className="text-[11px] text-slate-500">
                      {item.id_pedido} · Área: {item.area_solicitante}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-800">{item.fornecedor}</td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {item.decisao === 'aprovado' ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                        <CheckCircle2 className="w-3 h-3" /> Aprovado
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-red-50 text-red-700 border border-red-200">
                        <XCircle className="w-3 h-3" /> Negado
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-semibold text-otto-purple whitespace-nowrap">{item.responsavel}</td>
                  <td className="px-4 py-3 text-slate-600 leading-relaxed max-w-md">{item.justificativa}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Panel Users Management (Finance Admin) */}
      {user.role === 'finance_admin' && (
        <div className="bg-white p-6 rounded-2xl border border-slate-200 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h4 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
                <Users className="w-4 h-4 text-otto-purple" />
                Usuários e Perfis Cadastrados no Painel Financeiro
              </h4>
              <p className="text-xs text-slate-500 mt-0.5">
                Gerencie os colaboradores autorizados a acessar este painel administrativo e financeiro.
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setUserMsg(null);
                setShowAddUser((prev) => !prev);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-otto-purple hover:bg-otto-purpleDark text-white text-xs font-bold shadow-xs transition"
            >
              <Plus className="w-4 h-4" />
              {showAddUser ? 'Fechar Cadastro' : 'Adicionar Usuário'}
            </button>
          </div>

          {userMsg && (
            <div
              className={`p-3 rounded-xl text-xs border ${
                userMsg.type === 'ok'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                  : 'bg-red-50 border-red-200 text-red-700'
              }`}
            >
              {userMsg.text}
            </div>
          )}

          {showAddUser && (
            <form
              onSubmit={handleCreateUser}
              className="p-4 rounded-2xl bg-slate-50 border border-slate-200 grid sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end text-xs"
            >
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Nome Completo</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="Ex: Mariana Ribeiro"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">E-mail Corporativo</label>
                <input
                  type="email"
                  required
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  placeholder="mariana.ribeiro@olx.com"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Perfil no Painel</label>
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value as 'finance_admin' | 'finance_analyst')}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                >
                  <option value="finance_analyst">Analista Financeiro</option>
                  <option value="finance_admin">Administrador Financeiro</option>
                </select>
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Área / Departamento</label>
                <input
                  type="text"
                  required
                  value={newDept}
                  onChange={(e) => setNewDept(e.target.value)}
                  placeholder="Finanças"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                />
              </div>
              <div className="flex gap-2 items-end">
                <div className="flex-1">
                  <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Senha (mín. 6)</label>
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="••••••"
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                  />
                </div>
                <button
                  type="submit"
                  disabled={savingUser}
                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white font-bold shrink-0"
                >
                  Salvar
                </button>
              </div>
            </form>
          )}

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
            {panelUsers.map((u) => {
              const isSelf = u.id === user.id;
              return (
                <div
                  key={u.id}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex items-start justify-between gap-2"
                >
                  <div className="min-w-0">
                    <div className="font-bold text-slate-900 truncate">{u.nome}</div>
                    <div className="text-slate-500 text-[11px] truncate">{u.email}</div>
                    <div className="mt-1.5 inline-block text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white border border-slate-200 text-otto-purple">
                      {formatRoleLabel(u.role)} · Área: {u.department}
                    </div>
                  </div>
                  {isSelf ? (
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-otto-purpleLight text-otto-purple shrink-0">
                      Você
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleDeleteUser(u)}
                      title={`Excluir acesso de ${u.nome}`}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition shrink-0"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
