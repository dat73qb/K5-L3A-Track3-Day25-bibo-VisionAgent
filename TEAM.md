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

## HoVaTen-MSSV

- Vai trò:
- Phần đã làm (file / commit):
- Điều đã hiểu được:
- Khó khăn và cách xử lý:
