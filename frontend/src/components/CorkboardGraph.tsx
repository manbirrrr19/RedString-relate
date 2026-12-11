import React, { useEffect, useMemo, useRef, useState } from 'react';
import cytoscape, { type Core, type ElementDefinition } from 'cytoscape';
import {
  Eye,
  EyeOff,
  FilePlus2,
  Filter,
  Maximize2,
  RefreshCw,
  RotateCcw,
  Search,
  Tag,
  Upload,
  X,
} from 'lucide-react';
import type { GraphEdge, GraphNode } from '../types';
import { PIN_SPRITES } from '../utils/pinSprites';

interface CorkboardGraphProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedNodeId: string | null;
  highlightNodeIds: string[];
  highlightEdgeIds: string[];
  highlightBanner?: string | null;
  onSelectNode: (nodeId: string) => void;
  onClearHighlight: () => void;
  onOpenIngest: () => void;
  onUploadFiles: (files: File[]) => void;
  onLoadSampleCase: () => void;
}

const ALL_LABELS = ['Person', 'Organization', 'Event', 'Claim', 'Document'] as const;

const LABEL_META: Record<
  string,
  { bgClass: string; borderClass: string; dotClass: string; kindHint: string }
> = {
  Person: {
    bgClass: 'bg-[#1f2937]/90 text-blue-200',
    borderClass: 'border-blue-400/50',
    dotClass: 'bg-blue-400',
    kindHint: 'Polaroids',
  },
  Organization: {
    bgClass: 'bg-[#2a1f36]/90 text-violet-200',
    borderClass: 'border-violet-400/50',
    dotClass: 'bg-violet-400',
    kindHint: 'Folders',
  },
  Event: {
    bgClass: 'bg-[#332414]/90 text-amber-200',
    borderClass: 'border-amber-400/50',
    dotClass: 'bg-amber-400',
    kindHint: 'Slips',
  },
  Claim: {
    bgClass: 'bg-[#132c29]/90 text-teal-200',
    borderClass: 'border-teal-400/50',
    dotClass: 'bg-teal-400',
    kindHint: 'Notes',
  },
  Document: {
    bgClass: 'bg-[#27221d]/90 text-[#e4d6be]',
    borderClass: 'border-[#a89578]/50',
    dotClass: 'bg-[#cbd5e1]',
    kindHint: 'Clippings',
  },
};

const HOT_EDGE_TYPES = new Set([
  'PAID',
  'TRANSFERRED_TO',
  'CONTROLS',
  'SECRETLY_MET',
  'SUBCONTRACTED_TO',
]);

function compactNodeLabel(n: GraphNode): string {
  if (n.label === 'Claim') {
    const words = n.name.replace(/^["“]|["”]$/g, '').split(/\s+/);
    const short = words.slice(0, 5).join(' ');
    return words.length > 5 ? `${short}…` : short;
  }
  if (n.label === 'Document') {
    return n.name.length > 22 ? n.name.slice(0, 20) + '…' : n.name;
  }
  return n.name.length > 25 ? n.name.slice(0, 23) + '…' : n.name;
}

