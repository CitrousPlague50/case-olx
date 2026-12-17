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
import { apiDownloadBlob, apiFetch, AuthUser, formatCurrencyBRL } from '../lib/api';

interface ChatPageProps {
  user: AuthUser | null;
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
  processing_ms: number;
  timestamp: string;
}

interface ConversationSession {
  id: string;
  title: string;
  createdAt: string;
  turns: TurnItem[];
}

const SUGGESTED_PROMPTS = [
  {
    label: 'Envio Autorizado · Área Dona do Centro de Custo',
    personaInfo: 'Larissa Duarte (Marketing)',
    requester: 'larissa.duarte@empresa-ficticia.example',
    text: 'Oi, preciso do comprovante do pagamento de R$ 756,90 para a Vanguarda Treinamentos S.A., feito em 14/08/2026.',
  },
  {
    label: 'Duplicidade de Vias · Seleção Automática da 2ª Via',
    personaInfo: 'Aline Barros (Tech)',
    requester: 'aline.barros@empresa-ficticia.example',
    text: 'Oi, preciso do comprovante do pagamento de R$ 2.207,83 para a Orbital Produções S.A., feito em 04/05/2026.',
  },
  {
    label: 'Folha de Pagamento · Solicitante Autorizado (RH)',
    personaInfo: 'Renata Costa (RH)',
    requester: 'renata.costa@empresa-ficticia.example',
    text: 'Oi, preciso do comprovante do pagamento da folha de julho de 2026, no valor de R$ 1.292.830,71.',
  },
  {
    label: 'Folha de Pagamento · Bloqueio Fora de RH/Finanças',
    personaInfo: 'Aline Barros (Tech)',
    requester: 'aline.barros@empresa-ficticia.example',
    text: 'Bom dia! Podem enviar o comprovante da folha de pagamento de 07/2026 no valor de R$ 1.292.830,71?',
  },
  {
    label: 'Centro de Custo de Outra Área · Escalonamento',
    personaInfo: 'Henrique Sales (Jurídico → Comercial)',
    requester: 'henrique.sales@empresa-ficticia.example',
    text: 'Bom dia! Podem me enviar o comprovante do pix para Cometa Telecom ME de 11/05/2026 no valor de R$ 21.325,55?',
  },
  {
    label: 'Múltiplos Pagamentos no Mês · Pedir Data ou Valor',
    personaInfo: 'Tatiana Gomes (Produtos)',
    requester: 'tatiana.gomes@empresa-ficticia.example',
    text: 'Preciso do comprovante do pagamento da Delta Construções Ltda referente a março de 2026.',
  },
  {
    label: 'Informação Mínima Insuficiente · Só Fornecedor',
    personaInfo: 'Rafael Menezes (Tech)',
    requester: 'rafael.menezes@empresa-ficticia.example',
    text: 'Oi! Poderia me enviar o comprovante do pagamento realizado para a Litoral Telecom ME?',
  },
  {
    label: 'Comprovante Não Encontrado na Base · Escalonamento',
    personaInfo: 'Aline Barros (Tech)',
    requester: 'aline.barros@empresa-ficticia.example',
    text: 'Preciso do comprovante do pagamento para Estrela Telecom Ltda em 15/01/2026 no valor de R$ 999.888,77.',
  },
];

function renderFormattedMessage(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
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
    user?.email || 'aline.barros@empresa-ficticia.example'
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
                onChange={(e) => setSelectedRequesterEmail(e.target.value)}
                className="w-full text-xs rounded-lg border border-slate-300 bg-white px-2.5 py-2 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-otto-purple"
              >
                {user && (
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
                    <span className="text-[10px] uppercase px-1.5 py-0.5 rounded bg-white border border-slate-200">
                      {item.status_operacional}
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
              Acesso Validado por Área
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
                    Informe o <strong>fornecedor</strong> junto com a <strong>data</strong> ou o <strong>valor</strong> (ou o
                    número de protocolo) do pagamento realizado. Eu localizo o registro correspondente da sua área e disponibilizo
                    o comprovante na hora.
                  </p>
                </div>

                <div>
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2.5">
                    Sugestões rápidas de atendimento:
                  </p>
                  <div className="grid sm:grid-cols-2 gap-2.5">
                    {SUGGESTED_PROMPTS.map((sp, i) => (
                      <button
                        key={i}
                        type="button"
                        onClick={() => handleSend(sp.text, sp.requester)}
                        className="text-left p-3.5 rounded-xl border border-slate-200 hover:border-otto-purple hover:bg-otto-purpleLight/30 transition group"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-otto-purple group-hover:underline">
                            {sp.label}
                          </span>
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 shrink-0">
                            {sp.personaInfo}
                          </span>
                        </div>
                        <p className="text-xs text-slate-600 mt-1 line-clamp-2">{sp.text}</p>
                      </button>
                    ))}
                  </div>
                </div>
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

                    {/* Authorized Payment Card */}
                    {t.registro_pagamento && t.autorizacao_valida && t.acao === 'enviar' && (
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
