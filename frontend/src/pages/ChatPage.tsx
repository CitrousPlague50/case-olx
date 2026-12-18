import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Download,
  FileText,
  HelpCircle,
  History,
  Plus,
  Send,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react';
import { apiDownloadBlob, apiFetch, AuthUser, formatCurrencyBRL, formatStatusLabel } from '../lib/api';
import { USER_SUGGESTIONS_BY_EMAIL, UserPromptSuggestion } from '../data/userSuggestions';

interface ChatPageProps {
  user: AuthUser | null;
}

interface ReceiptSampleItem {
  protocolo: string;
  fornecedor_canonico: string;
  data_pagamento: string;
  data_formatada: string;
  valor: number;
  valor_formatado: string;
  forma_pagamento: string;
  centro_custo?: string | null;
  via: number;
  conta_mascarada: string;
  arquivo_origem: string;
  download_token?: string | null;
}

interface TurnItem {
  id_pedido: string;
  conversation_id: string;
  protocolo_atendimento: string;
  requester_name: string;
  requester_email: string;
  requester_area: string;
  user_message: string;
  assistant_message: string;
  acao: 'enviar' | 'pedir_informacao' | 'escalar' | 'conversa';
  status_operacional: string;
  justificativa: string;
  dados_extraidos: Record<string, any>;
  regras_acionadas: string[];
  autorizacao_valida: boolean;
  requer_aprovacao_humana: boolean;
  fornecedor_identificado?: string | null;
  protocolo_pagamento?: string | null;
  arquivo_origem?: string | null;
  registro_pagamento?: Record<string, any> | null;
  download_token?: string | null;
  registros_pagamento_lista?: ReceiptSampleItem[] | null;
  resumo_analitico?: {
    total_encontrados: number;
    soma_total_formatada?: string;
    media_por_comprovante_formatada?: string;
    media_volume_mensal_formatada?: string;
    por_mes?: {
      mes: string;
      mes_nome: string;
      quantidade: number;
      soma_formatada: string;
      media_formatada: string;
    }[];
    csv_export_token?: string | null;
  } | null;
  processing_ms: number;
  timestamp: string;
}

interface ConversationSession {
  id: string;
  title: string;
  createdAt: string;
  turns: TurnItem[];
}

