# INT1405 — Hệ thống Phân tán | Bài tập Chương 7 (Lecture 07)

---

## (A) Thông tin hành chính

- **Trường / Khoa**: Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh (PTITHCM)
- **Môn học phần**: `INT1405` — Hệ thống Phân tán
- **Thông tin sinh viên**:
  - **Mã sinh viên**: `N23DCCN178`
  - **Họ và tên**: Nguyễn Trọng Nhân
  - **Email do trường cung cấp**: `n23dccn178@student.ptithcm.edu.vn` *(cung cấp theo quy định vì tài khoản GitHub tạo repository sử dụng email cá nhân)*
- **Đường dẫn Git Repository**: `https://github.com/nhannguyen2005/Lecture-07`

---

## (B) Thông tin bài tập

### 1. Mô tả bài tập (Chương 7 — Lecture 07)

- **Chủ đề**: `Client-Centric Session Proxy Simulator`
- **Lĩnh vực / Công nghệ**: `Python, Java, or Go`
- **Yêu cầu đề bài**:
  > Client proxy between client apps and 3 replicated stores (`S1`, `S2`, `S3`) tracking session vectors (`V_read`, `V_write`).
- **Sản phẩm yêu cầu**:
  > Proxy & replica simulator code, stale-replica recovery trace, design report.
- **Tiêu chí đánh giá (Rubric)**:
  - **Session Vector Tracking & Validation Logic (40%)**: Correct tracking and comparison of client `V_read` and `V_write` vectors.
  - **Monotonic Reads & Read-Your-Writes Enforcement (30%)**: Proxy enforces both session guarantees across replica switches.
  - **Stale Replica Write-Set Fetching & Recovery (20%)**: Proxy stalls and fetches missing write sets when routed to stale replica.
  - **Code Documentation & Design Report (10%)**: Clean code comments and clear explanation of session guarantee behavior.

---

### 2. Kiến trúc & Cơ chế Đảm bảo Phiên (Session Guarantees)

> Báo cáo thiết kế chi tiết xem tại **[DESIGN_REPORT.md](DESIGN_REPORT.md)**.

```mermaid
sequenceDiagram
    actor C as Client-A
    participant P as SessionProxy (V_read, V_write)
    participant S1 as Replica S1
    participant S2 as Replica S2 (Stale)

    C->>P: WRITE balance=500 -> S1
    P->>S1: apply_local_write() -> S1#1, V=[1,0,0]
    Note over P: V_write = [1,0,0]
    C->>P: READ balance -> S2
    Note over P: S2.V=[0,0,0] < required max(V_read,V_write)=[1,0,0] -> STALL (RYW)
    P->>S1: get_missing_writes([0,0,0])
    S1-->>P: [WriteOp S1#1]
    P->>S2: apply_remote_writes([S1#1]) -> S2.V=[1,0,0]
    P-->>C: balance=500 (V_read=[1,0,0])
```

- **Theo dõi vector phiên (`V_read`, `V_write`)**: Khi chuyển replica sang $S_k$, proxy kiểm tra $V_{S_k} \ge \max(V_{\text{read}}, V_{\text{write}})$ để đồng thời đảm bảo **Read-Your-Writes** ($V_{S_k} \ge V_{\text{write}}$) và **Monotonic Reads** ($V_{S_k} \ge V_{\text{read}}$).
- **Chặn tạm thời & đồng bộ write-set (Stall & Recovery)**: Khi gặp replica cũ ($S_2$ hoặc $S_3$ chưa kịp nhận gossip), proxy tạm dừng lệnh đọc, kéo đúng phần `WriteOp` còn thiếu từ các replica mới hơn, áp dụng theo thứ tự nhân quả rồi mới trả dữ liệu mới cho client.

---

### 3. Cấu trúc mã nguồn

| Tệp | Mô tả |
|---|---|
| `store.py` | 3 bản sao kho dữ liệu (`S1`, `S2`, `S3`) lưu vector phiên bản và nhật ký `WriteOp` phục vụ trích xuất delta write-set. |
| `session_proxy.py` | `SessionProxy` quản lý `V_read`/`V_write`, cưỡng chế MR & RYW, stall và kéo bù write-set khi gặp replica bị trễ. |
| `main.py` | Chạy 3 kịch bản: Read-Your-Writes (`S1 -> S2`), Monotonic Reads (`S2 -> S3`), và phiên độc lập không bị stall thừa. |
| `DESIGN_REPORT.md` | Báo cáo thiết kế chi tiết về bất biến vector, cơ chế stall/recovery và đánh đổi. |
| `test_session_proxy.py` | Bộ kiểm thử tự động `unittest` (3 test cases). |
| `screenshots/run-demo.png` | Ảnh chụp màn hình kết quả chạy thực tế. |

---

### 4. Hướng dẫn cài đặt và chạy chương trình

#### Yêu cầu môi trường
- **Python `>= 3.10`** (đã kiểm thử trên **Python 3.13.9**), **không cần thư viện ngoài**.

#### Các bước thực thi
```bash
# 1. Clone repository
git clone https://github.com/nhannguyen2005/Lecture-07.git
cd Lecture-07

# 2. Chạy chương trình mô phỏng Session Proxy
python main.py

# 3. Chạy bộ kiểm thử tự động
python -m unittest discover -v
```

---

### 5. Ảnh chụp màn hình minh chứng chương trình đã chạy

![Lecture 07 Demo & Test Output](screenshots/run-demo.png)

