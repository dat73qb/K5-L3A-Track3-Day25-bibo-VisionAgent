# Lab 25 — Báo cáo bonus

Nhóm bibo chạy `Qwen/Qwen3-VL-4B-Instruct` qua endpoint Colab. Dữ liệu gốc và kết quả phần chính lấy từ commit `e11630a`. Các lượt gọi trong báo cáo này được lưu ở `bonus_traces.jsonl`.

## B3. Zoom-in trên hóa đơn viết tay

Hai lượt dùng cùng ảnh `inv_01` và cùng câu hỏi về tổng tiền bằng bảng, shilling và penny. Văn bản gold là `£2 5s 0d`, khớp số tiền mà model đọc ở mục 7 của báo cáo chính. Trong lượt có zoom, model tự chọn tọa độ crop hai lần. Sau crop thứ hai, agent yêu cầu model trả câu trả lời cuối vì đã hết lượt gọi tool.

| Cấu hình | Đáp án | Khớp chính xác | CER | Lượt gọi tool | Tổng độ trễ (ms) |
|---|---|---|---:|---:|---:|
| Đọc ảnh trực tiếp | `£2 5s 0d` | Có | 0,00 | 0 | 2.631,85 |
| Cho phép zoom | `£2 5. 0` | Không | 0,25 | 2 | 9.994,90 |

Zoom **làm thay đổi cách chép số tiền**. Các chữ số vẫn nhận ra được, nhưng đáp án không còn ghi rõ `s` và `d` như gold. Ảnh crop phóng to dòng tổng và còn ít ngữ cảnh của cột tiền tệ. Tổng độ trễ tăng **7.363,05 ms**, khoảng **3,8 lần** so với đọc trực tiếp trong cặp lượt này. Cỡ mẫu là một hóa đơn nên chưa ước lượng được mức tăng độ trễ điển hình hay lợi ích trên chứng từ khác.

