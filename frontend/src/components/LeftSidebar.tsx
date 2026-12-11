import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Eraser,
  FilePlus2,
  FileText,
  FileWarning,
  GitBranch,
  MessageSquare,
  Network,
  RotateCcw,
  Send,
  ShieldAlert,
  Sparkles,
  Upload,
} from 'lucide-react';
import type {
  AskResponse,
  GraphNode,
  PathResponse,
  RedFlagsResponse,
} from '../types';

export type SidebarTab = 'flags' | 'path' | 'ask' | 'ingest';

interface LeftSidebarProps {
  activeTab: SidebarTab;
  onTabChange: (tab: SidebarTab) => void;
  nodes: GraphNode[];
  redFlags: RedFlagsResponse | null;
  isDemoCase: boolean;
  leakedMemoIngested: boolean;
  pathSource: string;
  pathTarget: string;
  pathResult: PathResponse | null;
  askHistory: Array<{ question: string; response: AskResponse }>;
  busyAction: string | null;
  onPathSourceChange: (id: string) => void;
  onPathTargetChange: (id: string) => void;
  onTracePath: (src?: string, tgt?: string) => void;
  onHighlight: (nodeIds: string[], edgeIds: string[], banner: string) => void;
  onSelectNode: (nodeId: string) => void;
  onAsk: (question: string) => void;
  onIngestText: (payload: {
    title: string;
    text: string;
    date: string;
    source_type: string;
  }) => Promise<void>;
  onIngestFiles: (files: File[]) => Promise<void>;
  onDropLeakedMemo: () => void;
  onResetDemo: () => void;
  onNewBlankCase: () => void;
  ingestFocusSignal?: number;
}

const DEMO_STARTER_QUESTIONS = [
  'How is Marcus Vance financially connected to Bluewater Holdings?',
  'Are there any contradictions or alibi conflicts?',
  'Follow the money from Apex Rail Systems',
  'Who is Elena Rostova connected to?',
];

