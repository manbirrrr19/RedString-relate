import React, { useRef } from 'react';
import {
  Database,
  Download,
  Eraser,
  FileWarning,
  RotateCcw,
  Sparkles,
  Upload,
} from 'lucide-react';
import type { GraphStats, HealthResponse } from '../types';
import { api } from '../api';

interface TopBarProps {
  caseName: string;
  activeFile: string;
  stats?: GraphStats;
  health?: HealthResponse;
  leakedMemoIngested: boolean;
  contradictionCount: number;
  busyAction: string | null;
  onDropLeakedMemo: () => void;
  onResetDemo: () => void;
  onNewBlankCase: () => void;
  onImportRl: (file: File) => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  caseName,
  activeFile,
  stats,
  health,
  leakedMemoIngested,
  contradictionCount,
  busyAction,
  onDropLeakedMemo,
  onResetDemo,
  onNewBlankCase,
  onImportRl,
}) => {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const isEmptyBoard = (stats?.total_nodes ?? 0) === 0;

  return (
    <header className="h-14 shrink-0 border-b border-[#3a2c20] bg-[#16110d] px-4 flex items-center justify-between gap-3 z-20 shadow-md">
      {/* Brand & Case Dossier Title */}
      <div className="flex items-center gap-3 min-w-0">
        <div className="flex items-center gap-2.5 shrink-0">
          {/* 3D Red Pushpin Logo */}
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-red-500 via-red-600 to-red-900 flex items-center justify-center shadow-lg shadow-black/70 ring-2 ring-red-400/35 relative">
            <span className="w-2.5 h-2.5 rounded-full bg-red-200/80 -translate-x-0.5 -translate-y-0.5 blur-[0.3px]" />
          </div>
          <div className="flex items-center gap-2">
            <span className="font-typewriter tracking-wider text-[#f7eedc] text-base leading-none pt-0.5">
              REDSTRING
            </span>
            <span className="text-[10px] font-mono-code uppercase tracking-wider font-semibold px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30">
              Relate DB
            </span>
          </div>
        </div>

        <div className="h-5 w-px bg-[#3a2c20] hidden sm:block" />

        <div className="min-w-0 hidden md:flex items-center gap-2.5">
          <span className="text-sm font-medium text-[#e7dac2] truncate">
            {caseName}
          </span>
          <span
            title="Portable single-file Relate graph database on disk"
            className="inline-flex items-center gap-1.5 text-[11px] font-mono-code text-[#c9b79c] bg-[#211913] border border-[#423224] px-2 py-0.5 rounded-md shrink-0"
          >
            <Database className="w-3 h-3 text-emerald-400" />
            {activeFile}
          </span>
          {stats && (
            <span className="text-xs text-[#8f7b65] shrink-0">
              {stats.total_nodes} cards · {stats.total_edges} strings
            </span>
          )}
        </div>
      </div>

      {/* Right Actions */}
      <div className="flex items-center gap-2 shrink-0">
        {contradictionCount > 0 && (
          <span className="hidden xl:inline-flex items-center gap-1.5 text-[11px] font-typewriter tracking-wider uppercase px-2.5 py-1 rounded border-2 border-red-500/70 bg-red-950/60 text-red-200">
            <FileWarning className="w-3.5 h-3.5 text-red-400" />
            {contradictionCount} Conflict{contradictionCount > 1 ? 's' : ''}
          </span>
        )}

        {isEmptyBoard ? (
          <button
            onClick={onResetDemo}
            disabled={busyAction !== null}
            title="Load the pre-seeded Harborview Transit Contract sample case"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-700 hover:bg-amber-600 text-[#fffbeb] border border-amber-400/30 shadow-md transition cursor-pointer disabled:opacity-50"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Load Sample Case
          </button>
        ) : !leakedMemoIngested ? (
          <button
            onClick={onDropLeakedMemo}
            disabled={busyAction !== null}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-red-700 hover:bg-red-600 active:bg-red-800 text-[#fff7ed] border border-red-400/30 shadow-md shadow-black/50 transition cursor-pointer disabled:opacity-50"
          >
            <FileWarning className="w-3.5 h-3.5" />
            {busyAction === 'memo' ? 'Pinning Memo...' : 'Drop Leaked Memo'}
          </button>
        ) : (
          <button
            onClick={onResetDemo}
            disabled={busyAction !== null}
            title="Reset back to the clean 5-document Harborview investigation"
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-[#291f17] hover:bg-[#382a1f] text-[#efe3cd] border border-[#4f3b2a] transition cursor-pointer disabled:opacity-50"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Demo
          </button>
        )}

        {!isEmptyBoard && (
          <button
            onClick={onNewBlankCase}
            disabled={busyAction !== null}
            title="Clear the corkboard and start a fresh empty .rl case"
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-[#211913] hover:bg-[#2e231a] text-[#dfd0b6] border border-[#3e2f22] transition cursor-pointer disabled:opacity-50"
          >
            <Eraser className="w-3.5 h-3.5 text-red-400" />
            <span className="hidden sm:inline">Blank Board</span>
          </button>
        )}

        <a
          href={api.exportCaseUrl}
          download="redstring_case.rl"
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-[#211913] hover:bg-[#2e231a] text-[#dfd0b6] border border-[#3e2f22] transition"
          title="Download this entire investigation as one portable .rl file"
        >
          <Download className="w-3.5 h-3.5 text-emerald-400" />
          <span className="hidden sm:inline">Export .rl</span>
        </a>

        <button
          onClick={() => fileInputRef.current?.click()}
          disabled={busyAction !== null}
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-[#211913] hover:bg-[#2e231a] text-[#dfd0b6] border border-[#3e2f22] transition cursor-pointer disabled:opacity-50"
          title="Open an existing .rl Relate case file"
        >
          <Upload className="w-3.5 h-3.5 text-amber-300" />
          <span className="hidden sm:inline">Load .rl</span>
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".rl"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onImportRl(f);
            e.target.value = '';
          }}
        />

        {health && (
          <span
            title={
              health.gemini_configured
                ? `Connected to ${health.gemini_model}`
                : 'Running in Zero-Key Demo Mode — set GEMINI_API_KEY in backend/.env for live Gemini extraction'
            }
            className={`hidden lg:inline-flex items-center gap-1 text-[11px] font-medium px-2 py-1 rounded-md border ${
              health.gemini_configured
                ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30'
                : 'bg-amber-500/10 text-amber-200 border-amber-500/30'
            }`}
          >
            <Sparkles className="w-3 h-3" />
            {health.gemini_configured ? 'Gemini Live' : 'Demo Mode'}
          </span>
        )}
      </div>
    </header>
  );
};
