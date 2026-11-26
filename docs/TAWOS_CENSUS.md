# TAWOS CENSUS `v1.4` — Kiểm kê tư cách tham gia Track A trên toàn bộ dự án TAWOS

- **Ngày chạy:** 2026-11-25 (hàng đợi FIFO `v1_4/tools/job_queue.py`; job `20261125T011517.602047Z_tawos_census` cho funnel + extract + 2 scope đầu, job `20261125T024634.164171Z_tawos_census` cho scope `all_projects` + report; log `v1_4/logs/queue_tawos_census.log`).
- **Công cụ:** `v1_4/tools/tawos_census.py`. **Bảng:** `v1_4/tables/tawos_census_by_project.csv` (39 dòng = 38 dự án có trong TAWOS.sql trừ `MDL` + dòng `MDL` ghi nhận loại trừ).
- **Phạm vi:** Chỉ kiểm kê **tư cách (eligibility)**. Không tính bất kỳ kết quả cơ chế nào (không chạy solver, không đọc `realized_records`; vector của evaluator được `del` ngay sau khi builder trả về). Vì vậy census không làm bẩn tiền đăng ký `PREREGISTRATION_V14.md`.
- **Vai trò:** Builder. Tài liệu này **không** tự kết luận chất lượng. Mọi số liệu cần được Adversarial Auditor kiểm ngược trên CSV và trên các tệp `scope_*.json` của work dir.

## 1. Kết luận và khuyến nghị

**Không mở rộng Track A.** Quy tắc quyết định: chỉ mở rộng nếu **≥ 3** dự án mới có **≥ 5** sprint đủ điều kiện. Thực tế có **0** dự án mới đạt ngưỡng. Dự án mới duy nhất có sprint đủ điều kiện là `TIMOB`, với 1 sprint.

| Scope | Dự án đủ điều kiện (sprint, có cap 12) | Tổng sprint |
|---|---|---|
| `repro_v13` (dữ liệu v1.3, 5 dự án) | DM 9, MULE 6, XD 1 | 16 |
| `five_new_extr` (extract mới, lọc về 5 dự án) | DM 9, MULE 6, XD 1 | 16 |
| `all_projects` (extract mới, 38 dự án) | DM 9, MULE 6, XD 1, **TIMOB 1** | 17 |

**Danh sách ứng viên mở rộng (≥ 5 sprint):** rỗng. Cột `widen_candidate` = 0 cho mọi dòng. Không cap nào bị chạm: số sprint chưa cap (`eligible_nocap`) bằng số sprint có cap ở mọi dự án.

Hệ quả cho v1.4: Track A TAWOS vẫn là bằng chứng mỏng, gồm 16–17 sprint, trong đó ≈ 94% thuộc DM và MULE. Muốn có thêm sprint thì phải nới bộ lọc Track A, mà đó là **thay đổi mô hình bài toán**. Theo AGENTS.md, thay đổi như vậy phải báo cáo như thí nghiệm riêng và phải đăng ký trước. Census này không thử nới bộ lọc nào.

## 2. Phương pháp và nguồn gốc bộ lọc

- Mọi bộ lọc lấy nguyên bằng cách **import read-only** từ `v1_3/src/tawos_tier1_pipeline.py`, với cấu hình `v1_3/config.json` khóa `track_a_tawos` (`min_clean_issues_per_sprint = 8`, `max_sprints_per_project_track_a = 12`, `rolling_min_train_sprints = 3`, `excluded_projects = ["MDL"]`). Census không định nghĩa lại hay đổi ngưỡng nào. Hai biến module bị monkeypatch lúc chạy là `V13_DIR` (đích ghi, chuyển sang work dir ngoài repo `%TEMP%/tawos_census_v1_4_work`) và `INCLUDED_TAWOS_PROJECTS` (danh sách dự án).
- Có 3 hàm v1.3 được gọi y nguyên:
  1. `extract_tawos_clean_dataset`: hygiene. Gồm base test (`sp>0`, có assignee, `inprog>0`), sprint thiếu ngày, sprint > 60 ngày, SP đổi sau ước lượng, issue tạo sau start, ước lượng sau start. Sau đó audit Change_Log Option A (bỏ SP đổi và issue thêm vào sau start), loại sprint có DAG vòng, rồi tính WIP sweep-line ra `d_eff_ws`.
  2. `run_tier1_rolling_hierarchical_bayes(option_a, write_bridge=False)`: các cổng rolling-origin. Gồm dự án > 3 sprint, train dự án ≥ 15 và train gộp ≥ 50 issue. Hàm này gán nhãn 1H/2H (`idx_s ≥ len//2`) và tín hiệu `sprint_x_signal`.
  3. `build_track_a_sprint_contexts`: bộ lọc Track A. Bỏ issue có WS cắt = 0, component `UNASSIGNED (-1)` hoặc assignee không rõ trước start. Sprint cần ≥ 8 issue sạch, ≥ 2 component, ≥ 2 dev, chỉ xét 2H, cap 12 sprint/dự án, và `k_teams = min(4, max(2, n_comps))`.
