import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Bot,
  Lock,
  LogOut,
  MessageSquare,
  Hash,
  LayoutDashboard,
} from 'lucide-react';
import { AuthUser, clearAuthSession } from '../lib/api';

interface NavbarProps {
  user: AuthUser | null;
  onLogout: () => void;
  onOpenSlack: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ user, onLogout, onOpenSlack }) => {
  const location = useLocation();
  const navigate = useNavigate();

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-slate-200 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
        <div className="flex items-center gap-6">
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-otto-purple flex items-center justify-center text-white shadow-md shadow-otto-purple/25 group-hover:bg-otto-purpleDark transition">
              <Bot className="w-5 h-5" />
            </div>
            <div className="leading-tight">
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-lg tracking-tight text-slate-900">
                  OTTO <span className="text-otto-purple">AI</span>
                </span>
              </div>
              <p className="text-[11px] text-slate-500 hidden sm:block">
                Governança & Comprovantes
              </p>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-1">
            <Link
              to="/"
              className={`px-3 py-1.5 rounded-lg text-sm font-medium transition ${
                location.pathname === '/'
                  ? 'bg-otto-purpleLight text-otto-purple'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              Visão Geral
            </Link>
            <Link
              to="/chat"
              className={`px-3 py-1.5 rounded-lg text-sm font-medium flex items-center gap-1.5 transition ${
                location.pathname === '/chat'
                  ? 'bg-otto-purpleLight text-otto-purple'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <MessageSquare className="w-4 h-4" />
              Chat do OTTO
            </Link>
            {user && (user.role === 'finance_admin' || user.role === 'finance_analyst') && (
              <Link
                to="/admin"
                className={`px-3 py-1.5 rounded-lg text-sm font-medium flex items-center gap-1.5 transition ${
                  location.pathname.startsWith('/admin')
                    ? 'bg-otto-purpleLight text-otto-purple'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                }`}
              >
                <LayoutDashboard className="w-4 h-4" />
                Painel Financeiro
              </Link>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onOpenSlack}
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold transition"
          >
            <Hash className="w-3.5 h-3.5 text-otto-purple" />
            Conversar com o OTTO no Slack
          </button>

          {user ? (
            <div className="flex items-center gap-2">
              <div className="hidden lg:flex flex-col items-end leading-tight mr-1">
                <span className="text-xs font-bold text-slate-900">{user.nome}</span>
                <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
                  {user.badge_label}
                </span>
              </div>
              {(user.role === 'finance_admin' || user.role === 'finance_analyst') &&
                !location.pathname.startsWith('/admin') && (
                  <button
                    onClick={() => navigate('/admin')}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-otto-purple hover:bg-otto-purpleDark text-white text-xs font-bold shadow-sm transition"
                  >
                    <LayoutDashboard className="w-3.5 h-3.5" />
                    Área Financeira
                  </button>
                )}
              <button
                onClick={() => {
                  clearAuthSession();
                  onLogout();
                  navigate('/');
                }}
                className="inline-flex items-center gap-1 px-2.5 py-2 rounded-xl border border-slate-200 text-slate-600 hover:text-red-600 hover:border-red-200 text-xs font-semibold transition"
                title="Encerrar sessão"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Sair</span>
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-otto-purple hover:bg-otto-purpleDark text-white text-xs sm:text-sm font-bold shadow-sm shadow-otto-purple/20 transition"
            >
              <Lock className="w-3.5 h-3.5" />
              Área restrita · Financeiro
            </Link>
          )}
        </div>
      </div>
    </header>
  );
};
