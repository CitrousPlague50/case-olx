export interface AuthUser {
  id: number;
  email: string;
  nome: string;
  role: 'finance_admin' | 'finance_analyst' | 'requester';
  department: string;
  badge_label: string;
  is_demo_account: boolean;
}

const TOKEN_KEY = 'otto_ai_token';
const USER_KEY = 'otto_ai_user';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthUser | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export function saveAuthSession(token: string, user: AuthUser): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> || {}),
  };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(path, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errMsg = `Erro HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (data?.detail) {
        errMsg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore json parse failure
    }
    if (response.status === 401 && path !== '/api/auth/login') {
      clearAuthSession();
    }
    throw new Error(errMsg);
  }

  return response.json() as Promise<T>;
}

export async function apiDownloadBlob(path: string, filename: string): Promise<void> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  const response = await fetch(path, { headers });
  if (!response.ok) {
    let errMsg = `Falha no download (${response.status})`;
    try {
      const d = await response.json();
      if (d?.detail) errMsg = d.detail;
    } catch {
      // ignore
    }
    throw new Error(errMsg);
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export function formatCurrencyBRL(value?: number | null): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(value);
}

function humanizeFallback(raw: string): string {
  return raw
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

const DECISION_LABELS: Record<string, string> = {
  enviar: 'Enviar',
  pedir_informacao: 'Pedir Informação',
  escalar: 'Escalar',
  conversa: 'Atendimento',
  aprovado: 'Aprovado',
  rejeitado: 'Rejeitado',
  escalado: 'Escalado',
};

export function formatDecisionLabel(value?: string | null): string {
  if (!value) return '—';
  const key = value.trim().toLowerCase();
  return DECISION_LABELS[key] || humanizeFallback(value);
}

const STATUS_LABELS: Record<string, string> = {
  concluido: 'Comprovante Enviado',
  aguardando_informacao: 'Informação Solicitada',
  aguardando_aprovacao: 'Aguardando Aprovação',
  escalado: 'Escalado ao Financeiro',
  respondido_financeiro: 'Respondido pelo Financeiro',
  aprovado: 'Aprovado',
  rejeitado: 'Rejeitado',
  orientacao_ia: 'Atendimento Concluído',
  autenticado: 'Autenticado',
  negado: 'Acesso Negado',
  autorizado: 'Autorizado',
  autorizado_acesso_total: 'Acesso Total Autorizado',
  bloqueado_ou_pendente: 'Bloqueado ou Pendente',
  bloqueado_politica: 'Bloqueado pela Política',
  escopo_autenticado: 'Escopo Autenticado',
  credenciais_invalidas: 'Credenciais Inválidas',
  autenticado_finance_admin: 'Autenticado (Admin)',
  autenticado_finance_analyst: 'Autenticado (Analista)',
  autenticado_requester: 'Autenticado (Solicitante)',
  revisado_humano: 'Revisado pelo Financeiro',
  tratativa_financeiro: 'Respondido pelo Financeiro',
};

export function formatStatusLabel(value?: string | null): string {
  if (!value) return '—';
  const key = value.trim().toLowerCase();
  return STATUS_LABELS[key] || humanizeFallback(value);
}

const CHANNEL_LABELS: Record<string, string> = {
  csv: 'Planilha',
  slack: 'Slack',
  email: 'E-mail',
  email_live: 'E-mail',
  email_rfc822: 'E-mail',
  web_chat: 'Chat Web',
  web_login: 'Login Web',
  web_admin: 'Painel Financeiro',
  lote_historico: 'Processamento em Lote',
};

export function formatChannelLabel(value?: string | null): string {
  if (!value) return '—';
  const key = value.trim().toLowerCase();
  return CHANNEL_LABELS[key] || humanizeFallback(value);
}

const ROLE_LABELS: Record<string, string> = {
  finance_admin: 'Administrador Financeiro',
  finance_analyst: 'Analista Financeiro',
  requester: 'Solicitante',
};

export function formatRoleLabel(value?: string | null): string {
  if (!value) return '—';
  const key = value.trim().toLowerCase();
  return ROLE_LABELS[key] || humanizeFallback(value);
}

const EVENT_TYPE_LABELS: Record<string, string> = {
  decisao_motor_lote: 'Análise Automática do Pedido',
  chat_solicitacao_avaliada: 'Solicitação Avaliada no Chat',
  chat_conversa_orientacao: 'Atendimento no Chat',
  chat_consulta_irrestrita_trainee: 'Consulta Global (Acesso Total)',
  login_sucesso: 'Acesso Autenticado',
  login_falhou: 'Tentativa de Acesso Inválida',
  aprovacao_humana_registrada: 'Revisão Humana Registrada',
  resposta_humana_escalonamento: 'Retorno do Financeiro ao Solicitante',
  tentativa_aprovacao_bloqueada_por_politica: 'Liberação Bloqueada por Política',
  exportacao_relatorio: 'Exportação de Relatório',
  feedback_registrado: 'Feedback Registrado',
  email_recebido: 'E-mail Recebido',
  slack_mencao_processada: 'Menção no Slack Processada',
  politica_atualizada: 'Política Operacional Atualizada',
  usuario_criado: 'Usuário Cadastrado',
};

export function formatEventTypeLabel(value?: string | null): string {
  if (!value) return '—';
  const key = value.trim().toLowerCase();
  return EVENT_TYPE_LABELS[key] || humanizeFallback(value);
}

const SEVERITY_LABELS: Record<string, string> = {
  critica: 'Crítica',
  alta: 'Alta',
  media: 'Média',
  baixa: 'Baixa',
};

export function formatSeverityLabel(value?: string | null): string {
  if (!value) return '—';
  const key = value.trim().toLowerCase();
  return SEVERITY_LABELS[key] || humanizeFallback(value);
}