- **Một vá kỹ thuật không đụng bộ lọc:** ở scope 38 dự án, khối thống kê Gate-1 của v1.3 gọi `hb["brier"]` cho cả dự án có 0 issue được chấm. Khi đó `brier_murphy_decomposition([])` trả `{"n": 0}` và gây `KeyError`. Với 5 dự án của v1.3, ca này chưa từng xảy ra. Census bọc hàm này (`_patch_empty_brier`) để input rỗng trả về metric NaN. Vá chỉ ảnh hưởng thống kê cổng sau khi chấm điểm. Nó không đổi chấm điểm, `x`, nhãn 1H/2H hay bộ lọc nào.
- **Kiểm tra chéo (assert, đều PASS):**
  - Chạy `repro_v13` trên dữ liệu v1.3 tái lập đúng DM 9 / MULE 6 / XD 1 và 494 sprint được chấm.
  - Bộ đếm funnel độc lập (quét Project/Sprint/Issue, phản chiếu dòng 455–479) khớp `trap_filter_counts` và `prelim_candidate_pool_size` của extractor.
  - Bản sao Track A trong tool (`_trackA_replica`) cho đúng tập sprint mà builder v1.3 trả khi bỏ cap, ở cả 3 scope.
  - Đây chỉ là điều kiện cần về toàn vẹn kỹ thuật, không phải bằng chứng khoa học.
- **Chống lách khi mở rộng tập trích xuất:** nạp thêm 33 dự án làm tập theo dõi WIP rộng ra (`wip_watch = 85 072`). So 5 dự án v1.3 trong extract mới với tệp v1.3 cho kết quả: 3 603/3 603 issue Option A, `only_in_v13 = 0`, `only_in_new = 0`, `decision_rows_differing = 0`, `ws_positive_flips = 0`, `d_eff_ws_changed = 0`. Nghĩa là extract mới không làm thay đổi dữ liệu của 5 dự án cũ.
- **Phụ thuộc tập gộp của `x`:** mô hình logistic gộp dùng train từ mọi dự án được đưa vào, nên `x` đổi theo tập dự án. Ở scope 5 dự án, sprint XD duy nhất có `x = 1`. Ở scope 38 dự án, sprint đó có `x = 0`. Tập sprint đủ điều kiện của DM, MULE và XD không đổi giữa 3 scope (cùng sprint_id). Muốn chuyển Track A sang tập gộp rộng hơn thì phải coi đó là thay đổi đầu vào ra quyết định và đăng ký trước.

## 3. Bảng theo dự án (các dự án có sprint đủ điều kiện, scope `all_projects`)

| Dự án | Sprint đủ ĐK (cap / no-cap) | Issue | Component (team) phân biệt | k_teams | Tỷ lệ sprint có ≥1 cạnh FS nội sprint | Tỷ lệ sprint `x=1` (pooled 38) | `x=1` ở scope v1.3 |
|---|---|---|---|---|---|---|---|
| DM | 9 / 9 | 89 | 21 (trung vị 5/sprint) | 4 ×9 | 1/9 = 0.111 (1 cạnh) | 0/9 | 0/9 |
| MULE | 6 / 6 | 60 | 22 (trung vị 7/sprint) | 4 ×6 | 0/6 | 0/6 | 0/6 |
| XD | 1 / 1 | 9 | 6 | 4 ×1 | 0/1 | 0/1 | 1/1 |
| TIMOB | 1 / 1 | 8 | 3 | 3 ×1 | 0/1 | 0/1 | — |

Tổng toàn census: **1 cạnh FS nội sprint trên 17 sprint**, và **0/17 sprint có `x=1`** ở tập gộp 38 dự án. Track A TAWOS gần như không có ràng buộc tiền nhiệm và gần như không có biến thiên tín hiệu. Mọi khẳng định về hiệu ứng của `x` hay của FS trên Track A TAWOS phải nêu rõ giới hạn này.

## 4. Dự án rơi ở đâu (cột `zero_at_stage`)

| Tầng làm rơi về 0 | Dự án |
|---|---|
| Không issue nào gắn sprint | DNN, EVG, SERVER |
| Audit Change_Log (SP hoặc sprint đổi sau start) | APSTUD, BAM, JRACLOUD, JSWCLOUD, JSWSERVER |
| `d_eff_ws = 0` (không chồng In-Progress trong sprint) | DURACLOUD |
| Cổng Tier 1 rolling-origin (≤ 3 sprint, hoặc train < 15/50) | CLI, CONFCLOUD, CWD, DAEMON, DATACASS, JAVA, JRASERVER, MXNET |
| Bộ lọc sprint Track A (≥ 8 issue sạch, ≥ 2 component, ≥ 2 dev) | ALOY, APIKIT, BE, CLOV, COMPASS, CONFSERVER, CXX, FAB, FE, INDY, IS, MESOS, NEXUS, STL, TIDOC, TISTUD, USERGRID |
| Loại theo cấu hình v1.3 | MDL |

