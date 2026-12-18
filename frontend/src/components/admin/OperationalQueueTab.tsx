import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  Download,
  Eye,
  FileCheck2,
  MessageSquarePlus,
  Paperclip,
  Reply,
  Search,
  Send,
  X,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-react';
import {
  apiDownloadBlob,
  apiFetch,
  formatChannelLabel,
  formatCurrencyBRL,
  formatDecisionLabel,
  formatStatusLabel,
} from '../../lib/api';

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
  const [actionMessage, setActionMessage] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Reply composer for escalated tickets
  const [showReplyBox, setShowReplyBox] = useState(false);
  const [replyText, setReplyText] = useState('');
  const [replyFile, setReplyFile] = useState<File | null>(null);
  const [sendingReply, setSendingReply] = useState(false);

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
    setShowReplyBox(false);
    setReplyText('');
    setReplyFile(null);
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

  const submitEscalatedReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTicket) return;
    if (replyText.trim().length < 3) {
      setActionMessage({ type: 'err', text: 'Digite uma mensagem de retorno para o solicitante.' });
      return;
    }
    setSendingReply(true);
    setActionMessage(null);
    try {
      const formData = new FormData();
      formData.append('mensagem', replyText.trim());
      if (replyFile) {
        formData.append('anexo', replyFile);
      }
      const res = await apiFetch(`/api/tickets/${selectedTicket.id_pedido}/respond`, {
        method: 'POST',
        body: formData,
      });
      setActionMessage({ type: 'ok', text: res.message || 'Resposta enviada ao solicitante com sucesso!' });
      setReplyText('');
      setReplyFile(null);
      setShowReplyBox(false);
      const updated = await apiFetch(`/api/tickets/${selectedTicket.id_pedido}`);
      setSelectedTicket(updated);
      loadQueue();
    } catch (err: any) {
      setActionMessage({ type: 'err', text: err.message });
    } finally {
      setSendingReply(false);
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
            <option value="chat_ao_vivo">Atendimentos ao Vivo (Chat & E-mail)</option>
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
            <option value="enviar">Enviar</option>
            <option value="pedir_informacao">Pedir Informação</option>
            <option value="escalar">Escalar</option>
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
            <option value="concluido">Comprovante Enviado</option>
            <option value="aguardando_informacao">Informação Solicitada</option>
            <option value="escalado">Escalado ao Financeiro</option>
            <option value="respondido_financeiro">Respondido pelo Financeiro</option>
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
          <span>Clique em “Analisar” para consultar o parecer, o comprovante enviado ou responder casos escalados</span>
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
                      <div className="text-[11px] text-slate-500">{r.solicitante_area} · {formatChannelLabel(r.canal)}</div>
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
                        {formatDecisionLabel(r.decisao_ia)}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-700">{formatStatusLabel(r.status_operacional)}</td>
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
              <div className="font-bold text-slate-700 uppercase text-[10px]">
                Solicitação Original ({formatChannelLabel(selectedTicket.canal)})
              </div>
              <p className="text-slate-800 whitespace-pre-line">{selectedTicket.texto_original}</p>
            </div>

            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3.5 rounded-xl border border-slate-200 flex flex-col justify-center space-y-1.5">
                <div className="font-bold text-slate-500 uppercase text-[10px]">Decisão Original da IA</div>
                <div className="font-extrabold text-lg text-otto-purple">
                  {formatDecisionLabel(selectedTicket.decisao_ia_original)}
                </div>
                {selectedTicket.decisao_ia_original === 'enviar' && (
                  <span className="inline-flex items-center gap-1 w-fit px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
                    <CheckCircle2 className="w-3 h-3" /> Comprovante já enviado ao solicitante
                  </span>
                )}
                {selectedTicket.decisao_ia_original === 'pedir_informacao' && (
                  <span className="inline-flex items-center gap-1 w-fit px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
                    <CheckCircle2 className="w-3 h-3" /> Solicitado ao usuário · Sem intervenção humana
                  </span>
                )}
                {selectedTicket.decisao_ia_original === 'escalar' && (
                  <span
                    className={`inline-flex items-center gap-1 w-fit px-2 py-0.5 rounded-full text-[11px] font-semibold border ${
                      selectedTicket.status_operacional === 'respondido_financeiro'
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : 'bg-purple-50 text-otto-purple border-purple-200'
                    }`}
                  >
                    {selectedTicket.status_operacional === 'respondido_financeiro' ? (
                      <>
                        <CheckCircle2 className="w-3 h-3" /> Respondido pelo Financeiro
                      </>
                    ) : (
                      <>
                        <Clock className="w-3 h-3" /> Aguardando retorno do Financeiro
                      </>
                    )}
                  </span>
                )}
              </div>
              <div className="p-3.5 rounded-xl border border-slate-200 space-y-1">
                <div className="font-bold text-slate-500 uppercase text-[10px]">Pagamento / Origem Relacionada</div>
                <div>
                  <strong>Protocolo:</strong>{' '}
                  {selectedTicket.protocolo_pagamento && String(selectedTicket.protocolo_pagamento).includes('|')
                    ? `${selectedTicket.quantidade_pagamentos_candidatos || (selectedTicket.candidatos || []).length} registros identificados no período`
                    : selectedTicket.protocolo_pagamento ||
                      (selectedTicket.decisao_ia_original === 'pedir_informacao'
                        ? 'Aguardando retorno do usuário'
                        : 'Nenhum')}
                </div>
                <div><strong>Arquivo:</strong> {selectedTicket.arquivo_comprovante || '—'}</div>
                <div><strong>Centro de Custo:</strong> {selectedTicket.centro_custo_identificado || '—'}</div>
              </div>
            </div>

            <div className="text-xs p-4 rounded-xl border border-slate-200 bg-white space-y-1.5">
              <div className="font-bold text-slate-700 uppercase text-[10px]">Parecer da Análise Automática</div>
              <p className="font-medium text-slate-800 leading-relaxed">
                {selectedTicket.parecer_analise || selectedTicket.justificativa}
              </p>
            </div>

            {selectedTicket.decisao_ia_original === 'enviar' && (
              <div className="p-4 rounded-2xl bg-emerald-50/60 border border-emerald-200 space-y-2.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-extrabold text-emerald-950 flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" />
                    Comprovante Já Enviado Automaticamente
                  </div>
                  <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-white text-emerald-800 border border-emerald-200">
                    Atendimento concluído · Sem intervenção humana
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-emerald-900">
                    <strong>Protocolo enviado:</strong> {selectedTicket.protocolo_pagamento || '—'}
                    {selectedTicket.arquivo_comprovante ? ` (${selectedTicket.arquivo_comprovante})` : ''}
                  </span>
                  {selectedTicket.protocolo_pagamento &&
                    !String(selectedTicket.protocolo_pagamento).includes('|') &&
                    selectedTicket.centro_custo_identificado !== 'CC-RH-02' && (
                      <button
                        type="button"
                        onClick={() => downloadReceiptPdf(selectedTicket.protocolo_pagamento)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-[11px] font-bold transition"
                      >
                        <Download className="w-3 h-3" /> Baixar PDF Enviado
                      </button>
                    )}
                </div>
                {selectedTicket.resposta_rascunho && (
                  <div className="p-3 rounded-xl bg-white border border-emerald-200/80 space-y-1">
                    <div className="text-[10px] font-bold uppercase text-slate-500">
                      Mensagem enviada automaticamente ao solicitante
                    </div>
                    <p className="text-slate-800 whitespace-pre-line leading-relaxed">
                      {selectedTicket.resposta_rascunho}
                    </p>
                  </div>
                )}
              </div>
            )}

            {selectedTicket.decisao_ia_original === 'pedir_informacao' && (
              <div className="p-4 rounded-2xl bg-emerald-50/60 border border-emerald-200 space-y-2.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-extrabold text-emerald-950 flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" />
                    Solicitação de Dados Enviada ao Usuário
                  </div>
                  <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-white text-emerald-800 border border-emerald-200">
                    Sem necessidade de intervenção humana
                  </span>
                </div>
                <div>
                  <span className="font-bold text-emerald-900">Informação solicitada ao colaborador: </span>
                  <span className="font-semibold text-slate-800">
                    {selectedTicket.dados_solicitados_usuario || 'Data ou valor do pagamento'}
                  </span>
                </div>
                {selectedTicket.resposta_rascunho && (
                  <div className="p-3 rounded-xl bg-white border border-emerald-200/80 space-y-1">
                    <div className="text-[10px] font-bold uppercase text-slate-500">
                      Mensagem enviada automaticamente pelo OTTO AI
                    </div>
                    <p className="text-slate-800 whitespace-pre-line leading-relaxed">
                      {selectedTicket.resposta_rascunho}
                    </p>
                  </div>
                )}
              </div>
            )}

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

            {/* Human Reply & Attachment Composer — Exclusively for Escalated Tickets */}
            {selectedTicket.decisao_ia_original === 'escalar' && (
              <div className="p-4 rounded-2xl bg-otto-purpleLight/40 border border-otto-purple/25 space-y-3.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-extrabold text-slate-900 flex items-center gap-1.5">
                      <Reply className="w-4 h-4 text-otto-purple" />
                      Tratativa do Financeiro · Retorno ao Solicitante
                    </div>
                    <p className="text-[11px] text-slate-600 mt-0.5">
                      Envie a orientação ou anexe manualmente o comprovante validado para{' '}
                      <strong>{selectedTicket.solicitante_nome}</strong> ({selectedTicket.solicitante_area}).
                    </p>
                  </div>
                  {!showReplyBox && (
                    <button
                      type="button"
                      onClick={() => setShowReplyBox(true)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-otto-purple hover:bg-otto-purpleDark text-white font-bold shadow-xs transition"
                    >
                      <Paperclip className="w-3.5 h-3.5" />
                      Responder e Anexar
                    </button>
                  )}
                </div>

                {/* Previous Finance Replies */}
                {(selectedTicket.respostas_financeiro || []).length > 0 && (
                  <div className="space-y-2">
                    {selectedTicket.respostas_financeiro.map((rep: any) => (
                      <div key={rep.id} className="p-3 rounded-xl bg-white border border-emerald-200 space-y-1.5">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                          <span className="font-bold text-emerald-800 flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5" /> Respondido por {rep.autor_nome}
                          </span>
                          <span className="text-slate-400">{rep.created_at}</span>
                        </div>
                        <p className="text-slate-800 whitespace-pre-line">{rep.mensagem}</p>
                        {rep.anexo_nome && rep.anexo_id && (
                          <button
                            type="button"
                            onClick={() =>
                              apiDownloadBlob(
                                `/api/tickets/${encodeURIComponent(selectedTicket.id_pedido)}/attachments/${encodeURIComponent(rep.anexo_id)}`,
                                rep.anexo_nome
                              ).catch((e) => setActionMessage({ type: 'err', text: e.message }))
                            }
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold text-[11px] border border-slate-200 transition"
                          >
                            <Paperclip className="w-3 h-3 text-otto-purple" />
                            {rep.anexo_nome}
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {showReplyBox && (
                  <form onSubmit={submitEscalatedReply} className="bg-white p-3.5 rounded-xl border border-slate-200 space-y-3">
                    <div className="text-[11px] text-slate-500">
                      <strong>Para:</strong> {selectedTicket.solicitante_nome}{' '}
                      {selectedTicket.solicitante_email ? `<${selectedTicket.solicitante_email}>` : ''}
                    </div>
                    <textarea
                      rows={3}
                      required
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                      placeholder="Escreva a resposta do Financeiro para o colaborador..."
                      className="w-full text-xs p-2.5 rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-otto-purple"
                    />

                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <label className="cursor-pointer inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 hover:border-otto-purple bg-slate-50 hover:bg-otto-purpleLight/30 text-slate-700 font-semibold transition">
                          <Paperclip className="w-3.5 h-3.5 text-otto-purple" />
                          <span>{replyFile ? 'Trocar Anexo' : 'Adicionar Anexo'}</span>
                          <input
                            type="file"
                            accept=".pdf,.png,.jpg,.jpeg,.xlsx,.xls,.csv,.xml,.txt"
                            className="hidden"
                            onChange={(e) => setReplyFile(e.target.files?.[0] || null)}
                          />
                        </label>
                        {replyFile && (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-otto-purpleLight text-otto-purple font-semibold text-[11px]">
                            <Paperclip className="w-3 h-3" />
                            <span className="max-w-[180px] truncate">{replyFile.name}</span>
                            <button
                              type="button"
                              onClick={() => setReplyFile(null)}
                              className="text-slate-500 hover:text-red-600 ml-0.5"
                              title="Remover anexo"
                            >
                              ✕
                            </button>
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            setShowReplyBox(false);
                            setReplyFile(null);
                          }}
                          className="px-3 py-1.5 rounded-lg border border-slate-300 text-slate-600 font-semibold hover:bg-slate-50"
                        >
                          Cancelar
                        </button>
                        <button
                          type="submit"
                          disabled={sendingReply}
                          className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-otto-purple hover:bg-otto-purpleDark disabled:opacity-60 text-white font-bold transition"
                        >
                          <Send className="w-3.5 h-3.5" />
                          {sendingReply ? 'Enviando...' : 'Enviar Resposta'}
                        </button>
                      </div>
                    </div>
                  </form>
                )}
              </div>
            )}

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
          </div>
        </div>
      )}
    </div>
  );
};
