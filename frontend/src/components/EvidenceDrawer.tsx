import React from 'react';
import {
  ArrowLeft,
  ArrowRight,
  FileText,
  GitBranch,
  Quote,
  X,
} from 'lucide-react';
import type { NodeEvidenceResponse } from '../types';

interface EvidenceDrawerProps {
  evidence: NodeEvidenceResponse | null;
  loading: boolean;
  onClose: () => void;
  onSelectNode: (nodeId: string) => void;
  onSetPathEndpoint: (side: 'source' | 'target', nodeId: string) => void;
}

const BADGE_STYLE: Record<string, string> = {
  Person: 'bg-blue-500/15 text-blue-200 border-blue-400/40',
  Organization: 'bg-violet-500/15 text-violet-200 border-violet-400/40',
  Event: 'bg-amber-500/15 text-amber-200 border-amber-400/40',
  Claim: 'bg-teal-500/15 text-teal-200 border-teal-400/40',
  Document: 'bg-[#362b21] text-[#ebd9b8] border-[#6b533b]',
};

export const EvidenceDrawer: React.FC<EvidenceDrawerProps> = ({
  evidence,
  loading,
  onClose,
  onSelectNode,
  onSetPathEndpoint,
}) => {
  if (!evidence && !loading) return null;

  const node = evidence?.node;
  const props = node?.properties || {};
  const canTrace =
    node && (node.label === 'Person' || node.label === 'Organization' || node.label === 'Event');

  const allConnections = evidence?.connections ?? [];
  const hasConflict = allConnections.some((c) => c.relationship === 'CONTRADICTS');
  const isLeaked = node?.id === 'doc_leaked_memo';

  const keyConnections =
    node?.label === 'Document'
      ? allConnections
      : allConnections.filter(
          (c) => !(c.relationship === 'MENTIONS' && c.other_label === 'Document')
        );

  const stampLabel = hasConflict
    ? 'CONFLICT'
    : isLeaked
      ? 'LEAKED'
      : 'EVIDENCE';
  const stampColor =
    hasConflict || isLeaked
      ? 'text-red-400 border-red-500/80'
      : 'text-amber-400/85 border-amber-500/60';

  return (
    <aside className="absolute top-16 right-4 bottom-4 w-[350px] max-w-[calc(100%-2rem)] rounded-2xl border border-[#5a432d] bg-[#19130e]/95 backdrop-blur-xl shadow-2xl shadow-black/80 flex flex-col overflow-hidden z-20">
      {/* Manila Folder Top Tab Accent */}
      <div className="h-1.5 w-full bg-gradient-to-r from-[#8f6a42] via-[#c9a26e] to-[#7c5833] opacity-85" />

      {/* Dossier Header */}
      <div className="px-4 py-3 border-b border-[#3a2c20] flex items-start justify-between gap-2 bg-[#211912]/80 relative">
        <div className="min-w-0 pr-2">
          {node ? (
            <>
              <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                <span
                  className={`inline-block text-[10px] font-mono-code font-semibold uppercase tracking-wider px-2 py-0.5 rounded border ${
                    BADGE_STYLE[node.label] || BADGE_STYLE.Document
                  }`}
                >
                  {node.label}
                </span>
                <span
                  className={`detective-stamp text-[9px] px-1.5 py-0.5 rounded-sm leading-none ${stampColor}`}
                >
                  {stampLabel}
                </span>
              </div>
              <h2 className="font-typewriter text-[15px] text-[#f8eedb] leading-snug break-words">
                {node.name}
              </h2>
              {Boolean(props.role || props.org_type || props.location || props.source_type) && (
                <p className="text-xs text-[#b59e82] mt-0.5">
                  {String(props.role || props.org_type || props.location || props.source_type)}
                  {props.jurisdiction ? ` · ${String(props.jurisdiction)}` : ''}
                  {props.date ? ` · ${String(props.date)}` : ''}
                </p>
              )}
            </>
          ) : (
            <div className="text-xs text-[#b59e82] font-typewriter">
              Opening case dossier...
            </div>
          )}
        </div>
        <button
          onClick={onClose}
          title="Close dossier"
          className="p-1.5 rounded-lg text-[#a89074] hover:text-[#f8eedb] hover:bg-[#31241a] cursor-pointer shrink-0 transition"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-4">
        {loading && !evidence ? (
          <div className="text-xs text-[#a89074] animate-pulse">
            Pulling records from Relate...
          </div>
        ) : (
          evidence && (
            <>
              {/* Quick Trace Buttons */}
              {canTrace && node && (
                <div className="grid grid-cols-2 gap-2">
                  <button
                    onClick={() => onSetPathEndpoint('source', node.id)}
                    className="flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-[#251c14] hover:bg-[#33261b] text-[#f3ead8] border border-[#4a3726] cursor-pointer transition"
                  >
                    <GitBranch className="w-3.5 h-3.5 text-red-400" />
                    Trace From
                  </button>
                  <button
                    onClick={() => onSetPathEndpoint('target', node.id)}
                    className="flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-[#251c14] hover:bg-[#33261b] text-[#f3ead8] border border-[#4a3726] cursor-pointer transition"
                  >
                    <GitBranch className="w-3.5 h-3.5 text-amber-400" />
                    Trace To
                  </button>
                </div>
              )}

              {/* Full Claim Statement */}
              {node?.label === 'Claim' && Boolean(props.statement) && (
                <div className="rounded-xl bg-[#2a2415] border border-amber-500/35 p-3 text-xs text-amber-100 leading-relaxed">
                  <div className="font-typewriter text-[10px] uppercase tracking-wider text-amber-300 mb-1">
                    Recorded Claim
                  </div>
                  “{String(props.statement)}”
                </div>
              )}

              {/* Full Document Source Text */}
              {node?.label === 'Document' && Boolean(props.text) && (
                <div className="rounded-xl bg-[#241c14] border border-[#4a3726] p-3 text-xs text-[#e8dcc6] leading-relaxed">
                  <div className="font-typewriter text-[10px] uppercase tracking-wider text-[#b59e82] mb-1.5 flex items-center gap-1">
                    <FileText className="w-3 h-3" /> Archival Transcript
                  </div>
                  <p className="whitespace-pre-wrap">{String(props.text)}</p>
                </div>
              )}

              {/* Relationships & Verbatim Quotes */}
              <div>
                <h3 className="font-typewriter text-[11px] uppercase tracking-wider text-[#b59e82] mb-2">
                  Pinned Leads &amp; Quotes ({keyConnections.length})
                </h3>
                {keyConnections.length === 0 ? (
                  <p className="text-xs text-[#8a7661] italic">No direct leads pinned yet.</p>
                ) : (
                  <div className="space-y-2">
                    {keyConnections.map((conn, idx) => {
                      const isContra = conn.relationship === 'CONTRADICTS';
                      return (
                        <div
                          key={idx}
                          className={`rounded-xl p-2.5 border text-xs ${
                            isContra
                              ? 'bg-red-950/45 border-red-500/50'
                              : 'dossier-paper border'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span
                              className={`inline-flex items-center gap-1 font-mono-code text-[10px] font-semibold px-1.5 py-0.5 rounded ${
                                isContra
                                  ? 'bg-red-500/20 text-red-200'
                                  : 'bg-[#31251b] text-[#e5d2b3]'
                              }`}
                            >
                              {conn.direction === 'outgoing' ? (
                                <ArrowRight className="w-3 h-3" />
                              ) : (
                                <ArrowLeft className="w-3 h-3" />
                              )}
                              {conn.relationship.replace(/_/g, ' ')}
                            </span>
                            {conn.amount && (
                              <span className="font-mono-code text-[11px] font-semibold text-emerald-400">
                                {conn.amount}
                              </span>
                            )}
                          </div>

                          <button
                            onClick={() => onSelectNode(conn.other_id)}
                            className="text-left font-semibold text-[#f8eedb] hover:text-amber-300 transition cursor-pointer leading-snug"
                          >
                            {conn.other_name}{' '}
                            <span className="text-[10px] font-normal text-[#9e8970]">
                              ({conn.other_label})
                            </span>
                          </button>

                          {conn.reason && (
                            <p className="mt-1.5 text-[11px] text-red-200 leading-relaxed">
                              {conn.reason}
                            </p>
                          )}

                          {conn.quote && (
                            <div className="mt-1.5 pl-2 border-l-2 border-[#7c5c3e] text-[11px] text-[#dfd1ba] italic flex gap-1.5 leading-relaxed">
                              <Quote className="w-3 h-3 shrink-0 text-[#9e8970] mt-0.5" />
                              <span>“{conn.quote}”</span>
                            </div>
                          )}

                          {conn.doc_title && conn.other_label !== 'Document' && (
                            <button
                              onClick={() => conn.doc_id && onSelectNode(conn.doc_id)}
                              className="mt-1.5 inline-flex items-center gap-1 text-[10px] text-amber-300/90 hover:text-amber-200 cursor-pointer"
                            >
                              <FileText className="w-3 h-3" />
                              {conn.doc_title}
                            </button>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Linked Source Documents */}
              {evidence.documents.length > 0 && node?.label !== 'Document' && (
                <div>
                  <h3 className="font-typewriter text-[11px] uppercase tracking-wider text-[#b59e82] mb-2">
                    Case Files ({evidence.documents.length})
                  </h3>
                  <div className="space-y-1.5">
                    {evidence.documents.map((doc) => (
                      <button
                        key={doc.id}
                        onClick={() => onSelectNode(doc.id)}
                        className="w-full text-left px-2.5 py-2 rounded-lg bg-[#241b13] hover:bg-[#31251b] border border-[#453425] flex items-center gap-2 text-xs text-[#f0e4ce] cursor-pointer transition"
                      >
                        <FileText className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                        <span className="truncate">{doc.name}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )
        )}
      </div>
    </aside>
  );
};