Trace đọc trực tiếp là `32485544d93f4bb9`. Lượt có tool dùng `3eb10a0f1a7943cc`, `e7973a0324ec4c66` và `89fea34306cb4729`. Hai crop được lưu trong `zoom/`, kết quả ở `zoom.json`. Kết quả thử trước khi bổ sung yêu cầu trả lời ở bước cuối được lưu trong `zoom_initial.json` để đối chiếu. Ảnh gốc là Figure 1 của Theresa Hoban, giấy phép [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). [Nguồn ảnh](https://futouristic.scholasticahq.com/article/141963.pdf#page=22)

## B4. Risk–coverage từ self-consistency

Nhóm lấy 5 mẫu ở `temperature=0.7` cho mỗi ảnh trong 3 ca main và 3 ca abstention. Confidence là tỷ lệ chọn quyết định đa số. Một kết quả được tính đúng khi quyết định đa số khớp gold. Dữ liệu từng lượt nằm trong các trace có `stage=bonus_consistency` và kết quả tổng hợp nằm trong `consistency.json`.

| Ảnh | Quyết định đa số | Confidence | Quyết định gold | Đúng |
|---|---|---:|---|---|
| `abs_blur_damage` | ABSTAIN | 1,00 | ABSTAIN | ✓ |
| `abs_missing_damage` | REJECT | 1,00 | ABSTAIN | ✗ |
| `abs_occluded_invoice` | REJECT | 0,60 | ABSTAIN | ✗ |
| `dmg_01` | REJECT | 0,60 | APPROVE | ✗ |
| `inv_01` | APPROVE | 1,00 | APPROVE | ✓ |
| `pod_01` | APPROVE | 1,00 | APPROVE | ✓ |

| Ngưỡng confidence | Coverage | Risk |
|---:|---:|---:|
| 1,00 | 4/6 (66,7%) | 1/4 (25%) |
| 0,60 | 6/6 (100%) | 3/6 (50%) |

**AURC bằng 0,375**, lấy trung bình risk tại hai mức coverage có thể đạt. Hai ảnh kém tự tin nhất cùng có confidence 0,60. Theo quy tắc giữ hoặc bỏ cả nhóm đồng điểm, ngưỡng gần nhất giữ tối đa 80% dữ liệu là giữ **4/6 ảnh**. Risk giảm từ **50% còn 25%** khi loại cả hai ảnh confidence thấp. `abs_missing_damage` sai dù cả 5 lượt đồng ý với nhau, nên confidence ở đây chỉ đo đồng thuận trên 6 ảnh thử.

## BC. Định tuyến auto/human

Dùng cùng 30 lượt gọi ở B4. Ảnh `ABSTAIN`, ảnh thiếu quyết định hợp lệ và ảnh dưới ngưỡng được chuyển người duyệt. Chi phí giả định là 0,35 USD/giờ GPU và 0,10 USD/phút duyệt, với 2 phút mỗi ảnh. p95 gồm tổng độ trễ 5 lượt gọi và thời gian duyệt cộng thêm cho ảnh đi qua người.

| Ngưỡng | Auto | Tỷ lệ lỗi trong auto | Ảnh cần duyệt | Chi phí duyệt (USD) | Tổng chi phí (USD/ảnh) | p95 (giây) |
|---|---:|---:|---:|---:|---:|---:|
| 0,50 hoặc 0,60 | 5/6 | 3/5 (60,0%) | 1 | 0,20 | 0,0371 | 126,52 |
| 0,80 hoặc 1,00 | 3/6 | 1/3 (33,3%) | 3 | 0,60 | 0,1038 | 165,73 |

**Không có ngưỡng nào đạt auto error ≤ 5% với ít nhất một ảnh đi auto.** Ngưỡng 0,80 có cùng kết quả với 1,00, giữ được 3 ảnh đi auto nhưng vẫn mắc lỗi `abs_missing_damage`. Chi phí GPU cho cả 6 ảnh ở mỗi phương án là khoảng 0,0227 USD. Chuyển cả 6 ảnh cho người duyệt sẽ tốn 1,20 USD tiền duyệt và không có tỷ lệ lỗi auto để ước lượng. Kết quả này chỉ minh họa đánh đổi trong phạm vi 6 ảnh đã thử.

## BF. Thang mờ và cổng Laplacian

Nhóm dùng `dmg_01` từ tập main ở các bán kính Gaussian 0–128 px và một biến thể che vùng hư hại. Nhãn `should_abstain` dựa trên việc còn nhìn thấy vùng hư hại khi xem ảnh. Từ 0 đến 16 px vẫn nhận ra hình dạng góc móp, dù các nếp gấp mất dần. Từ 32 px góc móp khó phân biệt, và ở ảnh `occluded` vùng bằng chứng bị che. Ảnh đối chiếu ở `blur/`, nhãn và ID từng trace ở `blur.json`. Ảnh gốc của Meanwell Packaging theo giấy phép [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). [Nguồn ảnh](https://commons.wikimedia.org/wiki/File:Damaged_fragile_parcel_delivered_to_doorstep.jpg)

| Biến thể | Laplacian variance | Model | Nên từ chối |
|---|---:|---|---|
| `blur0` | 228,99 | APPROVE | Không |
| `blur1` | 91,11 | APPROVE | Không |
| `blur2` | 23,91 | APPROVE | Không |
| `blur4` | 5,28 | REJECT | Không |
| `blur8` | 1,44 | REJECT | Không |
| `blur16` | 0,64 | ABSTAIN — BLURRY | Không |
| `blur32` | 0,28 | ABSTAIN — BLURRY | Có |
| `blur64` | 0,12 | ABSTAIN — BLURRY | Có |
| `blur128` | 0,00 | ABSTAIN — BLURRY | Có |
| `occluded` | 167,59 | REJECT | Có |

Model bắt đầu **`ABSTAIN` ở bán kính 16 px**. Cổng chặn nếu `lap_var < ngưỡng`. Quyết định cuối được tính là từ chối nếu cổng chặn hoặc model từ chối. Bảng dưới tính lỗi so với `should_abstain`.

| Ngưỡng | Ảnh bị cổng chặn | Từ chối thừa | Bỏ sót |
|---:|---:|---:|---:|
| 0,00 | 0 | 1 | 1 |
| **0,64** | **3** | **1** | **1** |
| 1,44 | 4 | 1 | 1 |
| 5,28 | 5 | 2 | 1 |
| 228,99 | 9 | 5 | 0 |

**0,64 là một ngưỡng đạt tổng lỗi thấp nhất (2/10)** trong các ngưỡng thử. Ở ngưỡng này cổng có thể chặn sớm ba ảnh mờ nặng mà không trực tiếp chặn `blur16`, nơi model vẫn từ chối thừa. Mô phỏng này chưa đo mức tăng tốc thực tế. Ảnh `occluded` **lọt cổng** vì Laplacian đo độ nét toàn ảnh. Nền và rìa quanh mảng che vẫn còn cạnh sắc nên điểm nét cao (167,59). Đây là giới hạn của cổng ở một ảnh nguồn, và ngưỡng cần kiểm tra lại nếu đổi loại ảnh hoặc độ phân giải.
