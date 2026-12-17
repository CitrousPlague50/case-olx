import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, Bot, KeyRound, Lock, Mail, ShieldCheck, UserCheck } from 'lucide-react';
import { apiFetch, AuthUser, saveAuthSession } from '../lib/api';

interface LoginPageProps {
  onLoginSuccess: (user: AuthUser) => void;
}

interface DemoProfileItem {
  email: string;
  nome: string;
  role: string;
  department: string;
  badge_label: string;
}

export const LoginPage: React.FC<LoginPageProps> = ({ onLoginSuccess }) => {
  const navigate = useNavigate();
  const [email, setEmail] = useState('gabrielfregolente@olx.com');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [demoProfiles, setDemoProfiles] = useState<DemoProfileItem[]>([]);

  useEffect(() => {
    apiFetch<{ profiles: DemoProfileItem[] }>('/api/auth/demo-profiles')
      .then((res) => setDemoProfiles(res.profiles || []))
      .catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      saveAuthSession(res.access_token, res.user);
      onLoginSuccess(res.user);
      if (res.user.role === 'requester') {
        navigate('/chat');
      } else {
        navigate('/admin');
      }
    } catch (err: any) {
      setError(err.message || 'Falha na autenticação.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-96px)] flex items-center justify-center px-4 py-10 bg-gradient-to-b from-otto-purpleLight/40 to-slate-50">
      <div className="max-w-4xl w-full grid md:grid-cols-12 bg-white rounded-3xl shadow-xl border border-slate-200 overflow-hidden">
        {/* Left Brand & RBAC Info */}
        <div className="md:col-span-5 bg-otto-purple text-white p-8 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 text-xs font-bold">
              <Lock className="w-3.5 h-3.5 text-otto-green" />
              Área Restrita · Financeiro & Perfis
            </div>
            <h1 className="text-2xl font-extrabold leading-snug">
              Controle Operacional e Governança OTTO AI
            </h1>
            <p className="text-xs text-purple-100 leading-relaxed">
              Autenticação protegida por hash <code>bcrypt</code> e RBAC validado no servidor em todas as rotas sensíveis.
            </p>

            <div className="space-y-2.5 pt-3 text-xs">
              <div className="p-3 rounded-xl bg-white/10 border border-white/15">
                <div className="font-bold text-otto-green">Finance Admin</div>
                <p className="text-purple-100 mt-0.5">
                  Dashboard completo, fila, aprovação, gestão de acessos, auditoria e exportações.
                </p>
              </div>
              <div className="p-3 rounded-xl bg-white/10 border border-white/15">
                <div className="font-bold text-white">Finance Analyst</div>
                <p className="text-purple-100 mt-0.5">
                  Fila de solicitações, aprovação de elegíveis, consulta sanitizada e indicadores.
                </p>
              </div>
              <div className="p-3 rounded-xl bg-white/10 border border-white/15">
                <div className="font-bold text-amber-200">Requester</div>
                <p className="text-purple-100 mt-0.5">
                  Acesso restrito ao próprio chat e histórico, com isolamento departamental.
                </p>
              </div>
            </div>
          </div>

          <div className="pt-6 text-[11px] text-purple-200 border-t border-white/15 mt-6">
            Gabriel Fregolente · Trainee
          </div>
        </div>

        {/* Right Login Form */}
        <div className="md:col-span-7 p-8 sm:p-10">
          <div className="flex items-center gap-2.5 mb-6">
            <div className="w-10 h-10 rounded-xl bg-otto-purpleLight text-otto-purple flex items-center justify-center">
              <Bot className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-extrabold text-slate-900">Entrar na Plataforma OTTO AI</h2>
              <p className="text-xs text-slate-500">Informe suas credenciais de acesso corporativo</p>
            </div>
          </div>

          {error && (
            <div className="mb-5 p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">E-mail corporativo</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-otto-purple focus:border-otto-purple"
                  placeholder="seu.email@exemplo.com"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">Senha</label>
              <div className="relative">
                <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-otto-purple focus:border-otto-purple"
                  placeholder="Digite sua senha de acesso"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl bg-otto-purple hover:bg-otto-purpleDark disabled:opacity-60 text-white font-bold text-sm shadow-md shadow-otto-purple/20 transition"
            >
              {loading ? 'Validando credenciais...' : 'Acessar Plataforma OTTO AI'}
            </button>
          </form>

          {demoProfiles.length > 0 && (
            <div className="mt-6 pt-5 border-t border-slate-200">
              <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mb-2.5">
                <UserCheck className="w-4 h-4 text-otto-purple" />
                Seleção rápida de perfil de acesso:
              </div>
              <div className="grid sm:grid-cols-2 gap-2">
                {demoProfiles.map((p) => (
                  <button
                    key={p.email}
                    type="button"
                    onClick={() => setEmail(p.email)}
                    className={`text-left p-2.5 rounded-xl border text-xs transition ${
                      email === p.email
                        ? 'border-otto-purple bg-otto-purpleLight/50'
                        : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <div className="font-bold text-slate-900 truncate">{p.nome}</div>
                    <div className="text-[11px] text-slate-500 truncate">{p.email}</div>
                    <div className="mt-1 inline-block text-[10px] font-semibold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">
                      {p.role} · {p.department}
                    </div>
                  </button>
                ))}
              </div>
              <p className="text-[11px] text-slate-500 mt-3 flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                Controle de permissões (RBAC) validado no servidor para cada área e perfil.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
