# Tiền đăng ký `v1.4` (PREREGISTRATION_V14)

- **Ngày lập:** 25/11/2026, phiên Builder `v1.4`.
- **Niêm phong:** SHA-256 của tệp này, của `data/fresh_holdout_spec.json`, của `config.json` và của mọi tệp `src/*.py`, `tools/*.py` được ghi vào `prereg_seal.json` kèm thời điểm UTC. Việc niêm phong xảy ra **trước** khi bất kỳ lệnh nào trong Mục 4 được nộp vào hàng đợi CPU.
- **Tính hợp lệ của niêm phong:** `logs/queue_*.log` của các job holdout mới phải có thời điểm `START` muộn hơn `sealed_utc`. Mọi thay đổi mã sau niêm phong phải được ghi thành *deviation* có lý do trong `V1_4_TECHNICAL_REPORT.md`. Hash là điều kiện cần về toàn vẹn, không phải bằng chứng khoa học.
- **Nguồn gốc:** đóng các mục `X-S1..X-S3`, `X-M1`, `X-M5`, `X-M7` của `v1_3_audit/CROSS_MODEL_OPUS_REVIEW.md`.

## 1. Dữ liệu xác nhận (*confirmatory*): holdout MSLIB mới

- **Nguồn:** MSLIB v2.2, các tập `MSLIB1`–`MSLIB4` (dữ liệu tổng hợp công khai, Snauwaert & Vanhoucke). Không dùng Set5: MSLIB5 chỉ có 8 mạng, trong đó 5 mạng phần mềm đã dùng hết ở `v1.3`, 3 mạng còn lại là xây dựng và bị loại theo `EXCLUDED_CONSTRUCTION_SET5_IDS`.
- **Rút mẫu:** `tools/draw_fresh_holdout.py`, seed `2026112501 + set_index`. Mỗi tập được hoán vị ngẫu nhiên, rồi giữ một instance khi và chỉ khi hash đồ thị ưu tiên (`pred`) của nó mới. "Mới" nghĩa là khác mọi mạng đã dùng ở `v1.0`–`v1.3` (Set1_1..28 và 5 mạng Set5) và khác mọi instance đã giữ trước đó. Do vậy **mỗi instance là một cụm độc lập**.
- **Cỡ mẫu chính:** `Set1_Fresh` 60, `Set2_Fresh` 30, `Set3_Fresh` 30, `Set4_Fresh` 30, tổng **150**. Mỗi tập có thêm 20 instance dự trữ.
  - `Set2_Fresh` gồm các instance 30, 60 và 90 tác vụ (9/7/14).
  - Danh sách đầy đủ nằm trong `data/fresh_holdout_spec.json`.
  - Tập lệch gồm 1 tệp không chuẩn tên `MSLIB_Set2_3563 copy.msrcp`, bị loại theo quy tắc tên.
- **Quy tắc thay thế:** nếu một instance không dựng được ngữ cảnh (ví dụ không phân được K = 3 đội), lấy instance dự trữ kế tiếp theo đúng thứ tự. Mọi lỗi được ghi vào `track_b_headline_summary.json → fresh_holdout_v14.build_failures_replaced`. **Không loại bất kỳ instance nào sau khi đã thấy kết quả.**
- **Mô hình và tham số:** giữ nguyên `v1.3`:
  - `K = 3`, `CLEAN_5_MODES`, `cap_by_k`.
  - Cầu nối TAWOS Option A.
  - `mc_draws = 128`, `eval_seeds` của `v1.3`.
  - Hai chế độ: Tight (slack `21/20`, phí `46`) và Calibrated (slack `3/2`, phí bằng 20% `B0_train`).
  - `λ ∈ {0, 1/4}`, `α_CVaR = 9/10`.
  - Biên đệm LP `m = 0.75` (mặc định `v1.3`; quét `m` chỉ mang tính thăm dò).
  - Seed MC mới: `fresh_mc_seed = 2026112601 + idx`.
- **Lệnh chạy:** `tools/run_track_b_mslib.py --mode fresh_holdout`. Kết quả được ghi vào `tables/track_b_fresh_{tight,calibrated}_*`.