function renderFormattedMessage(text: string): React.ReactNode {
  const normalizedBullets = text.replace(/^[*-]\s+/gm, '• ');
  const parts = normalizedBullets.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export const ChatPage: React.FC<ChatPageProps> = ({ user }) => {
  const [requesters, setRequesters] = useState<{ nome: string; email: string; area: string }[]>([]);
  const [selectedRequesterEmail, setSelectedRequesterEmail] = useState<string>(
    user?.email || 'gabrielfregolente@olx.com'
  );
  const [sessions, setSessions] = useState<ConversationSession[]>(() => [
    {
      id: `conv-${Date.now()}`,
      title: 'Atendimento #1',
      createdAt: new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }),
      turns: [],
    },
  ]);
  const [activeSessionId, setActiveSessionId] = useState<string>(sessions[0].id);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeSideTab, setActiveSideTab] = useState<'conversas' | 'andamento'>('conversas');
  const [myRequests, setMyRequests] = useState<any[]>([]);
  const endRef = useRef<HTMLDivElement>(null);

  const activeSession = sessions.find((s) => s.id === activeSessionId) || sessions[0];
  const isLockedRequester = user?.role === 'requester';
  const activeEmailLower = (isLockedRequester ? user!.email : selectedRequesterEmail).trim().toLowerCase();
  const isTraineeFullAccess = activeEmailLower === 'gabrielfregolente@olx.com';
  const currentSuggestions: UserPromptSuggestion[] = isTraineeFullAccess
    ? []
    : USER_SUGGESTIONS_BY_EMAIL[activeEmailLower] || [];
  const askSuggestion = currentSuggestions.find((s) => s.type === 'pedir_informacao');
  const activeRequesterObj = requesters.find((r) => r.email.toLowerCase() === activeEmailLower);

  useEffect(() => {
    if (user?.email && user.role === 'requester') {
      setSelectedRequesterEmail(user.email);
    }
    apiFetch<{ requesters: { nome: string; email: string; area: string }[] }>('/api/auth/demo-profiles')
      .then((res) => {
        if (res.requesters?.length) setRequesters(res.requesters);
      })
      .catch(() => {});
  }, [user]);

  const refreshMyRequests = () => {
    const q = !isLockedRequester ? `?demo_requester_email=${encodeURIComponent(selectedRequesterEmail)}` : '';
    apiFetch<{ items: any[] }>(`/api/chat/my-requests${q}`)
      .then((res) => setMyRequests(res.items || []))
      .catch(() => {});
  };

  useEffect(() => {
    if (activeSideTab === 'andamento') {
      refreshMyRequests();
    }
  }, [activeSideTab, selectedRequesterEmail]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeSession.turns.length, sending]);

  const startNewSession = () => {
    const newId = `conv-${Date.now()}`;
    const nextNum = sessions.length + 1;
    setSessions((prev) => [
      {
        id: newId,
        title: `Atendimento #${nextNum}`,
        createdAt: new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }),
        turns: [],
      },
      ...prev,
    ]);
    setActiveSessionId(newId);
    setError(null);
  };

  const handleSend = async (customText?: string, overrideEmail?: string) => {
    const textToSend = (customText ?? input).trim();
    if (!textToSend || sending) return;

    const reqEmail = isLockedRequester ? user!.email : (overrideEmail || selectedRequesterEmail);
    if (!isLockedRequester && overrideEmail) {
      setSelectedRequesterEmail(overrideEmail);
    }

    setSending(true);
    setError(null);
    if (!customText) setInput('');

    try {
      const turn = await apiFetch<TurnItem>('/api/chat/message', {
        method: 'POST',
        body: JSON.stringify({
          message: textToSend,
          conversation_id: activeSession.id,
          demo_requester_email: reqEmail,
        }),
      });

      setSessions((prev) =>
        prev.map((s) =>
          s.id === activeSession.id
            ? {
                ...s,
                title: s.turns.length === 0 ? (turn.fornecedor_identificado || textToSend.slice(0, 28)) : s.title,
                turns: [...s.turns, turn],
              }
            : s
        )
      );
      if (activeSideTab === 'andamento') refreshMyRequests();
    } catch (err: any) {
      setError(err.message || 'Erro ao processar sua mensagem.');
    } finally {
      setSending(false);
    }
  };

  const renderDecisionBadge = (acao: string) => {
    if (acao === 'conversa') {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
          <Sparkles className="w-3.5 h-3.5" /> ATENDIMENTO OTTO
        </span>
      );
    }
    if (acao === 'enviar') {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
          <CheckCircle2 className="w-3.5 h-3.5" /> COMPROVANTE DISPONÍVEL
        </span>
      );
    }
    if (acao === 'pedir_informacao') {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200">
          <HelpCircle className="w-3.5 h-3.5" /> DADOS COMPLEMENTARES
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold bg-purple-50 text-otto-purple border border-purple-200">
        <AlertTriangle className="w-3.5 h-3.5" /> ENCAMINHADO AO FINANCEIRO
      </span>
    );
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <div className="grid lg:grid-cols-12 gap-5 min-h-[calc(100vh-120px)]">
        {/* Left Sidebar: Conversations & My Requests */}
        <aside className="lg:col-span-3 bg-white rounded-2xl border border-slate-200 shadow-xs flex flex-col overflow-hidden">
          <div className="p-4 border-b border-slate-100 space-y-3">
            <button
              onClick={startNewSession}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-otto-purple hover:bg-otto-purpleDark text-white text-xs font-bold shadow-xs transition"
            >
              <Plus className="w-4 h-4" />
              Nova Solicitação
            </button>

            <div className="grid grid-cols-2 bg-slate-100 p-1 rounded-xl text-xs font-semibold">
              <button
                onClick={() => setActiveSideTab('conversas')}
                className={`py-1.5 rounded-lg transition ${
                  activeSideTab === 'conversas' ? 'bg-white text-otto-purple shadow-2xs' : 'text-slate-600'
                }`}
              >
                Conversas ({sessions.length})
              </button>
              <button
                onClick={() => setActiveSideTab('andamento')}
                className={`py-1.5 rounded-lg transition flex items-center justify-center gap-1 ${
                  activeSideTab === 'andamento' ? 'bg-white text-otto-purple shadow-2xs' : 'text-slate-600'
                }`}
              >
                <History className="w-3.5 h-3.5" />
                Meus Pedidos
              </button>
            </div>
          </div>

          {/* Requester Selector */}
          <div className="px-4 py-3 bg-slate-50 border-b border-slate-200/80">
            <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1">
              Solicitante
            </label>
            {isLockedRequester ? (
              <div className="text-xs font-bold text-slate-800">
                {user?.nome} · <span className="text-otto-purple">{user?.department}</span>
              </div>
            ) : (
              <select
                value={selectedRequesterEmail}
                onChange={(e) => {
                  const nextEmail = e.target.value;
                  setSelectedRequesterEmail(nextEmail);
                  if (activeSession.turns.length > 0) {
                    const newId = `conv-${Date.now()}`;
                    const nextNum = sessions.length + 1;
                    setSessions((prev) => [
                      {
                        id: newId,
                        title: `Atendimento #${nextNum}`,
                        createdAt: new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }),
                        turns: [],
                      },
                      ...prev,
                    ]);
                    setActiveSessionId(newId);
                    setError(null);
                  }
                }}
                className="w-full text-xs rounded-lg border border-slate-300 bg-white px-2.5 py-2 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-otto-purple"
              >
                {user && !requesters.some((r) => r.email.toLowerCase() === user.email.toLowerCase()) && (
                  <option value={user.email}>
                    {user.nome} — {user.department}
                  </option>
                )}
                {requesters.map((r) => (
                  <option key={r.email} value={r.email}>
                    {r.nome} — {r.area}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-3 space-y-2 max-h-[520px]">
            {activeSideTab === 'conversas' ? (
              sessions.map((s) => (
                <button
                  key={s.id}
                  onClick={() => setActiveSessionId(s.id)}
                  className={`w-full text-left p-3 rounded-xl border text-xs transition ${
                    s.id === activeSession.id
                      ? 'border-otto-purple bg-otto-purpleLight/50 text-slate-900'
                      : 'border-slate-200/80 hover:bg-slate-50 text-slate-600'
                  }`}
                >
                  <div className="font-bold truncate">{s.title}</div>
                  <div className="flex items-center justify-between text-[11px] text-slate-400 mt-1">
                    <span>{s.turns.length} mensagem(ns)</span>
                    <span>{s.createdAt}</span>
                  </div>
                </button>
              ))
            ) : myRequests.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-8">
                Nenhuma solicitação registrada para este solicitante ainda.
              </p>
            ) : (
              myRequests.map((item) => (
                <div key={item.id_pedido} className="p-3 rounded-xl border border-slate-200 bg-slate-50/60 text-xs space-y-1">
                  <div className="flex items-center justify-between font-bold text-slate-800">
                    <span>{item.protocolo_atendimento}</span>
                    <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-white border border-slate-200">
                      {formatStatusLabel(item.status_operacional)}
                    </span>
                  </div>
                  <div className="text-slate-600 truncate">{item.fornecedor || 'Solicitação em análise'}</div>
                  <div className="text-[11px] text-slate-400 flex items-center justify-between">
                    <span>{item.data_solicitacao}</span>
                    {item.protocolo_pagamento && <span className="text-emerald-700 font-semibold">{item.protocolo_pagamento}</span>}
                  </div>
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Main Conversational Panel */}
        <main className="lg:col-span-9 bg-white rounded-2xl border border-slate-200 shadow-xs flex flex-col overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3 bg-gradient-to-r from-otto-purpleLight/40 to-white">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-otto-purple text-white flex items-center justify-center shadow-sm">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h1 className="font-extrabold text-slate-900 text-base">
                  OTTO AI · Atendimento de Comprovantes
                </h1>
                <p className="text-xs text-slate-500">
                  Assistente inteligente do Financeiro para localização e envio de comprovantes de pagamento
                </p>
              </div>
            </div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-3 py-1 rounded-full">
              <ShieldCheck className="w-3.5 h-3.5" />
              {isTraineeFullAccess ? 'Acesso Total Liberado' : 'Acesso Validado por Área'}
            </div>
          </div>

          {/* Messages Stream */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6 max-h-[600px]">
            {activeSession.turns.length === 0 && (
              <div className="space-y-5 py-4">
                <div className="bg-slate-50 rounded-2xl p-5 border border-slate-200">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900 mb-1.5">
                    <Sparkles className="w-4 h-4 text-otto-purple" />
                    Como posso ajudar hoje?
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    {isTraineeFullAccess ? (
                      <>
                        Perfil <strong>Gabriel Fregolente (Trainee)</strong> com acesso global irrestrito ativo. Você pode
                        solicitar comprovantes individuais, lotes completos por mês/fornecedor ou comparativos e médias entre
                        períodos.
                      </>
                    ) : (
                      <>
                        Informe o <strong>fornecedor</strong> junto com a <strong>data</strong> ou o <strong>valor</strong> (ou
                        o número de protocolo) do pagamento realizado. Eu localizo o registro correspondente da área{' '}
                        <strong>{activeRequesterObj?.area || 'do solicitante'}</strong> e disponibilizo o comprovante na hora.
                      </>
                    )}
                  </p>
                </div>

                {currentSuggestions.length > 0 && (
                  <div>
                    <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2.5">
                      Sugestões personalizadas para {activeRequesterObj?.nome || 'este solicitante'} ({activeRequesterObj?.area}):
                    </p>
                    <div className="grid gap-3">
                      {currentSuggestions.map((sp, i) => {
                        const badgeClass =
                          sp.type === 'enviar'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : sp.type === 'pedir_informacao'
                            ? 'bg-amber-50 text-amber-800 border-amber-200'
                            : 'bg-purple-50 text-otto-purple border-purple-200';
                        return (
                          <button
                            key={i}
                            type="button"
                            onClick={() => handleSend(sp.text)}
                            className="text-left p-4 rounded-xl border border-slate-200 hover:border-otto-purple hover:bg-otto-purpleLight/30 transition group space-y-1.5"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="text-xs font-bold text-otto-purple group-hover:underline">
                                {sp.label}
                              </span>
                              <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border shrink-0 ${badgeClass}`}>
                                {sp.badge}
                              </span>
                            </div>
                            <p className="text-xs text-slate-700 leading-relaxed">{sp.text}</p>
                            {sp.followupHint && (
                              <div className="text-[11px] font-medium text-amber-800 bg-amber-50/80 border border-amber-200/70 rounded-lg px-2.5 py-1 inline-block">
                                💡 Dados que o OTTO vai pedir em seguida ({sp.followupHint}) — aparecerão prontos para clicar!
                              </div>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            )}

            {activeSession.turns.map((t) => (
              <div key={t.id_pedido} className="space-y-3">
                {/* User Message */}
                <div className="flex justify-end">
                  <div className="max-w-2xl bg-otto-purple text-white rounded-2xl rounded-tr-sm px-4 py-3 shadow-xs">
                    <div className="flex items-center gap-2 text-[11px] text-purple-200 mb-1">
                      <User className="w-3 h-3" />
                      <span>
                        {t.requester_name} ({t.requester_area})
                      </span>
                    </div>
                    <p className="text-sm leading-relaxed">{t.user_message}</p>
                  </div>
                </div>

                {/* OTTO Response */}
                <div className="flex justify-start">
                  <div className="max-w-3xl w-full bg-slate-50 border border-slate-200 rounded-2xl rounded-tl-sm p-5 space-y-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 pb-2.5">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-extrabold text-slate-900">OTTO AI</span>
                        <span className="text-[11px] font-mono bg-white border border-slate-200 px-2 py-0.5 rounded text-slate-600">
                          {t.protocolo_atendimento}
                        </span>
                      </div>
                      <div>{renderDecisionBadge(t.acao)}</div>
                    </div>

                    {/* Natural Language Reply */}
                    <div className="text-sm text-slate-800 whitespace-pre-line leading-relaxed bg-white p-4 rounded-xl border border-slate-200/80">
                      {renderFormattedMessage(t.assistant_message)}
                    </div>

                    {/* Quick Follow-up Suggestion when OTTO asks for missing Date or Value */}
                    {t.acao === 'pedir_informacao' &&
                      askSuggestion?.followupText &&
                      activeSession.turns[activeSession.turns.length - 1]?.id_pedido === t.id_pedido && (
                        <div className="p-3.5 rounded-xl bg-amber-50/80 border border-amber-200 space-y-2">
                          <div className="text-[11px] font-bold text-amber-900 flex items-center gap-1.5">
                            <Sparkles className="w-3.5 h-3.5 text-amber-700" />
                            Sugestão pronta para enviar os dados complementares solicitados:
                          </div>
                          <button
                            type="button"
                            disabled={sending}
                            onClick={() => handleSend(askSuggestion.followupText)}
                            className="w-full text-left px-3.5 py-2.5 rounded-lg bg-white hover:bg-amber-100/50 border border-amber-300 text-xs font-semibold text-slate-900 flex items-center justify-between gap-2 transition"
                          >
                            <span>“{askSuggestion.followupText}”</span>
                            <span className="text-[11px] font-bold text-otto-purple shrink-0">Enviar agora →</span>
                          </button>
                        </div>
                      )}

                    {/* Authorized Single Payment Card */}
                    {t.registro_pagamento && t.autorizacao_valida && t.acao === 'enviar' && !t.registros_pagamento_lista && (
                      <div className="p-3.5 rounded-xl bg-emerald-50/70 border border-emerald-200 flex flex-wrap items-center justify-between gap-3">
                        <div className="text-xs space-y-0.5">
                          <div className="font-bold text-emerald-900 flex items-center gap-1.5">
                            <FileText className="w-4 h-4 text-emerald-700" />
                            Comprovante {t.protocolo_pagamento} ({t.registro_pagamento.via}ª via)
                          </div>
                          <div className="text-emerald-800">
                            {t.registro_pagamento.fornecedor_canonico || t.fornecedor_identificado} ·{' '}
                            {formatCurrencyBRL(t.registro_pagamento.valor)} · {t.registro_pagamento.conta_mascarada}
                          </div>
                        </div>
                        {(user || t.download_token) && (
                          <button
                            type="button"
                            onClick={() => {
                              const dlQuery = t.download_token ? `&dl_token=${encodeURIComponent(t.download_token)}` : '';
                              apiDownloadBlob(
                                `/api/receipts/${encodeURIComponent(t.protocolo_pagamento || '')}/demo-sheet?format=pdf${dlQuery}`,
                                `comprovante_${t.protocolo_pagamento}.pdf`
                              ).catch((e) => setError(e.message));
                            }}
                            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold transition"
                          >
                            <Download className="w-3.5 h-3.5" />
                            Baixar Comprovante (PDF)
                          </button>
                        )}
                      </div>
                    )}

                    {/* Multi-Receipt & Executive Analytics Card (Trainee Full Access) */}
                    {t.resumo_analitico && t.resumo_analitico.total_encontrados > 1 && (
                      <div className="rounded-2xl border border-emerald-200 bg-white overflow-hidden shadow-2xs">
                        {/* Analytics Summary Header */}
                        <div className="p-3.5 bg-emerald-50/80 border-b border-emerald-200 flex flex-wrap items-center justify-between gap-3">
                          <div className="flex flex-wrap items-center gap-4 text-xs">
                            <div>
                              <span className="text-[10px] uppercase font-bold text-emerald-800 block">Comprovantes</span>
                              <strong className="text-sm text-emerald-950">
                                {t.resumo_analitico.total_encontrados.toLocaleString('pt-BR')}
                              </strong>
                            </div>
                            <div>
                              <span className="text-[10px] uppercase font-bold text-emerald-800 block">Soma Total</span>
                              <strong className="text-sm text-emerald-950">{t.resumo_analitico.soma_total_formatada}</strong>
                            </div>
                            <div>
                              <span className="text-[10px] uppercase font-bold text-emerald-800 block">Ticket Médio</span>
                              <strong className="text-sm text-otto-purple">{t.resumo_analitico.media_por_comprovante_formatada}</strong>
                            </div>
                          </div>

                          {t.resumo_analitico.csv_export_token && (
                            <button
                              type="button"
                              onClick={() =>
                                apiDownloadBlob(
                                  `/api/receipts/export-filtered-csv?token=${encodeURIComponent(
                                    t.resumo_analitico!.csv_export_token!
                                  )}`,
                                  `comprovantes_exportados_otto.csv`
                                ).catch((e) => setError(e.message))
                              }
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-otto-purple hover:bg-otto-purpleDark text-white text-xs font-bold transition"
                            >
                              <Download className="w-3.5 h-3.5" />
                              Exportar Lista Completa (CSV)
                            </button>
                          )}
                        </div>

                        {/* Monthly Comparison Breakdown (when > 1 month compared) */}
                        {t.resumo_analitico.por_mes && t.resumo_analitico.por_mes.length > 1 && (
                          <div className="p-3 bg-slate-50 border-b border-slate-200 grid sm:grid-cols-2 md:grid-cols-3 gap-2 text-xs">
                            {t.resumo_analitico.por_mes.map((m) => (
                              <div key={m.mes} className="p-2.5 rounded-xl bg-white border border-slate-200">
                                <div className="font-bold text-otto-purple">{m.mes_nome}</div>
                                <div className="text-[11px] text-slate-600 mt-0.5">
                                  {m.quantidade.toLocaleString('pt-BR')} reg. · Total: <strong>{m.soma_formatada}</strong>
                                </div>
                                <div className="text-[11px] text-emerald-700 font-semibold">
                                  Média: {m.media_formatada}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}

                        {/* Individual Receipts List with instant PDF Download */}
                        {t.registros_pagamento_lista && t.registros_pagamento_lista.length > 0 && (
                          <div className="divide-y divide-slate-100 max-h-64 overflow-y-auto">
                            {t.registros_pagamento_lista.map((rec) => (
                              <div
                                key={rec.protocolo}
                                className="px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs hover:bg-slate-50"
                              >
                                <div className="min-w-0">
                                  <div className="font-bold text-slate-900 truncate">
                                    <span className="font-mono text-otto-purple">{rec.protocolo}</span> ·{' '}
                                    {rec.fornecedor_canonico}
                                  </div>
                                  <div className="text-[11px] text-slate-500">
                                    {rec.data_formatada} · <strong>{rec.valor_formatado}</strong> · {rec.forma_pagamento} ·{' '}
                                    {rec.centro_custo || '—'} · {rec.conta_mascarada}
                                  </div>
                                </div>
                                <button
                                  type="button"
                                  onClick={() => {
                                    const dlQ = rec.download_token
                                      ? `&dl_token=${encodeURIComponent(rec.download_token)}`
                                      : '';
                                    apiDownloadBlob(
                                      `/api/receipts/${encodeURIComponent(rec.protocolo)}/demo-sheet?format=pdf${dlQ}`,
                                      `comprovante_${rec.protocolo}.pdf`
                                    ).catch((e) => setError(e.message));
                                  }}
                                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-[11px] font-bold shrink-0 transition"
                                >
                                  <Download className="w-3 h-3" /> PDF
                                </button>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}

            {sending && (
              <div className="text-xs text-slate-500 flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-otto-purple animate-ping" />
                OTTO AI está verificando sua solicitação...
              </div>
            )}
            <div ref={endRef} />
          </div>

          {error && (
            <div className="mx-6 mb-3 px-4 py-2.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
              {error}
            </div>
          )}

          {/* Compact Quick Scenarios Bar when conversation already started (non-Trainee users) */}
          {activeSession.turns.length > 0 && currentSuggestions.length > 0 && (
            <div className="px-4 py-2.5 border-t border-slate-200/80 bg-white flex flex-wrap items-center gap-2 text-[11px]">
              <span className="font-bold text-slate-400 uppercase text-[10px] mr-1">Testar neste perfil:</span>
              {currentSuggestions.map((sp, idx) => (
                <button
                  key={idx}
                  type="button"
                  disabled={sending}
                  onClick={() => handleSend(sp.text)}
                  className={`px-2.5 py-1 rounded-full font-semibold border transition disabled:opacity-50 ${
                    sp.type === 'enviar'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                      : sp.type === 'pedir_informacao'
                      ? 'bg-amber-50 text-amber-800 border-amber-200 hover:bg-amber-100'
                      : 'bg-purple-50 text-otto-purple border-purple-200 hover:bg-purple-100'
                  }`}
                >
                  {sp.badge}
                </button>
              ))}
            </div>
          )}

          {/* Input Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-4 border-t border-slate-200 bg-slate-50 flex items-center gap-2.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Digite sua mensagem ou solicite um comprovante (fornecedor, data ou valor)..."
              className="flex-1 px-4 py-3 rounded-xl border border-slate-300 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-otto-purple"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-otto-purple hover:bg-otto-purpleDark disabled:opacity-50 text-white font-bold text-sm shadow-sm transition"
            >
              <Send className="w-4 h-4" />
              Enviar
            </button>
          </form>
        </main>
      </div>
    </div>
  );
};
