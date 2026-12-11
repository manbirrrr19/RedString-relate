import { useCallback, useEffect, useState } from 'react';
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { api } from './api';
import { CorkboardGraph } from './components/CorkboardGraph';
import { CypherXRay } from './components/CypherXRay';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { LeftSidebar, type SidebarTab } from './components/LeftSidebar';
import { TopBar } from './components/TopBar';
import type {
  AskResponse,
  CypherLogEntry,
  GraphResponse,
  HealthResponse,
  NodeEvidenceResponse,
  PathResponse,
  RedFlagsResponse,
} from './types';

export function App() {
  const [health, setHealth] = useState<HealthResponse | undefined>();
  const [graph, setGraph] = useState<GraphResponse | null>(null);
  const [redFlags, setRedFlags] = useState<RedFlagsResponse | null>(null);
  const [activeTab, setActiveTab] = useState<SidebarTab>('flags');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [ingestFocusSignal, setIngestFocusSignal] = useState(0);

  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<NodeEvidenceResponse | null>(null);
  const [loadingEvidence, setLoadingEvidence] = useState(false);

  const [highlightNodeIds, setHighlightNodeIds] = useState<string[]>([]);
  const [highlightEdgeIds, setHighlightEdgeIds] = useState<string[]>([]);
  const [highlightBanner, setHighlightBanner] = useState<string | null>(null);

  const [pathSource, setPathSource] = useState('person_marcus_vance');
  const [pathTarget, setPathTarget] = useState('org_bluewater_holdings');
  const [pathResult, setPathResult] = useState<PathResponse | null>(null);

  const [askHistory, setAskHistory] = useState<
    Array<{ question: string; response: AskResponse }>
  >([]);

  const [cypherLogs, setCypherLogs] = useState<CypherLogEntry[]>([]);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [toast, setToast] = useState<{ kind: 'info' | 'error'; text: string } | null>(
    null
  );

  const showToast = useCallback((text: string, kind: 'info' | 'error' = 'info') => {
    setToast({ text, kind });
    setTimeout(() => {
      setToast((curr) => (curr?.text === text ? null : curr));
    }, 4500);
  }, []);

  const refreshCase = useCallback(async (appendLogs = false) => {
    const [g, rf] = await Promise.all([api.getGraph(), api.getRedFlags()]);
    setGraph(g);
    setRedFlags(rf);
    const combined = [...g.cypher_log, ...rf.cypher_log];
    setCypherLogs((prev) => (appendLogs ? [...prev.slice(-20), ...combined] : combined));

    // Keep path dropdowns valid if another .rl file is loaded
    const entityIds = new Set(
      g.nodes
        .filter((n) => n.label === 'Person' || n.label === 'Organization' || n.label === 'Event')
        .map((n) => n.id)
    );
    const firstIds = Array.from(entityIds);
    setPathSource((prev) => (entityIds.has(prev) ? prev : firstIds[0] || ''));
    setPathTarget((prev) =>
      entityIds.has(prev) ? prev : firstIds[Math.min(1, firstIds.length - 1)] || ''
    );
  }, []);

  useEffect(() => {
    api
      .health()
      .then(setHealth)
      .catch(() => {});
    refreshCase(false).catch((err) => showToast(String(err.message || err), 'error'));
  }, [refreshCase, showToast]);

  const handleSelectNode = useCallback(
    async (nodeId: string) => {
      setSelectedNodeId(nodeId);
      setLoadingEvidence(true);
      try {
        const ev = await api.getNodeEvidence(nodeId);
        setEvidence(ev);
        setCypherLogs(ev.cypher_log);
      } catch (err: unknown) {
        showToast(err instanceof Error ? err.message : 'Failed to load node', 'error');
      } finally {
        setLoadingEvidence(false);
      }
    },
    [showToast]
  );

  const handleHighlight = useCallback(
    (nodeIds: string[], edgeIds: string[], banner: string) => {
      setHighlightNodeIds(nodeIds);
      setHighlightEdgeIds(edgeIds);
      setHighlightBanner(banner);
    },
    []
  );

  const handleClearHighlight = useCallback(() => {
    setHighlightNodeIds([]);
    setHighlightEdgeIds([]);
    setHighlightBanner(null);
  }, []);

  const handleTracePath = useCallback(
    async (overrideSrc?: string, overrideTgt?: string) => {
      const src = overrideSrc ?? pathSource;
      const tgt = overrideTgt ?? pathTarget;
      if (!src || !tgt) return;
      setBusyAction('path');
      try {
        const res = await api.findPath(src, tgt);
        setPathResult(res);
        setCypherLogs(res.cypher_log);
        if (res.found) {
          handleHighlight(res.node_ids, res.edge_ids, res.summary);
        } else {
          handleClearHighlight();
          showToast(res.summary, 'info');
        }
      } catch (err: unknown) {
        showToast(err instanceof Error ? err.message : 'Path query failed', 'error');
      } finally {
        setBusyAction(null);
      }
    },
    [pathSource, pathTarget, handleHighlight, handleClearHighlight, showToast]
  );

  const handleSetPathEndpoint = useCallback(
    (side: 'source' | 'target', nodeId: string) => {
      if (side === 'source') setPathSource(nodeId);
      else setPathTarget(nodeId);
      setActiveTab('path');
    },
    []
  );

  const handleDropLeakedMemo = useCallback(async () => {
    setBusyAction('memo');
    try {
      const res = await api.dropLeakedMemo();
      await refreshCase(false);
      setCypherLogs(res.cypher_log);
      const entityOnlyIds = res.highlight_node_ids.filter(
        (id) => !id.startsWith('doc_') && !id.startsWith('claim_')
      );
      handleHighlight(
        entityOnlyIds.length > 0 ? entityOnlyIds : res.highlight_node_ids,
        [],
        `Leaked Memo ingested: +${res.added_relationships} links & ${res.added_contradictions} contradictions flagged!`
      );
      setActiveTab('flags');
      showToast(
        `Smoking-gun memo ingested into Relate! ${res.added_contradictions} contradictions flagged.`
      );
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : 'Failed to drop memo', 'error');
    } finally {
      setBusyAction(null);
    }
  }, [refreshCase, handleHighlight, showToast]);

  const handleResetDemo = useCallback(async () => {
    setBusyAction('reset');
    try {
      await api.resetDemo();
      await refreshCase(false);
      setPathResult(null);
      setAskHistory([]);
      setSelectedNodeId(null);
      setEvidence(null);
      handleClearHighlight();
      showToast('Case reset to initial 5 public filings.');
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : 'Reset failed', 'error');
    } finally {
      setBusyAction(null);
    }
  }, [refreshCase, handleClearHighlight, showToast]);

  const handleNewBlankCase = useCallback(async () => {
    setBusyAction('new');
    try {
      await api.newBlankCase('Untitled Investigation');
      await refreshCase(false);
      setPathResult(null);
      setAskHistory([]);
      setSelectedNodeId(null);
      setEvidence(null);
      handleClearHighlight();
      setActiveTab('ingest');
      showToast('Started a fresh blank .rl corkboard.');
    } catch (err: unknown) {
      showToast(err instanceof Error ? err.message : 'Could not clear board', 'error');
    } finally {
      setBusyAction(null);
    }
  }, [refreshCase, handleClearHighlight, showToast]);

  const handleIngestText = useCallback(
    async (payload: {
      title: string;
      text: string;
      date: string;
      source_type: string;
    }) => {
      setBusyAction('ingest');
      try {
        const res = await api.ingestText(payload);
        await refreshCase(false);
        setCypherLogs(res.cypher_log);
        handleHighlight(
          res.highlight_node_ids,
          [],
          `Extracted "${res.doc_title}" (${res.added_entities} entities, ${res.added_relationships} links)`
        );
        showToast(
          `Ingested "${res.doc_title}" via ${res.mode} (+${res.added_entities} entities, +${res.added_relationships} links).`
        );
      } catch (err: unknown) {
        showToast(err instanceof Error ? err.message : 'Ingestion failed', 'error');
      } finally {
        setBusyAction(null);
      }
    },
    [refreshCase, handleHighlight, showToast]
  );

  const handleIngestFiles = useCallback(
    async (files: File[]) => {
      if (files.length === 0) return;
      setBusyAction('ingest');
      try {
        const res = await api.ingestFiles(files);
        await refreshCase(false);
        setCypherLogs(res.cypher_log);
        const entityOnlyIds = res.highlight_node_ids.filter(
          (id) => !id.startsWith('doc_') && !id.startsWith('claim_')
        );
        if (entityOnlyIds.length > 0 && res.files_processed <= 3) {
          handleHighlight(
            entityOnlyIds,
            [],
            `Pinned ${res.files_processed} file${res.files_processed > 1 ? 's' : ''} (+${res.total_added_entities} entities, +${res.total_added_relationships} links)`
          );
        } else {
          handleClearHighlight();
        }
        const errNote = res.errors.length > 0 ? ` (${res.errors.length} skipped)` : '';
        showToast(
          `Pinned ${res.files_processed} file${res.files_processed > 1 ? 's' : ''} into Relate (+${res.total_added_entities} entities, +${res.total_added_relationships} links${res.total_added_contradictions > 0 ? `, ${res.total_added_contradictions} conflict(s)` : ''})${errNote}.`
        );
      } catch (err: unknown) {
        showToast(err instanceof Error ? err.message : 'File upload failed', 'error');
      } finally {
        setBusyAction(null);
      }
    },
    [refreshCase, handleHighlight, handleClearHighlight, showToast]
  );

  const handleRenameCase = useCallback(
    async (newName: string) => {
      try {
        const g = await api.renameCase(newName);
        setGraph(g);
        showToast(`Renamed investigation to "${g.case_name}".`);
      } catch (err: unknown) {
        showToast(err instanceof Error ? err.message : 'Rename failed', 'error');
      }
    },
    [showToast]
  );

  const handleAsk = useCallback(
    async (question: string) => {
      setBusyAction('ask');
      try {
        const res = await api.askCase(question);
        setAskHistory((prev) => [{ question, response: res }, ...prev]);
        setCypherLogs(res.cypher_log);
        if (res.highlight_node_ids.length > 0) {
          handleHighlight(
            res.highlight_node_ids,
            [],
            `Q&A Subgraph: "${question.slice(0, 56)}"`
          );
        }
      } catch (err: unknown) {
        showToast(err instanceof Error ? err.message : 'Question failed', 'error');
      } finally {
        setBusyAction(null);
      }
    },
    [handleHighlight, showToast]
  );

  const handleImportRl = useCallback(
    async (file: File) => {
      setBusyAction('import');
      try {
        const g = await api.importCaseFile(file);
        setGraph(g);
        const rf = await api.getRedFlags();
        setRedFlags(rf);
        setCypherLogs([...g.cypher_log, ...rf.cypher_log]);
        setSelectedNodeId(null);
        setEvidence(null);
        setPathResult(null);
        handleClearHighlight();
        showToast(`Loaded Relate case "${file.name}" (${g.stats.total_nodes} nodes).`);
      } catch (err: unknown) {
        showToast(err instanceof Error ? err.message : 'Invalid .rl file', 'error');
      } finally {
        setBusyAction(null);
      }
    },
    [handleClearHighlight, showToast]
  );

  return (
    <div className="h-screen w-screen flex flex-col bg-[#14100c] text-[#f3ead8] overflow-hidden select-none">
      <TopBar
        caseName={graph?.case_name || 'The Harborview Transit Contract'}
        activeFile={graph?.active_file || 'active_case.rl'}
        stats={graph?.stats}
        health={health}
        isDemoCase={graph?.is_demo_case ?? false}
        leakedMemoIngested={graph?.leaked_memo_ingested ?? false}
        contradictionCount={redFlags?.contradictions.length ?? 0}
        busyAction={busyAction}
        onDropLeakedMemo={handleDropLeakedMemo}
        onResetDemo={handleResetDemo}
        onNewBlankCase={handleNewBlankCase}
        onUploadFiles={handleIngestFiles}
        onRenameCase={handleRenameCase}
        onImportRl={handleImportRl}
      />

      {/* Main Workspace */}
      <div className="flex-1 flex min-h-0 overflow-hidden relative">
        {sidebarOpen && (
          <LeftSidebar
            activeTab={activeTab}
            onTabChange={setActiveTab}
            nodes={graph?.nodes || []}
            redFlags={redFlags}
            isDemoCase={graph?.is_demo_case ?? false}
            leakedMemoIngested={graph?.leaked_memo_ingested ?? false}
            pathSource={pathSource}
            pathTarget={pathTarget}
            pathResult={pathResult}
            askHistory={askHistory}
            busyAction={busyAction}
            onPathSourceChange={setPathSource}
            onPathTargetChange={setPathTarget}
            onTracePath={handleTracePath}
            onHighlight={handleHighlight}
            onSelectNode={handleSelectNode}
            onAsk={handleAsk}
            onIngestText={handleIngestText}
            onIngestFiles={handleIngestFiles}
            onDropLeakedMemo={handleDropLeakedMemo}
            onResetDemo={handleResetDemo}
            onNewBlankCase={handleNewBlankCase}
            ingestFocusSignal={ingestFocusSignal}
          />
        )}

        <main className="flex-1 flex min-w-0 min-h-0 relative">
          {/* Sidebar collapse/expand pill */}
          <button
            onClick={() => setSidebarOpen((v) => !v)}
            title={sidebarOpen ? 'Hide sidebar for full-screen corkboard' : 'Show investigation sidebar'}
            className="absolute top-16 left-4 z-20 p-2 rounded-xl bg-[#18120d]/90 hover:bg-[#261c14] text-[#d8c8b0] border border-[#4a3726] backdrop-blur-md cursor-pointer transition shadow-xl"
          >
            {sidebarOpen ? (
              <PanelLeftClose className="w-3.5 h-3.5" />
            ) : (
              <PanelLeftOpen className="w-3.5 h-3.5" />
            )}
          </button>

          <CorkboardGraph
            nodes={graph?.nodes || []}
            edges={graph?.edges || []}
            selectedNodeId={selectedNodeId}
            highlightNodeIds={highlightNodeIds}
            highlightEdgeIds={highlightEdgeIds}
            highlightBanner={highlightBanner}
            onSelectNode={handleSelectNode}
            onClearHighlight={handleClearHighlight}
            onOpenIngest={() => {
              setSidebarOpen(true);
              setActiveTab('ingest');
              setIngestFocusSignal((n) => n + 1);
            }}
            onUploadFiles={handleIngestFiles}
            onLoadSampleCase={handleResetDemo}
          />

          <EvidenceDrawer
            evidence={evidence}
            loading={loadingEvidence}
            onClose={() => {
              setSelectedNodeId(null);
              setEvidence(null);
            }}
            onSelectNode={handleSelectNode}
            onSetPathEndpoint={handleSetPathEndpoint}
          />
        </main>

        {/* Floating Toast Notification */}
        {toast && (
          <div className="fixed top-16 right-5 z-50 max-w-sm">
            <div
              className={`px-3.5 py-2.5 rounded-xl text-xs font-medium shadow-2xl border backdrop-blur-md ${
                toast.kind === 'error'
                  ? 'bg-red-950/95 border-red-500/60 text-red-100'
                  : 'bg-[#1c140e]/95 border-amber-500/45 text-[#faf2e1]'
              }`}
            >
              {toast.text}
            </div>
          </div>
        )}
      </div>

      <CypherXRay logs={cypherLogs} />
    </div>
  );
}

export default App;
