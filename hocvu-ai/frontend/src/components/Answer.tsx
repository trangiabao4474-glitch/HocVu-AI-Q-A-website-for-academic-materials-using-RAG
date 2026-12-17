import { useState } from 'react';
import { ArrowLeftRight, BookOpen, Check, ChevronDown, Copy, RotateCcw, Sparkles } from 'lucide-react';
import { methodLabels, type QueryResponse } from '@shared/types';

export interface Entry {
  question: string;
  response: QueryResponse;
  time: string;
}

function highlight(text: string, question: string) {
  const keywords = [...new Set(question.toLowerCase().normalize('NFC').match(/[\p{L}\p{N}]{3,}/gu))].slice(0, 10);
  if (!keywords.length) return text;
  return text.split(new RegExp('(' + keywords.join('|') + ')', 'giu'))
    .map((part, i) => i % 2 ? <mark key={i}>{part}</mark> : part);
}

export function Answer({ entry, busy, compare, reset }: {
  entry: Entry; busy: boolean; compare: () => void; reset: () => void;
}) {
  const [copyStatus, setCopyStatus] = useState('');
  const { question, response: result } = entry;
  const next = result.retrievalMethod === 'bm25' ? 'embedding' : result.retrievalMethod === 'embedding' ? 'hybrid' : 'bm25';
  const top = result.sources[0];
  const extract = result.mode === 'extractive' && top;
  async function copy() {
    const sources = result.sources.map((s, i) =>
      `[${i+1}] ${s.docName} · Trang ${s.pageNumber} · ${s.chunkId}\n${s.content}`).join('\n\n');
    try {
      await navigator.clipboard.writeText([question, result.answer, sources].filter(Boolean).join('\n\n'));
      setCopyStatus('Đã sao chép');
    } catch {
      setCopyStatus('Không thể sao chép');
    }
    window.setTimeout(() => setCopyStatus(''), 2400);
  }

  return <section className="answer">
    <div className="row">
      <h3><Sparkles/> {result.modeLabel}</h3>
      <button className="minor" onClick={reset} disabled={busy}><RotateCcw/> Hỏi câu khác</button>
    </div>
    <div className="metadata">{methodLabels[result.retrievalMethod]} · {result.latencyMs} ms · {entry.time}</div>
    {result.requestedMethod !== result.retrievalMethod &&
      <p className="notice">Mô hình ngữ nghĩa chưa sẵn sàng. Kết quả này dùng từ khóa BM25.</p>}
    {result.reason !== 'generated' && <p className="notice">{result.message}</p>}
    <h4>{question}</h4>
    <p className="excerpt">{extract ? top.content : result.answer}</p>
    {extract && <p className="metadata">{top.docName} · Trang {top.pageNumber}</p>}
    <div className="actions">
      <button className="minor" disabled={busy} onClick={compare}><ArrowLeftRight/> Thử bằng {methodLabels[next]}</button>
      <button className="minor" onClick={copy}>{copyStatus === 'Đã sao chép' ? <Check/> : <Copy/>}
        <span aria-live="polite">{copyStatus || 'Sao chép'}</span>
      </button>
    </div>
    {top && <>
      <h3><BookOpen/> Nguồn đối chiếu ({result.sources.length})</h3>
      {result.sources.map((src, index) => <details key={src.chunkId}>
        <summary><b>{index+1}</b><span>{src.docName} · Trang {src.pageNumber}</span><ChevronDown/></summary>
        <p>{highlight(src.content, question)}</p>
        <p className="metadata">{src.chunkId} · Điểm {src.score.toFixed(4)}</p>
      </details>)}
    </>}
  </section>;
}

