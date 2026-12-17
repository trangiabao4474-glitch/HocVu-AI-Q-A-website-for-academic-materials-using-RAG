import { useEffect, useState } from 'react';
import { BarChart3, Clock3, Download, Loader2, Play, RefreshCw, Search } from 'lucide-react';
import type { EvaluationReport, EvalMethodResult } from '@shared/types';
import { fetchEvaluationReport, runEvaluationReport } from '../api';

const percent = (v: number | null) => v == null ? '—' : (100 * v).toFixed(1) + '%';
const latency = (v: number | null) => v == null ? '—' : v.toFixed(2) + ' ms';
const metrics = ['recallAt1', 'recallAt3', 'recallAt5'] as const;
const names = ['Recall@1', 'Recall@3', 'Recall@5'];

function MethodDetails({ data }: { data: EvalMethodResult }) {
  return <section className="panel metric-card">
    <h3>{data.label}</h3>
    {data.hits === null ? <p className="notice">{data.errorMessage || 'Chưa đánh giá'}</p> :
      <>
        <dl>
          <div><dt>Đã chấm theo trang</dt><dd>{data.evaluatedCount}/{data.answerableCount}</dd></div>
          <div><dt>Đúng / sai trong top 5</dt><dd>{data.hits} / {data.evaluatedCount - data.hits}</dd></div>
          <div><dt>Hit Rate@5</dt><dd>{percent(data.hitRateAt5)}</dd></div>
          <div><dt>Recall@5 theo 5 đoạn gốc</dt><dd>{percent(data.legacyPageRecallAt5)}</dd></div>
          <div><dt>Từ chối đúng</dt><dd>{data.correctRejections}/{data.outOfScopeCount} · {percent(data.rejectionRate)}</dd></div>
          <div><dt>Từ chối nhầm</dt><dd>{percent(data.falseRejectionRate)}</dd></div>
        </dl>
        <p className="metadata">Sai ở vị trí đầu tiên ({data.errorExamples.length})</p>
        {data.errorExamples.length === 0 ? null :
          data.errorExamples.map(ex => <details key={ex.id}>
            <summary>{ex.id} · {ex.missReason === 'wrong_page' ? 'Sai trang' : 'Sai tài liệu'} · {ex.firstCorrectRank ? 'Đúng ở hạng ' + ex.firstCorrectRank : 'Không tìm thấy'}</summary>
            <p>{ex.question}</p>
            <p><strong>Nguồn đúng</strong> · {ex.expectedDocName} · Trang {ex.expectedPages.join(', ')}</p>
            <ol>{ex.retrievedTop5.map(hit => <li key={hit.chunkId}>
              {hit.docName.replace(' (Dữ liệu minh họa)', '')} · Trang {hit.pageNumber} · {hit.score.toFixed(4)}
            </li>)}</ol>
          </details>)}
      </>}
  </section>;
}

export function EvalTab() {
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [action, setAction] = useState<'load' | 'run' | 'csv' | null>('load');
  const [error, setError] = useState('');
  const [metric, setMetric] = useState<typeof metrics[number]>('recallAt1');
  const rows = report ? Object.values(report.methods) : [];

  useEffect(() => {
    let active = true;
    fetchEvaluationReport().then(data => { if (active) setReport(data); })
      .catch(() => { if (active) setError('Không thể đọc báo cáo. Hãy kiểm tra kết nối máy chủ.'); })
      .finally(() => { if (active) setAction(null); });
    return () => { active = false; };
  }, []);

  async function perform(next: 'load' | 'run' | 'csv') {
    setAction(next);
    setError('');
    try {
      if (next === 'csv') {
        const response = await fetch('/api/eval/csv');
        if (!response.ok) throw new Error('Chưa thể xuất CSV. Hãy tải lại kết quả.');
        const url = URL.createObjectURL(await response.blob());
        const link = document.createElement('a');
        link.href = url;
        link.download = 'hocvu-evaluation.csv';
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      } else {
        setReport(await (next === 'load' ? fetchEvaluationReport() : runEvaluationReport()));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể tải kết quả.');
    } finally {
      setAction(null);
    }
  }

  return <div className="evaluation">
    <section className="panel">
      <div className="row">
        <h2><BarChart3/> Đánh giá truy xuất</h2>
        <div className="eval-actions">
          <button className="primary" disabled={!!action} onClick={() => perform('run')}>
            {action === 'run' ? <Loader2 className="animate-spin"/> : <Play/>}
            {action === 'run' ? 'Đang đánh giá…' : 'Chạy đánh giá'}
          </button>
          <button className="secondary" disabled={!!action} onClick={() => perform('load')}>
            <RefreshCw className={action === 'load' ? 'animate-spin' : ''}/> Tải lại kết quả
          </button>
          <button className="secondary" disabled={!!action || !report?.generatedAt} onClick={() => perform('csv')}>
            <Download/> Xuất CSV
          </button>
        </div>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {report && <>
        <p className="eval-info">{report.datasetName} · <b>{report.totalQuestions} câu</b> ({report.categories.direct} trực tiếp, {report.categories.paraphrase} diễn đạt lại, {report.categories.out_of_scope} ngoài phạm vi)</p>
        <div className="metadata eval-info">
          <Search size={16}/> {report.modelName} {report.device && '· ' + report.device.toUpperCase()}
          {report.chunkCount != null && ' · ' + report.chunkCount + ' đoạn'}
          {report.generatedAt && <><Clock3 size={16}/> {new Date(report.generatedAt).toLocaleString('vi-VN')} · {((report.durationMs ?? 0)/1000).toFixed(2)} giây</>}
        </div>
      </>}
    </section>
    {report && !report.generatedAt && <p className="notice">Chọn “Chạy đánh giá” để tạo báo cáo đầu tiên.</p>}
    {report?.generatedAt && <>
      <section className="panel results">
        <div className="row">
          <h3>So sánh theo trang</h3>
          <div className="methods" aria-label="Chỉ số biểu đồ" role="group">{metrics.map((m, i) =>
            <button key={m} aria-pressed={metric === m} onClick={() => setMetric(m)}>{names[i]}</button>)}</div>
        </div>
        <div className="chart">{rows.map(m => <div key={m.method}>
          <b>{m.label}</b>
          <div className="track"><div className={m.method} style={{width: ((m[metric] ?? 0) * 100) + '%'}}/></div>
          <strong>{percent(m[metric])}</strong>
        </div>)}</div>
        <div className="overflow-x-auto" role="region" aria-label="Bảng chỉ số truy xuất" tabIndex={0}>
          <table><thead><tr>{['Phương pháp', ...names, 'MRR', 'Trung bình', 'P95'].map(n => <th key={n}>{n}</th>)}</tr></thead>
          <tbody>{rows.map(m => <tr key={m.method}>
            <th>{m.label}</th>
            {metrics.map(k => <td key={k}>{percent(m[k])}</td>)}
            <td>{m.mrr?.toFixed(3) ?? '—'}</td><td>{latency(m.averageLatencyMs)}</td><td>{latency(m.p95LatencyMs)}</td>
          </tr>)}</tbody></table>
        </div>
        <p className="metadata">Mỗi trang chỉ được tính một lần. MRR đo thứ hạng của trang đúng đầu tiên. Thời gian truy xuất không bao gồm khâu tạo câu trả lời bằng Ollama.</p>
      </section>
      <div className="metric-grid">{rows.map(m => <MethodDetails key={m.method} data={m}/>)}</div>
    </>}
  </div>;
}
