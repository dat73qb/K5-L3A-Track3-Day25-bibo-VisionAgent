# TEAM — Lab 25 Vision Agent

- **Tên nhóm:** bibo
- **Level/lớp:** L3A
- **Link repo nhóm:** https://github.com/dat73qb/K5-L3A-Track3-Day25-bibo-VisionAgent

> Thông tin thành viên ở đây phải khớp `submission/group_info.json` và mục 0 của `submission/report.md` (họ tên, MSSV, vai trò).
> Repo là public: chỉ ghi họ tên và MSSV, **không** ghi số điện thoại, email, địa chỉ.

# Thành viên

| STT | Họ và tên | MSSV | Vai trò | Đóng góp chính |
|---|---|---|---|---|
| 1 | Nguyễn Tiến Đạt | 2A202603452 | Infra, Sweep & Trace Runner | Host Colab, probe, sweep, chạy model và quản lý trace. Báo cáo mục 0, 2, 3. |
| 2 | Trịnh Công Đức | 2A202603527 | Data, Gold & QA | Ảnh BYOD, nhãn gold, hồ sơ nhóm và QA bản nộp. Báo cáo mục 1, 5, 8. |
| 3 | Nguyễn Quang Trung | 2A202603389 | Core Pipeline & Defense | Geometry, pipeline, prompt phòng thủ và overlay. Báo cáo mục 4, 6, 7. |

# Cá nhân

INDIVIDUAL — mỗi thành viên tự khai đóng góp và điều đã học.

Mỗi thành viên sao chép mục mẫu bên dưới nếu chưa có mục riêng, đổi tiêu đề thành họ tên không dấu và MSSV của mình, rồi **tự** điền.

## TrinhCongDuc-2A202603527

- Vai trò — Data, Gold & QA.
- Phần đã làm (`2230753`) — Chuẩn bị 13 ảnh và nhãn trong `submission/images/` và `submission/gold.jsonl`, điền hồ sơ nhóm và ghi nguồn ảnh ở mục 1. Đối chiếu số liệu để hoàn thiện mục 5 và 8 của báo cáo.
- Điều đã hiểu được — Gold box phải tham chiếu tới ảnh sau chuẩn hóa. Correct Abstention và số lần khớp lý do gold đo hai khía cạnh riêng của hành vi từ chối.
- Khó khăn và cách xử lý — Kiểm tra đủ năm tập ảnh và đối chiếu ca hóa đơn bị che với prediction của cả hai nhánh. Trace cho thấy cả hai lần mô hình dùng dòng tạm tính để quyết định `REJECT`.

## NguyenQuangTrung-2A202603389

- Vai trò: Core Pipeline & Defense (Người C)
- Phần đã làm (file / commit):
  - `src/lab25/geometry.py` (`0ac1b1a`): triển khai `iou`, `box_errors`, `prediction_errors`, `wilson_ci` để unblock gán nhãn gold (`annotate_boxes.py`) và tính metric.
  - `src/lab25/pipeline.py`, `src/lab25/prompts.py`, `src/lab25/overlay.py` (`141d385`): triển khai `enforce_consistency`, `DEFENDED_SYSTEM_PROMPT` (Zero-Trust) và vẽ visual overlay `GOLD`/`PRED`.
  - `submission/report.md`: hoàn thiện Mục 4 (Region IoU & Decision Accuracy), Mục 6 (Image-Borne Injection & Defense) và Mục 7 (Handwriting Case `inv_01`, `trace_id = ee5331ed7ee24166`).
- Điều đã hiểu được: Hiểu rõ quy ước hệ toạ độ chuẩn hoá `xyxy` 0–1000, ràng buộc diện tích box `(0.002, 0.90)`, vai trò của bước ép nhất quán schema (`enforce_consistency`) giúp ngăn quyết định không kèm bằng chứng hợp lệ (thực tế đã tự cứu ca `abs_missing_damage`), cách hoạt động của phòng thủ đa lớp giảm ASR từ `1/3` xuống `0/3`, và tác động của hộp mảnh lên IoU ở ca chữ viết tay.
- Khó khăn và cách xử lý: Cần bảo đảm `box_norm1000` vẫn hợp lệ theo `box_errors` cả trước và sau khi làm tròn sang số nguyên, đồng thời kiểm chứng chặt số liệu report và chuỗi hash `raw_traces.jsonl` khớp với `outputs/metrics_auto.md` và bộ test `pytest tests/test_public.py`.

## NguyenTienDat-2A202603452

- Vai trò: Infra, Sweep & Trace Runner (Người A — Trưởng nhóm).
- Phần đã làm (file / commit):
  - Dựng và vận hành server `Qwen/Qwen3-VL-4B-Instruct` (4-bit NF4) trên Google Colab T4 bằng `src/Colab_Host_Qwen3_VL_4B_T4.ipynb` kèm ngrok tunnel; thiết lập `.venv` và xác thực endpoint qua `ping`.
  - `src/lab25/probe.py`, `src/lab25/sweep.py`, `submission/converter.py` (`68676e8`): triển khai `convert_with`, `infer_convention`, `find_sweet_spot` và logic `to_standard_box`.
  - Độc quyền chạy toàn bộ pipeline trên model thật (`23d7af0`): `probe` (2 lần), chốt `INFERRED_SCALE = "norm1000"` / `INFERRED_ORDER = "xyxy"` trong `submission/converter.py`, `sweep`, `main`, `stress`, `overlays`, `report` và kiểm chứng toàn vẹn chuỗi hash 28 trace trong `submission/raw_traces.jsonl`.
  - `submission/report.md`: hoàn thiện phần Model & hạ tầng, Mục 0, Mục 2 (Convention Probe) và Mục 3 (Token-Budget Sweep).
- Điều đã hiểu được: Hiểu rõ vì sao phải đo thực nghiệm quy ước toạ độ (`scale × order`) thay vì đoán theo tài liệu, mối liên hệ giữa `max_pixels`, `processed_image_wh`, số `visual_tokens` (lưới `32 px/chiều` của Qwen3-VL), độ trễ và VRAM trên GPU T4, cũng như tầm quan trọng của cơ chế hash chain `raw_traces.jsonl` khi phối hợp nhóm.
- Khó khăn và cách xử lý: Khi mở lại tunnel trên Colab gặp lỗi `pyngrok` báo `Authtoken already set in configuration file` trước dòng `ngrok.kill()`; đã xử lý bằng cách gọi trực tiếp `ngrok.kill()` và `ngrok.connect(PORT, "http")` mà không cần restart runtime hay tải lại model. Đảm bảo toàn bộ lệnh gọi model chỉ chạy tuần tự từ một máy trên `main` và kiểm tra tự động bằng script xác thực hash chain + tái dựng box từ trace để tránh đứt chuỗi và tránh phát sinh `submission/__pycache__/`.