Bộ lọc Track A là nút cổ chai chính: 17/21 dự án có sprint 2H được chấm ở Tier 1 rơi tại đây. Các dự án có nhiều sprint 2H được chấm nhất mà vẫn rơi:

| Dự án | Sprint 2H chấm | Issue bỏ vì comp −1 / assignee không rõ / WS=0 | Sprint bị loại: 0 dòng / < 8 issue |
|---|---|---|---|
| TISTUD | 43 | 27 / 3 / 15 | 8 / 35 |
| TIDOC | 35 | 1 / 0 / 19 | 0 / 35 |
| INDY | 27 | 64 / 0 / 4 | 27 / 0 |
| MESOS | 27 | 28 / 7 / 13 | 11 / 16 |
| IS | 24 | 49 / 10 / 2 | 21 / 3 |
| NEXUS | 15 | 5 / 30 / 2 | 10 / 5 |
| APIKIT | 16 | 21 / 0 / 4 | 10 / 6 |
| CONFSERVER | 13 | 1 / 5 / 3 | 6 / 7 |
| STL | 11 | 149 / 0 / 7 | 7 / 4 |

Có hai kiểu thất bại. Kiểu thứ nhất là thiếu nhãn component: INDY, IS, STL, APIKIT có cả sprint mất hết dòng. Kiểu thứ hai là sprint quá nhỏ: TIDOC, TISTUD, MESOS có mọi sprint còn lại dưới 8 issue. Không dự án nào rơi vì điều kiện ≥ 2 component hay ≥ 2 dev.

## 5. Vì sao STL và MESOS ra 0 sprint ở v1.3

Hai dự án qua hết hygiene và Tier 1. Cả hai chết ở bộ lọc sprint Track A, không phải ở hygiene. Số liệu dưới đây giống hệt nhau giữa `repro_v13` và `all_projects`.

- **STL:** 22 sprint Option A, 21 sprint DAG sạch, 21 sprint có WS > 0, chấm được 7 sprint 1H và 11 sprint 2H. Ở 2H, 149 issue bị bỏ vì component `UNASSIGNED (-1)` và 7 issue vì WS cắt = 0. Kết quả: 7 sprint còn 0 dòng, 4 sprint còn < 8 issue, tức 0 sprint đủ điều kiện. Nguyên nhân là STL hầu như không gán component trước start.
- **MESOS:** 79 sprint Option A, 53 sprint có WS > 0, chấm 16 sprint 1H và 27 sprint 2H. Ở 2H, bỏ 28 issue vì comp −1, 7 issue vì assignee không rõ và 13 issue vì WS = 0. Kết quả: 11 sprint còn 0 dòng, 16 sprint còn < 8 issue, tức 0 sprint đủ điều kiện. Nguyên nhân là sprint MESOS nhỏ (701 issue prelim chỉ còn 218 sau Option A: audit Change_Log bỏ 325 lượt vì SP đổi sau start và 442 lượt vì issue thêm vào sprint sau start, hai nhóm có chồng lấn), nên không sprint nào đạt `min_clean_issues_per_sprint = 8`.

## 6. Giới hạn

- Census chỉ đo tư cách tham gia. Nó không nói gì về hiệu quả cơ chế trên dự án nào, cũng không dự báo kết quả khi nới bộ lọc.
- Tỷ lệ `x=1` phụ thuộc tập dự án gộp (mục 2). Số liệu ở cột pooled 38 không phải là `x` mà Track A v1.3 đã dùng.
- `TIMOB` (1 sprint, 8 issue, `k_teams = 3`) chỉ đủ điều kiện ở scope 38 dự án. Một sprint không đủ để thành nhóm phân tầng riêng.
- Số đếm funnel/hygiene trong CSV là số ở mức issue và sprint của TAWOS.sql. Nguồn dữ liệu là `public` (TAWOS); không có thành phần `synthetic`.
- Builder không tự xác nhận. Auditor nên kiểm lại ba điều: assert tái lập, phép so extract (`report_inputs.json`), và việc vá `_patch_empty_brier` không chạm vào đường chấm điểm (xem dòng 1451–1488 của `v1_3/src/tawos_tier1_pipeline.py`).

## 7. Tái lập

```powershell
python redo/baseline/versions/v1_4/tools/job_queue.py submit --name tawos_census --by census --timeout 14400 -- redo/baseline/versions/v1_4/tools/tawos_census.py --stage all --timeout 10800
```

Các stage `funnel`, `extract`, `tier1`, `report` và `resume_tier1` đều chạy trong tiến trình con qua `subprocess.run(..., timeout=...)` với `PYTHONDONTWRITEBYTECODE=1`. Tệp trung gian (`funnel_scan.json`, `scope_*.json`, `report_inputs.json`, các extract) nằm ngoài repo, trong `%TEMP%/tawos_census_v1_4_work`.