export const CorkboardGraph: React.FC<CorkboardGraphProps> = ({
  nodes,
  edges,
  selectedNodeId,
  highlightNodeIds,
  highlightEdgeIds,
  highlightBanner,
  onSelectNode,
  onClearHighlight,
  onOpenIngest,
  onUploadFiles,
  onLoadSampleCase,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const emptyUploadRef = useRef<HTMLInputElement>(null);
  const [dragOverBoard, setDragOverBoard] = useState(false);

  const [visibleLabels, setVisibleLabels] = useState<Set<string>>(
    () => new Set(['Person', 'Organization', 'Event'])
  );
  const [showAllEdgeLabels, setShowAllEdgeLabels] = useState(false);
  const [isolateHighlight, setIsolateHighlight] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [hoverInfo, setHoverInfo] = useState<string | null>(null);

  const hasHighlight = highlightNodeIds.length > 0 || highlightEdgeIds.length > 0;

  useEffect(() => {
    if (!hasHighlight) {
      setIsolateHighlight(false);
    }
  }, [hasHighlight]);

  const contradictingNodeIds = useMemo(() => {
    const set = new Set<string>();
    for (const e of edges) {
      if (e.type === 'CONTRADICTS') {
        set.add(e.source);
        set.add(e.target);
      }
    }
    return set;
  }, [edges]);

  const labelCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const n of nodes) {
      counts[n.label] = (counts[n.label] || 0) + 1;
    }
    return counts;
  }, [nodes]);

  const searchMatches = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return nodes
      .filter((n) => n.name.toLowerCase().includes(q) || n.label.toLowerCase().includes(q))
      .slice(0, 6);
  }, [nodes, searchQuery]);

  const elements = useMemo<ElementDefinition[]>(() => {
    const hlNodeSet = new Set(highlightNodeIds);
    const visibleNodeSet = new Set<string>();
    const nodeDefs: ElementDefinition[] = [];

    for (const n of nodes) {
      const isHighlighted = hasHighlight && hlNodeSet.has(n.id);
      if (isolateHighlight && hasHighlight) {
        if (!isHighlighted) continue;
      } else {
        const allowTempSurface = isHighlighted && n.label !== 'Document';
        if (!visibleLabels.has(n.label) && !allowTempSurface) continue;
      }

      visibleNodeSet.add(n.id);
      const isContradicted = contradictingNodeIds.has(n.id);
      const subtitle = String(
        n.properties?.role || n.properties?.org_type || n.properties?.source_type || n.label
      );
      nodeDefs.push({
        data: {
          id: n.id,
          label: compactNodeLabel(n),
          fullName: n.name,
          subtitle,
          entityType: n.label,
        },
        classes: [
          `type-${n.label.toLowerCase()}`,
          isContradicted ? 'contradicted-node' : '',
        ]
          .filter(Boolean)
          .join(' '),
      });
    }

    const edgeDefs: ElementDefinition[] = [];
    for (const e of edges) {
      if (!visibleNodeSet.has(e.source) || !visibleNodeSet.has(e.target)) continue;
      const amount = e.properties?.amount ? ` · ${String(e.properties.amount)}` : '';
      const classes: string[] = [];
      if (e.type === 'CONTRADICTS') classes.push('contradicts-edge');
      else if (HOT_EDGE_TYPES.has(e.type)) classes.push('hot-edge');
      else if (e.type === 'MENTIONS' || e.type === 'ASSERTS' || e.type === 'ABOUT') {
        classes.push('meta-edge');
      }
      edgeDefs.push({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          label: `${e.type.replace(/_/g, ' ')}${amount}`,
          relType: e.type,
        },
        classes: classes.join(' '),
      });
    }

    return [...nodeDefs, ...edgeDefs];
  }, [
    nodes,
    edges,
    visibleLabels,
    contradictingNodeIds,
    isolateHighlight,
    hasHighlight,
    highlightNodeIds,
  ]);

  const runLayout = (cy: Core, animate = true) => {
    const count = cy.nodes().length;
    cy.layout({
      name: 'cose',
      animate,
      animationDuration: 420,
      padding: 85,
      nodeRepulsion: () => (count > 14 ? 85000 : 62000),
      idealEdgeLength: () => (count > 14 ? 215 : 185),
      nodeOverlap: 54,
      componentSpacing: 130,
      edgeElasticity: () => 120,
      gravity: 0.12,
      numIter: 900,
    }).run();
  };

  useEffect(() => {
    if (!containerRef.current) return;

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      minZoom: 0.35,
      maxZoom: 2.3,
      wheelSensitivity: 0.22,
      style: [
        // Base pinned artifact card
        {
          selector: 'node',
          style: {
            shape: 'rectangle',
            'background-opacity': 0,
            'background-fit': 'contain',
            'background-clip': 'none',
            'border-width': 0,
            label: 'data(label)',
            color: '#f8efdc',
            'font-size': '11.5px',
            'font-weight': 600,
            'font-family': 'Inter, ui-sans-serif, system-ui, sans-serif',
            'text-valign': 'bottom',
            'text-halign': 'center',
            'text-margin-y': 6,
            'text-background-color': '#18110b',
            'text-background-opacity': 0.92,
            'text-background-padding': '4px',
            'text-background-shape': 'roundrectangle',
            'text-border-color': '#5c432c',
            'text-border-width': 1,
            'text-border-opacity': 0.85,
            'text-wrap': 'wrap',
            'text-max-width': '138px',
            width: 68,
            height: 76,
            'overlay-opacity': 0,
            'transition-property': 'opacity, text-opacity',
            'transition-duration': 180,
          },
        },
        {
          selector: 'node.type-person',
          style: {
            'background-image': PIN_SPRITES.person,
            width: 68,
            height: 78,
          },
        },
        {
          selector: 'node.type-organization',
          style: {
            'background-image': PIN_SPRITES.organization,
            width: 78,
            height: 68,
          },
        },
        {
          selector: 'node.type-event',
          style: {
            'background-image': PIN_SPRITES.event,
            width: 74,
            height: 66,
          },
        },
        {
          selector: 'node.type-claim',
          style: {
            'background-image': PIN_SPRITES.claim,
            width: 64,
            height: 66,
            'font-size': '10.5px',
            color: '#fef08a',
          },
        },
        {
          selector: 'node.type-document',
          style: {
            'background-image': PIN_SPRITES.document,
            width: 64,
            height: 72,
            'font-size': '10px',
            color: '#e5dac3',
          },
        },
        {
          selector: 'node.contradicted-node',
          style: {
            'background-image': PIN_SPRITES.claimConflict,
            width: 72,
            height: 72,
            color: '#fecdd3',
            'text-border-color': '#dc2626',
          },
        },

        // Routine connections: warm hemp twine string
        {
          selector: 'edge',
          style: {
            width: 2.1,
            'line-color': '#d8b991',
            'target-arrow-color': '#d8b991',
            'target-arrow-shape': 'triangle',
            'arrow-scale': 0.8,
            'curve-style': 'bezier',
            opacity: 0.72,
            label: '',
            'font-size': '9.5px',
            'font-weight': 600,
            'font-family': 'IBM Plex Mono, ui-monospace, monospace',
            color: '#fdf6e7',
            'text-rotation': 'autorotate',
            'text-background-color': '#1b130c',
            'text-background-opacity': 0.95,
            'text-background-padding': '3px',
            'text-background-shape': 'roundrectangle',
            'text-border-color': '#6b4c31',
            'text-border-width': 1,
            'text-border-opacity': 0.85,
            'text-margin-y': -8,
            'overlay-opacity': 0,
            'transition-property': 'opacity, line-color, width',
            'transition-duration': 180,
          },
        },
        {
          selector: 'edge.show-label',
          style: {
            label: 'data(label)',
          },
        },
        // Key financial / secret links: taut red detective yarn!
        {
          selector: 'edge.hot-edge',
          style: {
            width: 3,
            'line-color': '#dc2626',
            'target-arrow-color': '#dc2626',
            opacity: 0.92,
            'text-border-color': '#dc2626',
          },
        },
        // Contradictions: bold dashed crimson yarn with stamped label
        {
          selector: 'edge.contradicts-edge',
          style: {
            width: 3.6,
            'line-style': 'dashed',
            'line-dash-pattern': [8, 5],
            'line-color': '#ef4444',
            'target-arrow-color': '#ef4444',
            'source-arrow-color': '#ef4444',
            'source-arrow-shape': 'triangle',
            opacity: 1,
            label: 'CONFLICT',
            color: '#fecdd3',
            'text-background-color': '#450a0a',
            'text-border-color': '#ef4444',
          },
        },
        {
          selector: 'edge.meta-edge',
          style: {
            width: 1.3,
            'line-style': 'dotted',
            'line-color': '#b69774',
            'target-arrow-color': '#b69774',
            opacity: 0.45,
          },
        },

        // Hover & selected-node incident focus
        {
          selector: 'edge.hovered',
          style: {
            label: 'data(label)',
            width: 3.6,
            'line-color': '#fbbf24',
            'target-arrow-color': '#fbbf24',
            color: '#fef3c7',
            'text-border-color': '#f59e0b',
            opacity: 1,
            'z-index': 30,
          },
        },
        {
          selector: 'edge.incident',
          style: {
            label: 'data(label)',
            width: 3,
            'line-color': '#f59e0b',
            'target-arrow-color': '#f59e0b',
            color: '#fef3c7',
            opacity: 1,
            'z-index': 15,
          },
        },

        // Detective Spotlight Dimming: background fades into shadow with ZERO text clutter
        {
          selector: 'node.dimmed',
          style: {
            opacity: 0.16,
            'text-opacity': 0,
          },
        },
        {
          selector: 'edge.dimmed',
          style: {
            opacity: 0.08,
            label: '',
          },
        },

        // Highlighted Red-String Trail
        {
          selector: 'node.highlighted',
          style: {
            opacity: 1,
            'text-opacity': 1,
            'underlay-color': '#f59e0b',
            'underlay-opacity': 0.25,
            'underlay-padding': 10,
            'underlay-shape': 'round-rectangle',
            'text-border-color': '#ef4444',
            'text-border-width': 1.5,
            'z-index': 20,
          },
        },
        {
          selector: 'edge.highlighted',
          style: {
            opacity: 1,
            width: 4.5,
            'line-color': '#ef4444',
            'target-arrow-color': '#ef4444',
            label: 'data(label)',
            color: '#fff1f2',
            'text-background-color': '#3b090c',
            'text-border-color': '#ef4444',
            'font-size': '10px',
            'z-index': 25,
          },
        },
        {
          selector: 'node.selected-node',
          style: {
            opacity: 1,
            'text-opacity': 1,
            'underlay-color': '#fbbf24',
            'underlay-opacity': 0.34,
            'underlay-padding': 11,
            'underlay-shape': 'round-rectangle',
            'text-border-color': '#fbbf24',
            'text-border-width': 1.5,
            'z-index': 30,
          },
        },
      ],
    });

    runLayout(cy, true);

    cy.on('tap', 'node', (evt) => {
      onSelectNode(evt.target.id());
    });

    cy.on('tap', 'edge', (evt) => {
      const sourceId = evt.target.data('source');
      if (sourceId) onSelectNode(sourceId);
    });

    cy.on('mouseover', 'node', (evt) => {
      const n = evt.target;
      setHoverInfo(`${n.data('fullName')} · ${n.data('subtitle')}`);
    });

    cy.on('mouseout', 'node', () => setHoverInfo(null));

    cy.on('mouseover', 'edge', (evt) => {
      const e = evt.target;
      e.addClass('hovered');
      const sName = e.source().data('fullName') || e.data('source');
      const tName = e.target().data('fullName') || e.data('target');
      setHoverInfo(`${sName} — ${e.data('label')} → ${tName}`);
    });

    cy.on('mouseout', 'edge', (evt) => {
      evt.target.removeClass('hovered');
      setHoverInfo(null);
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [elements, onSelectNode]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;

    cy.elements().removeClass('dimmed highlighted selected-node incident show-label');

    if (showAllEdgeLabels) {
      cy.edges().not('.meta-edge').addClass('show-label');
    }

    if (selectedNodeId) {
      const sel = cy.getElementById(selectedNodeId);
      if (sel.length > 0) {
        sel.addClass('selected-node');
        if (!hasHighlight) {
          sel.connectedEdges().addClass('incident');
        }
      }
    }

    if (!hasHighlight) return;

    const hlNodeSet = new Set(highlightNodeIds);
    const hlEdgeSet = new Set(highlightEdgeIds);

    cy.elements().addClass('dimmed');

    cy.nodes().forEach((n) => {
      if (hlNodeSet.has(n.id())) {
        n.removeClass('dimmed').addClass('highlighted');
      }
    });

    cy.edges().forEach((e) => {
      const s = e.data('source');
      const t = e.data('target');
      const explicitMatch = hlEdgeSet.has(e.id());
      const endpointMatch = hlEdgeSet.size === 0 && hlNodeSet.has(s) && hlNodeSet.has(t);
      if (explicitMatch || endpointMatch) {
        e.removeClass('dimmed').addClass('highlighted');
        e.source().removeClass('dimmed').addClass('highlighted');
        e.target().removeClass('dimmed').addClass('highlighted');
      }
    });

    const highlightedEles = cy.elements('.highlighted');
    if (highlightedEles.length > 0) {
      cy.animate({
        fit: { eles: highlightedEles, padding: 100 },
        duration: 360,
      });
    }
  }, [highlightNodeIds, highlightEdgeIds, selectedNodeId, showAllEdgeLabels, hasHighlight]);

  const toggleLabel = (lbl: string) => {
    setVisibleLabels((prev) => {
      const next = new Set(prev);
      if (next.has(lbl)) {
        if (next.size > 1) next.delete(lbl);
      } else {
        next.add(lbl);
      }
      return next;
    });
  };

  const handleJumpToNode = (node: GraphNode) => {
    setSearchQuery('');
    if (!visibleLabels.has(node.label)) {
      setVisibleLabels((prev) => new Set(prev).add(node.label));
    }
    onSelectNode(node.id);
    setTimeout(() => {
      const cy = cyRef.current;
      if (!cy) return;
      const ele = cy.getElementById(node.id);
      if (ele.length > 0) {
        cy.animate({ center: { eles: ele }, zoom: 1.2, duration: 320 });
      }
    }, 60);
  };

  const handleFit = () => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.animate({ fit: { eles: cy.elements(), padding: 80 }, duration: 280 });
  };

  const handleRelayout = () => {
    if (cyRef.current) runLayout(cyRef.current, true);
  };

  return (
    <div
      className="relative flex-1 h-full corkboard-bg overflow-hidden"
      onDragOver={(e) => {
        e.preventDefault();
        if (!dragOverBoard) setDragOverBoard(true);
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setDragOverBoard(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDragOverBoard(false);
        const dropped = Array.from(e.dataTransfer.files || []).filter((f) =>
          /\.(pdf|txt|md)$/i.test(f.name)
        );
        if (dropped.length > 0) onUploadFiles(dropped);
      }}
    >
      {/* Drag-and-drop multi-PDF overlay */}
      {dragOverBoard && (
        <div className="pointer-events-none absolute inset-4 z-40 rounded-2xl border-2 border-dashed border-amber-400 bg-[#18120d]/85 backdrop-blur-sm flex items-center justify-center">
          <div className="text-center space-y-1.5">
            <Upload className="w-8 h-8 text-amber-400 mx-auto" />
            <div className="font-typewriter text-base text-[#f8eedb]">
              Drop PDF, TXT, or Markdown Files to Pin
            </div>
            <div className="text-xs text-[#cbb89d]">
              Multiple files are cross-linked automatically in Relate
            </div>
          </div>
        </div>
      )}
      {/* Subtle Detective Spotlight lamp dimmer overlay when a trail is active */}
      {hasHighlight && (
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_62%_58%_at_50%_48%,transparent_25%,rgba(10,6,3,0.45)_100%)] z-[1] transition-opacity duration-300" />
      )}

      {/* Cytoscape Corkboard Canvas */}
      <div ref={containerRef} className="w-full h-full relative z-[2]" />

      {/* Clean Empty Corkboard State */}
      {nodes.length === 0 && (
        <div className="absolute inset-0 z-10 flex items-center justify-center p-6 pointer-events-none">
          <div className="pointer-events-auto max-w-md w-full rounded-2xl border border-[#5a432d] bg-[#18120d]/92 backdrop-blur-md p-6 text-center shadow-2xl shadow-black/80 space-y-3.5">
            <div className="w-10 h-10 rounded-full bg-gradient-to-br from-red-500 to-red-800 mx-auto flex items-center justify-center shadow-lg ring-2 ring-red-400/30">
              <span className="w-2.5 h-2.5 rounded-full bg-red-100/80" />
            </div>
            <h2 className="font-typewriter text-lg text-[#f8eedb] tracking-wide">
              Blank Caseboard Ready
            </h2>
            <p className="text-xs text-[#cbb89d] leading-relaxed">
              This is a fresh, empty Relate (<code className="font-mono-code text-amber-200">.rl</code>)
              graph. Paste an article or upload a PDF/TXT file to start pinning people,
              organizations, and leads—or reload the Harborview demo anytime.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
              <button
                onClick={() => emptyUploadRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-red-700 hover:bg-red-600 text-white border border-red-400/30 cursor-pointer transition"
              >
                <Upload className="w-3.5 h-3.5" />
                Upload PDFs / Docs
              </button>
              <input
                ref={emptyUploadRef}
                type="file"
                accept=".txt,.md,.pdf"
                multiple
                className="hidden"
                onChange={(e) => {
                  const list = e.target.files ? Array.from(e.target.files) : [];
                  if (list.length > 0) onUploadFiles(list);
                  e.target.value = '';
                }}
              />
              <button
                onClick={onOpenIngest}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-amber-700 hover:bg-amber-600 text-[#fffbeb] border border-amber-400/30 cursor-pointer transition"
              >
                <FilePlus2 className="w-3.5 h-3.5" />
                Paste Text
              </button>
              <button
                onClick={onLoadSampleCase}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-[#291f17] hover:bg-[#382a1f] text-[#efe3cd] border border-[#4f3b2a] cursor-pointer transition"
              >
                <RotateCcw className="w-3.5 h-3.5 text-amber-400" />
                Load Sample Case
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Top-Left Toolbar: Pushpin Legend Filters + Quick Search */}
      <div className="absolute top-4 left-4 right-36 flex flex-wrap items-center gap-2 z-10 pointer-events-none">
        <div className="flex flex-wrap items-center gap-1.5 bg-[#18120d]/90 border border-[#4a3726] backdrop-blur-md px-2 py-1.5 rounded-xl pointer-events-auto shadow-xl">
          {ALL_LABELS.map((lbl) => {
            const active = visibleLabels.has(lbl);
            const meta = LABEL_META[lbl];
            const count = labelCounts[lbl] || 0;
            return (
              <button
                key={lbl}
                onClick={() => toggleLabel(lbl)}
                title={`Toggle ${lbl}s (${meta.kindHint})`}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium border transition cursor-pointer ${
                  active
                    ? `${meta.bgClass} ${meta.borderClass}`
                    : 'bg-[#221a13]/70 text-[#8a7661] border-transparent hover:text-[#d8c8b0]'
                }`}
              >
                <span
                  className={`w-2.5 h-2.5 rounded-full shadow-inner ring-1 ring-black/40 ${
                    active ? meta.dotClass : 'bg-[#5c4a3a]'
                  }`}
                />
                {lbl}s
                <span className="opacity-70">{count}</span>
              </button>
            );
          })}
        </div>

        {/* Quick Search */}
        <div className="relative pointer-events-auto">
          <div className="flex items-center gap-1.5 bg-[#18120d]/90 border border-[#4a3726] backdrop-blur-md rounded-xl px-2.5 py-1.5 shadow-xl">
            <Search className="w-3.5 h-3.5 text-[#a89074]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Find pinned card..."
              className="w-28 focus:w-44 transition-all bg-transparent text-xs text-[#f3ead8] placeholder:text-[#8a7661] focus:outline-none"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                className="text-[#8a7661] hover:text-[#f3ead8] cursor-pointer"
              >
                <X className="w-3 h-3" />
              </button>
            )}
          </div>
          {searchMatches.length > 0 && (
            <div className="absolute left-0 mt-1.5 w-64 rounded-xl bg-[#1a130e]/95 border border-[#5c432c] shadow-2xl overflow-hidden z-30">
              {searchMatches.map((m) => (
                <button
                  key={m.id}
                  onClick={() => handleJumpToNode(m)}
                  className="w-full text-left px-3 py-2 text-xs hover:bg-[#2b2017] flex items-center justify-between gap-2 cursor-pointer border-b border-[#33261b] last:border-0"
                >
                  <span className="text-[#f3ead8] truncate">{m.name}</span>
                  <span className="text-[10px] text-[#a89074] shrink-0">{m.label}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Top-Right Board Controls */}
      <div className="absolute top-4 right-4 flex items-center gap-1.5 z-10">
        <button
          onClick={() => setShowAllEdgeLabels((v) => !v)}
          title={
            showAllEdgeLabels
              ? 'Hide string tags (show only on hover/selection)'
              : 'Show all string tags'
          }
          className={`inline-flex items-center gap-1.5 px-2.5 py-2 rounded-xl text-[11px] font-medium border backdrop-blur-md cursor-pointer transition shadow-xl ${
            showAllEdgeLabels
              ? 'bg-amber-600/25 border-amber-400/60 text-amber-200'
              : 'bg-[#18120d]/90 hover:bg-[#261c14] text-[#d8c8b0] border-[#4a3726]'
          }`}
        >
          <Tag className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Strings</span>
        </button>
        <button
          onClick={handleFit}
          title="Fit corkboard to view"
          className="p-2 rounded-xl bg-[#18120d]/90 hover:bg-[#261c14] text-[#d8c8b0] border border-[#4a3726] backdrop-blur-md cursor-pointer transition shadow-xl"
        >
          <Maximize2 className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={handleRelayout}
          title="Re-pin & re-space cards"
          className="p-2 rounded-xl bg-[#18120d]/90 hover:bg-[#261c14] text-[#d8c8b0] border border-[#4a3726] backdrop-blur-md cursor-pointer transition shadow-xl"
        >
          <RefreshCw className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Detective Spotlight Active Trail Bar */}
      {hasHighlight && (
        <div className="absolute bottom-5 left-1/2 -translate-x-1/2 z-10 max-w-2xl w-[90%] sm:w-auto">
          <div className="flex items-center gap-2.5 px-3.5 py-2 rounded-full bg-[#1a100c]/95 border border-red-500/65 shadow-2xl shadow-black/80 backdrop-blur-md text-xs text-red-100">
            <span className="w-2.5 h-2.5 rounded-full bg-red-500 shadow-[0_0_8px_#ef4444] animate-pulse shrink-0" />
            <span className="truncate font-medium">
              {highlightBanner || `Spotlight on ${highlightNodeIds.length} pinned cards`}
            </span>
            <button
              onClick={() => setIsolateHighlight((v) => !v)}
              title="Clear unrelated cards off the corkboard temporarily"
              className={`inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-1 rounded-full border cursor-pointer shrink-0 transition ${
                isolateHighlight
                  ? 'bg-red-600 text-white border-red-400'
                  : 'bg-[#2a1d15] hover:bg-[#3a281d] text-[#f3ead8] border-[#5c432c]'
              }`}
            >
              {isolateHighlight ? (
                <>
                  <Eye className="w-3 h-3" />
                  Show All
                </>
              ) : (
                <>
                  <Filter className="w-3 h-3" />
                  Isolate
                </>
              )}
            </button>
            <button
              onClick={onClearHighlight}
              className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-1 rounded-full bg-red-500/20 hover:bg-red-500/40 text-red-100 cursor-pointer shrink-0 transition"
            >
              <X className="w-3 h-3" />
              Clear
            </button>
          </div>
        </div>
      )}

      {/* Bottom-Left Hover Readout */}
      <div className="absolute bottom-4 left-4 hidden sm:flex items-center gap-2 pointer-events-none text-[11px] bg-[#18120d]/90 px-3 py-1.5 rounded-lg border border-[#4a3726] backdrop-blur-md shadow-xl max-w-md truncate z-10">
        {hoverInfo ? (
          <span className="truncate font-medium text-amber-200">{hoverInfo}</span>
        ) : (
          <span className="text-[#9e8970] flex items-center gap-1.5">
            <EyeOff className="w-3 h-3" />
            Hover any red string to inspect · Click any pinned card for case dossier
          </span>
        )}
      </div>
    </div>
  );
};
