# Hướng dẫn trình bày HocVu AI khi phỏng vấn

## Demo trong hai phút

1. Mở tab Hỏi đáp. Nếu phiên đang trống, chọn **Dùng tài liệu mẫu**. Ba PDF này là dữ liệu minh họa.
2. Chọn **Hybrid** và hỏi “Mẫu đơn xin bảo lưu kết quả học tập có mã gì?”. Mở **Nguồn đối chiếu** để kiểm tra **HV-BL01** ở trang 2. Chỉ ra phần nội dung PDF và phần câu trả lời do Qwen sinh.
3. Hỏi “Hôm nay thời tiết Đà Nẵng như thế nào?”. Giải thích vì sao bộ lọc có thể dừng trước khi gọi Ollama.
4. Mở **Đánh giá truy xuất**, đổi từ Recall@5 sang Recall@1. Giải thích vì sao một trang đúng ở hạng bốn vẫn đạt Recall@5 nhưng chỉ đóng góp 0,25 vào MRR.

## Đọc mã theo đường đi của một câu hỏi

| Tệp | Điều cần giải thích |
| --- | --- |
| [pdf_processor.py](../backend/app/services/pdf_processor.py) và [chunking.py](../backend/app/services/chunking.py) | Giữ ranh giới trang để trích dẫn được. Dùng vị trí token trên chuỗi gốc để bảo toàn tiếng Việt. Khoảng chồng lấn giúp giữ ý ở biên đoạn nhưng làm tăng số vector. |
| [session_store.py](../backend/app/services/session_store.py) | Mỗi phiên có khóa ghi riêng. Tạo xong bộ chỉ mục mới rồi mới thay bộ cũ. Khi lỗi, phiên vẫn đọc được dữ liệu trước đó. |
| [bm25_retriever.py](../backend/app/services/bm25_retriever.py) | Tần suất từ, độ dài đoạn và độ hiếm của từ ảnh hưởng thứ hạng. IDF dương tránh mất tín hiệu trong kho chỉ có vài đoạn. |
| [embedding_service.py](../backend/app/services/embedding_service.py) và [vector_store.py](../backend/app/services/vector_store.py) | E5 dùng tiền tố khác nhau cho câu hỏi và đoạn văn. Khi cả hai vector có chuẩn L2 bằng 1, tích vô hướng bằng cosine. FAISS trả chỉ số hàng, ứng dụng dùng hàng đó để lấy đúng metadata. |
| [hybrid_retriever.py](../backend/app/services/hybrid_retriever.py) | RRF cộng điểm theo thứ hạng vì điểm BM25 và cosine có thang đo khác nhau. Đoạn xuất hiện ở hạng 1 và 3 có điểm 1/61 + 1/63. Chỉ cộng một lần cho mỗi danh sách. |
| [rag_pipeline.py](../backend/app/services/rag_pipeline.py) và [ollama_client.py](../backend/app/services/ollama_client.py) | Phân biệt thiếu bằng chứng với lỗi sinh câu trả lời. Kiểm tra JSON và ID, lấy tên tài liệu và số trang từ máy chủ. ID hợp lệ vẫn chưa chứng minh mọi câu do mô hình sinh đều đúng. |
| [metrics.py](../backend/app/evaluation/metrics.py) | Gộp theo tài liệu và trang trước khi lấy K. Tách đánh giá xếp hạng khỏi đánh giá quyết định từ chối. |

## Ba câu hỏi dễ gặp

**Vì sao dùng Hybrid khi BM25 tốt hơn trên bộ mẫu?** BM25 đứng đầu ở 26/32 câu, Semantic và Hybrid ở 24/32. Hybrid đưa cả 32 trang đúng vào ba hạng đầu, còn Semantic đạt 30/32. Đây là kết quả trên chín trang. Muốn chọn cấu hình cho trường khác cần thử trên quy định thực tế, nhiều cách diễn đạt và nhiều câu dễ nhầm hơn.

**Vì sao Recall@5 đạt 100% mà hệ thống vẫn có thể trả lời sai?** Điểm này đo vị trí trang trước bộ lọc. BM25 từ chối nhầm 6/32 câu có đáp án. Hybrid chỉ loại đúng 3/8 câu ngoài phạm vi. Sau truy xuất, mô hình còn có thể hiểu sai đoạn văn. Cần chấm thêm tính đúng đắn và mức độ được nguồn hỗ trợ của từng câu trả lời.

**Nếu được làm thêm một thí nghiệm, bạn sẽ làm gì?** Đóng băng tập kiểm tra, mở rộng tập phát triển với những câu gần chủ đề nhưng không có đáp án. So sánh các ngưỡng theo cả tỷ lệ từ chối nhầm và tỷ lệ bỏ lọt. Đo lại với nhiều tài liệu hơn trước khi kết luận về tốc độ hoặc độ chính xác.
