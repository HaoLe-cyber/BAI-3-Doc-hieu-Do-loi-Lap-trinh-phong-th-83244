# PTIT - K24 - AI Integration: Lập Trình Phòng Thủ Chống Ảo Tưởng Tham Số (Parameter Illusion Defense)

## Mô tả Bài tập
Trong tích hợp AI (Tool Calling / Function Calling với LLMs), **Ảo tưởng tham số (Parameter Illusion / Parameter Hallucination)** là hiện tượng AI tự nghĩ ra các tham số không tồn tại, truyền sai kiểu dữ liệu, hoặc chèn các chuỗi nguy hiểm vào tham số.

Bài tập này triển khai cơ chế **Lập trình phòng thủ (Defensive Programming)** nâng cao nhằm:
1. **Sanitizing / Stripping**: Tự động phát hiện và loại bỏ các tham số rác/ảo tưởng do LLM bịa ra.
2. **Type Coercion & Bounds Checking**: Ép kiểu dữ liệu an toàn và chặn các giá trị nằm ngoài khoảng cho phép (ví dụ: `limit` quá lớn).
3. **Self-Healing & Fallback**: Tự chữa lành dữ liệu sai định dạng (ví dụ: tự ép kiểu chữ hoa/chữ thường, fallback về giá trị mặc định nếu enum bị hỏng).
4. **Security Sanitization**: Chống các cuộc tấn công chèn lệnh (SQL Injection/Command Injection) qua tham số bị biến dạng.

---

## Cấu trúc Dự án
- `main.py`: Mã nguồn chính triển khai mô hình `DefensiveToolExecutor` kết hợp thư viện `Pydantic` v2.
- `README.md`: Tài liệu hướng dẫn và giải thích giải pháp.

---

## Cách chạy chương trình

### Yêu cầu môi trường
- **Python**: `>= 3.9`
- **Pydantic**: `>= 2.0`

### Các bước thực hiện

1. **Cài đặt thư viện phụ thuộc:**
   ```bash
   pip install pydantic
   ```

2. **Chạy ứng dụng:**
   ```bash
   python main.py
   ```

---

## Giải thích Code Chi tiết

1. **`DatabaseQuerySchema` (Pydantic Model)**:
   - Sử dụng `Field(ge=1, le=100)` để khóa biên dữ liệu đầu vào.
   - Sử dụng `@field_validator('table_name', 'order_by')` để kiểm tra Regex `^[a-zA-Z0-9_]+$`, triệt tiêu rủi ro SQL Injection hoặc chuỗi rác do AI sinh ra.
   - Sử dụng `@field_validator('filter_status')` triển khai cơ chế **Self-Healing**: Nếu AI truyền sai giá trị enum, ứng dụng không bị sập (`crash`) mà ghi log cảnh báo và hạ cấp an toàn (Fallback) về giá trị mặc định `"ACTIVE"`.

2. **`DefensiveToolExecutor`**:
   - **Giai đoạn 1**: Lấy danh sách field hợp lệ từ Schema (`DatabaseQuerySchema.model_fields.keys()`). So sánh và loại bỏ ngay lập tức các tham số ảo tưởng (`hallucinated_keys`).
   - **Giai đoạn 2**: Đưa dictionary đã lọc qua bộ kiểm duyệt `Pydantic`. Bắt lỗi `ValidationError` và trả về thông điệp JSON chuẩn thay vì để chương trình gặp Unhandled Exception.
   - **Giai đoạn 3**: Trả về câu truy vấn/kết quả thực thi an toàn.