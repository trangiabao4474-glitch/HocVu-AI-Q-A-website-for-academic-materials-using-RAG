import { useEffect, useRef, useState } from 'react';
import {
  AlertCircle, ArrowUpRight, Award, BookOpen, CalendarDays, CircleCheck,
  CloudUpload, Coins, FileText, FolderOpen, GraduationCap, History, Lightbulb,
  Layers, LoaderCircle, MessagesSquare, Network, Search, Send, ShieldCheck, Sparkles, Trash2, X,
} from 'lucide-react';
import type { RetrievalMethod, SessionStateResponse } from '@shared/types';
import {
  activateSampleDocuments, askQuestion, clearSessionDocuments, EmptySessionError,
  fetchSessionState, removeSessionDocument, session, uploadPdfDocuments,
} from '../api';
import { methodLabels } from '@shared/types';
import { Answer, type Entry } from './Answer';

const suggestions = [
  { icon: GraduationCap, color: 'blue', text: 'Mỗi học kỳ chính được đăng ký tối đa bao nhiêu tín chỉ?' },
  { icon: Award, color: 'purple', text: 'Cần GPA bao nhiêu để nhận học bổng mức Giỏi?' },
  { icon: CalendarDays, color: 'green', text: 'Hồ sơ xin bảo lưu kết quả học tập gồm những gì?' },
  { icon: Coins, color: 'orange', text: 'Rút học phần khi nào được hoàn 100% học phí?' },
];

const sampleNames: Record<string, string> = {
  'sample-dang-ky-hoc-phan': 'Đăng ký học phần',
  'sample-bao-luu-ket-qua': 'Bảo lưu kết quả học tập',
  'sample-hoc-bong': 'Học bổng khuyến khích',
};

const message = (error: unknown) => error instanceof Error && !(error instanceof TypeError)
  ? error.message : 'Không thể kết nối với máy chủ. Vui lòng thử lại.';

