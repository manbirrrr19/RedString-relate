import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Copy, Check, Terminal } from 'lucide-react';
import type { CypherLogEntry } from '../types';

interface CypherXRayProps {
  logs: CypherLogEntry[];
}

export const CypherXRay: React.FC<CypherXRayProps> = ({ logs }) => {
  const [open, setOpen] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const totalMs = logs.reduce((acc, item) => acc + item.duration_ms, 0).toFixed(2);

  const handleCopy = (query: string, idx: number) => {
    navigator.clipboard?.writeText(query);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1400);
  };

  return (
    <div className="shrink-0 border-t border-[#3a2c20] bg-[#140f0b] z-20">
      <button
        onClick={() => setOpen((v) => !v)}
        className="w-full px-4 py-2 flex items-center justify-between text-xs hover:bg-[#1e1711] transition cursor-pointer"
      >
        <div className="flex items-center gap-2.5 text-[#e6d8c0]">
          <Terminal className="w-3.5 h-3.5 text-amber-400" />
          <span className="font-typewriter tracking-wide text-[12px] pt-0.5">
            Relate Cypher X-Ray
          </span>
          <span className="text-[11px] font-mono-code text-[#b8a287] bg-[#201812] border border-[#3d2e21] px-2 py-0.5 rounded">
            {logs.length} {logs.length === 1 ? 'query' : 'queries'} · {totalMs} ms
          </span>
          {logs.length > 0 && (
            <span className="hidden md:inline text-[11px] text-[#8a7661] truncate max-w-lg font-mono-code">
              Last: {logs[logs.length - 1].purpose}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1 text-[#a89074]">
          <span className="text-[11px]">{open ? 'Hide' : 'Inspect Cypher'}</span>
          {open ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
        </div>
      </button>

      {open && (
        <div className="max-h-56 overflow-y-auto border-t border-[#33261b] px-4 py-2.5 space-y-2 bg-[#0e0a07]">
          {logs.length === 0 ? (
            <p className="text-xs text-[#8a7661] italic">
              Interact with the corkboard to inspect live Relate Cypher queries.
            </p>
          ) : (
            logs.map((entry, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-[#3a2c20] bg-[#1a130e] p-2.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className="font-medium text-[#f3ead8]">{entry.purpose}</span>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono-code text-[11px] text-emerald-400">
                      {entry.duration_ms.toFixed(2)} ms
                    </span>
                    <span className="font-mono-code text-[11px] text-[#9e8970]">
                      {entry.row_count} rows
                    </span>
                    <button
                      onClick={() => handleCopy(entry.query, idx)}
                      className="text-[#a89074] hover:text-[#f3ead8] p-1 rounded hover:bg-[#2c2118] cursor-pointer"
                      title="Copy Cypher query"
                    >
                      {copiedIdx === idx ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : (
                        <Copy className="w-3 h-3" />
                      )}
                    </button>
                  </div>
                </div>
                <pre className="font-mono-code text-[11px] text-amber-200/90 whitespace-pre-wrap break-words bg-[#110c09] rounded px-2.5 py-1.5 border border-[#2f2319]">
                  {entry.query}
                </pre>
                {Object.keys(entry.params || {}).length > 0 && (
                  <div className="mt-1 font-mono-code text-[10px] text-[#9e8970] truncate">
                    params: {JSON.stringify(entry.params)}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};
