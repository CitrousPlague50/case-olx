import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, CheckCircle2, Clock, Filter, HelpCircle, Sparkles, TrendingUp } from 'lucide-react';
import { apiFetch } from '../../lib/api';

const PIE_COLORS = ['#16A34A', '#F28000', '#6E0AD6'];

export const ExecutiveDashboardTab: React.FC = () => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [periodo, setPeriodo] = useState('todos');
  const [departamento, setDepartamento] = useState('todos');
  const [fornecedor, setFornecedor] = useState('');
  const [decisao, setDecisao] = useState('todos');

  const fetchOverview = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (periodo !== 'todos') params.set('periodo', periodo);
      if (departamento !== 'todos') params.set('departamento', departamento);
      if (fornecedor.trim()) params.set('fornecedor', fornecedor.trim());
      if (decisao !== 'todos') params.set('decisao', decisao);
      const res = await apiFetch(`/api/dashboard/overview?${params.toString()}`);
      setData(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverview();
  }, [periodo, departamento, decisao]);

  if (loading && !data) {
    return <div className="p-10 text-center text-sm text-slate-500">Calculando indicadores da base processada...</div>;
  }
  if (error) {
    return <div className="p-6 bg-red-50 border border-red-200 rounded-2xl text-red-700 text-sm">{error}</div>;
  }
  if (!data) return null;

  const k = data.measured_kpis;
  const imp = data.estimated_impact;
  const eo = data.executive_overview;
  const ch = data.charts;

  return (
    <div className="space-y-6">
      {/* Filter Bar */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-2xs flex flex-wrap items-end gap-3">
        <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mr-2 self-center">
          <Filter className="w-4 h-4 text-otto-purple" />
          Filtros Executivos:
        </div>

        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Período Solicitação</label>
          <select
            value={periodo}
            onChange={(e) => setPeriodo(e.target.value)}
            className="text-xs border border-slate-300 rounded-lg px-3 py-2 bg-white"
          >
            <option value="todos">Base Oficial Completa (8.000 pedidos)</option>
            <option value="2026-11">Novembro / 2026 (Base Oficial)</option>
            <option value="chat_live">Atendimentos Chat / Canais Live</option>
          </select>
        </div>

        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Departamento</label>
          <select
            value={departamento}
            onChange={(e) => setDepartamento(e.target.value)}
            className="text-xs border border-slate-300 rounded-lg px-3 py-2 bg-white"
          >
            <option value="todos">Todas as áreas</option>
            {(data.available_filters?.departamentos || []).map((dep: string) => (
              <option key={dep} value={dep}>
                {dep}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Decisão</label>
          <select
            value={decisao}
            onChange={(e) => setDecisao(e.target.value)}
            className="text-xs border border-slate-300 rounded-lg px-3 py-2 bg-white"
          >
            <option value="todos">Todas as decisões</option>
            <option value="enviar">Enviar</option>
            <option value="pedir_informacao">Pedir Informação</option>
            <option value="escalar">Escalar</option>
          </select>
        </div>

        <div className="flex-1 min-w-[180px]">
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Fornecedor</label>
          <div className="flex gap-2">
            <input
              type="text"
              value={fornecedor}
              onChange={(e) => setFornecedor(e.target.value)}
              placeholder="Filtrar fornecedor..."
              className="w-full text-xs border border-slate-300 rounded-lg px-3 py-2"
            />
            <button
              onClick={fetchOverview}
              className="px-3.5 py-2 rounded-lg bg-otto-purple text-white text-xs font-bold hover:bg-otto-purpleDark"
            >
              Aplicar
            </button>
          </div>
        </div>
      </div>

      {/* Executive Overview Narrative */}
      <div className="bg-gradient-to-r from-otto-purple to-otto-purpleDark text-white rounded-2xl p-6 shadow-md">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-otto-green mb-3">
          <Sparkles className="w-4 h-4" />
          Executive Overview · Síntese para Liderança e Financeiro
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs leading-relaxed">
          <div className="bg-white/10 rounded-xl p-3.5 border border-white/15">
            <div className="font-bold text-white mb-1">1. Qual é o volume da operação?</div>
            <p className="text-purple-100">{eo.volume_operacao}</p>
          </div>
          <div className="bg-white/10 rounded-xl p-3.5 border border-white/15">
            <div className="font-bold text-otto-green mb-1">2. Quanto pode ser automatizado?</div>
            <p className="text-purple-100">{eo.potencial_automacao}</p>
          </div>
          <div className="bg-white/10 rounded-xl p-3.5 border border-white/15">
            <div className="font-bold text-amber-200 mb-1">3. Onde estão as exceções?</div>
            <p className="text-purple-100">{eo.principais_excecoes}</p>
          </div>
          <div className="bg-white/10 rounded-xl p-3.5 border border-white/15">
            <div className="font-bold text-rose-200 mb-1">4. Quais riscos exigem atenção?</div>
            <p className="text-purple-100">{eo.riscos_lideranca}</p>
          </div>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <div className="bg-white p-4 rounded-2xl border border-slate-200">
          <span className="text-[11px] font-bold text-slate-500 uppercase">Total Solicitações</span>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">
            {k.total_solicitacoes.toLocaleString('pt-BR')}
          </div>
          <span className="text-[11px] text-slate-400">Medido na base</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-emerald-200">
          <span className="text-[11px] font-bold text-emerald-700 uppercase flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5" /> Atendidas / Elegíveis
          </span>
          <div className="text-2xl font-extrabold text-emerald-700 mt-1">
            {k.solicitacoes_atendidas_elegiveis.toLocaleString('pt-BR')}
          </div>
          <span className="text-[11px] text-emerald-600 font-semibold">
            {k.taxa_automacao_envio_pct}% de automação direta
          </span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-amber-200">
          <span className="text-[11px] font-bold text-amber-700 uppercase flex items-center gap-1">
            <HelpCircle className="w-3.5 h-3.5" /> Aguardando Info
          </span>
          <div className="text-2xl font-extrabold text-amber-700 mt-1">
            {k.solicitacoes_aguardando_informacao.toLocaleString('pt-BR')}
          </div>
          <span className="text-[11px] text-amber-700">Triagem automática de dados</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-purple-200">
          <span className="text-[11px] font-bold text-otto-purple uppercase flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5" /> Escaladas
          </span>
          <div className="text-2xl font-extrabold text-otto-purple mt-1">
            {k.solicitacoes_escaladas.toLocaleString('pt-BR')}
          </div>
          <span className="text-[11px] text-slate-500">Fila humana especializada</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-slate-200">
          <span className="text-[11px] font-bold text-slate-500 uppercase flex items-center gap-1">
            <Clock className="w-3.5 h-3.5" /> Latência Motor
          </span>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">{k.tempo_medio_motor_ms} ms</div>
          <span className="text-[11px] text-slate-400">Resolução: {k.taxa_resolucao_operacional_pct}%</span>
        </div>

        <div className="bg-otto-purpleLight/70 p-4 rounded-2xl border border-otto-purple/25">
          <span className="text-[11px] font-bold text-otto-purple uppercase flex items-center gap-1">
            <TrendingUp className="w-3.5 h-3.5" /> Horas Potenciais
          </span>
          <div className="text-2xl font-extrabold text-otto-purple mt-1">
            {imp.horas_potencialmente_economizadas.toLocaleString('pt-BR')} h
          </div>
          <span className="text-[10px] text-slate-600">
            Estimativa ({imp.premissa_minutos_manuais_por_solicitacao} min/pedido)
          </span>
        </div>
      </div>

      {/* Charts Grid Row 1 */}
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 bg-white p-5 rounded-2xl border border-slate-200">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Distribuição de Decisões do Motor</h3>
          <p className="text-xs text-slate-500 mb-3">Proporção entre enviar, pedir informação e escalar</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={ch.decisoes_por_categoria}
                  dataKey="quantidade"
                  nameKey="label"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={82}
                  paddingAngle={3}
                >
                  {ch.decisoes_por_categoria.map((_: any, i: number) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '12px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-8 bg-white p-5 rounded-2xl border border-slate-200">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Volume de Solicitações por Área</h3>
          <p className="text-xs text-slate-500 mb-3">Demanda acumulada por departamento solicitante</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ch.solicitacoes_por_area}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="area" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="quantidade" name="Solicitações" fill="#6E0AD6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Grid Row 2 */}
      <div className="grid lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 bg-white p-5 rounded-2xl border border-slate-200">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Evolução Diária de Solicitações Recebidas</h3>
          <p className="text-xs text-slate-500 mb-3">Volume de pedidos ao longo do período analisado</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={ch.volume_por_periodo}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="data" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="quantidade" name="Pedidos" stroke="#6E0AD6" strokeWidth={2.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-6 bg-white p-5 rounded-2xl border border-slate-200">
          <h3 className="text-sm font-bold text-slate-900 mb-1">Principais Motivos de Escalonamento</h3>
          <p className="text-xs text-slate-500 mb-3">Exceções encaminhadas de forma segura ao time Financeiro</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ch.motivos_escalonamento} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="motivo" width={175} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="quantidade" name="Escalados" fill="#F28000" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Top Suppliers Table */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Principais Fornecedores Demandados</h3>
        <div className="grid sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2.5 text-xs">
          {ch.principais_fornecedores.map((f: any, idx: number) => (
            <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between gap-2">
              <span className="font-medium text-slate-800 truncate">{f.fornecedor}</span>
              <span className="font-extrabold text-otto-purple shrink-0">{f.quantidade}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
