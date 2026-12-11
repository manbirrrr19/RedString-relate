export interface CypherLogEntry {
  purpose: string;
  query: string;
  params: Record<string, unknown>;
  duration_ms: number;
  row_count: number;
}

export interface GraphNode {
  id: string;
  label: 'Person' | 'Organization' | 'Event' | 'Document' | 'Claim' | string;
  name: string;
  properties: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  properties: Record<string, unknown>;
}

export interface GraphStats {
  total_nodes: number;
  total_edges: number;
  by_label: Record<string, number>;
}

export interface GraphResponse {
  case_name: string;
  active_file: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: GraphStats;
  is_demo_case: boolean;
  leaked_memo_ingested: boolean;
  cypher_log: CypherLogEntry[];
}

export interface EvidenceQuote {
  doc_id?: string | null;
  doc_title?: string | null;
  doc_date?: string | null;
  relationship: string;
  direction: 'outgoing' | 'incoming';
  other_id: string;
  other_name: string;
  other_label: string;
  quote?: string | null;
  date?: string | null;
  amount?: string | null;
  reason?: string | null;
}

export interface NodeEvidenceResponse {
  node: GraphNode;
  connections: EvidenceQuote[];
  documents: GraphNode[];
  cypher_log: CypherLogEntry[];
}

export interface PathStep {
  source_id: string;
  source_name: string;
  target_id: string;
  target_name: string;
  rel_type: string;
  quote?: string | null;
  doc_id?: string | null;
  doc_title?: string | null;
  amount?: string | null;
  date?: string | null;
}

export interface PathResponse {
  found: boolean;
  source_id: string;
  target_id: string;
  hops: number;
  node_ids: string[];
  edge_ids: string[];
  steps: PathStep[];
  summary: string;
  cypher_log: CypherLogEntry[];
}

export interface ContradictionFlag {
  claim1_id: string;
  claim1_statement: string;
  doc1_id?: string | null;
  doc1_title?: string | null;
  claim2_id: string;
  claim2_statement: string;
  doc2_id?: string | null;
  doc2_title?: string | null;
  reason: string;
  severity: 'high' | 'medium';
  highlight_node_ids: string[];
}

export interface BridgeFlag {
  node_id: string;
  name: string;
  label: string;
  role?: string | null;
  degree: number;
  neighbor_types: string[];
  neighbor_ids: string[];
  reason: string;
}

export interface SingleSourceClaimFlag {
  claim_id: string;
  statement: string;
  doc_id?: string | null;
  doc_title?: string | null;
  about_names: string[];
  highlight_node_ids: string[];
}

export interface RedFlagsResponse {
  contradictions: ContradictionFlag[];
  bridges: BridgeFlag[];
  single_source_claims: SingleSourceClaimFlag[];
  total_flags: number;
  cypher_log: CypherLogEntry[];
}

export interface IngestResponse {
  doc_id: string;
  doc_title: string;
  mode: 'gemini' | 'demo_fixture' | 'heuristic';
  added_entities: number;
  added_relationships: number;
  added_claims: number;
  added_contradictions: number;
  highlight_node_ids: string[];
  cypher_log: CypherLogEntry[];
}

export interface BatchIngestResponse {
  files_processed: number;
  results: IngestResponse[];
  errors: string[];
  total_added_entities: number;
  total_added_relationships: number;
  total_added_claims: number;
  total_added_contradictions: number;
  highlight_node_ids: string[];
  cypher_log: CypherLogEntry[];
}

export interface Citation {
  doc_id: string;
  doc_title: string;
  quote?: string | null;
}

export interface AskResponse {
  answer: string;
  citations: Citation[];
  highlight_node_ids: string[];
  mode: 'gemini' | 'graph_fallback';
  cypher_log: CypherLogEntry[];
}

export interface HealthResponse {
  status: string;
  relate_version: string;
  active_case: string;
  gemini_configured: boolean;
  gemini_model: string;
}
