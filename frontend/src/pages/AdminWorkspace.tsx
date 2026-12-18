import React, { useState } from 'react';
import { Navigate } from 'react-router-dom';
import {
  BarChart3,
  FileSearch,
  Gauge,
  Inbox,
  ShieldAlert,
  FileSpreadsheet,
} from 'lucide-react';
import { AuthUser, formatRoleLabel } from '../lib/api';
import { ExecutiveDashboardTab } from '../components/admin/ExecutiveDashboardTab';
import { OperationalQueueTab } from '../components/admin/OperationalQueueTab';
import { ReceiptsLookupTab } from '../components/admin/ReceiptsLookupTab';
import { RiskAndQualityTab } from '../components/admin/RiskAndQualityTab';
import { SlaAndCostsTab } from '../components/admin/SlaAndCostsTab';
import { ReportsAndAuditTab } from '../components/admin/ReportsAndAuditTab';

interface AdminWorkspaceProps {
  user: AuthUser | null;
}

export const AdminWorkspace: React.FC<AdminWorkspaceProps> = ({ user }) => {
  const [activeTab, setActiveTab] = useState<string>('dashboard');

  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role === 'requester') {
    return <Navigate to="/chat" replace />;
  }

  const tabs = [
    { id: 'dashboard', label: 'Dashboard Executivo', icon: BarChart3, roles: ['finance_admin', 'finance_analyst'] },
    { id: 'fila', label: 'Fila & Aprovação', icon: Inbox, roles: ['finance_admin', 'finance_analyst'] },
    { id: 'comprovantes', label: 'Consulta Comprovantes', icon: FileSearch, roles: ['finance_admin', 'finance_analyst'] },
    { id: 'riscos', label: 'Central de Riscos Operacionais', icon: ShieldAlert, roles: ['finance_admin', 'finance_analyst'] },
    { id: 'sla', label: 'SLA, Impacto & Custos IA', icon: Gauge, roles: ['finance_admin', 'finance_analyst'] },
    { id: 'relatorios', label: 'Relatórios & Auditoria', icon: FileSpreadsheet, roles: ['finance_admin', 'finance_analyst'] },
  ].filter((t) => t.roles.includes(user.role));

  const displayDepartment =
    user.email.toLowerCase() === 'gabrielfregolente@olx.com' ? 'Trainee' : user.department;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-5">
      {/* Header Banner */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 flex flex-wrap items-center justify-between gap-4 shadow-2xs">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-extrabold text-slate-900">Central de Operações e Governança Financeira</h1>
            <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200">
              {user.badge_label}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Perfil ativo: <strong>{formatRoleLabel(user.role)}</strong> · Departamento: <strong>{displayDepartment}</strong>
          </p>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-1.5 bg-white p-1.5 rounded-2xl border border-slate-200 shadow-2xs">
        {tabs.map((t) => {
          const Icon = t.icon;
          const isActive = activeTab === t.id;
          return (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              className={`px-3.5 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 transition ${
                isActive
                  ? 'bg-otto-purple text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <Icon className="w-4 h-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      <div>
        {activeTab === 'dashboard' && <ExecutiveDashboardTab />}
        {activeTab === 'fila' && <OperationalQueueTab />}
        {activeTab === 'comprovantes' && <ReceiptsLookupTab />}
        {activeTab === 'riscos' && <RiskAndQualityTab />}
        {activeTab === 'sla' && <SlaAndCostsTab />}
        {activeTab === 'relatorios' && <ReportsAndAuditTab user={user} />}
      </div>
    </div>
  );
};