## 2. Chỉ số và đơn vị suy luận

- **Chỉ số chính:** `Actual_EOOS_Pess` `J_sys`, tức cột `<m>_Jsys` của `*_by_project.csv`, tính trên phân phối 2H với tín hiệu quan sát, trung bình theo nhánh `x`.
- **Báo cáo kèm, không dùng để kiểm định chính:** `Opt`, `WorstFeasFB` (fallback), `J_worst_contract`, `J_astar_followed`, W/T/L, trung vị, và IR xấu nhất của từng bên.
- **Đơn vị suy luận:** một instance. Ô kiểm định chính là `Fresh_All_150` × chế độ × `λ`, tức 4 ô.
- **Phân tầng thứ cấp:** `Set1/2/3/4_Fresh`, chỉ để mô tả tính không đồng nhất. Không dùng để cứu một giả thuyết chính đã thất bại.
- **Kiểm định:**
  - Wilcoxon signed-rank cặp, `zero_method = wilcox`, như `src/common_v13.py`.
  - TOST: hai kiểm định Wilcoxon một phía trên `Δ ± δ`.
- **Hiệu chỉnh:** Holm–Bonferroni trên **toàn họ xác nhận** ở Mục 3, `α_FW = 0.01`, khớp `meta_audit_gate_thresholds.wilcoxon_alpha`. Họ Wilcoxon và họ TOST được hiệu chỉnh riêng.
- **Biên tương đương:** `δ_abs = 1` NCU, và `δ_rel = 2%` của trung bình `J_sys` đối chứng trong cùng ô. Tương đương được tuyên bố chỉ khi **cả hai** biên đều đạt sau Holm.

## 3. Giả thuyết xác nhận

`Δ = J(đề xuất) − J(đối chứng)`. `Δ < 0` nghĩa là đề xuất tốt hơn.

