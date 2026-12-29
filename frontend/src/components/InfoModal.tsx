import React, { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  FileText,
  Info,
  Loader2,
  RefreshCw,
  ShieldCheck,
  X,
} from 'lucide-react';
import { APP_NAME, APP_TAGLINE } from '../config/constants';
import { fetchIngestionStatus, triggerIngestion } from '../services/api';
import type { DocumentInfo, HealthInfo } from '../types/chat';
import { BrandLogo } from './BrandLogo';

interface InfoModalProps {
  mode: 'about' | 'document' | null;
  onClose: () => void;
  documentInfo: DocumentInfo | null;
  healthInfo: HealthInfo | null;
  onRefreshData: () => Promise<void>;
}

export const InfoModal: React.FC<InfoModalProps> = ({
  mode,
  onClose,
  documentInfo,
  healthInfo,
  onRefreshData,
}) => {
  const [rebuilding, setRebuilding] = useState(false);
  const [rebuildNotice, setRebuildNotice] = useState<string | null>(null);
  const [rebuildError, setRebuildError] = useState<string | null>(null);

  React.useEffect(() => {
    if (!mode) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mode, onClose]);

  if (!mode) return null;

  const handleRebuild = async () => {
    setRebuilding(true);
    setRebuildNotice(null);
    setRebuildError(null);
    try {
      let res = await triggerIngestion(true);
      let attempts = 0;
      while (res.state === 'running' && attempts < 120) {
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        res = await fetchIngestionStatus();
        attempts += 1;
      }
      setRebuildNotice(res.message);
      await onRefreshData();
    } catch (err) {
      setRebuildError(err instanceof Error ? err.message : 'Rebuild failed.');
    } finally {
      setRebuilding(false);
    }
  };

  const ingestionState = documentInfo?.ingestion_status.state || 'unknown';
  const statusMeta = {
    ready: { icon: CheckCircle2, className: 'text-emerald-300' },
    running: { icon: Loader2, className: 'text-sky-300' },
    failed: { icon: AlertCircle, className: 'text-rose-300' },
    idle: { icon: Clock, className: 'text-slate-300' },
    unknown: { icon: Clock, className: 'text-slate-300' },
  }[ingestionState] ?? { icon: Clock, className: 'text-slate-300' };
  const StatusIcon = statusMeta.icon;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-fade-up"
      role="dialog"
      aria-modal="true"
      aria-labelledby="info-modal-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg rounded-2xl border border-white/[0.1] bg-[#0F121B] shadow-2xl shadow-black/60 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.08]">
          <div className="flex items-center gap-2.5">
            {mode === 'about' ? (
              <BrandLogo size="sm" />
            ) : (
              <div className="w-7 h-7 rounded-lg bg-indigo-500/15 border border-indigo-400/25 flex items-center justify-center">
                <FileText className="w-4 h-4 text-indigo-400" />
              </div>
            )}
            <div>
              <h2 id="info-modal-title" className="text-sm font-semibold text-white">
                {mode === 'about' ? `About ${APP_NAME}` : 'Document Information'}
              </h2>
              <p className="text-xs text-slate-400">
                {mode === 'about' ? APP_TAGLINE : 'Indexed PDF & vector store status'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.08] transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 text-sm text-slate-300">
          {mode === 'about' ? (
            <>
              <p className="leading-relaxed text-slate-300">
                <strong className="text-white">{APP_NAME}</strong> is a Retrieval-Augmented Generation
                (RAG) conversational assistant built exclusively to understand and answer questions
                about <em className="text-sky-200">The Digital Deadlock</em>.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 space-y-1">
                  <div className="flex items-center gap-1.5 font-medium text-sky-300">
                    <Database className="w-3.5 h-3.5" />
                    <span>Retrieval Layer</span>
                  </div>
                  <p className="text-slate-400">PyMuPDF + Sentence Transformers + ChromaDB cosine search</p>
                </div>
                <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 space-y-1">
                  <div className="flex items-center gap-1.5 font-medium text-indigo-300">
                    <Cpu className="w-3.5 h-3.5" />
                    <span>Generation Layer</span>
                  </div>
                  <p className="text-slate-400">
                    Groq API ({healthInfo?.groq_model || 'openai/gpt-oss-120b'}) streamed via WebSockets
                  </p>
                </div>
              </div>

              <div className="rounded-xl border border-emerald-400/20 bg-emerald-500/[0.06] p-3.5 flex items-start gap-2.5 text-xs">
                <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <p className="text-emerald-100/90 leading-relaxed">
                  Answers are strictly grounded using configurable similarity thresholds. If the story
                  does not support an answer, {APP_NAME} says so rather than inventing facts.
                </p>
              </div>
            </>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                  <div className="text-slate-500 mb-1">Document</div>
                  <div className="font-medium text-white">
                    {documentInfo?.document_name || 'The Digital Deadlock'}
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                  <div className="text-slate-500 mb-1">Status</div>
                  <div className={`inline-flex items-center gap-1.5 font-medium capitalize ${statusMeta.className}`}>
                    <StatusIcon className={`w-3.5 h-3.5 ${ingestionState === 'running' ? 'animate-spin' : ''}`} />
                    <span>{ingestionState}</span>
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                  <div className="text-slate-500 mb-1">Pages / Chapters</div>
                  <div className="font-mono text-white">
                    {documentInfo?.total_pages ?? 0} pages · {documentInfo?.total_chapters ?? 0} chapters
                  </div>
                </div>
                <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                  <div className="text-slate-500 mb-1">Vector Chunks</div>
                  <div className="font-mono text-white">{documentInfo?.total_chunks ?? 0} chunks</div>
                </div>
                <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 col-span-2">
                  <div className="text-slate-500 mb-1">Embedding Model &amp; Collection</div>
                  <div className="font-mono text-slate-200 break-all">
                    {documentInfo?.embedding_model || 'all-MiniLM-L6-v2'} ·{' '}
                    {documentInfo?.collection_name || 'the_digital_deadlock'}
                  </div>
                </div>
              </div>

              {documentInfo?.ingestion_status.message && (
                <div className="flex items-start gap-2 rounded-xl border border-white/[0.07] bg-white/[0.02] p-3 text-xs text-slate-400">
                  <Info className="w-3.5 h-3.5 text-sky-400 shrink-0 mt-0.5" />
                  <span>{documentInfo.ingestion_status.message}</span>
                </div>
              )}

              {rebuildNotice && (
                <div className="rounded-xl border border-emerald-400/25 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
                  {rebuildNotice}
                </div>
              )}
              {rebuildError && (
                <div className="rounded-xl border border-rose-400/25 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                  {rebuildError}
                </div>
              )}

              <div className="flex items-center justify-between pt-1">
                <span className="text-[11px] font-mono text-slate-500">
                  Threshold: {healthInfo?.retrieval_threshold ?? 0.28} · Top-K: {healthInfo?.retrieval_top_k ?? 6}
                </span>
                <button
                  type="button"
                  onClick={handleRebuild}
                  disabled={rebuilding}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-sky-400/35 bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-200 hover:bg-sky-500/25 transition-colors disabled:opacity-50 cursor-pointer"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${rebuilding ? 'animate-spin' : ''}`} />
                  <span>{rebuilding ? 'Rebuilding…' : 'Rebuild Index'}</span>
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
