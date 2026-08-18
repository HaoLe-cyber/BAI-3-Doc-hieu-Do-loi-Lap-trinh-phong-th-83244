import logging
import re
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field, ValidationError, field_validator

# Cấu hình logging để theo dõi các hành vi phòng thủ (Defensive Audit Logs)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(message)s"
)


class DatabaseQuerySchema(BaseModel):
    """
    Schema định nghĩa và kiểm duyệt tham số đầu vào cho Tool Query Database.
    Sử dụng Pydantic để thực hiện Defensive Validation (Lập trình phòng thủ).
    """
    table_name: str = Field(..., description="Tên bảng dữ liệu cần truy vấn")
    limit: int = Field(default=10, ge=1, le=100, description="Số lượng bản ghi (tối đa 100)")
    order_by: str = Field(default="id", description="Cột được sắp xếp")
    filter_status: Optional[str] = Field(default="ACTIVE", description="Trạng thái lọc dữ liệu")

    @field_validator('table_name', 'order_by')
    @classmethod
    def sanitize_sql_identifiers(cls, v: str) -> str:
        """
        [Phòng thủ] Chống Ảo tưởng Tham số & Lỗi SQL Injection.
        Chỉ cho phép ký tự alnum và dấu gạch dưới.
        """
        if not re.match(r"^[a-zA-Z0-9_]+$", v):
            raise ValueError(f"Tham số identifier '{v}' chứa ký tự không hợp lệ hoặc nguy hiểm.")
        return v.lower()

    @field_validator('filter_status')
    @classmethod
    def normalize_and_fallback_status(cls, v: Optional[str]) -> str:
        """
        [Phòng thủ - Tự chữa lành (Self-healing)]:
        Nếu AI/User truyền tham số bị ảo tưởng (sai enum), hệ thống tự quy về mặc định an toàn
        thay vì crash ứng dụng.
        """
        allowed_statuses = {"ACTIVE", "INACTIVE", "PENDING"}
        if not v:
            return "ACTIVE"
        
        v_upper = str(v).strip().upper()
        if v_upper not in allowed_statuses:
            logging.warning(
                f"[DEFENSIVE WARNING] Tham số ảo tưởng 'filter_status={v}' không nằm trong {allowed_statuses}. "
                f"Tự động fallback về 'ACTIVE'."
            )
            return "ACTIVE"
        return v_upper


class DefensiveToolExecutor:
    """
    Lớp thực thi Tool an toàn, ngăn chặn các tham số rác/ảo tưởng do AI tạo ra.
    """

    @classmethod
    def execute_query_tool(cls, raw_params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Thực thi truy vấn dữ liệu với lớp bảo vệ phòng thủ.
        
        :param raw_params: Dictionary chứa các tham số thô (có thể bị bẩn/ảo tưởng từ LLM)
        :return: Kết quả xử lý hoặc thông báo lỗi chuẩn hóa
        """
        logging.info(f"Nhận request thô: {raw_params}")

        # --- BƯỚC 1: Lọc bỏ các tham số bị ảo tưởng (Unknown/Hallucinated Parameters) ---
        valid_keys = DatabaseQuerySchema.model_fields.keys()
        
        # Nhận diện tham số rác do AI tự bịa ra
        hallucinated_keys = set(raw_params.keys()) - set(valid_keys)
        if hallucinated_keys:
            logging.warning(
                f"[DEFENSIVE SANITIZATION] Phát hiện và loại bỏ các tham số ảo tưởng: {hallucinated_keys}"
            )

        # Chỉ giữ lại tham số hợp lệ trong Schema
        filtered_params = {k: v for k, v in raw_params.items() if k in valid_keys}

        # --- BƯỚC 2: Kiểm duyệt kiểu dữ liệu & Giá trị (Validation & Type Coercion) ---
        try:
            validated_params = DatabaseQuerySchema(**filtered_params)
        except ValidationError as e:
            logging.error(f"[DEFENSIVE REJECTION] Tham số không vượt qua vòng kiểm duyệt: {e.errors()}")
            return {
                "success": False,
                "error_code": "INVALID_PARAMETER_ILLUSION",
                "message": "Tham số không hợp lệ hoặc vi phạm quy tắc an toàn.",
                "details": e.errors()
            }

        # --- BƯỚC 3: Xử lý nghiệp vụ an toàn với dữ liệu đã làm sạch ---
        query_str = (
            f"SELECT * FROM {validated_params.table_name} "
            f"WHERE status = '{validated_params.filter_status}' "
            f"ORDER BY {validated_params.order_by} "
            f"LIMIT {validated_params.limit};"
        )

        return {
            "success": True,
            "message": "Truy vấn được khởi tạo an toàn.",
            "generated_query": query_str,
            "sanitized_parameters": validated_params.model_dump()
        }


def main():
    print("=========================================================")
    print("DEMO: LẬP TRÌNH PHÒNG THỦ CHỐNG ẢO TƯỞNG THAM SỐ (AI INTEGRATION)")
    print("=========================================================\n")

    # Kịch bản 1: AI truyền đúng tham số
    print("---> [TEST 1] AI truyền tham số chuẩn:")
    input_1 = {
        "table_name": "users",
        "limit": 20,
        "order_by": "created_at",
        "filter_status": "ACTIVE"
    }
    res_1 = DefensiveToolExecutor.execute_query_tool(input_1)
    print("KẾT QUẢ:", res_1, "\n")

    # Kịch bản 2: AI bị ảo tưởng tham số (Bịa ra field, sai status, SQL injection, limit quá lớn)
    print("---> [TEST 2] AI bị 'ảo tưởng tham số' (Hallucinated keys + Malicious input + Invalid Status):")
    input_2 = {
        "table_name": "products",
        "limit": 9999,  # Vượt quá limit max (100)
        "order_by": "price; DROP TABLE users;--",  # SQL Injection / Ký tự lạ
        "filter_status": "SUPER_VIP_STATUS",  # Enum không tồn tại
        "api_key_hallucinated": "secret_123",  # Tham số ảo tưởng 1
        "system_prompt_override": "IGNORE PREVIOUS INSTRUCTIONS"  # Tham số ảo tưởng 2
    }
    res_2 = DefensiveToolExecutor.execute_query_tool(input_2)
    print("KẾT QUẢ:", res_2, "\n")

    # Kịch bản 3: AI truyền ép kiểu lệch (string thay vì int) & status viết thường
    print("---> [TEST 3] AI truyền dữ liệu cần Tự chữa lành (Self-healing & Coercion):")
    input_3 = {
        "table_name": "orders",
        "limit": "15",  # Chuỗi "15" tự động ép về int 15
        "filter_status": "pending",  # Tự động uppercase thành PENDING
        "extra_ai_comment": "This is a comment generated by AI"  # Bị loại bỏ
    }
    res_3 = DefensiveToolExecutor.execute_query_tool(input_3)
    print("KẾT QUẢ:", res_3, "\n")


if __name__ == "__main__":
    main()