function renderFormattedLine(line: string): React.ReactNode {
  const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={idx} className="font-semibold text-[#faf3e3]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded bg-[#33261b] text-amber-200 font-mono-code text-[10px]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={idx} className="italic text-[#d5c3a8]">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function FormattedAnswer({ text }: { text: string }) {
  const lines = text.split('\n').filter((l) => l.trim().length > 0);
  return (
    <div className="space-y-1.5 text-[#ece0cb] leading-relaxed">
      {lines.map((raw, idx) => {
        const trimmed = raw.trim();
        const isBullet = trimmed.startsWith('- ');
        const isSubBullet = raw.startsWith('  - ');
        const content = isBullet ? trimmed.slice(2) : trimmed;
        return (
          <div
            key={idx}
            className={
              isSubBullet
                ? 'pl-3.5 text-[11px] text-[#d4c2a7] border-l border-[#5c4530]'
                : isBullet
                  ? 'pl-2 flex gap-1.5'
                  : ''
            }
          >
            {isBullet && !isSubBullet && (
              <span className="text-red-400 shrink-0">•</span>
            )}
            <span>{renderFormattedLine(content)}</span>
          </div>
        );
      })}
    </div>
  );
}

export const LeftSidebar: React.FC<LeftSidebarProps> = ({
  activeTab,
  onTabChange,
  nodes,
  redFlags,
  isDemoCase,
  leakedMemoIngested,
  pathSource,
  pathTarget,
  pathResult,
  askHistory,
  busyAction,
  onPathSourceChange,
  onPathTargetChange,
  onTracePath,
  onHighlight,
  onSelectNode,
  onAsk,
  onIngestText,
  onIngestFiles,
  onDropLeakedMemo,
  onResetDemo,
  onNewBlankCase,
  ingestFocusSignal = 0,
}) => {
  const [questionInput, setQuestionInput] = useState('');
  const [docTitle, setDocTitle] = useState('');
  const [docDate, setDocDate] = useState(new Date().toISOString().slice(0, 10));
  const [docSourceType, setDocSourceType] = useState('Investigative Note');
  const [docText, setDocText] = useState('');
  const [pulseForm, setPulseForm] = useState(false);
  const [dragOverZone, setDragOverZone] = useState(false);
  const uploadRef = useRef<HTMLInputElement>(null);
  const titleInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!ingestFocusSignal || activeTab !== 'ingest') return;
    setPulseForm(true);
    setTimeout(() => {
      titleInputRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      titleInputRef.current?.focus();
    }, 40);
    const t = setTimeout(() => setPulseForm(false), 1200);
    return () => clearTimeout(t);
  }, [ingestFocusSignal, activeTab]);

  const entityNodes = nodes
    .filter((n) => n.label === 'Person' || n.label === 'Organization' || n.label === 'Event')
    .sort((a, b) => a.name.localeCompare(b.name));

  const starterQuestions = isDemoCase
    ? DEMO_STARTER_QUESTIONS
    : entityNodes.length >= 2
      ? [
          `How is ${entityNodes[0].name} connected to ${entityNodes[1].name}?`,
          'Are there any contradictions or conflicts across documents?',
          'Follow the money and key financial links',
          `Summarize everything connected to ${entityNodes[0].name}`,
        ]
      : [
          'Summarize the key entities and relationships in this case',
          'Are there any contradictions or red flags?',
          'Follow the money and key financial links',
        ];

  const contradictionCount = redFlags?.contradictions.length ?? 0;

  const handleAskSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = questionInput.trim();
    if (!q || busyAction !== null) return;
    setQuestionInput('');
    onAsk(q);
  };

  const handleTextIngestSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!docTitle.trim() || docText.trim().length < 10) return;
    await onIngestText({
      title: docTitle.trim(),
      text: docText.trim(),
      date: docDate,
      source_type: docSourceType,
    });
    setDocTitle('');
    setDocText('');
  };

  return (
    <aside className="w-80 shrink-0 border-r border-[#3a2c20] bg-[#16110d] flex flex-col h-full overflow-hidden z-10">
      {/* Desk Folder Tabs */}
      <nav className="grid grid-cols-4 border-b border-[#3a2c20] bg-[#130e0a] shrink-0">
        {(
          [
            {
              id: 'flags',
              label: 'Red Flags',
              icon: ShieldAlert,
              badge: contradictionCount > 0 ? contradictionCount : undefined,
            },
            { id: 'path', label: 'Link', icon: GitBranch },
            { id: 'ask', label: 'Ask', icon: MessageSquare },
            { id: 'ingest', label: 'Ingest', icon: FilePlus2 },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => onTabChange(tab.id)}
              className={`relative py-2.5 px-1 flex flex-col items-center gap-1 text-[11px] font-medium border-b-2 transition cursor-pointer ${
                isActive
                  ? 'border-red-500 text-[#faf2e1] bg-[#211912]'
                  : 'border-transparent text-[#9c876f] hover:text-[#e7dac2] hover:bg-[#1c1510]'
              }`}
            >
              <div className="relative">
                <Icon
                  className={`w-4 h-4 ${isActive ? 'text-red-400' : 'text-[#8f7b65]'}`}
                />
                {'badge' in tab && tab.badge !== undefined && (
                  <span className="absolute -top-1.5 -right-2.5 min-w-[16px] h-4 px-1 rounded-full bg-red-600 text-white text-[10px] font-bold flex items-center justify-center shadow">
                    {tab.badge}
                  </span>
                )}
              </div>
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Tab Body */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-4">
        {/* === RED FLAGS TAB === */}
        {activeTab === 'flags' && (
          <>
            {isDemoCase && !leakedMemoIngested && (
              <div className="rounded-xl border border-red-500/40 bg-gradient-to-br from-[#2d1412] to-[#1e1610] p-3.5 space-y-2.5 shadow-inner">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-red-300 font-typewriter text-xs tracking-wide">
                    <FileWarning className="w-4 h-4 shrink-0" />
                    <span>CASE BRIEFING</span>
                  </div>
                  <span className="detective-stamp text-[8px] px-1.5 py-0.5 text-amber-300 border-amber-400/60">
                    DEMO
                  </span>
                </div>
                <p className="text-xs text-[#e5d6be] leading-relaxed">
                  5 public filings pinned with{' '}
                  <strong className="text-[#faf2e1]">0 conflicts</strong>. Drop the leaked
                  whistleblower memo to trigger contradictions and expose the hidden
                  3-hop money trail.
                </p>
                <button
                  onClick={onDropLeakedMemo}
                  disabled={busyAction !== null}
                  className="w-full py-2 px-3 rounded-lg text-xs font-semibold bg-red-700 hover:bg-red-600 text-[#fff7ed] border border-red-400/30 transition cursor-pointer disabled:opacity-50"
                >
                  {busyAction === 'memo'
                    ? 'Pinning Memo to Board...'
                    : 'Drop Leaked Memo (Live Reveal)'}
                </button>
              </div>
            )}

            {/* Contradictions */}
            <section className="space-y-2">
              <h3 className="font-typewriter text-[11px] uppercase tracking-wider text-red-400 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5" />
                Contradictions ({redFlags?.contradictions.length ?? 0})
              </h3>

              {!redFlags || redFlags.contradictions.length === 0 ? (
                <div className="rounded-xl border border-[#3a2c20] bg-[#1e1711] p-3 text-xs text-[#9c876f]">
                  No direct contradictions flagged across current filings yet.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {redFlags.contradictions.map((c, idx) => (
                    <button
                      key={idx}
                      onClick={() =>
                        onHighlight(
                          c.highlight_node_ids,
                          [`${c.claim1_id}__CONTRADICTS__${c.claim2_id}`],
                          `Conflict: ${c.reason.slice(0, 68)}`
                        )
                      }
                      className="w-full text-left rounded-xl border border-red-500/45 bg-red-950/35 hover:bg-red-950/55 p-3 space-y-2 transition cursor-pointer"
                    >
                      <div className="text-xs font-semibold text-red-200 leading-snug">
                        {c.reason}
                      </div>
                      <div className="space-y-1.5 text-[11px]">
                        <div className="rounded-lg bg-[#18120d]/90 p-2 border border-[#3c2d20]">
                          <div className="text-[10px] font-semibold text-amber-300 mb-0.5">
                            {c.doc1_title || 'Document 1'}
                          </div>
                          <div className="text-[#e8dcc6]">“{c.claim1_statement}”</div>
                        </div>
                        <div className="rounded-lg bg-[#18120d]/90 p-2 border border-red-900/60">
                          <div className="text-[10px] font-semibold text-red-300 mb-0.5">
                            {c.doc2_title || 'Document 2'}
                          </div>
                          <div className="text-[#e8dcc6]">“{c.claim2_statement}”</div>
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </section>

            {/* Bridge Intermediaries */}
            <section className="space-y-2">
              <h3 className="font-typewriter text-[11px] uppercase tracking-wider text-amber-400 flex items-center gap-1.5">
                <Network className="w-3.5 h-3.5" />
                Key Intermediaries ({redFlags?.bridges.length ?? 0})
              </h3>
              <div className="space-y-2">
                {(redFlags?.bridges ?? []).map((b) => (
                  <button
                    key={b.node_id}
                    onClick={() => {
                      onHighlight(
                        [b.node_id, ...b.neighbor_ids],
                        [],
                        `Key Hub: ${b.name} (${b.degree} direct leads)`
                      );
                      onSelectNode(b.node_id);
                    }}
                    className="w-full text-left rounded-xl dossier-paper border hover:border-amber-500/50 p-2.5 transition cursor-pointer"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#faf2e1]">
                        {b.name}
                      </span>
                      <span className="text-[10px] font-mono-code px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                        {b.degree} links
                      </span>
                    </div>
                    {b.role && (
                      <div className="text-[11px] text-[#a89074] mt-0.5">{b.role}</div>
                    )}
                    <div className="text-[11px] text-amber-200/80 mt-1">{b.reason}</div>
                  </button>
                ))}
              </div>
            </section>

            {/* Single-Source Claims */}
            <section className="space-y-2">
              <h3 className="font-typewriter text-[11px] uppercase tracking-wider text-teal-400">
                Single-Source Claims ({redFlags?.single_source_claims.length ?? 0})
              </h3>
              <div className="space-y-1.5">
                {(redFlags?.single_source_claims ?? []).map((sc) => (
                  <button
                    key={sc.claim_id}
                    onClick={() => {
                      onHighlight(
                        sc.highlight_node_ids,
                        [],
                        `Uncorroborated Claim (${sc.doc_title || '1 source'})`
                      );
                      onSelectNode(sc.claim_id);
                    }}
                    className="w-full text-left rounded-xl dossier-paper border hover:border-teal-500/40 p-2.5 text-xs transition cursor-pointer"
                  >
                    <div className="text-[#ede1cc] leading-snug">“{sc.statement}”</div>
                    <div className="text-[10px] text-[#a89074] mt-1 flex items-center gap-1">
                      <FileText className="w-3 h-3 text-teal-400 shrink-0" />
                      <span className="truncate">{sc.doc_title || 'Single source'}</span>
                    </div>
                  </button>
                ))}
              </div>
            </section>
          </>
        )}

        {/* === HIDDEN LINK FINDER TAB === */}
        {activeTab === 'path' && (
          <div className="space-y-3.5">
            <div className="space-y-2">
              <p className="text-xs text-[#b59e82] leading-relaxed">
                Pick any two pinned cards and Relate pulls the taut red string tracing the
                shortest financial &amp; investigative trail between them.
              </p>

              {/* Quick Presets: Harborview presets only on Demo; dynamic entity presets on custom cases */}
              {isDemoCase ? (
                <div className="flex flex-wrap gap-1.5">
                  <button
                    onClick={() => {
                      onPathSourceChange('person_marcus_vance');
                      onPathTargetChange('org_bluewater_holdings');
                      onTracePath('person_marcus_vance', 'org_bluewater_holdings');
                    }}
                    className="text-[11px] px-2.5 py-1 rounded-lg bg-red-600/20 hover:bg-red-600/35 text-red-200 border border-red-500/40 cursor-pointer transition"
                  >
                    Vance → Bluewater (Money Trail)
                  </button>
                  <button
                    onClick={() => {
                      onPathSourceChange('person_marcus_vance');
                      onPathTargetChange('person_victor_chen');
                      onTracePath('person_marcus_vance', 'person_victor_chen');
                    }}
                    className="text-[11px] px-2.5 py-1 rounded-lg bg-[#251c14] hover:bg-[#33261b] text-[#e5d6be] border border-[#4a3726] cursor-pointer transition"
                  >
                    Vance → Victor Chen
                  </button>
                </div>
              ) : (
                entityNodes.length >= 2 && (
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      onClick={() => {
                        const a = entityNodes[0].id;
                        const b = entityNodes[entityNodes.length - 1].id;
                        onPathSourceChange(a);
                        onPathTargetChange(b);
                        onTracePath(a, b);
                      }}
                      className="text-[11px] px-2.5 py-1 rounded-lg bg-red-600/20 hover:bg-red-600/35 text-red-200 border border-red-500/40 cursor-pointer transition truncate max-w-full"
                    >
                      {entityNodes[0].name} → {entityNodes[entityNodes.length - 1].name}
                    </button>
                  </div>
                )
              )}
            </div>

            <div className="space-y-2.5 rounded-xl dossier-paper border p-3">
              <div>
                <label className="block font-typewriter text-[10px] uppercase tracking-wider text-[#b59e82] mb-1">
                  Pin A (Start)
                </label>
                <select
                  value={pathSource}
                  onChange={(e) => onPathSourceChange(e.target.value)}
                  className="w-full rounded-lg bg-[#140f0b] border border-[#4a3726] px-2.5 py-2 text-xs text-[#f3ead8] focus:outline-none focus:border-red-500"
                >
                  {entityNodes.map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.name} ({n.label})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-typewriter text-[10px] uppercase tracking-wider text-[#b59e82] mb-1">
                  Pin B (Target)
                </label>
                <select
                  value={pathTarget}
                  onChange={(e) => onPathTargetChange(e.target.value)}
                  className="w-full rounded-lg bg-[#140f0b] border border-[#4a3726] px-2.5 py-2 text-xs text-[#f3ead8] focus:outline-none focus:border-red-500"
                >
                  {entityNodes.map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.name} ({n.label})
                    </option>
                  ))}
                </select>
              </div>

              <button
                onClick={() => onTracePath()}
                disabled={busyAction !== null || !pathSource || !pathTarget}
                className="w-full py-2 px-3 rounded-lg text-xs font-semibold bg-red-700 hover:bg-red-600 text-white border border-red-400/30 flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 transition"
              >
                <GitBranch className="w-3.5 h-3.5" />
                {busyAction === 'path' ? 'Tracing Red String...' : 'Trace Hidden Link'}
              </button>
            </div>

            {pathResult && (
              <div className="space-y-2.5">
                <div
                  className={`rounded-xl p-3 text-xs border ${
                    pathResult.found
                      ? 'bg-red-950/40 border-red-500/45 text-red-100'
                      : 'bg-[#1e1711] border-[#3a2c20] text-[#a89074]'
                  }`}
                >
                  <div className="font-semibold leading-snug">{pathResult.summary}</div>
                </div>

                {pathResult.steps.map((step, i) => (
                  <div
                    key={i}
                    className="rounded-xl dossier-paper border p-2.5 text-xs space-y-1.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono-code text-[10px] font-bold uppercase tracking-wider text-red-400">
                        Hop {i + 1} · {step.rel_type.replace(/_/g, ' ')}
                      </span>
                      {step.amount && (
                        <span className="font-mono-code text-[11px] font-semibold text-emerald-400">
                          {step.amount}
                        </span>
                      )}
                    </div>
                    <div className="text-[#faf2e1] font-medium">
                      <button
                        onClick={() => onSelectNode(step.source_id)}
                        className="hover:text-amber-300 cursor-pointer"
                      >
                        {step.source_name}
                      </button>{' '}
                      <span className="text-[#8a7661]">→</span>{' '}
                      <button
                        onClick={() => onSelectNode(step.target_id)}
                        className="hover:text-amber-300 cursor-pointer"
                      >
                        {step.target_name}
                      </button>
                    </div>
                    {step.quote && (
                      <p className="text-[11px] text-[#dfd1ba] italic border-l-2 border-red-500/50 pl-2 leading-relaxed">
                        “{step.quote}”
                      </p>
                    )}
                    {step.doc_title && (
                      <button
                        onClick={() => step.doc_id && onSelectNode(step.doc_id)}
                        className="inline-flex items-center gap-1 text-[10px] text-amber-300/90 hover:text-amber-200 cursor-pointer"
                      >
                        <FileText className="w-3 h-3" />
                        {step.doc_title}
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* === ASK THE CASE TAB === */}
        {activeTab === 'ask' && (
          <div className="flex flex-col h-full space-y-3">
            <form onSubmit={handleAskSubmit} className="space-y-2">
              <div className="relative">
                <textarea
                  rows={2}
                  value={questionInput}
                  onChange={(e) => setQuestionInput(e.target.value)}
                  placeholder="Interrogate the caseboard..."
                  className="w-full rounded-xl bg-[#201812] border border-[#4a3726] px-3 py-2 pr-10 text-xs text-[#f3ead8] placeholder:text-[#8a7661] focus:outline-none focus:border-red-500 resize-none"
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      handleAskSubmit(e);
                    }
                  }}
                />
                <button
                  type="submit"
                  disabled={busyAction !== null || !questionInput.trim()}
                  className="absolute right-2 bottom-2 p-1.5 rounded-lg bg-red-700 hover:bg-red-600 text-white disabled:opacity-40 cursor-pointer transition"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {starterQuestions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={busyAction !== null}
                    onClick={() => onAsk(q)}
                    className="text-left text-[11px] px-2.5 py-1 rounded-lg bg-[#201812] hover:bg-[#2c2118] text-[#dfd0b6] border border-[#3e2f22] cursor-pointer transition"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </form>

            {busyAction === 'ask' && (
              <div className="rounded-xl dossier-paper border p-3 text-xs text-[#e5d6be] flex items-center gap-2 animate-pulse">
                <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                Cross-checking Relate graph &amp; transcripts...
              </div>
            )}

            <div className="space-y-3">
              {askHistory.map((item, idx) => (
                <div
                  key={idx}
                  className="rounded-xl dossier-paper border p-3 space-y-2.5 text-xs"
                >
                  <div className="font-semibold text-amber-300">{item.question}</div>
                  <FormattedAnswer text={item.response.answer} />
                  {item.response.citations.length > 0 && (
                    <div className="pt-2 border-t border-[#3a2c20] space-y-1">
                      <div className="font-typewriter text-[10px] uppercase tracking-wider text-[#9c876f]">
                        Cited Case Files
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {item.response.citations.map((cit) => (
                          <button
                            key={cit.doc_id}
                            onClick={() => onSelectNode(cit.doc_id)}
                            className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded bg-amber-500/10 text-amber-200 border border-amber-500/30 hover:bg-amber-500/20 cursor-pointer"
                          >
                            <FileText className="w-3 h-3" />
                            {cit.doc_title}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                  {item.response.highlight_node_ids.length > 0 && (
                    <button
                      onClick={() =>
                        onHighlight(
                          item.response.highlight_node_ids,
                          [],
                          `Spotlight: "${item.question.slice(0, 48)}"`
                        )
                      }
                      className="text-[11px] font-medium text-red-400 hover:text-red-300 cursor-pointer"
                    >
                      Spotlight {item.response.highlight_node_ids.length} pinned cards →
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* === INGEST DOCUMENTS TAB === */}
        {activeTab === 'ingest' && (
          <div className="space-y-4">
            {/* Multi-File Upload (.pdf / .txt / .md) — Primary Real-World Workflow */}
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragOverZone(true);
              }}
              onDragLeave={() => setDragOverZone(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOverZone(false);
                const dropped = Array.from(e.dataTransfer.files || []).filter((f) =>
                  /\.(pdf|txt|md)$/i.test(f.name)
                );
                if (dropped.length > 0) onIngestFiles(dropped);
              }}
              className={`rounded-xl border border-dashed p-4 text-center space-y-2 transition ${
                dragOverZone
                  ? 'border-amber-400 bg-amber-950/30'
                  : 'border-[#5c4530] hover:border-amber-400/60 bg-[#1e1711]'
              }`}
            >
              <Upload className="w-5 h-5 text-amber-400 mx-auto" />
              <div className="text-xs font-semibold text-[#f3ead8]">
                Upload One or Multiple PDFs / Docs
              </div>
              <p className="text-[11px] text-[#9c876f] leading-relaxed">
                Drop or select multiple <code className="font-mono-code">.pdf</code>,{' '}
                <code className="font-mono-code">.txt</code>, or{' '}
                <code className="font-mono-code">.md</code> files—entities, trails &amp;
                conflicts cross-link automatically across files in Relate.
              </p>
              <button
                onClick={() => uploadRef.current?.click()}
                disabled={busyAction !== null}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-red-700 hover:bg-red-600 text-white border border-red-400/30 cursor-pointer disabled:opacity-50 transition"
              >
                {busyAction === 'ingest' ? 'Extracting & Cross-Linking...' : 'Choose Files'}
              </button>
              <input
                ref={uploadRef}
                type="file"
                accept=".txt,.md,.pdf"
                multiple
                className="hidden"
                onChange={(e) => {
                  const list = e.target.files ? Array.from(e.target.files) : [];
                  if (list.length > 0) onIngestFiles(list);
                  e.target.value = '';
                }}
              />
            </div>

            {/* Paste Custom Text */}
            <form
              onSubmit={handleTextIngestSubmit}
              className={`space-y-2.5 rounded-xl dossier-paper border p-3 transition-all ${
                pulseForm ? 'ring-2 ring-amber-400 border-amber-400' : ''
              }`}
            >
              <div className="font-typewriter text-xs text-[#f3ead8]">
                Paste Article, Memo, or Filing
              </div>
              <input
                ref={titleInputRef}
                type="text"
                required
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
                placeholder="Document title (e.g. Offshore Registry Extract)"
                className="w-full rounded-lg bg-[#140f0b] border border-[#4a3726] px-2.5 py-1.5 text-xs text-[#f3ead8] placeholder:text-[#8a7661] focus:outline-none focus:border-amber-500"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="date"
                  value={docDate}
                  onChange={(e) => setDocDate(e.target.value)}
                  className="rounded-lg bg-[#140f0b] border border-[#4a3726] px-2 py-1.5 text-xs text-[#e5d6be] focus:outline-none focus:border-amber-500"
                />
                <input
                  type="text"
                  value={docSourceType}
                  onChange={(e) => setDocSourceType(e.target.value)}
                  placeholder="Source type"
                  className="rounded-lg bg-[#140f0b] border border-[#4a3726] px-2 py-1.5 text-xs text-[#e5d6be] focus:outline-none focus:border-amber-500"
                />
              </div>
              <textarea
                rows={5}
                required
                minLength={10}
                value={docText}
                onChange={(e) => setDocText(e.target.value)}
                placeholder="Paste investigative notes, news excerpts, or financial records..."
                className="w-full rounded-lg bg-[#140f0b] border border-[#4a3726] px-2.5 py-2 text-xs text-[#f3ead8] placeholder:text-[#8a7661] focus:outline-none focus:border-amber-500 resize-y"
              />
              <button
                type="submit"
                disabled={busyAction !== null || !docTitle.trim() || docText.trim().length < 10}
                className="w-full py-2 px-3 rounded-lg text-xs font-semibold bg-amber-700 hover:bg-amber-600 text-[#fffbeb] cursor-pointer disabled:opacity-40 transition"
              >
                {busyAction === 'ingest' ? 'Extracting & Pinning to .rl...' : 'Pin Text Into Relate'}
              </button>
            </form>

            {/* Case Management & Optional Demo Controls */}
            {isDemoCase ? (
              <div className="rounded-xl border border-red-500/40 bg-red-950/25 p-3 space-y-2">
                <div className="font-typewriter text-xs text-red-200 flex items-center gap-1.5">
                  <FileWarning className="w-4 h-4 text-red-400" />
                  HARBORVIEW SAMPLE CONTROLS
                </div>
                <p className="text-[11px] text-[#e5d6be] leading-relaxed">
                  Pin the holdback whistleblower memo to reveal conflicts &amp; the $350K
                  trust wire, or clear the board for your own investigation.
                </p>
                <div className="flex gap-2">
                  <button
                    onClick={onDropLeakedMemo}
                    disabled={busyAction !== null || leakedMemoIngested}
                    className="flex-1 py-1.5 px-2.5 rounded-lg text-xs font-semibold bg-red-700 hover:bg-red-600 text-white disabled:opacity-40 cursor-pointer transition"
                  >
                    {leakedMemoIngested ? 'Memo Pinned ✓' : 'Drop Leaked Memo'}
                  </button>
                  <button
                    onClick={onResetDemo}
                    disabled={busyAction !== null}
                    title="Reset back to the 5-document Harborview sample case"
                    className="py-1.5 px-2.5 rounded-lg text-xs font-medium bg-[#291f17] hover:bg-[#382a1f] text-[#efe3cd] border border-[#4f3b2a] flex items-center gap-1 cursor-pointer disabled:opacity-40"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Reset
                  </button>
                </div>
                <button
                  onClick={onNewBlankCase}
                  disabled={busyAction !== null}
                  className="w-full py-1.5 px-2.5 rounded-lg text-xs font-medium bg-[#1a130e] hover:bg-[#2a1f16] text-[#dfd0b6] border border-[#4a3726] flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 transition"
                >
                  <Eraser className="w-3.5 h-3.5 text-red-400" />
                  Start Blank Investigation
                </button>
              </div>
            ) : (
              <div className="rounded-xl border border-[#3a2c20] bg-[#1a130e] p-3 space-y-2">
                <div className="font-typewriter text-[11px] text-[#b59e82]">
                  CASEBOARD CONTROLS
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={onNewBlankCase}
                    disabled={busyAction !== null || nodes.length === 0}
                    className="flex-1 py-1.5 px-2.5 rounded-lg text-xs font-medium bg-[#241b13] hover:bg-[#31251b] text-[#dfd0b6] border border-[#4a3726] flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 transition"
                  >
                    <Eraser className="w-3.5 h-3.5 text-red-400" />
                    Clear Board
                  </button>
                  <button
                    onClick={onResetDemo}
                    disabled={busyAction !== null}
                    className="flex-1 py-1.5 px-2.5 rounded-lg text-xs font-medium bg-[#241b13] hover:bg-[#31251b] text-[#dfd0b6] border border-[#4a3726] flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 transition"
                  >
                    <RotateCcw className="w-3.5 h-3.5 text-amber-400" />
                    Load Sample
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  );
};
