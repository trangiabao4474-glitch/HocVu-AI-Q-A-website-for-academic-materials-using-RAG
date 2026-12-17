import { useEffect, useRef, useState } from 'react';
import { ChartNoAxesColumn, CircleHelp, MessagesSquare, X } from 'lucide-react';
import { QaTab } from './components/QaTab';
import { EvalTab } from './components/EvalTab';

export function App() {
  const [tab, setTab] = useState<'qa' | 'eval'>(() => location.hash === '#evaluation' ? 'eval' : 'qa');
  const [visitedEval, setVisitedEval] = useState(tab === 'eval');
  useEffect(() => {
    const syncTab = () => {
      const evaluation = location.hash === '#evaluation';
      if (evaluation) setVisitedEval(true);
      setTab(evaluation ? 'eval' : 'qa');
    };
    window.addEventListener('hashchange', syncTab);
    return () => window.removeEventListener('hashchange', syncTab);
  }, []);
  const help = useRef<HTMLDialogElement>(null);

  return <>
    <header className="app-header">
      <div className="wrap topbar">
        <button className="brand" onClick={() => { location.hash = ''; }} aria-label="HocVu AI – Hỏi đáp">
          <img src="/logo.svg" alt="" width="42" height="42" />
          <span>HocVu <b>AI</b></span>
        </button>
        <nav aria-label="Chức năng chính">
          <button aria-current={tab === 'qa' ? 'page' : undefined} onClick={() => { location.hash = ''; }}>
            <MessagesSquare/> Hỏi đáp
          </button>
          <button aria-current={tab === 'eval' ? 'page' : undefined} onClick={() => { location.hash = 'evaluation'; }}>
            <ChartNoAxesColumn/> Đánh giá truy xuất
          </button>
        </nav>
        <button className="help" onClick={() => help.current?.showModal()} aria-label="Hướng dẫn sử dụng">
          <CircleHelp/> <span>Hướng dẫn</span>
        </button>
      </div>
    </header>
    <main className="wrap">
      <div hidden={tab !== 'qa'}><QaTab /></div>
      {visitedEval && <div hidden={tab !== 'eval'}><EvalTab /></div>}
    </main>
    <dialog ref={help} aria-labelledby="help-title">
      <div className="row">
        <h2 id="help-title"><CircleHelp/> Hướng dẫn sử dụng</h2>
        <button className="icon" onClick={() => help.current?.close()} aria-label="Đóng"><X/></button>
      </div>
      <ol className="guide">
        <li><strong>Chọn tài liệu.</strong> Ba PDF mẫu chứa quy định giả lập. Để tra cứu quy định của trường bạn, hãy tải PDF có văn bản (mặc định tối đa 15 MB/tệp). Tệp riêng sẽ thay thế bộ mẫu.</li>
        <li><strong>Đặt câu hỏi.</strong> BM25 tìm theo từ khóa. Semantic tìm theo nghĩa. Hybrid kết hợp hai cách bằng thứ hạng của từng đoạn. Nhấn Enter để gửi, Shift + Enter để xuống dòng.</li>
        <li><strong>Kiểm tra nguồn.</strong> Mở từng đoạn trích để xem tên PDF và số trang. Khi không có Ollama, ứng dụng hiển thị nguyên văn đoạn phù hợp nhất.</li>
        <li><strong>Xem lại câu hỏi.</strong> Lịch sử giữ tối đa 8 câu gần đây trong tab này và được xóa khi tải lại trang hoặc thay đổi bộ tài liệu. Phiên tài liệu hết hạn sau thời gian không hoạt động đã cấu hình (mặc định 1 giờ) hoặc khi máy chủ khởi động lại.</li>
      </ol>
    </dialog>
  </>;
}

export default App;