export function QaTab() {
  const [state, setState] = useState<SessionStateResponse | null>(null);
  const [operation, setOperation] = useState<'loading' | 'upload' | 'update' | 'ask' | null>('loading');
  const [docError, setDocError] = useState('');
  const [queryError, setQueryError] = useState('');
  const [dragging, setDragging] = useState(false);
  const [question, setQuestion] = useState('');
  const [method, setMethod] = useState<RetrievalMethod>('bm25');
  const [history, setHistory] = useState<Entry[]>([]);
  const [selected, setSelected] = useState<Entry | null>(null);
  const historyDialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const docs = state?.documents ?? [];
  const isSample = state?.usingSampleData;
  const uploadLimit = state?.maxUploadSizeMb ?? 15;
  const busy = !!operation;
  const asking = operation === 'ask';
  const canAsk = !busy && docs.length > 0;

  function updateCorpus(next: SessionStateResponse) {
    setState(next);
    setQueryError('');
    setSelected(null);
    setHistory([]);
  }

  async function changeDocuments(action: () => Promise<SessionStateResponse>, loading = false) {
    if (busy) return;
    setOperation(loading ? 'loading' : 'update');
    setDocError('');
    try {
      updateCorpus(await action());
    } catch (err) {
      setDocError(message(err));
    } finally {
      setOperation(null);
    }
  }

  const initialRequest = useRef<Promise<SessionStateResponse> | null>(null);
  useEffect(() => {
    const request = initialRequest.current ??= session.isNew
      ? activateSampleDocuments(session.id, true)
      : fetchSessionState(session.id);
    let active = true;
    request.then(next => {
      if (active) setState(next);
    }).catch(error => {
      if (active) setDocError(message(error));
    }).finally(() => {
      initialRequest.current = null;
      if (active) setOperation(null);
    });
    return () => { active = false; };
  }, []);

  // Only refresh service status. A slow poll must never restore a deleted document.
  useEffect(() => {
    if (state?.embeddingStatus.status !== 'loading') return;
    let stopped = false;
    let timer: number;
    async function poll() {
      try {
        const status = await fetchSessionState(session.id);
        if (stopped) return;
        setState(prev => prev && { ...prev, embeddingStatus: status.embeddingStatus, ollamaStatus: status.ollamaStatus });
        if (status.embeddingStatus.status !== 'loading') return;
      } catch { /* A temporary disconnect can recover on the next poll. */ }
      if (!stopped) timer = window.setTimeout(poll, 3000);
    }
    timer = window.setTimeout(poll, 2000);
    return () => { stopped = true; window.clearTimeout(timer); };
  }, [state?.embeddingStatus.status]);

  async function upload(files: File[]) {
    if (busy || !files.length) return;
    const normalizedName = (file: File) => file.name.normalize('NFC').trim().replace(/\s+/g, ' ');
    const replacing = files.some(f => docs.some(doc => doc.docName === normalizedName(f)));
    if (replacing && !window.confirm('Thay thế các tệp trùng tên và xóa lịch sử hỏi đáp hiện tại?')) return;
    setDocError('');
    setOperation('upload');
    const errors: string[] = [];
    // Files with the same name must reach the API together to avoid replacing each other.
    const groups = new Map<string, File[]>();
    try {
      for (const file of files) {
        if (!/\.pdf$/i.test(file.name) || file.size > uploadLimit * 1024 * 1024 || !file.size) {
          errors.push(file.name + ' — Chọn tệp PDF có nội dung, tối đa ' + uploadLimit + ' MB.');
          continue;
        }
        const name = normalizedName(file);
        const batch = groups.get(name) ?? [];
        batch.push(file);
        groups.set(name, batch);
      }
      for (const [name, batch] of groups) {
        try {
          updateCorpus(await uploadPdfDocuments(session.id, batch));
        } catch (err) {
          errors.push(name + ' — ' + message(err));
        }
      }
    } finally {
      setDocError(errors.join('\n'));
      setOperation(null);
    }
  }

  async function ask(text: string, chosen = method) {
    const trimmed = text.trim();
    if (!canAsk || !trimmed) return;
    setQuestion(trimmed);
    setMethod(chosen);
    setQueryError('');
    setOperation('ask');
    try {
      const response = await askQuestion(session.id, trimmed, chosen);
      const entry = { question: trimmed, response, time: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }) };
      setState(prev => prev && { ...prev, embeddingStatus: response.embeddingStatus });
      setHistory(prev => [entry, ...prev].slice(0, 8));
      setSelected(entry);
      setQuestion('');
    } catch (err) {
      if (err instanceof EmptySessionError) {
        setState(null);
        setHistory([]);
        setSelected(null);
      }
      setQueryError(message(err));
    } finally {
      setOperation(null);
    }
  }

  const showSamples = () => {
    if (docs.length && !window.confirm('Thay toàn bộ PDF riêng bằng bộ mẫu và xóa lịch sử hỏi đáp hiện tại?')) return;
    void changeDocuments(() => activateSampleDocuments(session.id, !docs.length));
  };

  return <>
    <section className="banner">
      <h1>Trợ lý học vụ <span>AI</span><Sparkles aria-hidden="true"/></h1>
      <p>Tra cứu quy định học vụ và nhận câu trả lời kèm trích dẫn từ tài liệu của bạn.</p>
    </section>
    <div className="workspace">
      <aside className="panel library" id="library" aria-busy={busy && !asking}>
        <div className="row">
          <h2><FolderOpen/> Tài liệu <span className="count">{docs.length}</span></h2>
          {!!docs.length && <button className="icon" disabled={busy} title="Xóa tất cả tài liệu" aria-label="Xóa tất cả tài liệu" onClick={() => {
            if (window.confirm('Xóa toàn bộ tài liệu và lịch sử hỏi đáp trong phiên này?'))
              void changeDocuments(() => clearSessionDocuments(session.id));
          }}><Trash2/></button>}
        </div>
        <input hidden type="file" multiple accept=".pdf,application/pdf" ref={fileInput}
          onChange={event => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = '';
            void upload(files);
          }}/>
        <button className={'upload' + (dragging ? ' dragging' : '')} disabled={busy}
          onClick={() => fileInput.current?.click()}
          onDragOver={event => { event.preventDefault(); if (!busy) setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={event => {
            event.preventDefault();
            setDragging(false);
            void upload(Array.from(event.dataTransfer.files));
          }}>
          {operation === 'upload' ? <LoaderCircle className="animate-spin"/> : <CloudUpload/>}
          <strong>{operation === 'upload' ? 'Đang đọc PDF…' : dragging ? 'Thả tệp vào đây' : 'Tải lên PDF'}</strong>
          <span>Hoặc kéo thả tệp · Tối đa {uploadLimit} MB/tệp</span>
        </button>
        {docError && <p className="error" role="alert">{docError}</p>}
        {docs.length > 0 && <a className="mobile-docs" href="#questions">Quay lại câu hỏi ↑</a>}
        {operation === 'loading' || operation === 'update' ? <p className="notice" role="status">Đang tải tài liệu…</p> :
          !state && docError ? <button className="secondary" onClick={() => void changeDocuments(() => fetchSessionState(session.id), true)}>Thử kết nối lại</button> :
          <>
            {!!docs.length && <div className="row list-heading">
              <strong>{isSample ? 'Tài liệu mẫu' : 'PDF của bạn'}</strong>
              {isSample && <span>Minh họa</span>}
            </div>}
            <ul className="documents">
              {docs.map(doc => <li key={doc.docId}>
                <span className="file-icon"><FileText/></span>
                <div title={doc.docName}>
                  <strong>{sampleNames[doc.docId] ?? doc.docName}</strong>
                  <small>{doc.pageCount} trang · {doc.chunkCount} đoạn</small>
                </div>
                {doc.isSample ? <CircleCheck className="ready" aria-label="Đã nạp"/> :
                  <button className="icon" disabled={busy} aria-label={'Xóa ' + doc.docName} onClick={() => {
                    if (window.confirm('Xóa ' + doc.docName + ' và lịch sử hỏi đáp hiện tại?'))
                      void changeDocuments(() => removeSessionDocument(session.id, doc.docId));
                  }}><X/></button>}
              </li>)}
            </ul>
            {!isSample && <button className="secondary" disabled={busy} onClick={showSamples}><BookOpen/> Dùng tài liệu mẫu</button>}
          </>}
      </aside>

      <section className="panel qa" id="questions">
        <div className="row">
          <h2><MessagesSquare/> Đặt câu hỏi</h2>
          <button className="minor" onClick={() => historyDialog.current?.showModal()} disabled={busy}><History/> Lịch sử{history.length > 0 && ' (' + history.length + ')'}</button>
        </div>
        <div className="mobile-docs">
          <a href="#library"><FolderOpen/> {docs.length} tài liệu{isSample && ' mẫu'}</a>
          <button onClick={() => fileInput.current?.click()} disabled={busy}><CloudUpload/> {operation === 'upload' ? 'Đang đọc…' : 'Tải lên PDF'}</button>
        </div>
        <form className="composer" onSubmit={event => { event.preventDefault(); void ask(question); }}>
          <textarea aria-label="Câu hỏi học vụ" id="question-input" ref={input} value={question} readOnly={asking}
            placeholder="Nhập câu hỏi học vụ của bạn…"
            onChange={event => setQuestion(event.target.value)}
            onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                void ask(question);
              }
            }}/>
          <div className="row toolbar">
            <div className="methods" role="group" aria-label="Phương pháp truy xuất">
              <button type="button" title="Tìm theo từ khóa" aria-pressed={method === 'bm25'} disabled={asking} onClick={() => setMethod('bm25')}><Search/> BM25</button>
              <button type="button" title="Tìm theo ngữ nghĩa với multilingual-e5-small" aria-pressed={method === 'embedding'} disabled={asking} onClick={() => setMethod('embedding')}><Network/> Semantic</button>
              <button type="button" title="Kết hợp từ khóa và ngữ nghĩa bằng RRF" aria-pressed={method === 'hybrid'} disabled={asking} onClick={() => setMethod('hybrid')}><Layers/> Hybrid</button>
            </div>
            <button type="submit" className="primary" aria-label="Gửi câu hỏi" disabled={!canAsk || !question.trim()}>
              <span>{asking ? 'Đang tìm…' : 'Gửi câu hỏi'}</span>{asking ? <LoaderCircle className="animate-spin"/> : <Send/>}
            </button>
          </div>
        </form>
        <div className="sr-only" role="status">
          {selected && !asking && 'Đã có kết quả cho câu hỏi ' + selected.question}
        </div>
        {method !== 'bm25' && state?.embeddingStatus.status !== 'ready' &&
          <p className="notice">Mô hình ngữ nghĩa {state?.embeddingStatus.status === 'loading' ? 'đang khởi tạo' : 'chưa sẵn sàng'}. Tạm thời dùng BM25.</p>}
        {docError && <p className="error mobile-docs">{docError}</p>}
        {queryError && <p role="alert" className="error"><AlertCircle/> {queryError}</p>}
        {asking ? <div className="pending" role="status"><LoaderCircle className="animate-spin"/> Đang tra cứu trong tài liệu…</div>
        : selected ? <Answer key={history.indexOf(selected)} entry={selected} busy={busy}
            compare={() => void ask(selected.question, selected.response.retrievalMethod === 'bm25' ? 'embedding' : selected.response.retrievalMethod === 'embedding' ? 'hybrid' : 'bm25')}
            reset={() => { setSelected(null); setQueryError(''); input.current?.focus(); }}/>
        : !docs.length && !busy ? <div className="pending">Tải lên PDF hoặc <button className="minor" onClick={showSamples}>dùng tài liệu mẫu</button> để bắt đầu.</div>
        : <section className="suggestions">
            <h3><Lightbulb/> Câu hỏi gợi ý</h3>
            <div className="suggestion-grid">
              {suggestions.map(({ icon: Icon, text, color }) =>
                <button key={text} disabled={!canAsk} onClick={() => void ask(text)}>
                  <span className={'topic ' + color}><Icon/></span><span>{text}</span><ArrowUpRight/>
                </button>)}
            </div>
          </section>}
      </section>
    </div>
    <footer><ShieldCheck/> {isSample ? 'Tài liệu mẫu chỉ dùng để minh họa. Hãy đối chiếu với quy định chính thức của trường.' :
      'Hãy kiểm tra nguồn trích dẫn trước khi sử dụng câu trả lời.'}</footer>

    <dialog ref={historyDialog} aria-labelledby="history-title">
      <div className="row">
        <h2 id="history-title"><History/> Lịch sử hỏi đáp</h2>
        <button className="icon" aria-label="Đóng" onClick={() => historyDialog.current?.close()}><X/></button>
      </div>
      {!history.length && <p className="notice">Chưa có câu hỏi nào trong phiên này.</p>}
      {history.map((entry, i) => <button className="history-item" key={i} onClick={() => {
        setSelected(entry);
        setMethod(entry.response.requestedMethod);
        setQueryError('');
        historyDialog.current?.close();
      }}>
        <small>{entry.time} · {methodLabels[entry.response.retrievalMethod]}</small>
        {entry.question}
      </button>)}
    </dialog>
  </>;
}