| Mã | Giả thuyết (mỗi giả thuyết × 4 ô) | Kiểm định | Thành công khi | Nếu thất bại, bài báo viết |
| --- | --- | --- | --- | --- |
| **H1a** | Quantities beat anonymous prices: `NamedQuota_Plus_AdminBan` < `2D_TauSigma_Unique` | Wilcoxon một phía | `p_Holm < 0.01` ở ≥ 3/4 ô | Bỏ khẳng định "quantities beat prices"; chỉ báo cáo cấp mô tả |
| **H1b** | `NamedQuota_Plus_AdminBan` < `1D_Tau_Pess` | Wilcoxon một phía | như trên | như trên |
| **H2** | `PersTax` có giá trị gia tăng so với trần đích danh không thuế: `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | Wilcoxon hai phía | `PersTax` tốt hơn, `p_Holm < 0.01` ở ≥ 3/4 ô | `PersTax` bị hạ thành ablation. Nếu `NamedModeCap` tốt hơn hoặc tương đương, đóng góp là "trần đích danh", không phải thuế |
| **H3** | Trần cứng có giá trị gia tăng so với khuyến nghị tiêu điểm tự cưỡng chế: `NamedQuota_Plus_AdminBan` < `Focal_AdminBan_Opt` | Wilcoxon một phía | `p_Holm < 0.01` ở ≥ 3/4 ô | Giá trị của hạn ngạch đích danh chỉ là chọn cân bằng; bài báo nói thẳng như vậy |
| **H4** | Price of Autonomy ≈ 0: `NamedQuota_PersTax_NonNegTau` tương đương `B6b1_Proactive_SAA` | TOST hai biên | Tương đương ở ≥ 3/4 ô | Báo cáo độ lớn PoA cùng khoảng tin cậy; không dùng chữ "tương đương" |
| **H2-TOST** | `NamedQuota_PersTax_NonNegTau` tương đương `NamedModeCap` | TOST hai biên | thông tin cho H2 | — |

Họ Wilcoxon gồm `16` kiểm định (H1a, H1b, H2, H3). Họ TOST gồm `8` (H4, H2-TOST).

**Mô tả kèm dự đoán (không kiểm định):** tỷ lệ `pct_astar_in_eq_oos` của `Focal_AdminBan_Opt` và `Focal_FirstBest`. Dự đoán: dưới `100%`, và thấp hơn ở chế độ Calibrated `λ = 1/4`.

## 4. Thí nghiệm không thuộc họ xác nhận (thứ cấp và thăm dò)

| Mã | Nội dung | Vai trò |
| --- | --- | --- |
| **H5** | VOI Bayes-nhất quán (`--part bayes_voi`), `η ∈ {0, 1/20, 3/20, 3/10, 9/20, 1/2}`, trên core 30 | Bất biến chính xác (lỗi nếu vi phạm): tại `η = 1/2`, quyết định trùng nhau và Gross VOI trong mẫu `= 0` (`Fraction`); Gross VOI trong mẫu của `B6b1` `≥ 0` ở mọi `η`. Đường cong VOI OOS báo cáo kèm cluster bootstrap (19 cụm). VOI âm của cơ chế phân tán chỉ được diễn giải nếu khoảng tin cậy cụm không chứa `0`. |
| **H6** | Mệnh đề P4 (IR bền vững của chuyển giao tĩnh) dự báo backfire của `*_WBB_IR` | Thăm dò: báo cáo độ nhạy/độ đặc hiệu. Tập mơ hồ `P = {1H, 5 eval bank 2H}`. |
| R | Chạy lại core 30, Holdout `Set1_15..28`, Track A với catalog mở rộng, cùng seed `v1.3` | Kiểm tra hồi quy: cơ chế `v1.3` phải khớp từng số. Cơ chế mới trên core 30 chỉ là thăm dò, vì tập này đã bị nhìn thấy. |
| S1 | `λ ∈ {1, 4}`, `α_CVaR ∈ {0.8, 0.95}` | Độ bền |
| S2 | Quét biên đệm `m ∈ {0.001, 0.05, 0.25, 0.75, 1.5}`; chọn `m` bằng kiểm định chéo trên `Set1_1..14` | Thăm dò. Không thay `m = 0.75` trong họ xác nhận. |
| S3 | Mở rộng `sens_03`: chi phí giảm nhẹ × {4, 8, 16}, efficacy {¼, ½} | Construct validity: tìm ngưỡng mà xung đột trần biến mất |
| T | Track A mở rộng, nếu census TAWOS (cùng bộ lọc `v1.3`) cho ≥ 3 dự án mới với ≥ 5 sprint | Thí nghiệm riêng. Track A `v1.3` vẫn là kết quả chính đã đăng ký. |

## 5. Sai lệch so với kế hoạch đã duyệt

- **Không cài `vGNE_ShadowPrice`.** Trong trò chơi hữu hạn này, trần chung là ràng buộc vật lý, và hồ sơ vượt trần không bao giờ được mô phỏng. Khi đó mọi GNE đều được đỡ bởi nhân tử chung `μ = 0` với độ lệch giới hạn trong tập khả thi, nên chọn lọc biến phân Rosen suy biến. Họ "prices" vẫn là `1D_Tau_*` và `2D_TauSigma_*`. Lập luận được trình bày trong `THEORY_V14.md` (nhận xét P2b).
- **Phân tầng rút mẫu:** dùng hoán vị ngẫu nhiên có seed kết hợp loại trùng mạng, thay vì phân tầng theo bảng tham số MSLIB. Lý do: đơn giản, minh bạch, không phải chọn biến phân tầng sau khi xem dữ liệu.

## 6. Quy tắc báo cáo

- Mọi giả thuyết, kể cả giả thuyết thất bại, xuất hiện trong bảng chính của `V1_4_TECHNICAL_REPORT.md`, kèm `p` thô, `p_Holm`, W/T/L, trung vị `Δ` và `Δ` xấu nhất.
- Không thêm hay bớt đối chứng, ô, hoặc instance sau niêm phong.
- Kết quả thăm dò không được dùng làm bằng chứng xác nhận.
- Phán quyết cuối cùng thuộc phiên Adversarial Auditor sạch ngữ cảnh (`v1_4_audit/`).
