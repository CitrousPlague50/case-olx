import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Download,
  Eye,
  FileCheck2,
  MessageSquarePlus,
  Search,
  ShieldAlert,
  X,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-react';
import { apiDownloadBlob, apiFetch, formatCurrencyBRL } from '../../lib/api';

export const OperationalQueueTab: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [decisao, setDecisao] = useState('todos');
  const [statusOp, setStatusOp] = useState('todos');
  const [origem, setOrigem] = useState('base_oficial');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(false);

  const [selectedTicket, setSelectedTicket] = useState<any | null>(null);
  const [sheetPreview, setSheetPreview] = useState<any | null>(null);
  const [approvalJustification, setApprovalJustification] = useState('');
  const [actionMessage, setActionMessage] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Feedback form
  const [fbEval, setFbEval] = useState<'correta' | 'incorreta'>('correta');
  const [fbCat, setFbCat] = useState('');
  const [fbJust, setFbJust] = useState('');
  const [fbSug, setFbSug] = useState('');

  const loadQueue = async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams({ page: String(page), page_size: '20', origem });
      if (decisao !== 'todos') p.set('decisao', decisao);
      if (statusOp !== 'todos') p.set('status_operacional', statusOp);
      if (search.trim()) p.set('search', search.trim());
      const res = await apiFetch(`/api/tickets?${p.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQueue();
  }, [page, decisao, statusOp, origem]);

  const openDetail = async (idPedido: string) => {
    setActionMessage(null);
    setSheetPreview(null);
    setApprovalJustification('');
    const detail = await apiFetch(`/api/tickets/${idPedido}`);
    setSelectedTicket(detail);
  };

  const viewReceiptSheet = async (proto: string) => {
    try {
      const sheet = await apiFetch(`/api/receipts/${encodeURIComponent(proto)}/demo-sheet?format=json`);
      setSheetPreview(sheet);
    } catch (err: any) {
      setActionMessage({ type: 'err', text: err.message });
    }
  };

  const downloadReceiptPdf = (proto: string) => {
    apiDownloadBlob(
      `/api/receipts/${encodeURIComponent(proto)}/demo-sheet?format=pdf`,
      `comprovante_${proto}.pdf`
    ).catch((err) => setActionMessage({ type: 'err', text: err.message }));
  };

  const executeHumanAction = async (decision: 'aprovado' | 'rejeitado' | 'escalado') => {
    if (!selectedTicket) return;
    if (approvalJustification.trim().length < 5) {
      setActionMessage({ type: 'err', text: 'Informe uma justificativa operacional (mínimo 5 caracteres).' });
      return;
    }
    try {
      await apiFetch(`/api/tickets/${selectedTicket.id_pedido}/approve`, {
        method: 'POST',
        body: JSON.stringify({
          decisao_humana: decision,
          justificativa: approvalJustification.trim(),
        }),
      });
      setActionMessage({
        type: 'ok',
        text: `Ação '${decision}' registrada! Decisão original da IA ('${selectedTicket.decisao_ia_original}') preservada na trilha de auditoria.`,
      });
      const updated = await apiFetch(`/api/tickets/${selectedTicket.id_pedido}`);
      setSelectedTicket(updated);
      loadQueue();
    } catch (err: any) {
      setActionMessage({ type: 'err', text: err.message });
    }
  };

  const submitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTicket || fbJust.trim().length < 4) return;
    try {
      const res = await apiFetch('/api/feedback', {
        method: 'POST',
        body: JSON.stringify({
          id_pedido: selectedTicket.id_pedido,
          avaliacao: fbEval,
          categoria_erro: fbCat || null,
          justificativa: fbJust,
          sugestao_melhoria: fbSug || null,
        }),
      });
      setActionMessage({ type: 'ok', text: res.message });
      setFbJust('');
      setFbSug('');
    } catch (err: any) {
      setActionMessage({ type: 'err', text: err.message });
    }
  };

  return (
    <div className="space-y-4">
      {/* Search & Filters */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[220px]">
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
            Buscar Pedido, Protocolo, Solicitante ou Fornecedor
          </label>
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && (setPage(1), loadQueue())}
              placeholder="Ex: PED-0045, Vanguarda Treinamentos, PAG-2026-110726..."
              className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-lg"
            />
          </div>
        </div>

        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Origem dos Pedidos</label>
          <select
            value={origem}
            onChange={(e) => {
              setPage(1);
              setOrigem(e.target.value);
            }}
            className="text-xs border border-slate-300 rounded-lg px-3 py-2 bg-white"
          >
            <option value="base_oficial">Solicitações Recebidas (8.000 pedidos)</option>
            <option value="chat_ao_vivo">Atendimentos via Chat Web</option>
            <option value="todos">Todas as origens</option>
          </select>
        </div>

        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Decisão da IA</label>
          <select
            value={decisao}
            onChange={(e) => {
              setPage(1);
              setDecisao(e.target.value);
            }}
            className="text-xs border border-slate-300 rounded-lg px-3 py-2 bg-white"
          >
            <option value="todos">Todas</option>
            <option value="enviar">enviar</option>
            <option value="pedir_informacao">pedir_informacao</option>
            <option value="escalar">escalar</option>
          </select>
        </div>

        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Status Operacional</label>
          <select
            value={statusOp}
            onChange={(e) => {
              setPage(1);
              setStatusOp(e.target.value);
            }}
            className="text-xs border border-slate-300 rounded-lg px-3 py-2 bg-white"
          >
            <option value="todos">Todos os estados</option>
            <option value="aguardando_aprovacao">Aguardando aprovação</option>
            <option value="aprovado">Aprovado</option>
            <option value="rejeitado">Rejeitado</option>
            <option value="escalado">Escalado</option>
            <option value="aguardando_informacao">Aguardando informação</option>
            <option value="concluido">Concluído</option>
          </select>
        </div>

        <button
          onClick={() => {
            setPage(1);
            loadQueue();
          }}
          className="px-4 py-2 rounded-lg bg-otto-purple text-white text-xs font-bold hover:bg-otto-purpleDark"
        >
          Pesquisar
        </button>
      </div>

      {/* Queue Table */}
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between text-xs text-slate-600 bg-slate-50">
          <span>
            Exibindo página <strong>{page}</strong> · Total filtrado: <strong>{total.toLocaleString('pt-BR')}</strong> solicitações
          </span>
          <span>Clique em “Analisar” para inspecionar detalhes, pagamentos relacionados e aprovação humana</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100/80 text-slate-600 uppercase text-[10px]">
              <tr>
                <th className="px-4 py-3">ID Pedido</th>
                <th className="px-4 py-3">Solicitante / Área</th>
                <th className="px-4 py-3">Fornecedor</th>
                <th className="px-4 py-3">Data / Valor</th>
                <th className="px-4 py-3">C. Custo</th>
                <th className="px-4 py-3">Decisão IA</th>
                <th className="px-4 py-3">Status Operacional</th>
                <th className="px-4 py-3">Protocolo</th>
                <th className="px-4 py-3">Responsável</th>
                <th className="px-4 py-3 text-right">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-slate-400">
                    Carregando fila operacional...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-slate-400">
                    Nenhuma solicitação encontrada para os filtros selecionados.
                  </td>
                </tr>
              ) : (
                items.map((r) => (
                  <tr key={r.id_pedido} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-bold text-slate-900">
                      {r.id_pedido}
                      <div className="text-[10px] font-normal text-slate-400">{r.data_solicitacao}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-800">{r.solicitante_nome}</div>
                      <div className="text-[11px] text-slate-500">{r.solicitante_area} · {r.canal}</div>
                    </td>
                    <td className="px-4 py-3 max-w-[180px] truncate">{r.fornecedor || '—'}</td>
                    <td className="px-4 py-3">
                      <div>{r.data_pagamento || '—'}</div>
                      <div className="font-semibold text-slate-700">{formatCurrencyBRL(r.valor)}</div>
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px]">{r.centro_custo || '—'}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                          r.decisao_ia === 'enviar'
                            ? 'bg-emerald-50 text-emerald-700'
                            : r.decisao_ia === 'pedir_informacao'
                            ? 'bg-amber-50 text-amber-800'
                            : 'bg-purple-50 text-otto-purple'
                        }`}
                      >
                        {r.decisao_ia}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-700">{r.status_operacional}</td>
                    <td className="px-4 py-3 font-mono text-[11px] max-w-[130px] truncate">
                      {r.protocolo_pagamento || r.protocolo_atendimento}
                    </td>
                    <td className="px-4 py-3 text-[11px] text-slate-500">{r.responsavel_analise}</td>
                    <td className="px-4 py-3 text-right whitespace-nowrap space-x-1.5">
                      {r.protocolo_pagamento && !String(r.protocolo_pagamento).includes('|') && r.centro_custo !== 'CC-RH-02' && (
                        <button
                          onClick={() => downloadReceiptPdf(r.protocolo_pagamento)}
                          title="Baixar Comprovante PDF"
                          className="inline-flex items-center gap-1 px-2 py-1.5 rounded-lg border border-slate-300 text-slate-700 font-semibold hover:bg-slate-100"
                        >
                          <Download className="w-3.5 h-3.5" /> PDF
                        </button>
                      )}
                      <button
                        onClick={() => openDetail(r.id_pedido)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-otto-purpleLight text-otto-purple font-bold hover:bg-otto-purple hover:text-white transition"
                      >
                        <Eye className="w-3.5 h-3.5" /> Analisar
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-5 py-3 border-t border-slate-200 flex items-center justify-between text-xs">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="px-3 py-1.5 rounded-lg border border-slate-300 disabled:opacity-40"
          >
            ← Anterior
          </button>
          <span>
            Página {page} de {Math.max(1, Math.ceil(total / 20))}
          </span>
          <button
            disabled={page * 20 >= total}
            onClick={() => setPage((p) => p + 1)}
            className="px-3 py-1.5 rounded-lg border border-slate-300 disabled:opacity-40"
          >
            Próxima →
          </button>
        </div>
      </div>

      {/* Slide-over Detail Drawer */}
      {selectedTicket && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex justify-end">
          <div className="bg-white w-full max-w-2xl h-full overflow-y-auto p-6 shadow-2xl space-y-5">
            <div className="flex items-start justify-between border-b border-slate-200 pb-4">
              <div>
                <span className="text-xs font-bold text-otto-purple">{selectedTicket.protocolo_atendimento}</span>
                <h3 className="text-lg font-extrabold text-slate-900">
                   Pedido {selectedTicket.id_pedido} · {selectedTicket.solicitante_nome} ({selectedTicket.solicitante_area})
                </h3>
              </div>
              <button onClick={() => setSelectedTicket(null)} className="p-1.5 text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>

            {actionMessage && (
              <div
                className={`p-3.5 rounded-xl text-xs border ${
                  actionMessage.type === 'ok'
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    : 'bg-red-50 border-red-200 text-red-700'
                }`}
              >
                {actionMessage.text}
              </div>
            )}

            <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 text-xs space-y-1.5">
              <div className="font-bold text-slate-700 uppercase text-[10px]">Solicitação Original ({selectedTicket.canal})</div>
              <p className="text-slate-800 whitespace-pre-line">{selectedTicket.texto_original}</p>
            </div>

            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3.5 rounded-xl border border-slate-200 space-y-1">
                <div className="font-bold text-slate-500 uppercase text-[10px]">Decisão Original da IA (Preservada)</div>
                <div className="font-extrabold text-base text-otto-purple">{selectedTicket.decisao_ia_original}</div>
                <div><strong>Autorização determinística:</strong> {selectedTicket.autorizacao_valida ? 'Válida ✓' : 'Negada / Pendente'}</div>
                <div><strong>Status Operacional Atual:</strong> {selectedTicket.status_operacional}</div>
              </div>
              <div className="p-3.5 rounded-xl border border-slate-200 space-y-1">
                <div className="font-bold text-slate-500 uppercase text-[10px]">Pagamento / Origem Relacionada</div>
                <div><strong>Protocolo:</strong> {selectedTicket.protocolo_pagamento || 'Nenhum'}</div>
                <div><strong>Arquivo:</strong> {selectedTicket.arquivo_comprovante || 'Nenhum'}</div>
                <div><strong>Centro de Custo:</strong> {selectedTicket.centro_custo_identificado || '—'}</div>
              </div>
            </div>

            <div className="text-xs p-3.5 rounded-xl border border-slate-200 space-y-1.5">
              <div className="font-bold text-slate-700 uppercase text-[10px]">Parecer da Análise Automática</div>
              <p className="font-medium text-slate-800">{selectedTicket.justificativa}</p>
            </div>

            {(selectedTicket.candidatos || []).length > 0 && (
              <div className="text-xs p-3.5 rounded-xl border border-slate-200 space-y-2">
                <div className="font-bold text-slate-700 uppercase text-[10px]">
                  Pagamentos Identificados & Arquivos Relacionados (Sanitizados)
                </div>
                {selectedTicket.candidatos.map((c: any, idx: number) => (
                  <div key={idx} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <strong>{c.protocolo}</strong> · {c.fornecedor} · {c.data_pagamento} · {formatCurrencyBRL(c.valor)}
                      <div className="text-[11px] text-slate-500">
                        CC: {c.centro_custo} · {c.conta_mascarada} · Arquivos: {(c.arquivos_relacionados || [c.arquivo_origem]).join(', ')}
                      </div>
                    </div>
                    {c.protocolo && (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => viewReceiptSheet(c.protocolo)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-300 bg-white text-slate-700 font-semibold hover:bg-slate-100"
                        >
                          <FileCheck2 className="w-3.5 h-3.5" /> Ver Ficha
                        </button>
                        <button
                          type="button"
                          onClick={() => downloadReceiptPdf(c.protocolo)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-otto-purple text-white font-bold hover:bg-otto-purpleDark"
                        >
                          <Download className="w-3.5 h-3.5" /> PDF
                        </button>
                      </div>
                    )}
                  </div>
                ))}
                {sheetPreview && (
                  <div className="mt-2 p-3.5 rounded-xl bg-otto-purpleLight/40 border border-otto-purple/30 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between font-bold text-otto-purple">
                      <span>{sheetPreview.titulo} ({sheetPreview.protocolo})</span>
                      <button type="button" onClick={() => setSheetPreview(null)} className="text-slate-500 hover:text-slate-800">
                        ✕
                      </button>
                    </div>
                    <div>
                      <strong>Fornecedor:</strong> {sheetPreview.fornecedor} ({sheetPreview.cnpj}) ·{' '}
                      <strong>Data:</strong> {sheetPreview.data_pagamento} ·{' '}
                      <strong>Valor:</strong> {formatCurrencyBRL(sheetPreview.valor)} ({sheetPreview.forma_pagamento})
                    </div>
                    <div>
                      <strong>Destino Sanitizado:</strong> {sheetPreview.conta_mascarada} ·{' '}
                      <strong>CC:</strong> {sheetPreview.centro_custo} ({sheetPreview.area_proprietaria}) ·{' '}
                      <strong>Origem:</strong> {sheetPreview.arquivo_origem} ({sheetPreview.via})
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Human Approval Layer */}
            <div className="p-4 rounded-2xl bg-otto-purpleLight/40 border border-otto-purple/25 space-y-3">
              <div className="flex items-center justify-between">
                <div className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
                  <ShieldAlert className="w-4 h-4 text-otto-purple" />
                  Camada de Aprovação e Intervenção Humana
                </div>
                <span className="text-[10px] font-semibold text-slate-500">
                  Não sobrescreve política de autorização
                </span>
              </div>
              <textarea
                rows={2}
                value={approvalJustification}
                onChange={(e) => setApprovalJustification(e.target.value)}
                placeholder="Justificativa obrigatória para auditoria da decisão humana..."
                className="w-full text-xs p-2.5 rounded-xl border border-slate-300 bg-white"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => executeHumanAction('aprovado')}
                  className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold flex items-center gap-1"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" /> Aprovar Envio Elegível
                </button>
                <button
                  onClick={() => executeHumanAction('rejeitado')}
                  className="px-3.5 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-bold"
                >
                  Rejeitar Operacionalmente
                </button>
                <button
                  onClick={() => executeHumanAction('escalado')}
                  className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-900 text-white text-xs font-bold"
                >
                  Manter Escalado
                </button>
              </div>
            </div>

            {/* Human Feedback Queue */}
            <form onSubmit={submitFeedback} className="p-4 rounded-2xl border border-slate-200 space-y-2.5 text-xs">
              <div className="font-bold text-slate-800 flex items-center gap-1.5">
                <MessageSquarePlus className="w-4 h-4 text-otto-purple" />
                Registrar Feedback para Fila de Melhoria (Sem auto-alteração de regras)
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setFbEval('correta')}
                  className={`px-3 py-1.5 rounded-lg border font-bold flex items-center gap-1 ${
                    fbEval === 'correta' ? 'bg-emerald-50 border-emerald-300 text-emerald-700' : 'border-slate-200'
                  }`}
                >
                  <ThumbsUp className="w-3.5 h-3.5" /> Decisão Correta
                </button>
                <button
                  type="button"
                  onClick={() => setFbEval('incorreta')}
                  className={`px-3 py-1.5 rounded-lg border font-bold flex items-center gap-1 ${
                    fbEval === 'incorreta' ? 'bg-amber-50 border-amber-300 text-amber-800' : 'border-slate-200'
                  }`}
                >
                  <ThumbsDown className="w-3.5 h-3.5" /> Decisão Incorreta
                </button>
                <input
                  type="text"
                  value={fbCat}
                  onChange={(e) => setFbCat(e.target.value)}
                  placeholder="Categoria (opcional)"
                  className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300"
                />
              </div>
              <input
                type="text"
                required
                value={fbJust}
                onChange={(e) => setFbJust(e.target.value)}
                placeholder="Justificativa da avaliação..."
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
              <div className="flex gap-2">
                <input
                  type="text"
                  value={fbSug}
                  onChange={(e) => setFbSug(e.target.value)}
                  placeholder="Sugestão de melhoria para curadoria..."
                  className="flex-1 px-3 py-2 rounded-lg border border-slate-300"
                />
                <button type="submit" className="px-4 py-2 rounded-lg bg-otto-purple text-white font-bold">
                  Enviar Feedback
                </button>
              </div>
            </form>

            {/* Audit Trail of this Ticket */}
            <div className="text-xs space-y-2">
              <div className="font-bold text-slate-700 uppercase text-[10px]">Histórico de Auditoria do Pedido</div>
              {(selectedTicket.audit_history || []).map((ev: any) => (
                <div key={ev.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-[11px]">
                  <div className="font-bold text-slate-800">
                    {ev.evento_tipo} · {ev.ator_responsavel}
                  </div>
                  <div className="text-slate-600">{ev.justificativa}</div>
                  <div className="text-slate-400">
                    IA Original: {ev.decisao_ia_original || '—'} | Humana: {ev.decisao_humana || '—'} | Resultado: {ev.resultado_final}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
