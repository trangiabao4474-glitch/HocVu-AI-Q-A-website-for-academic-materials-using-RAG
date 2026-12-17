export type RetrievalMethod = 'bm25' | 'embedding' | 'hybrid';

export const methodLabels = { bm25: 'BM25', embedding: 'Semantic', hybrid: 'Hybrid' } as const;

export type ResponseMode = 'ollama' | 'extractive';

export type EmbeddingRuntimeStatus = 'ready' | 'loading' | 'unavailable';

export interface EmbeddingStatusInfo {
  status: EmbeddingRuntimeStatus;
  modelName: string;
  message: string;
}

export interface OllamaStatusInfo {
  available: boolean;
  baseUrl: string;
  modelName: string;
  message: string;
}

export interface DocumentChunk {
  chunkId: string;
  docId: string;
  docName: string;
  pageNumber: number;
  content: string;
  isSample: boolean;
  embedding?: number[];
}

export interface IndexedDocumentSummary {
  docId: string;
  docName: string;
  pageCount: number;
  chunkCount: number;
  isSample: boolean;
  indexedAt: string;
}

export interface SessionStateResponse {
  maxUploadSizeMb: number;
  sessionTtlSeconds: number;
  sessionId: string;
  usingSampleData: boolean;
  documents: IndexedDocumentSummary[];
  totalChunks: number;
  embeddingStatus: EmbeddingStatusInfo;
  ollamaStatus: OllamaStatusInfo;
}

export interface RetrievedSource {
  chunkId: string;
  docId: string;
  docName: string;
  pageNumber: number;
  content: string;
  score: number;
  isSample: boolean;
}

export interface QueryResponse {
  mode: ResponseMode;
  modeLabel: string;
  modelName: string | null;
  requestedMethod: RetrievalMethod;
  retrievalMethod: RetrievalMethod;
  embeddingStatus: EmbeddingStatusInfo;
  answer: string;
  insufficientEvidence: boolean;
  sources: RetrievedSource[];
  latencyMs: number;
  message: string;
  reason: string;
}

export interface EvalErrorExample {
  id: string;
  question: string;
  category: 'direct' | 'paraphrase' | 'out_of_scope';
  expectedDocName: string;
  expectedPages: number[];
  firstCorrectRank: number | null;
  missReason: 'wrong_document' | 'wrong_page';
  retrievedTop5: Array<{
    chunkId: string;
    docName: string;
    pageNumber: number;
    score: number;
  }>;
}

export interface EvalMethodResult {
  method: RetrievalMethod;
  label: string;
  status: 'evaluated' | 'not_evaluated';
  evaluatedCount: number;
  totalQuestions: number;
  answerableCount: number;
  outOfScopeCount: number;
  correctRejections: number | null;
  hits: number | null;
  recallAt1: number | null;
  recallAt3: number | null;
  recallAt5: number | null;
  hitRateAt5: number | null;
  legacyPageRecallAt5: number | null;
  mrr: number | null;
  averageLatencyMs: number | null;
  p95LatencyMs: number | null;
  rejectionRate: number | null;
  falseRejectionRate: number | null;
  docRecallAt5: number | null;
  pageRecallAt5: number | null;
  errorMessage?: string;
  errorExamples: EvalErrorExample[];
}

export interface EvaluationReport {
  generatedAt: string | null;
  durationMs: number | null;
  modelName: string;
  device: string | null;
  chunkCount: number | null;
  categories: Record<string, number>;
  datasetName: string;
  totalQuestions: number;
  methods: {
    bm25: EvalMethodResult;
    embedding: EvalMethodResult;
    hybrid: EvalMethodResult;
  };
}
