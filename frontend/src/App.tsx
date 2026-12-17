import React, { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { Construction, Hash, MessageSquare, X } from 'lucide-react';
import { Navbar } from './components/Navbar';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { ChatPage } from './pages/ChatPage';
import { AdminWorkspace } from './pages/AdminWorkspace';
import { apiFetch, AuthUser, getStoredUser } from './lib/api';

function SlackDevelopmentModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const navigate = useNavigate();
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-3xl max-w-lg w-full p-7 shadow-2xl border border-slate-200 space-y-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3.5">
            <div className="w-12 h-12 rounded-2xl bg-amber-100 text-amber-700 flex items-center justify-center shrink-0">
              <Construction className="w-6 h-6" />
            </div>
            <div>
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-50 text-amber-800 border border-amber-200 mb-1">
                Em Desenvolvimento
              </span>
              <h3 className="text-lg font-extrabold text-slate-900">
                Integração com o Slack em Desenvolvimento
              </h3>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-700 p-1 rounded-lg"
            aria-label="Fechar aviso"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <p className="text-sm text-slate-600 leading-relaxed">
          A conexão direta do <strong>OTTO AI</strong> com o Slack (canal <code>#otto-ai</code>) está atualmente{' '}
          <strong>em desenvolvimento</strong> e prevista para a próxima etapa de implantação corporativa.
        </p>

        <div className="bg-otto-purpleLight/50 rounded-2xl p-4 border border-otto-purple/20 text-xs text-slate-700 flex items-start gap-2.5">
          <Hash className="w-4 h-4 text-otto-purple shrink-0 mt-0.5" />
          <span>
            Enquanto finalizamos o conector do Slack, todo o atendimento inteligente e o download imediato de
            comprovantes já estão 100% disponíveis aqui pelo <strong>Chat Web do OTTO</strong>.
          </span>
        </div>

        <div className="flex flex-wrap justify-end gap-2.5 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2.5 rounded-xl border border-slate-300 text-slate-700 text-xs font-bold hover:bg-slate-50 transition"
          >
            Entendi
          </button>
          <button
            type="button"
            onClick={() => {
              onClose();
              navigate('/chat');
            }}
            className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-otto-purple hover:bg-otto-purpleDark text-white text-xs font-bold shadow-sm transition"
          >
            <MessageSquare className="w-4 h-4" />
            Ir para o Chat do OTTO
          </button>
        </div>
      </div>
    </div>
  );
}

export function App() {
  const [user, setUser] = useState<AuthUser | null>(() => getStoredUser());
  const [health, setHealth] = useState<any>(null);
  const [slackModalOpen, setSlackModalOpen] = useState(false);

  useEffect(() => {
    apiFetch('/api/health')
      .then((h) => setHealth(h))
      .catch(() => {});
    if (user) {
      apiFetch<AuthUser>('/api/auth/me')
        .then((u) => setUser(u))
        .catch(() => setUser(null));
    }
  }, []);

  const handleOpenSlack = () => {
    if (health?.slack?.enabled && health?.slack?.channel_url) {
      window.open(health.slack.channel_url, '_blank', 'noopener,noreferrer');
    } else {
      setSlackModalOpen(true);
    }
  };

  return (
    <BrowserRouter>
      <div className="min-h-screen flex flex-col bg-slate-50">
        <Navbar user={user} onLogout={() => setUser(null)} onOpenSlack={handleOpenSlack} />

        <SlackDevelopmentModal open={slackModalOpen} onClose={() => setSlackModalOpen(false)} />

        <Routes>
          <Route path="/" element={<LandingPage health={health} onOpenSlack={handleOpenSlack} />} />
          <Route path="/login" element={<LoginPage onLoginSuccess={(u) => setUser(u)} />} />
          <Route path="/chat" element={<ChatPage user={user} />} />
          <Route path="/admin/*" element={<AdminWorkspace user={user} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}

export default App;
