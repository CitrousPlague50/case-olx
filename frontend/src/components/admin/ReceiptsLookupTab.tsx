import React, { useEffect, useState } from 'react';
import { Download, FileCheck2, RotateCcw, Search, ShieldCheck } from 'lucide-react';
import { apiDownloadBlob, apiFetch, formatCurrencyBRL } from '../../lib/api';

export const ReceiptsLookupTab: React.FC = () => {
  const [protocolo, setProtocolo] = useState('');
  const [fornecedor, setFornecedor] = useState('');
  const [centroCusto, setCentroCusto] = useState('todos');
  const [forma, setForma] = useState('todos');
  const [origemTipo, setOrigemTipo] = useState('todos');
  const [dataPgto, setDataPgto] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<any>({ items: [], total: 0, available_filters: {} });
  const [loading, setLoading] = useState(false);
  const [previewJson, setPreviewJson] = useState<any | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const searchReceipts = async (targetPage?: number) => {
    setLoading(true);
    setErr(null);
    try {
      const p = new URLSearchParams({
        page: String(targetPage ?? page),
        page_size: '20',
      });
      if (protocolo.trim()) p.set('protocolo', protocolo.trim());
      if (fornecedor.trim()) p.set('fornecedor', fornecedor.trim());
      if (centroCusto !== 'todos') p.set('centro_custo', centroCusto);
      if (forma !== 'todos') p.set('forma', forma);
      if (origemTipo !== 'todos') p.set('origem_tipo', origemTipo);
      if (dataPgto.trim()) p.set('data_pagamento', dataPgto.trim());
      const res = await apiFetch(`/api/receipts?${p.toString()}`);
      setData(res);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    searchReceipts();
  }, [page, centroCusto, forma, origemTipo]);

  const clearFilters = () => {
    setProtocolo('');
    setFornecedor('');
    setCentroCusto('todos');
    setForma('todos');
    setOrigemTipo('todos');
    setDataPgto('');
    setPage(1);
    setLoading(true);
    setErr(null);
    apiFetch('/api/receipts?page=1&page_size=20')
      .then((res) => setData(res))
      .catch((e: any) => setErr(e.message))
      .finally(() => setLoading(false));
  };

  const openSheetPreview = async (proto: string) => {
    setErr(null);
    try {
      const res = await apiFetch(`/api/receipts/${encodeURIComponent(proto)}/demo-sheet?format=json`);
      setPreviewJson(res);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const downloadSheetPdf = (proto: string) => {
    setErr(null);
    apiDownloadBlob(
      `/api/receipts/${encodeURIComponent(proto)}/demo-sheet?format=pdf`,
      `comprovante_${proto}.pdf`
    ).catch((e) => setErr(e.message));
  };

  const totalPages = Math.max(1, Math.ceil((data.total || 0) / 20));
  const ccOptions = data.available_filters?.centros_custo || [];

  return (
    <div className="space-y-5">
      {/* Sanitization Banner */}
      <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs text-emerald-900">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-emerald-700 shrink-0" />
          <div>
            <strong>Base Central de Comprovantes:</strong>{' '}
            {(data.total || 0).toLocaleString('pt-BR')} registros válidos disponíveis dos 175 arquivos processados
            (XML, TXT e Excel). Contas exibem no máximo os 4 últimos dígitos e códigos de barras são omitidos.
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 grid sm:grid-cols-2 lg:grid-cols-7 gap-3 items-end">
        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Protocolo</label>
          <input
            type="text"
            value={protocolo}
            onChange={(e) => setProtocolo(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && (setPage(1), searchReceipts(1))}
            placeholder="Ex: PAG-2026-..."
            className="w-full text-xs border border-slate-300 rounded-lg px-3 py-2"
          />
        </div>
        <div className="lg:col-span-2">
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Fornecedor</label>
          <input
            type="text"
            value={fornecedor}
            onChange={(e) => setFornecedor(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && (setPage(1), searchReceipts(1))}
            placeholder="Buscar fornecedor na base..."
            className="w-full text-xs border border-slate-300 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Centro de Custo</label>
          <select
            value={centroCusto}
            onChange={(e) => {
              setPage(1);
              setCentroCusto(e.target.value);
            }}
            className="w-full text-xs border border-slate-300 rounded-lg px-2.5 py-2 bg-white"
          >
            <option value="todos">Todos</option>
            {ccOptions.map((c: any) => (
              <option key={c.codigo} value={c.codigo}>
                {c.codigo} ({c.area_dona})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Meio / Origem</label>
          <div className="grid grid-cols-2 gap-1.5">
            <select
              value={forma}
              onChange={(e) => {
                setPage(1);
                setForma(e.target.value);
              }}
              className="w-full text-xs border border-slate-300 rounded-lg px-2 py-2 bg-white"
            >
              <option value="todos">Meios</option>
              <option value="PIX">PIX</option>
              <option value="TED">TED</option>
              <option value="BOLETO">BOLETO</option>
            </select>
            <select
              value={origemTipo}
              onChange={(e) => {
                setPage(1);
                setOrigemTipo(e.target.value);
              }}
              className="w-full text-xs border border-slate-300 rounded-lg px-2 py-2 bg-white"
            >
              <option value="todos">Arquivos</option>
              <option value="xml">XML</option>
              <option value="txt">TXT</option>
              <option value="excel">Excel</option>
            </select>
          </div>
        </div>
        <div>
          <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Data (AAAA-MM-DD)</label>
          <input
            type="text"
            value={dataPgto}
            onChange={(e) => setDataPgto(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && (setPage(1), searchReceipts(1))}
            placeholder="2026-01-01"
            className="w-full text-xs border border-slate-300 rounded-lg px-3 py-2"
          />
        </div>
        <div className="flex gap-1.5">
          <button
            onClick={() => {
              setPage(1);
              searchReceipts(1);
            }}
            className="flex-1 py-2 px-3 rounded-lg bg-otto-purple text-white text-xs font-bold hover:bg-otto-purpleDark flex items-center justify-center gap-1"
          >
            <Search className="w-3.5 h-3.5" /> Filtrar
          </button>
          <button
            onClick={clearFilters}
            title="Limpar filtros"
            className="py-2 px-2.5 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-100 text-xs font-semibold flex items-center justify-center"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {err && <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">{err}</div>}

      {/* Preview Modal of Demo Payment Sheet */}
      {previewJson && (
        <div className="bg-white rounded-2xl border-2 border-otto-purple p-6 shadow-md space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-200 pb-3">
            <div>
              <h3 className="font-extrabold text-otto-purple text-base">{previewJson.titulo}</h3>
              {previewJson.aviso && (
                <p className="text-xs text-slate-600 bg-slate-100 border border-slate-200 px-2.5 py-1 rounded mt-1 inline-block">
                  {previewJson.aviso}
                </p>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => downloadSheetPdf(previewJson.protocolo)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-otto-purple text-white text-xs font-bold hover:bg-otto-purpleDark"
              >
                <Download className="w-3.5 h-3.5" /> Baixar PDF
              </button>
              <button
                onClick={() => setPreviewJson(null)}
                className="text-xs font-bold text-slate-500 hover:text-slate-800 px-2 py-1"
              >
                Fechar ✕
              </button>
            </div>
          </div>
          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Protocolo & Via</span>
              <strong>{previewJson.protocolo}</strong> ({previewJson.via})
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Fornecedor & CNPJ</span>
              <strong>{previewJson.fornecedor}</strong> · {previewJson.cnpj}
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Data & Valor</span>
              <strong>{previewJson.data_pagamento}</strong> · {formatCurrencyBRL(previewJson.valor)} ({previewJson.forma_pagamento})
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Conta de Destino</span>
              <strong>{previewJson.conta_mascarada}</strong>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Centro de Custo & Área</span>
              <strong>{previewJson.centro_custo}</strong> ({previewJson.area_proprietaria})
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Rastreabilidade de Origem</span>
              <strong>{previewJson.arquivo_origem}</strong>
              {previewJson.aba_origem ? ` · Aba ${previewJson.aba_origem}` : ''}
              {previewJson.linha_origem ? ` · Linha ${previewJson.linha_origem}` : ''}
            </div>
          </div>
        </div>
      )}

      {/* Results Table */}
      <div className="bg-white rounded-2xl border border-slate-200 overflow-hidden">
        <div className="px-5 py-3 bg-slate-50 border-b border-slate-200 text-xs text-slate-600 flex flex-wrap justify-between gap-2">
          <span>
            Registros válidos disponíveis na consulta: <strong>{(data.total || 0).toLocaleString('pt-BR')}</strong> ·
            Página <strong>{page}</strong> de <strong>{totalPages.toLocaleString('pt-BR')}</strong>
          </span>
          <span>Clique em “Ver Ficha” ou “PDF” em qualquer comprovante da base</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100 text-slate-600 uppercase text-[10px]">
              <tr>
                <th className="px-4 py-3">Protocolo</th>
                <th className="px-4 py-3">Fornecedor</th>
                <th className="px-4 py-3">Data</th>
                <th className="px-4 py-3">Valor</th>
                <th className="px-4 py-3">Meio / Conta Sanitizada</th>
                <th className="px-4 py-3">C. Custo</th>
                <th className="px-4 py-3">Via</th>
                <th className="px-4 py-3">Origem Auditada</th>
                <th className="px-4 py-3 text-right">Comprovante</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-slate-400">
                    Consultando base sanitizada...
                  </td>
                </tr>
              ) : (data.items || []).length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-8 text-center text-slate-400">
                    Nenhum registro encontrado para os filtros informados.
                  </td>
                </tr>
              ) : (
                (data.items || []).map((r: any) => (
                  <tr key={r.protocolo} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-bold text-otto-purple">{r.protocolo}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{r.fornecedor}</td>
                    <td className="px-4 py-3">{r.data_pagamento}</td>
                    <td className="px-4 py-3 font-semibold">{formatCurrencyBRL(r.valor)}</td>
                    <td className="px-4 py-3">
                      <span className="font-semibold">{r.forma_pagamento}</span> ·{' '}
                      <span className="text-slate-500">{r.conta_mascarada}</span>
                    </td>
                    <td className="px-4 py-3 font-mono">{r.centro_custo || '—'}</td>
                    <td className="px-4 py-3">{r.via}ª via</td>
                    <td className="px-4 py-3 text-[11px] text-slate-500">
                      {r.arquivo_origem}
                      {r.aba_origem ? ` (${r.aba_origem}, L${r.linha_origem})` : ''}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap space-x-1.5">
                      <button
                        onClick={() => openSheetPreview(r.protocolo)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-300 text-slate-700 font-semibold hover:bg-slate-100"
                      >
                        <FileCheck2 className="w-3.5 h-3.5" /> Ver Ficha
                      </button>
                      <button
                        onClick={() => downloadSheetPdf(r.protocolo)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-otto-purple text-white font-bold hover:bg-otto-purpleDark"
                      >
                        <Download className="w-3.5 h-3.5" /> PDF
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-5 py-3 border-t border-slate-200 flex items-center justify-between text-xs bg-slate-50/50">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="px-3.5 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 font-semibold disabled:opacity-40"
          >
            ← Anterior
          </button>
          <span className="text-slate-600">
            Página <strong>{page}</strong> de <strong>{totalPages.toLocaleString('pt-BR')}</strong>
          </span>
          <button
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="px-3.5 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 font-semibold disabled:opacity-40"
          >
            Próxima →
          </button>
        </div>
      </div>
    </div>
  );
};
