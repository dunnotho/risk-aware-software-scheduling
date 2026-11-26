# Hồ Sơ Số Liệu & Khung Lập Luận Chuẩn Bản Thảo *JSS / COR* (`v1.4` Hậu Kiểm Toán — `V1_4_MANUSCRIPT_READY_REPORT.md`)

> **Tuyên bố tách vai bắt buộc (`AGENTS.md`):** Tài liệu này do phiên **Builder (`v1_4_remediation`)** sinh tự động `100%` từ các bảng CSV/JSON đã niêm phong trong `v1_4/tables/`, các phép phản thực tế đã kiểm chứng trong `v1_4_audit/tables/`, và bộ bảng khôi phục `IR/VOI` bit-exact trong `v1_4_remediation/tables/` (`max_abs_diff = 0.0` trên toàn bộ 10 cổng đối chiếu). **Không mở `v1.5`**: giữ nguyên `100%` mô hình toán, hàm mục tiêu, bộ giải, tham số `config.json`, danh sách dự án và hạt giống của `v1.4`. Theo kỷ luật tách vai, phiên Builder **không tự tuyên bố công trình đã đủ chuẩn nộp tạp chí**; toàn bộ `10/10` hạng mục chỉnh sửa (`V14-S1..S4`, `V14-M1..M6`) được bàn giao qua `HANDOFF_FOR_AUDITOR_V14_REMEDIATION.md` để một phiên kiểm tra nhanh độc lập xác nhận đóng gói.

---

## 1. Tóm Tắt Thực Thi & Câu Chuyện Cốt Lõi Đã Chuẩn Hóa (*Quantities Beat Anonymous Prices Out-of-Sample*)

Hồ sơ này hoàn tất toàn bộ 10 yêu cầu chỉnh sửa hậu kiểm toán từ phán quyết `Conditional Go` tại `v1_4_audit/AUDIT_REPORT.md` (`0 FATAL`, `4 SEVERE`, `6 MINOR`, không cần mở `v1.5`), nhằm tạo một trục lập luận khoa học không có điểm hở khi soạn bản thảo nộp *Journal of Systems and Software* (*JSS*, dự phòng *Computers & Operations Research* — *COR*).

**Câu chuyện lõi chuẩn hóa cho Abstract / Introduction (tách bạch xác nhận tiền đăng ký khỏi phân tách hậu `H2` — đóng `V14-S3` & `V14-S1`):**
> *Khi các đội phát triển phần mềm tự chủ chia sẻ một kho năng lực giảm nhẹ rủi ro hữu hạn dưới bất định vượt tiến độ hiệu chỉnh từ dữ liệu Jira (`TAWOS`), định giá ẩn danh (`1D/2D pricing`) sụp đổ ngoài mẫu vì ràng buộc trần chung sinh đa cân bằng vét trần (Mệnh đề `P2`; kể cả khi nới sang giá ẩn biến phân Rosen hoặc trần mềm phạt tuyến tính — Mệnh đề `P2b` và kiểm chứng phản thực tế trên $M^K=125$). Trên `150` mạng `MSLIB1`–`MSLIB4` độc lập chưa từng thấy được tiền đăng ký và niêm phong trước khi chạy (`Fresh_All_150`, Holm $\alpha_{\text{FW}} = 0.01$), **hạn ngạch đích danh hành chính kèm cấm ưu tiên (`NamedQuota_Plus_AdminBan`)** vượt mạnh định giá ẩn danh 2 chiều (`H1a`: giảm **`32.0%` đến `43.8%`**, tức `−14.84` đến `−53.45` NCU, `p_Holm ≤ 1.89e-22`, `4/4` ô) và 1 chiều (`H1b`: giảm `22.0%` đến `37.0%`, `p_Holm ≤ 1.25e-22`, `4/4` ô). Kiểm định tách nhân tố (`H2`, `H2-TOST`) cho thấy việc bổ sung thuế cá nhân hóa (`PersTax`) **không** vượt qua **trần cứng đích danh theo chế độ không thuế (`NamedModeCap`)** (`H2` thất bại `0/4`; `H2-TOST` tương đương `4/4`, `p_Holm ≤ 1.03e-7`; tại Tight `λ=1/4` `NamedModeCap` còn tốt hơn `p_Holm = 0.00245`), nên `PersTax` được hạ thành nhánh đối chứng (chỉ cần ở pha ngoại ứng dương chi phí cao `S3`), còn `NamedModeCap` (giảm **`34.2%` đến `45.0%`** so với `2D_TauSigma_Unique` ở cấp mô tả tách nhân tố) là cơ chế chính. Về tính duy nhất cân bằng, hạn ngạch đích danh **triển khai cân bằng duy nhất trong mẫu dưới tính đơn điệu suất (Hệ quả `P2.2`; đạt `360/360` trạng thái `Core-30` dù solver không ép cứng điều kiện lọc `eq_count == 1`), và duy trì tính duy nhất ngoài mẫu trên `99.0%–99.7%` nhánh Tight và `66.3%–69.0%` nhánh Calibrated** (với `2/300` = `0.67%` nhánh rỗng OOS ở Calibrated `λ=0`). So với khuyến nghị tiêu điểm (`Focal_*`) dưới quyền hạn đơn điệu `C3m`, `H3` thất bại quy tắc tiền đăng ký (`2/4` ở $\varepsilon=0$ và `0/4` dưới độ ì $\varepsilon \ge 0.5$ NCU), nên đóng góp bền vững của hạn ngạch cứng gồm đúng hai vế: (i) **bảo hiểm chọn cân bằng / chống sụp đổ phối hợp** (chặn thiệt hại `7.55–33.95` NCU khi phối hợp tiêu điểm gãy) và (ii) **mở khóa trần ưu tiên cá nhân hóa ở chế độ Tight** (`−2.58/−3.55` NCU bất biến với mọi $\varepsilon \ge 0$). Price of Autonomy của `NamedModeCap` so với bộ lập lịch tập trung `B6b1` rất nhỏ ở Tight (`+0.15% / +0.06%`, đạt TOST) và ở mức `+3.83% / +2.22%` ở Calibrated (đạt biên tuyệt đối `±1` NCU nhưng vượt biên tương đối `±2%`), đồng thời Mệnh đề `P4` chứng minh chuyển giao trọn gói tĩnh không thể bảo đảm hợp lý cá nhân bền vững ngoài mẫu khi phân phối dịch chuyển.*

**Biên nhận toàn vẹn kỹ thuật (điều kiện cần, tuyệt đối không phải bằng chứng khoa học theo `AGENTS.md`):**
- Hồi quy `v1.4` vs `v1.3`: `32,908` ô chung (Track B Tight/Calibrated, Holdout, Track A) có `max_numeric_diff = 0.0`; `pytest` `29/29 PASS`.
- Toàn vẹn tiền đăng ký (`prereg_seal.json`): `sealed_utc = 2026-11-25T01:13:07.457060+00:00` < `fresh_holdout.started_utc = 20261125T013154.465328Z` (`+18 phút 47 giây`); `0/150` lỗi thay thế dự trữ; `0` va chạm hash đồ thị `pred` giữa `Fresh_All_150` và `v1.0–v1.3`; `20/22` tệp khớp SHA-256 niêm phong và tái dựng chính xác `100%` SHA-256 `config.json` trước seal.
- **Khôi phục `IR/VOI` hậu kiểm toán (`remed_01_parity_receipt.json`, `max_abs_diff = 0.0` trên 10/10 cổng):** Fresh Tight `J_sys` (`4200` ô, `diff = 0.0`), Fresh Calibrated `J_sys` (`4184` ô + `16` ô khuyết khớp tuyệt đối, `diff = 0.0`), Core-30 `J_sys` (`840 + 836` ô, `diff = 0.0`), mẫu 12 dự án `audit_07` (`192/192` dòng, `diff = 0.0`), Core-30 `audit_03` (`600/600` dòng, `diff = 0.0`), và các cơ chế mỏ neo `voi_and_ir_audit` (`80 + 80 + 48 + 48` dòng tổng hợp, `diff = 0.0`).

## 2. Kết Quả Xác Nhận Tiền Đăng Ký (`Fresh_All_150`), Độ Nhạy Thống Kê & Phân Tầng (`V14-S1`, `V14-M4`)

Quy ước dấu: $\Delta = J_{\text{sys}}(\text{đề xuất}) - J_{\text{sys}}(\text{đối chứng})$ trên `Actual_EOOS_Pess` (`<m>_Jsys`). $\Delta < 0$ nghĩa là đề xuất tốt hơn. Hiệu chỉnh Holm–Bonferroni tách riêng họ Wilcoxon (`16` phép: `H1a`, `H1b`, `H2`, `H3`) và họ TOST (`8` phép: `H4`, `H2-TOST`) tại $\alpha_{\text{FW}} = 0.01$. Mọi giả thuyết thất bại được giữ nguyên trong bảng chính và chấp hành nghiêm quy tắc viết bài đã niêm phong tại `PREREGISTRATION_V14.md` §3.

### Bảng 2A. Chi tiết `24` kiểm định xác nhận trên `Fresh_All_150` (`n = 150` cụm độc lập)

| Họ | Mã | Chế độ | `λ` | Đề xuất vs Đối chứng | `n` | `mean(Prop)` | `mean(Comp)` | `mean Δ` (`%` Comp) | `median Δ` | `worst Δ` | `W/T/L` | `p_raw` | `p_Holm` | Ý nghĩa (`<0.01`) |
| --- | --- | --- | :---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | ---: | :---: |
| wilcoxon | **H1a** | tight | `0` | `NamedQuota_Plus_AdminBan` vs `2D_TauSigma_Unique` | 150 | 80.008 | 117.664 | -37.655 (-32.00%) | -40.019 | +21.323 | `133/2/15` | `1.64e-23` | `1.64e-22` | **ĐẠT** |
| wilcoxon | **H1a** | tight | `1/4` | `NamedQuota_Plus_AdminBan` vs `2D_TauSigma_Unique` | 150 | 112.600 | 166.046 | -53.446 (-32.19%) | -53.797 | +31.201 | `132/3/15` | `2.10e-23` | `1.89e-22` | **ĐẠT** |
| wilcoxon | **H1a** | calibrated | `0` | `NamedQuota_Plus_AdminBan` vs `2D_TauSigma_Unique` | 150 | 19.011 | 33.853 | -14.842 (-43.84%) | -12.906 | +0.917 | `148/1/1` | `1.75e-26` | `2.80e-25` | **ĐẠT** |
| wilcoxon | **H1a** | calibrated | `1/4` | `NamedQuota_Plus_AdminBan` vs `2D_TauSigma_Unique` | 150 | 28.940 | 47.110 | -18.170 (-38.57%) | -16.610 | +2.333 | `145/0/5` | `2.32e-26` | `3.48e-25` | **ĐẠT** |
| wilcoxon | **H1b** | tight | `0` | `NamedQuota_Plus_AdminBan` vs `1D_Tau_Pess` | 150 | 80.008 | 102.638 | -22.629 (-22.05%) | -19.919 | +15.623 | `139/2/9` | `1.32e-24` | `1.58e-23` | **ĐẠT** |
| wilcoxon | **H1b** | tight | `1/4` | `NamedQuota_Plus_AdminBan` vs `1D_Tau_Pess` | 150 | 112.600 | 145.316 | -32.715 (-22.51%) | -28.070 | +27.232 | `134/2/14` | `1.14e-23` | `1.25e-22` | **ĐẠT** |
| wilcoxon | **H1b** | calibrated | `0` | `NamedQuota_Plus_AdminBan` vs `1D_Tau_Pess` | 150 | 19.011 | 29.763 | -10.752 (-36.12%) | -7.355 | +1.213 | `143/1/6` | `3.40e-26` | `4.76e-25` | **ĐẠT** |
| wilcoxon | **H1b** | calibrated | `1/4` | `NamedQuota_Plus_AdminBan` vs `1D_Tau_Pess` | 150 | 28.940 | 45.908 | -16.967 (-36.96%) | -9.733 | +2.669 | `138/2/10` | `2.59e-25` | `3.37e-24` | **ĐẠT** |
| wilcoxon | **H2** | tight | `0` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 77.698 | 77.432 | +0.266 (+0.34%) | +0.000 | +11.495 | `3/132/15` | `0.0208` | `0.0833` | Không |
| wilcoxon | **H2** | tight | `1/4` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 109.497 | 109.048 | +0.449 (+0.41%) | +0.000 | +9.616 | `4/127/19` | `0.0004` | `0.0024` | **Ngược chiều** (`NMC` thắng) |
| wilcoxon | **H2** | calibrated | `0` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 18.470 | 18.614 | -0.144 (-0.77%) | +0.000 | +4.925 | `47/82/21` | `0.0035` | `0.0175` | Không |
| wilcoxon | **H2** | calibrated | `1/4` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 28.834 | 28.580 | +0.254 (+0.89%) | +0.000 | +6.809 | `24/93/33` | `0.1994` | `0.5983` | Không |
| wilcoxon | **H3** | tight | `0` | `NamedQuota_Plus_AdminBan` vs `Focal_AdminBan_Opt` | 150 | 80.008 | 80.008 | +0.000 (+0.00%) | +0.000 | +0.000 | `0/150/0` | `1.0000` | `1.0000` | Không |
| wilcoxon | **H3** | tight | `1/4` | `NamedQuota_Plus_AdminBan` vs `Focal_AdminBan_Opt` | 150 | 112.600 | 112.600 | +0.000 (+0.00%) | +0.000 | +0.000 | `0/150/0` | `1.0000` | `1.0000` | Không |
| wilcoxon | **H3** | calibrated | `0` | `NamedQuota_Plus_AdminBan` vs `Focal_AdminBan_Opt` | 150 | 19.011 | 19.508 | -0.497 (-2.55%) | +0.000 | +2.735 | `50/86/14` | `1.26e-05` | `8.82e-05` | **ĐẠT** |
| wilcoxon | **H3** | calibrated | `1/4` | `NamedQuota_Plus_AdminBan` vs `Focal_AdminBan_Opt` | 150 | 28.940 | 30.289 | -1.349 (-4.45%) | +0.000 | +1.401 | `66/78/6` | `7.64e-12` | `6.11e-11` | **ĐẠT** |
| tost | **H4** | tight | `0` | `NamedQuota_PersTax_NonNegTau` vs `B6b1_Proactive_SAA` | 150 | 77.698 | 77.314 | +0.383 (+0.50%) | +0.000 | +11.495 | `7/123/20` | `1.26e-17` | `8.82e-17` | **ĐẠT** |
| tost | **H4** | tight | `1/4` | `NamedQuota_PersTax_NonNegTau` vs `B6b1_Proactive_SAA` | 150 | 109.497 | 108.982 | +0.514 (+0.47%) | +0.000 | +9.616 | `9/118/23` | `4.33e-12` | `2.17e-11` | **ĐẠT** |
| tost | **H4** | calibrated | `0` | `NamedQuota_PersTax_NonNegTau` vs `B6b1_Proactive_SAA` | 150 | 18.470 | 17.927 | +0.543 (+3.03%) | +0.055 | +4.925 | `17/57/76` | `0.9656` | `1.0000` | Không |
| tost | **H4** | calibrated | `1/4` | `NamedQuota_PersTax_NonNegTau` vs `B6b1_Proactive_SAA` | 150 | 28.834 | 27.960 | +0.874 (+3.12%) | +0.343 | +6.757 | `10/49/91` | `0.6196` | `1.0000` | Không |
| tost | **H2-TOST** | tight | `0` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 77.698 | 77.432 | +0.266 (+0.34%) | +0.000 | +11.495 | `3/132/15` | `9.53e-22` | `7.62e-21` | **ĐẠT** |
| tost | **H2-TOST** | tight | `1/4` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 109.497 | 109.048 | +0.449 (+0.41%) | +0.000 | +9.616 | `4/127/19` | `5.41e-15` | `3.25e-14` | **ĐẠT** |
| tost | **H2-TOST** | calibrated | `0` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 18.470 | 18.614 | -0.144 (-0.77%) | +0.000 | +4.925 | `47/82/21` | `3.43e-08` | `1.03e-07` | **ĐẠT** |
| tost | **H2-TOST** | calibrated | `1/4` | `NamedQuota_PersTax_NonNegTau` vs `NamedModeCap` | 150 | 28.834 | 28.580 | +0.254 (+0.89%) | +0.000 | +6.809 | `24/93/33` | `1.08e-10` | `4.34e-10` | **ĐẠT** |

### Bảng 2B. Phán quyết tiền đăng ký & quy tắc viết bài đã chấp hành nghiêm (`PREREGISTRATION_V14.md` §3 — đóng `V14-S1`)

| Mã | Tiêu chí tiền đăng ký | Số ô đạt / 4 | Phán quyết | Quy tắc viết bài báo áp dụng (chuẩn hóa hậu kiểm toán) |
| --- | --- | :---: | :---: | --- |
| **H1a** | `NQ+AdminBan < 2D_Unique` (`p_Holm < 0.01` ở `≥ 3/4` ô) | **4/4** | **ĐẠT** | Giữ khẳng định lõi xác nhận *"Quantities beat anonymous prices out-of-sample"* trên đúng chủ thể tiền đăng ký `NQ+AdminBan` (`−32.00%` đến `−43.84%`, `−14.84` đến `−53.45` NCU, `p_Holm ≤ 1.89e-22`). |
| **H1b** | `NQ+AdminBan < 1D_Tau_Pess` (`p_Holm < 0.01` ở `≥ 3/4` ô) | **4/4** | **ĐẠT** | Xác nhận vượt mạnh định giá ẩn danh 1 chiều (`−22.05%` đến `−36.96%`, `−10.75` đến `−32.72` NCU, `p_Holm ≤ 1.25e-22`). |
| **H2** | `PersTax` tốt hơn `NamedModeCap` (`2` phía, `p_Holm < 0.01` ở `≥ 3/4` ô) | **0/4** *(Tight `λ=1/4`: `NMC` thắng `p_Holm=0.00245`)* | **THẤT BẠI** | **Hạ `PersTax` thành ablation.** Chuyển cơ chế chính sang trần cứng đích danh không thuế (`NamedModeCap`). *(Ghi chú D8: `verdicts.json` báo `cells_NamedModeCap_better=0` do lọc `median_delta > 0` khi `127/150` ca hòa kéo trung vị về `0.0`; pseudomedian Hodges–Lehmann khác 0 là `+2.797` NCU nghiêng về `NamedModeCap`.)* |
| **H2-TOST** | `PersTax ≈ NamedModeCap` (cả `±1` NCU và `±2%`) | **4/4** | **ĐẠT** | Củng cố kết luận H2: hai cơ chế tương đương thống kê ở cả 4 ô (`p_Holm ≤ 1.03e-7`), thuế cá nhân hóa không đem lại giá trị gia tăng ổn định. |
| **H3** | `NQ+AdminBan < Focal_AdminBan_Opt` (`p_Holm < 0.01` ở `≥ 3/4` ô) | **2/4** *(ở `ε=0`; sụp về **`0/4`** ở `ε ≥ 0.5` NCU `4A` và `ε = 1.0` NCU `4B`)* | **THẤT BẠI** | **Chấp hành nghiêm `PREREGISTRATION_V14.md:48` (đóng `V14-S1`):** **bỏ hoàn toàn** luận điểm cứu vãn rằng hạn ngạch cứng "cải thiện chi phí kỳ vọng OOS có ý nghĩa trước khuyến nghị tiêu điểm ở Calibrated". Trên `31%–32%` nhánh lệch Calibrated, hối tiếc đơn phương chỉ có trung vị `0.521–0.771` NCU (`max ≤ 1.466` NCU), khiến lợi thế ở $\varepsilon=0$ biến mất ngay tại $\varepsilon = 0.5$ NCU. Giá trị bền vững của hạn ngạch cứng vs `Focal_*` dưới `C3m` gồm đúng 2 vế: **(i) bảo hiểm chọn cân bằng / chống sụp đổ phối hợp** (chặn tổn thất `7.55–33.95` NCU — Bảng `4C-3`) và **(ii) mở khóa trần ưu tiên cá nhân hóa ở Tight** (`NamedModeCap` thắng `Focal_AB` `−2.58/−3.55` NCU với mọi $\varepsilon \ge 0$). |
| **H4** | `PersTax ≈ B6b1_Proactive_SAA` (TOST cả `±1` NCU và `±2%` ở `≥ 3/4` ô) | **2/4** *(2/2 Tight, 0/2 Calibrated)* | **THẤT BẠI** | **Không dùng chữ "tương đương" tổng quát với `B6b1`.** Báo cáo độ lớn Price of Autonomy kèm CI 95% và kết quả TOST hậu nghiệm của `NamedModeCap − B6b1` (Bảng 5A): đạt tương đương chặt ở Tight (`+0.15% / +0.06%`), nhưng vượt biên `±2%` ở Calibrated (`+3.83% / +2.22%`, `p_TOST = 1.000 / 0.632`). |

### Bảng 2C. Phân tầng thứ cấp `Set1_Fresh`–`Set4_Fresh` (mô tả tính không đồng nhất; không dùng để cứu giả thuyết chính)

| Chế độ | `λ` | Tập (`n`) | H1a `mean Δ` (`W/T/L`, `p_raw`) | H1b `mean Δ` (`W/T/L`, `p_raw`) | H2 `mean Δ` (`W/T/L`, `p_raw`) | H3 `mean Δ` (`W/T/L`, `p_raw`) |
| --- | :---: | --- | --- | --- | --- | --- |
| tight | `0` | `Set1_Fresh` (`60`) | `-43.79` (`55/1/4`, `2.99e-11`) | `-28.88` (`59/0/1`, `1.28e-11`) | `+0.21` (`1/54/5`, `0.2188`) | `+0.00` (`0/60/0`, `1.0000`) |
| tight | `0` | `Set2_Fresh` (`30`) | `-42.30` (`30/0/0`, `9.31e-10`) | `-23.77` (`30/0/0`, `9.31e-10`) | `-0.00` (`1/26/3`, `0.8750`) | `+0.00` (`0/30/0`, `1.0000`) |
| tight | `0` | `Set3_Fresh` (`30`) | `-43.90` (`29/0/1`, `2.79e-09`) | `-23.23` (`30/0/0`, `9.31e-10`) | `+0.11` (`1/27/2`, `0.7500`) | `+0.00` (`0/30/0`, `1.0000`) |
| tight | `0` | `Set4_Fresh` (`30`) | `-14.50` (`19/1/10`, `0.0630`) | `-8.39` (`20/2/8`, `0.0010`) | `+0.80` (`0/25/5`, `0.0625`) | `+0.00` (`0/30/0`, `1.0000`) |
| tight | `1/4` | `Set1_Fresh` (`60`) | `-67.15` (`56/1/3`, `2.57e-11`) | `-42.92` (`58/0/2`, `1.22e-11`) | `+0.51` (`0/53/7`, `0.0156`) | `+0.00` (`0/60/0`, `1.0000`) |
| tight | `1/4` | `Set2_Fresh` (`30`) | `-61.92` (`29/1/0`, `1.86e-09`) | `-34.47` (`30/0/0`, `9.31e-10`) | `+0.26` (`0/26/4`, `0.1250`) | `+0.00` (`0/30/0`, `1.0000`) |
| tight | `1/4` | `Set3_Fresh` (`30`) | `-56.43` (`29/0/1`, `6.52e-09`) | `-33.59` (`29/0/1`, `1.86e-09`) | `+0.24` (`0/28/2`, `0.5000`) | `+0.00` (`0/30/0`, `1.0000`) |
| tight | `1/4` | `Set4_Fresh` (`30`) | `-14.57` (`18/1/11`, `0.0460`) | `-9.68` (`17/2/11`, `0.0179`) | `+0.72` (`4/20/6`, `0.2754`) | `+0.00` (`0/30/0`, `1.0000`) |
| calibrated | `0` | `Set1_Fresh` (`60`) | `-16.68` (`59/0/1`, `8.57e-12`) | `-13.60` (`58/0/2`, `9.48e-12`) | `-0.20` (`21/32/7`, `0.0247`) | `-0.70` (`24/32/4`, `6.77e-05`) |
| calibrated | `0` | `Set2_Fresh` (`30`) | `-18.32` (`30/0/0`, `9.31e-10`) | `-10.40` (`29/0/1`, `4.66e-09`) | `-0.15` (`8/17/5`, `0.3054`) | `-0.57` (`11/17/2`, `0.0133`) |
| calibrated | `0` | `Set3_Fresh` (`30`) | `-14.64` (`30/0/0`, `9.31e-10`) | `-9.93` (`30/0/0`, `9.31e-10`) | `-0.12` (`9/17/4`, `0.3054`) | `-0.57` (`11/15/4`, `0.0473`) |
| calibrated | `0` | `Set4_Fresh` (`30`) | `-7.90` (`29/1/0`, `1.86e-09`) | `-6.23` (`26/1/3`, `4.66e-08`) | `-0.05` (`9/16/5`, `0.3910`) | `+0.05` (`4/22/4`, `0.4727`) |
| calibrated | `1/4` | `Set1_Fresh` (`60`) | `-20.51` (`59/0/1`, `9.48e-12`) | `-21.38` (`56/1/3`, `1.80e-11`) | `+0.28` (`12/35/13`, `0.4908`) | `-1.64` (`22/35/3`, `5.04e-06`) |
| calibrated | `1/4` | `Set2_Fresh` (`30`) | `-25.05` (`30/0/0`, `9.31e-10`) | `-17.73` (`30/0/0`, `9.31e-10`) | `-0.15` (`7/18/5`, `0.3394`) | `-1.01` (`15/14/1`, `0.0002`) |
| calibrated | `1/4` | `Set3_Fresh` (`30`) | `-17.03` (`30/0/0`, `9.31e-10`) | `-16.53` (`28/1/1`, `3.73e-09`) | `+0.81` (`0/22/8`, `0.0078`) | `-1.45` (`16/13/1`, `1.53e-05`) |
| calibrated | `1/4` | `Set4_Fresh` (`30`) | `-7.75` (`26/0/4`, `4.16e-07`) | `-7.81` (`24/0/6`, `6.17e-05`) | `+0.06` (`5/18/7`, `0.7910`) | `-0.99` (`13/16/1`, `0.0009`) |

### Mục 2D. Độ nhạy phương pháp thống kê (`Pratt`, Hodges–Lehmann, `t`-TOST) & Giải phẫu không đồng nhất `Set4_Fresh` / `Set2_Fresh` (`V14-M4`)

Do các phép so sánh `H2`, `H3` và `H2-TOST` có tỷ lệ ca hòa tuyệt đối lớn (`78–150/150` dự án), phương pháp `zero_method="wilcox"` bỏ qua các ca $\Delta = 0$ trong xếp hạng. Bảng 2D-1 tổng hợp kiểm tra độ nhạy độc lập (`v1_4_audit/tables/audit_02_confirmatory_recomputed.csv`) với phương pháp `Pratt` (giữ thứ hạng ca `0`), pseudomedian Hodges–Lehmann trên các cặp khác `0`, và kiểm định ghép cặp tham số `t`-test / `t`-TOST:

#### Bảng 2D-1. Độ nhạy thống kê cho các ô có tỷ lệ hòa cao (`H2`, `H3`, `H4`, `H2-TOST`; `n = 150`)

| Mã | Chế độ | `λ` | `W/T/L` | `mean Δ` | `median Δ` | `HL` (≠0) | `p_Holm (wilcox)` | `p_Holm (Pratt)` | `p_Holm (t-test/TOST)` | Ghi chú bất biến phán quyết |
| --- | --- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **H2** | tight | `0` | `3/132/15` | +0.266 | +0.000 | +1.913 | `0.0833` | `0.0197` | `0.1214` | Bất biến |
| **H2** | tight | `1/4` | `4/127/19` | +0.449 | +0.000 | +2.797 | `0.0024` | `0.0088` | `0.0113` | `HL = +2.797` NCU (`NMC` thắng; giải thích lỗi đếm `D8`) |
| **H2** | calibrated | `0` | `47/82/21` | -0.144 | +0.000 | -0.394 | `0.0175` | `0.0088` | `0.2584` | `Pratt` `< 0.01` (`PersTax` `-0.144`), nhưng vẫn `1/4 < 3/4` → `H2` giữ THẤT BẠI |
| **H2** | calibrated | `1/4` | `24/93/33` | +0.254 | +0.000 | +0.477 | `0.5983` | `0.6360` | `0.2584` | Bất biến |
| **H3** | tight | `0` | `0/150/0` | +0.000 | +0.000 | +0.000 | `1.0000` | `1.0000` | `1.0000` | Bất biến |
| **H3** | tight | `1/4` | `0/150/0` | +0.000 | +0.000 | +0.000 | `1.0000` | `1.0000` | `1.0000` | Bất biến |
| **H3** | calibrated | `0` | `50/86/14` | -0.497 | +0.000 | -0.635 | `8.82e-05` | `1.97e-05` | `0.0226` | Tại `ε = 0` cứng; xem Bảng 4C-2 về sụp đổ tại `ε ≥ 0.5` NCU |
| **H3** | calibrated | `1/4` | `66/78/6` | -1.349 | +0.000 | -2.160 | `6.11e-11` | `2.91e-12` | `8.44e-08` | Tại `ε = 0` cứng; xem Bảng 4C-2 về sụp đổ tại `ε ≥ 0.5` NCU |
| **H4** | tight | `0` | `7/123/20` | +0.383 | +0.000 | +1.805 | `8.82e-17` | `8.82e-17` | `4.86e-05` | Bất biến |
| **H4** | tight | `1/4` | `9/118/23` | +0.514 | +0.000 | +2.178 | `2.17e-11` | `2.17e-11` | `0.0036` | Bất biến |
| **H4** | calibrated | `0` | `17/57/76` | +0.543 | +0.055 | +0.825 | `1.0000` | `1.0000` | `1.0000` | Bất biến |
| **H4** | calibrated | `1/4` | `10/49/91` | +0.874 | +0.343 | +1.137 | `1.0000` | `1.0000` | `1.0000` | Bất biến |
| **H2-TOST** | tight | `0` | `3/132/15` | +0.266 | +0.000 | +1.913 | `7.62e-21` | `7.62e-21` | `1.38e-08` | Bất biến |
| **H2-TOST** | tight | `1/4` | `4/127/19` | +0.449 | +0.000 | +2.797 | `3.25e-14` | `3.25e-14` | `0.0004` | Bất biến |
| **H2-TOST** | calibrated | `0` | `47/82/21` | -0.144 | +0.000 | -0.394 | `1.03e-07` | `1.03e-07` | `0.0071` | Bất biến |
| **H2-TOST** | calibrated | `1/4` | `24/93/33` | +0.254 | +0.000 | +0.477 | `4.34e-10` | `4.34e-10` | `0.0466` | `t`-TOST `0.0466` do đuôi lệch phải (`worst Δ = +6.809` NCU) |

#### Bảng 2D-2. Giải phẫu định lượng tính không đồng nhất trên `Set4_Fresh` (khan hiếm nhân sự) & `Set2_Fresh` (`30/60/90` tác vụ)

| Chế độ | `λ` | Tầng (`n`) | `% det_dyn==CP` | `mean workforce` | `H1a: NQ+AB − 2D` (`W/T/L`, `p`) | **`NMC − 2D`** (`W/T/L`, `p`) | `NMC − NQ+AB` |
| --- | :---: | --- | ---: | ---: | --- | --- | ---: |
| tight | `0` | `Set1_Fresh` (`60`) | 63.33% | 65.47 | `-43.79` (`55/1/4`, `2.99e-11`) | **`-44.69`** (`56/3/1`, `2.86e-11`) | `-0.90` |
| tight | `0` | `Set2_Fresh_n30` (`9`) | 44.44% | 69.78 | `-39.63` (`9/0/0`, `0.0020`) | **`-41.82`** (`9/0/0`, `0.0020`) | `-2.19` |
| tight | `0` | `Set2_Fresh_n60` (`7`) | 71.43% | 134.57 | `-45.37` (`7/0/0`, `0.0078`) | **`-45.79`** (`7/0/0`, `0.0078`) | `-0.42` |
| tight | `0` | `Set2_Fresh_n90` (`14`) | 64.29% | 131.86 | `-42.47` (`14/0/0`, `6.10e-05`) | **`-42.67`** (`14/0/0`, `6.10e-05`) | `-0.20` |
| tight | `0` | `Set3_Fresh` (`30`) | 56.67% | 75.43 | `-43.90` (`29/0/1`, `2.79e-09`) | **`-45.00`** (`29/0/1`, `1.86e-09`) | `-1.10` |
| tight | `0` | `Set4_Fresh` (`30`) | 3.33% | 46.37 | `-14.50` (`19/1/10`, `0.0630`) | **`-23.63`** (`21/5/4`, `2.62e-06`) | `-9.14` |
| tight | `1/4` | `Set1_Fresh` (`60`) | 63.33% | 65.47 | `-67.15` (`56/1/3`, `2.57e-11`) | **`-68.66`** (`57/2/1`, `1.85e-11`) | `-1.51` |
| tight | `1/4` | `Set2_Fresh_n30` (`9`) | 44.44% | 69.78 | `-71.09` (`9/0/0`, `0.0020`) | **`-73.82`** (`9/0/0`, `0.0020`) | `-2.73` |
| tight | `1/4` | `Set2_Fresh_n60` (`7`) | 71.43% | 134.57 | `-63.58` (`7/0/0`, `0.0078`) | **`-64.15`** (`7/0/0`, `0.0078`) | `-0.57` |
| tight | `1/4` | `Set2_Fresh_n90` (`14`) | 64.29% | 131.86 | `-55.19` (`13/1/0`, `0.0001`) | **`-55.46`** (`13/1/0`, `0.0001`) | `-0.27` |
| tight | `1/4` | `Set3_Fresh` (`30`) | 56.67% | 75.43 | `-56.43` (`29/0/1`, `6.52e-09`) | **`-57.44`** (`29/0/1`, `1.86e-09`) | `-1.01` |
| tight | `1/4` | `Set4_Fresh` (`30`) | 3.33% | 46.37 | `-14.57` (`18/1/11`, `0.0460`) | **`-27.24`** (`24/5/1`, `8.94e-08`) | `-12.66` |
| calibrated | `0` | `Set1_Fresh` (`60`) | 63.33% | 65.47 | `-16.68` (`59/0/1`, `8.57e-12`) | **`-16.74`** (`59/0/1`, `8.57e-12`) | `-0.07` |
| calibrated | `0` | `Set2_Fresh_n30` (`9`) | 44.44% | 69.78 | `-16.42` (`9/0/0`, `0.0020`) | **`-17.10`** (`9/0/0`, `0.0020`) | `-0.68` |
| calibrated | `0` | `Set2_Fresh_n60` (`7`) | 71.43% | 134.57 | `-16.22` (`7/0/0`, `0.0078`) | **`-16.33`** (`7/0/0`, `0.0078`) | `-0.11` |
| calibrated | `0` | `Set2_Fresh_n90` (`14`) | 64.29% | 131.86 | `-20.58` (`14/0/0`, `6.10e-05`) | **`-20.57`** (`14/0/0`, `6.10e-05`) | `+0.01` |
| calibrated | `0` | `Set3_Fresh` (`30`) | 56.67% | 75.43 | `-14.64` (`30/0/0`, `9.31e-10`) | **`-14.85`** (`30/0/0`, `9.31e-10`) | `-0.21` |
| calibrated | `0` | `Set4_Fresh` (`30`) | 3.33% | 46.37 | `-7.90` (`29/1/0`, `1.86e-09`) | **`-9.32`** (`29/1/0`, `1.86e-09`) | `-1.42` |
| calibrated | `1/4` | `Set1_Fresh` (`60`) | 63.33% | 65.47 | `-20.51` (`59/0/1`, `9.48e-12`) | **`-20.63`** (`59/0/1`, `9.02e-12`) | `-0.12` |
| calibrated | `1/4` | `Set2_Fresh_n30` (`9`) | 44.44% | 69.78 | `-23.91` (`9/0/0`, `0.0020`) | **`-23.45`** (`9/0/0`, `0.0020`) | `+0.46` |
| calibrated | `1/4` | `Set2_Fresh_n60` (`7`) | 71.43% | 134.57 | `-25.85` (`7/0/0`, `0.0078`) | **`-26.11`** (`7/0/0`, `0.0078`) | `-0.25` |
| calibrated | `1/4` | `Set2_Fresh_n90` (`14`) | 64.29% | 131.86 | `-25.38` (`14/0/0`, `6.10e-05`) | **`-25.35`** (`14/0/0`, `6.10e-05`) | `+0.03` |
| calibrated | `1/4` | `Set3_Fresh` (`30`) | 56.67% | 75.43 | `-17.03` (`30/0/0`, `9.31e-10`) | **`-17.45`** (`30/0/0`, `9.31e-10`) | `-0.42` |
| calibrated | `1/4` | `Set4_Fresh` (`30`) | 3.33% | 46.37 | `-7.75` (`26/0/4`, `4.16e-07`) | **`-8.99`** (`28/0/2`, `9.31e-09`) | `-1.24` |

**Diễn giải cấu trúc (`V14-M4`):** (1) **Ổn định theo quy mô tác vụ (`Set2_Fresh`):** Hiệu ứng *quantities beat prices* hoàn toàn không suy giảm khi tăng gấp 3 số tác vụ từ `30` (`n=9`, thắng `9/0/0`, `−39.63/−71.09` NCU ở Tight) lên `60` (`n=7`, `7/0/0`, `−45.37/−63.58` NCU) và `90` (`n=14`, `14/0/0` và `13/1/0`, `−42.47/−55.19` NCU, `p ≤ 1.2e-4`). (2) **Vì sao `Set4_Fresh` cần `NamedModeCap` thay vì cấm ưu tiên đồng loạt `NQ+AdminBan`:** `Set4_Fresh` có nhân sự đặc biệt khan hiếm (`mean_workforce = 46.37` so với `65.47–134.57` ở `Set1–Set3`), khiến tỷ lệ mạng đủ người chạy bằng đường găng không nghẽn kỹ năng (`det_dyn_eq_cp`) tụt xuống chỉ **`3.33%` (`1/30` mạng)** so với `56.67%–63.33%` ở `Set1–Set3`. Trong môi trường nghẽn kỹ năng cực đoan đó, cấm đồng loạt $\beta = 0$ (`NQ+AdminBan`) làm mất quyền ưu tiên tháo nút thắt cổ chai nên `H1a` yếu đi ở Tight (`−14.50/−14.57` NCU, `p_raw = 0.063 / 0.046`). Khi chuyển sang **`NamedModeCap`** (mở khóa $\beta_i > 0$ có chọn lọc không thuế), lợi thế trên `Set4_Fresh` Tight nhảy vọt thêm `−9.14` và `−12.66` NCU lên **`−23.63` NCU (`21/5/4`, `p = 2.62e-6`)** và **`−27.24` NCU (`24/5/1`, `p = 8.94e-8`)**.

## 3. Bảng Kết Quả Chính Cấp Cụm & Kiểm Toán `IR` Đầy Đủ (`V14-S2`, `V14-S4`)

Tách bạch hoàn toàn dữ liệu tổng hợp (`Fresh_All_150`, `Set1_14`, `Holdout Set1_15..28`) khỏi dữ liệu thực nghiệm (`Set5` **5 cụm mạng độc lập**, `Track A` **3 cụm dự án**). Toàn bộ các ô `IR` bị bỏ trống (`"—"`) ở `v1.4` của `NamedModeCap`, `Focal_AdminBan_Opt`, `Focal_Untolled_Stack_Opt`, `Focal_FirstBest`, `Untolled_Stack_Pess` và `B0_Det_MSRCPSP` nay đã được khôi phục chính xác `100%` (`remed_01_fresh150_ir_voi_summary.csv`, `max_abs_diff = 0.0` so với `v1_4` và `v1_4_audit`). Cột `avail` được hiển thị tường minh ở cả 4 bảng `3A-1..3A-4` (đóng `V14-S4`).

### Bảng 3A-1. `Fresh_All_150` — Tight `λ = 0` (`n = 150` cụm độc lập)

| Cơ chế | `avail` | `Pess` mean | `Pess` med (IQR) | `Opt` mean | `WorstFeasFB` | `J_worst_contract` | `% E=∅` | `% a*∈E` | `% uniq` | `TeamHarm` raw/reb (`max`) | `LeaderHarm` reb | `Joint IR OK` |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: |
| `B0_Det_MSRCPSP` | `150/150` | 138.054 | 128.796 (24.95) | 138.054 | 138.054 | 138.054 | 0.0% | — | — | 15.79 / 15.79 (43.6) | 10.46 | `0/300` |
| `B6a_CCPM_RSEM` | `150/150` | 86.898 | 80.395 (22.20) | 86.898 | 86.898 | 86.898 | 0.0% | — | — | 1.87 / 1.87 (25.1) | 25.87 | `54/300` |
| `B6b1_Proactive_SAA` | `150/150` | 77.314 | 75.310 (16.04) | 77.314 | 77.314 | 77.314 | 0.0% | — | — | 2.48 / 2.48 (22.6) | 23.34 | `44/300` |
| `B6b2_Reactive_SAA_S1` | `150/150` | 78.293 | 79.210 (14.75) | 78.293 | 78.293 | 78.293 | 0.0% | — | — | — *(2-stage)* | — | `—` |
| `Untolled_Stack_Pess` | `150/150` | 104.711 | 97.197 (25.30) | 79.068 | 104.711 | 171.142 | 0.0% | 95.7 | 2.0 | 0.33 / 0.33 (17.5) | 30.37 | `92/300` |
| `AdminBan_Pess` | `150/150` | 105.383 | 97.925 (23.78) | 79.814 | 105.383 | 171.021 | 0.0% | 100.0 | 0.0 | 2.48 / 2.48 (22.3) | 31.01 | `53/300` |
| `1D_Tau_Pess` | `150/150` | 102.638 | 96.985 (26.86) | 79.673 | 105.103 | 174.668 | 2.3% | 94.7 | 5.7 | 1.13 / 1.13 | 31.28 | `55/300` |
| `2D_TauSigma_Unique` | `150/150` | 117.664 | 118.160 (48.53) | 115.056 | 121.420 | 169.762 | 4.3% | 23.3 | 20.7 | 7.42 / 7.42 | 34.31 | `9/300` |
| `Focal_FirstBest` | `150/150` | 83.907 | 78.315 (20.82) | 77.795 | 83.907 | 170.835 | 0.0% | 80.3 | 0.0 | 2.37 / 2.37 (22.6) | 25.40 | `49/300` |
| `Focal_Untolled_Stack_Opt` | `150/150` | 78.784 | 75.612 (15.32) | 77.486 | 78.784 | 169.762 | 0.0% | 96.7 | 0.3 | 2.51 / 2.51 (22.6) | 23.69 | `48/300` |
| `Focal_AdminBan_Opt` | `150/150` | 80.008 | 77.293 (15.37) | 79.806 | 80.008 | 172.554 | 0.0% | 100.0 | 0.0 | 1.69 / 1.69 (17.3) | 25.79 | `43/300` |
| `NamedQuota_Only` | `150/150` | 78.852 | 76.610 (16.75) | 78.715 | 79.925 | 170.471 | 1.0% | 95.7 | 91.3 | 2.44 / 2.44 (22.6) | 23.90 | `46/300` |
| `NamedQuota_Plus_AdminBan` | `150/150` | 80.008 | 77.293 (15.37) | 80.008 | 80.008 | 172.554 | 0.0% | 100.0 | 100.0 | 1.69 / 1.69 (17.3) | 25.79 | `43/300` |
| **`NamedModeCap`** | `150/150` | 77.432 | 75.310 (16.04) | 77.432 | 77.432 | 169.726 | 0.0% | 99.0 | 99.0 | 2.51 / 2.51 (22.6) | 23.40 | `44/300` |
| `NamedQuota_PersTax_NonNegTau` | `150/150` | 77.698 | 75.704 (16.04) | 77.698 | 77.698 | 170.471 | 0.0% | 99.7 | 99.7 | 2.41 / 2.41 (22.6) | 23.71 | `46/300` |
| `NamedQuota_PersTax_NonNegTau_WBB_IR` | `150/150` | 77.698 | 75.704 (16.04) | 77.698 | 77.698 | 170.471 | 0.0% | — | — | 2.41 / 3.34 (22.6) | 0.92 | `182/300` |

### Bảng 3A-2. `Fresh_All_150` — Tight `λ = 1/4` (`n = 150` cụm độc lập)

| Cơ chế | `avail` | `Pess` mean | `Pess` med (IQR) | `Opt` mean | `WorstFeasFB` | `J_worst_contract` | `% E=∅` | `% a*∈E` | `% uniq` | `TeamHarm` raw/reb (`max`) | `LeaderHarm` reb | `Joint IR OK` |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: |
| `B0_Det_MSRCPSP` | `150/150` | 194.373 | 180.402 (37.76) | 194.373 | 194.373 | 194.373 | 0.0% | — | — | 20.84 / 20.84 (60.7) | 13.39 | `0/300` |
| `B6a_CCPM_RSEM` | `150/150` | 123.322 | 113.674 (30.78) | 123.322 | 123.322 | 123.322 | 0.0% | — | — | 2.09 / 2.09 (35.9) | 33.01 | `45/300` |
| `B6b1_Proactive_SAA` | `150/150` | 108.982 | 109.359 (16.12) | 108.982 | 108.982 | 108.982 | 0.0% | — | — | 2.41 / 2.41 (37.4) | 29.95 | `17/300` |
| `B6b2_Reactive_SAA_S1` | `150/150` | 109.726 | 109.158 (15.69) | 109.726 | 109.726 | 109.726 | 0.0% | — | — | — *(2-stage)* | — | `—` |
| `Untolled_Stack_Pess` | `150/150` | 149.272 | 137.214 (35.27) | 110.882 | 149.272 | 242.664 | 0.0% | 94.3 | 1.0 | 0.92 / 0.92 (29.6) | 39.46 | `56/300` |
| `AdminBan_Pess` | `150/150` | 150.355 | 137.615 (33.34) | 112.046 | 150.355 | 242.481 | 0.0% | 100.0 | 0.0 | 2.66 / 2.66 (31.8) | 40.44 | `29/300` |
| `1D_Tau_Pess` | `150/150` | 145.316 | 136.406 (39.74) | 110.932 | 148.060 | 244.389 | 2.0% | 94.3 | 6.3 | 1.70 / 1.70 | 39.40 | `33/300` |
| `2D_TauSigma_Unique` | `150/150` | 166.046 | 165.220 (67.99) | 159.014 | 174.511 | 241.897 | 7.0% | 20.7 | 16.3 | 8.56 / 8.56 | 47.75 | `6/300` |
| `Focal_FirstBest` | `150/150` | 121.257 | 112.413 (29.30) | 109.695 | 121.257 | 244.772 | 0.0% | 74.7 | 0.0 | 2.36 / 2.36 (37.4) | 33.97 | `19/300` |
| `Focal_Untolled_Stack_Opt` | `150/150` | 111.509 | 109.359 (19.74) | 109.166 | 111.509 | 242.855 | 0.0% | 96.0 | 0.0 | 2.64 / 2.64 (37.4) | 29.97 | `20/300` |
| `Focal_AdminBan_Opt` | `150/150` | 112.600 | 110.299 (17.57) | 112.275 | 112.600 | 247.081 | 0.0% | 100.0 | 0.0 | 1.33 / 1.33 (19.8) | 32.52 | `19/300` |
| `NamedQuota_Only` | `150/150` | 110.973 | 109.923 (16.92) | 110.796 | 113.483 | 244.435 | 1.7% | 94.7 | 89.7 | 2.57 / 2.57 (37.4) | 30.47 | `17/300` |
| `NamedQuota_Plus_AdminBan` | `150/150` | 112.600 | 110.299 (17.57) | 112.600 | 112.600 | 247.081 | 0.0% | 100.0 | 100.0 | 1.33 / 1.33 (19.8) | 32.52 | `19/300` |
| **`NamedModeCap`** | `150/150` | 109.048 | 109.359 (16.12) | 109.048 | 109.048 | 243.414 | 0.0% | 99.7 | 99.7 | 2.41 / 2.41 (37.4) | 30.00 | `17/300` |
| `NamedQuota_PersTax_NonNegTau` | `150/150` | 109.497 | 109.359 (17.59) | 109.497 | 109.497 | 244.435 | 0.0% | 100.0 | 100.0 | 2.37 / 2.37 (37.4) | 30.19 | `18/300` |
| `NamedQuota_PersTax_NonNegTau_WBB_IR` | `150/150` | 109.497 | 109.359 (17.59) | 109.497 | 109.497 | 244.435 | 0.0% | — | — | 2.37 / 3.64 (37.4) | 1.23 | `188/300` |

### Bảng 3A-3. `Fresh_All_150` — Calibrated `λ = 0` (`n = 150` cụm độc lập)

| Cơ chế | `avail` | `Pess` mean | `Pess` med (IQR) | `Opt` mean | `WorstFeasFB` | `J_worst_contract` | `% E=∅` | `% a*∈E` | `% uniq` | `TeamHarm` raw/reb (`max`) | `LeaderHarm` reb | `Joint IR OK` |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: |
| `B0_Det_MSRCPSP` | `150/150` | 58.387 | 48.320 (25.33) | 58.387 | 58.387 | 58.387 | 0.0% | — | — | 11.90 / 11.90 (23.8) | 9.18 | `0/300` |
| `B6a_CCPM_RSEM` | `150/150` | 38.974 | 40.123 (14.31) | 38.974 | 38.974 | 38.974 | 0.0% | — | — | 6.46 / 6.46 (22.0) | 8.72 | `28/300` |
| `B6b1_Proactive_SAA` | `150/150` | 17.927 | 13.377 (11.92) | 17.927 | 17.927 | 17.927 | 0.0% | — | — | 0.33 / 0.33 (3.9) | 6.89 | `81/300` |
| `B6b2_Reactive_SAA_S1` | `150/150` | 19.507 | 18.960 (13.83) | 19.507 | 19.507 | 19.507 | 0.0% | — | — | — *(2-stage)* | — | `—` |
| `Untolled_Stack_Pess` | `150/150` | 30.427 | 23.041 (11.79) | 22.090 | 31.538 | 75.093 | 2.3% | 54.7 | 2.7 | 0.35 / 0.35 (18.9) | 11.92 | `38/300` |
| `AdminBan_Pess` | `150/150` | 30.322 | 23.010 (10.55) | 22.339 | 30.322 | 74.345 | 0.0% | 57.3 | 1.3 | 0.57 / 0.57 (18.9) | 12.46 | `17/300` |
| `1D_Tau_Pess` | `150/150` | 29.763 | 21.980 (10.67) | 22.333 | 31.265 | 75.813 | 3.0% | 52.3 | 2.7 | 0.39 / 0.39 | 12.35 | `19/300` |
| `2D_TauSigma_Unique` | `150/150` | 33.853 | 30.730 (17.77) | 32.701 | 36.019 | 70.433 | 4.0% | 8.7 | 3.7 | 4.19 / 4.19 | 10.06 | `8/300` |
| `Focal_FirstBest` | `141/150` | 22.586 | 16.378 (15.12) | 18.772 | 23.436 | 69.065 | 1.4% | 51.2 | 0.7 | 0.51 / 0.51 (18.9) | 7.88 | `84/282` |
| `Focal_Untolled_Stack_Opt` | `150/150` | 20.720 | 15.534 (13.94) | 18.427 | 21.618 | 70.501 | 1.7% | 63.3 | 1.3 | 0.60 / 0.60 (18.9) | 7.28 | `84/300` |
| `Focal_AdminBan_Opt` | `150/150` | 19.508 | 14.871 (11.73) | 18.356 | 19.508 | 69.497 | 0.0% | 67.7 | 1.0 | 0.32 / 0.32 (3.7) | 7.66 | `80/300` |
| `NamedQuota_Only` | `150/150` | 19.389 | 15.218 (13.16) | 19.169 | 23.293 | 70.429 | 6.3% | 66.7 | 57.3 | 0.42 / 0.42 (4.9) | 7.46 | `80/300` |
| `NamedQuota_Plus_AdminBan` | `150/150` | 19.011 | 14.628 (11.88) | 18.802 | 19.011 | 69.497 | 0.0% | 67.7 | 67.7 | 0.33 / 0.33 (3.7) | 7.62 | `74/300` |
| **`NamedModeCap`** | `150/150` | 18.614 | 14.133 (12.15) | 18.433 | 19.087 | 69.200 | 0.7% | 66.3 | 66.3 | 0.36 / 0.36 (3.7) | 7.22 | `82/300` |
| `NamedQuota_PersTax_NonNegTau` | `150/150` | 18.470 | 14.078 (12.00) | 18.380 | 18.470 | 70.429 | 0.0% | 72.7 | 72.7 | 0.38 / 0.38 (3.7) | 7.24 | `78/300` |
| `NamedQuota_PersTax_NonNegTau_WBB_IR` | `150/150` | 18.470 | 14.078 (12.00) | 18.380 | 18.470 | 70.429 | 0.0% | — | — | 0.38 / 1.10 (3.7) | 0.91 | `157/300` |

### Bảng 3A-4. `Fresh_All_150` — Calibrated `λ = 1/4` (`n = 150` cụm độc lập)

| Cơ chế | `avail` | `Pess` mean | `Pess` med (IQR) | `Opt` mean | `WorstFeasFB` | `J_worst_contract` | `% E=∅` | `% a*∈E` | `% uniq` | `TeamHarm` raw/reb (`max`) | `LeaderHarm` reb | `Joint IR OK` |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: |
| `B0_Det_MSRCPSP` | `150/150` | 93.690 | 80.264 (36.62) | 93.690 | 93.690 | 93.690 | 0.0% | — | — | 16.71 / 16.71 (37.4) | 12.27 | `0/300` |
| `B6a_CCPM_RSEM` | `150/150` | 64.121 | 66.232 (22.52) | 64.121 | 64.121 | 64.121 | 0.0% | — | — | 9.22 / 9.22 (27.6) | 10.90 | `33/300` |
| `B6b1_Proactive_SAA` | `150/150` | 27.960 | 23.925 (12.62) | 27.960 | 27.960 | 27.960 | 0.0% | — | — | 0.10 / 0.10 (2.0) | 8.19 | `79/300` |
| `B6b2_Reactive_SAA_S1` | `150/150` | 29.301 | 24.839 (10.56) | 29.301 | 29.301 | 29.301 | 0.0% | — | — | — *(2-stage)* | — | `—` |
| `Untolled_Stack_Pess` | `150/150` | 47.379 | 32.443 (26.96) | 29.716 | 49.490 | 115.592 | 3.3% | 66.7 | 1.3 | 0.52 / 0.52 (24.0) | 12.98 | `20/300` |
| `AdminBan_Pess` | `150/150` | 47.550 | 33.324 (25.95) | 29.515 | 47.550 | 114.318 | 0.0% | 76.3 | 0.3 | 0.82 / 0.82 (24.0) | 13.37 | `7/300` |
| `1D_Tau_Pess` | `150/150` | 45.908 | 31.594 (24.86) | 29.532 | 48.180 | 116.075 | 3.3% | 68.0 | 3.0 | 0.52 / 0.52 | 13.08 | `12/300` |
| `2D_TauSigma_Unique` | `150/150` | 47.110 | 41.589 (21.17) | 45.580 | 51.951 | 113.915 | 6.0% | 10.7 | 5.3 | 3.54 / 3.54 | 13.06 | `19/300` |
| `Focal_FirstBest` | `143/150` | 35.096 | 28.061 (18.06) | 28.901 | 36.481 | 112.248 | 2.1% | 49.1 | 1.0 | 0.44 / 0.44 (24.0) | 9.98 | `68/286` |
| `Focal_Untolled_Stack_Opt` | `150/150` | 32.144 | 27.585 (16.71) | 28.161 | 33.998 | 113.504 | 2.7% | 61.3 | 1.3 | 0.40 / 0.40 (23.4) | 8.94 | `82/300` |
| `Focal_AdminBan_Opt` | `150/150` | 30.289 | 26.614 (12.18) | 27.990 | 30.289 | 112.267 | 0.0% | 69.0 | 1.0 | 0.29 / 0.29 (6.3) | 8.93 | `81/300` |
| `NamedQuota_Only` | `150/150` | 30.106 | 26.565 (13.39) | 29.736 | 34.945 | 114.154 | 5.7% | 64.0 | 55.7 | 0.29 / 0.29 (6.4) | 8.95 | `74/300` |
| `NamedQuota_Plus_AdminBan` | `150/150` | 28.940 | 25.830 (13.46) | 28.693 | 28.940 | 112.267 | 0.0% | 69.0 | 69.0 | 0.23 / 0.23 (6.2) | 8.52 | `81/300` |
| **`NamedModeCap`** | `150/150` | 28.580 | 25.830 (13.79) | 28.316 | 28.580 | 112.128 | 0.0% | 66.7 | 66.7 | 0.17 / 0.17 (6.2) | 8.42 | `84/300` |
| `NamedQuota_PersTax_NonNegTau` | `150/150` | 28.834 | 25.479 (12.09) | 28.617 | 28.834 | 114.154 | 0.0% | 70.3 | 70.3 | 0.19 / 0.19 (6.3) | 8.76 | `76/300` |
| `NamedQuota_PersTax_NonNegTau_WBB_IR` | `150/150` | 28.834 | 25.479 (12.09) | 28.617 | 28.834 | 114.154 | 0.0% | — | — | 0.19 / 1.06 (6.3) | 1.68 | `162/300` |

**Giải thích minh bạch cột `avail` của `Focal_FirstBest` (`V14-S4`):** Ở chế độ Calibrated, `Focal_FirstBest` bị `SubgameNoPureGNE` ở `9/150` dự án (`λ=0`, còn `avail = 141/150` dự án = `282` nhánh ghép cặp dự án) và `7/150` dự án (`λ=1/4`, còn `avail = 143/150` = `286` nhánh ghép cặp dự án). Do Bảng `3A-3, 3A-4` tính trung bình cấp dự án (chỉ giữ dự án có **cả 2 nhánh** $x \in \{0, 1\}$ đều `OK`, cho `Pess = 22.586 / 35.096` NCU và mẫu số `Joint IR OK` lần lượt là `/282` và `/286`), còn Bảng `4C` thống kê cấp nhánh đơn lẻ trên mọi nhánh `OK` (`291/300` ở `λ=0` và `293/300` ở `λ=1/4`, cho `Pess = 22.339 / 34.749` NCU), hai con số chênh nhau đúng phần các dự án bị rỗng 1 trong 2 nhánh. Cơ chế `B6b2_Reactive_SAA_S1` là chính sách lập lịch tập trung 2 giai đoạn động nên không có phân rã `IR` tĩnh theo một hồ sơ hành động duy nhất (ghi `— *(2-stage)*`).

**Phân tích thẳng đánh đổi kinh tế về Hợp lý cá nhân (`IR`) của `NamedModeCap` (`V14-S2`):** Khôi phục đủ `150` dự án `Fresh_All_150` (và `Core-30` ở Bảng `3C`) làm lộ rõ một đánh đổi phân phối quan trọng mà bản thảo *JSS* phải trình bày trực diện: (1) **Tại chế độ Tight**, việc mở khóa trần ưu tiên cá nhân hóa $\beta_i > 0$ (`NamedModeCap` so với `NamedQuota_Plus_AdminBan`) giảm chi phí toàn hệ thống (`−2.58` / `−3.55` NCU) và giảm thiệt hại cho Leader (`LeaderHarm_reb`: `25.79 → 23.40` NCU ở `λ=0`; `32.52 → 30.00` NCU ở `λ=1/4`), **nhưng làm tăng thiệt hại cá biệt `TeamHarm_raw` lên các đội không được cấp ưu tiên** (trung bình tăng từ `1.69 → 2.51` NCU ở `λ=0` [`+48.3%`, `max` vọt `17.33 → 22.61` NCU], và từ `1.33 → 2.41` NCU ở `λ=1/4` [`+80.9%`, `max` vọt `19.83 → 37.37` NCU]; hiệu ứng tương tự lặp lại rõ hơn trên `Core Set1_14` Tight: `1.24 → 5.52` NCU, tăng `4.44×`). Nguyên nhân vật lý trực tiếp: cấp ưu tiên điều phối cho đội nằm trên đường găng giúp rút ngắn makespan chung nhưng đẩy đội còn lại xuống sau trong hàng đợi nhân sự đa kỹ năng ở những mạng khan hiếm nhân lực (đặc biệt `Fresh_Set4_30`). (2) **Tại chế độ Calibrated**, ngoại ứng trễ hàng đợi rất nhỏ (`TeamHarm_raw` của `NamedModeCap` chỉ `0.36` ở `λ=0` và `0.17` ở `λ=1/4`, thậm chí thấp hơn `NQ+AdminBan` `0.23` ở `λ=1/4`), còn `Joint IR OK` đạt `82/300` (`27.33%`) và `84/300` (`28.0%`). (3) **Giới hạn chung của mọi cơ chế không chuyển giao:** Do Leader tự chịu toàn bộ phí mở rộng năng lực $f$ khi không có chuyển giao từ đội sang Leader (`Strict BB` / zero-transfer), tỷ lệ đạt `Joint Pareto-IR` tự nhiên của `NamedModeCap` chỉ là **`44/300` (`14.67%`)** và **`17/300` (`5.67%`)** ở Tight (`82/300` / `84/300` ở Calibrated) — ngang mức `B6b1_Proactive_SAA` (`44/300`, `17/300`, `81/300`, `79/300`), và lý giải trực tiếp vì sao câu hỏi chuyển giao bù trừ cần được đóng khung bằng định lý giới hạn `P4` (Mục 6).

### Bảng 3B. Tổng hợp `J_sys` cấp cụm trên `Core-30` (thăm dò), `Holdout Set1_15..28`, và `Track A` (`TAWOS` 3 cụm dự án)

> **Lưu ý suy luận cấp cụm (`X-S1`, `REANALYSIS_R1_R2_REMEDIATED.md`):** `Set5_Software_16` chỉ có **`5` cụm mạng độc lập** (sàn toán học Wilcoxon 2 phía `p = 0.0625`), và `Track A` chỉ có **`3` cụm dự án** (`DM 9, MULE 6, XD 1`, sàn `p = 0.25`). Không phép so sánh nào trên `Set5` hay `Track A` đạt ý nghĩa thống kê ở cấp cụm (`p < 0.05`); toàn bộ bảng 3B và 3C là mô tả cấp cụm, không dùng thay thế bằng chứng xác nhận của `Fresh_All_150`.

| Tập / Tầng (`số cụm`) | `λ` | `B6b1` (FB) | `B6a` | `2D_Unique` | `Focal_AB` | `NQ_Only` | `NQ+AdminBan` | **`NamedModeCap`** | `NQ+PersTax` |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Core `Set1_14` Tight (`14` cụm, tổng hợp) | `0` | 70.752 | 84.215 | 95.905 | 80.111 | 74.077 | 80.111 | **70.752** | 70.805 |
| Core `Set1_14` Tight (`14` cụm, tổng hợp) | `1/4` | 99.439 | 118.003 | 135.010 | 112.817 | 105.708 | 112.817 | **99.506** | 100.454 |
| Core `Set5_16` Tight (**`5` cụm mạng**, thực nghiệm) | `0` | 78.253 | 82.787 | 113.476 | 78.115 | 78.187 | 78.115 | **78.029** | 78.115 |
| Core `Set5_16` Tight (**`5` cụm mạng**, thực nghiệm) | `1/4` | 109.659 | 117.116 | 173.997 | 110.241 | 110.566 | 110.241 | **109.864** | 110.241 |
| Core `Set1_14` Calibrated (`14` cụm, tổng hợp) | `0` | 15.278 | 34.365 | 25.554 | 18.007 | 19.565 | 17.957 | **16.050** | 15.629 |
| Core `Set1_14` Calibrated (`14` cụm, tổng hợp) | `1/4` | 24.413 | 58.527 | 34.653 | 30.169 | 29.511 | 28.298 | **25.867** | 25.071 |
| Core `Set5_16` Calibrated (**`5` cụm mạng**, thực nghiệm) | `0` | 16.524 | 31.091 | 29.784 | 17.065 | 17.050 | 17.014 | **17.014** | 16.905 |
| Core `Set5_16` Calibrated (**`5` cụm mạng**, thực nghiệm) | `1/4` | 25.752 | 51.561 | 41.185 | 26.856 | 26.302 | 26.302 | **26.302** | 26.302 |
| Holdout `Set1_15..28` Tight (`14` cụm, tổng hợp) | `0` | 75.961 | 89.249 | 108.079 | 77.805 | 80.115 | 77.805 | **76.023** | 76.197 |
| Holdout `Set1_15..28` Tight (`14` cụm, tổng hợp) | `1/4` | 106.665 | 127.941 | 139.225 | 108.583 | 113.622 | 108.583 | **106.626** | 107.224 |
| Holdout `Set1_15..28` Calibrated (`14` cụm, tổng hợp) | `0` | 19.621 | 24.596 | 28.457 | 21.612 | 22.661 | 20.379 | **20.192** | 20.342 |
| Holdout `Set1_15..28` Calibrated (`14` cụm, tổng hợp) | `1/4` | 29.785 | 41.025 | 39.597 | 31.059 | 32.680 | 30.253 | **29.873** | 30.031 |
| Track A `Held` (`3` cụm: DM/MULE/XD, trung bình cụm) | `0` | 70.524 | 76.288 | 100.164 | 72.653 | 96.521 | 72.653 | **70.686** | 71.437 |
| Track A `Held` (`3` cụm: DM/MULE/XD, trung bình cụm) | `1/4` | 108.715 | 115.258 | 132.311 | 112.127 | 141.717 | 112.127 | **108.800** | 109.364 |
| Track A `Realized` (`16` sprint, trung bình sprint) | `0` | 54.040 | 62.302 | 73.800 | 57.031 | 76.317 | 57.031 | **54.211** | 56.316 |
| Track A `Realized` (`16` sprint, trung bình sprint) | `1/4` | 84.010 | 82.993 | 99.074 | 84.292 | 108.699 | 84.292 | **84.223** | 85.047 |
| Track A `Realized` (`3` cụm: DM/MULE/XD, trung bình cụm) | `0` | 80.227 | 86.202 | 104.372 | 82.761 | 105.169 | 82.761 | **80.378** | 81.626 |
| Track A `Realized` (`3` cụm: DM/MULE/XD, trung bình cụm) | `1/4` | 111.178 | 111.904 | 121.126 | 112.277 | 140.085 | 112.277 | **111.367** | 111.856 |

**Báo cáo trung thực Track A (`TAWOS`, *feasibility case study*):** Trên `Realized λ=1/4` (`16` sprint), `NamedModeCap` (`84.223` sprint-mean / `111.367` 3-cluster mean) tốt hơn `NQ+PersTax` (`85.047` / `111.856`) và `2D_TauSigma_Unique` (`99.074` / `121.126`), nhưng **thua** `B6a_CCPM_RSEM` (`82.993` sprint-mean) và `B6b2_Reactive_SAA_S1` (`81.007` sprint-mean / `109.907` 3-cluster mean). Kiểm kê `39` dự án trong `TAWOS.sql` (`TAWOS_CENSUS.md`, `0` sai lệch phễu trên `38/38` dự án theo `v1_4_audit`) xác nhận có **`0` dự án mới đạt `≥ 5` sprint** dưới chuẩn chống rò rỉ Option A (`TIMOB` thêm duy nhất `1` sprint, `0` cạnh FS, `x=0`), nên không mở rộng Track A và định vị trung thực là *small-sample feasibility case study* (`n_eff ≈ 3`, `15/16` sprint không có cạnh FS).

### Bảng 3C. Khôi phục đầy đủ `IR` & `GrossVOI` trên `Core-30` — Tách riêng `Set1_14` (tổng hợp) vs. `Set5` (`5` cụm mạng thực nghiệm) (`V14-S2`)

| Chế độ | `λ` | Tầng (`đơn vị`) | Cơ chế | `avail` | `Pess` mean | `TeamHarm` raw (`max`) | `LeaderHarm` reb | `Joint IR OK` | `GrossVOI_cond` |
| --- | :---: | --- | --- | :---: | ---: | :---: | ---: | :---: | ---: |
| tight | `0` | `Set1_14` (`14` đồ thị) | **`NamedModeCap`** | `14/14` | 70.752 | 5.129 (17.15) | 19.933 | `0/28` | +0.726 |
| tight | `0` | `Set1_14` (`14` đồ thị) | `NamedQuota_Plus_AdminBan` | `14/14` | 80.111 | 3.392 (10.72) | 29.699 | `0/28` | +1.629 |
| tight | `0` | `Set1_14` (`14` đồ thị) | `NamedQuota_PersTax_NonNegTau` | `14/14` | 70.805 | 5.367 (17.15) | 19.623 | `0/28` | +0.312 |
| tight | `0` | `Set1_14` (`14` đồ thị) | `Focal_AdminBan_Opt` | `14/14` | 80.111 | 3.392 (10.72) | 29.699 | `0/28` | +1.629 |
| tight | `0` | `Set1_14` (`14` đồ thị) | `Focal_Untolled_Stack_Opt` | `14/14` | 70.585 | 5.187 (17.15) | 17.017 | `2/28` | +1.439 |
| tight | `0` | `Set1_14` (`14` đồ thị) | `Focal_FirstBest` | `14/14` | 82.869 | 5.129 (17.15) | 23.067 | `0/28` | +4.311 |
| tight | `0` | `Set1_14` (`14` đồ thị) | `B6b1_Proactive_SAA` | `14/14` | 70.752 | 5.129 (17.15) | 19.933 | `0/28` | +0.726 |
| tight | `0` | `Set5` (**`5` cụm mạng**) | **`NamedModeCap`** | `5/5 (16/16)` | 78.029 | 0.233 (4.66) | 28.818 | `17.5% (6/32)` | +1.731 |
| tight | `0` | `Set5` (**`5` cụm mạng**) | `NamedQuota_Plus_AdminBan` | `5/5 (16/16)` | 78.115 | 0.233 (4.66) | 28.977 | `17.5% (6/32)` | +1.645 |
| tight | `0` | `Set5` (**`5` cụm mạng**) | `NamedQuota_PersTax_NonNegTau` | `5/5 (16/16)` | 78.115 | 0.233 (4.66) | 28.977 | `17.5% (6/32)` | +1.645 |
| tight | `0` | `Set5` (**`5` cụm mạng**) | `Focal_AdminBan_Opt` | `5/5 (16/16)` | 78.115 | 0.233 (4.66) | 28.977 | `17.5% (6/32)` | +1.645 |
| tight | `0` | `Set5` (**`5` cụm mạng**) | `Focal_Untolled_Stack_Opt` | `5/5 (16/16)` | 81.187 | 0.233 (4.66) | 29.134 | `27.5% (7/32)` | +1.590 |
| tight | `0` | `Set5` (**`5` cụm mạng**) | `Focal_FirstBest` | `5/5 (16/16)` | 88.250 | 0.233 (4.66) | 31.028 | `24.17% (6/32)` | +1.306 |
| tight | `0` | `Set5` (**`5` cụm mạng**) | `B6b1_Proactive_SAA` | `5/5 (16/16)` | 78.253 | 0.233 (4.66) | 29.422 | `14.17% (5/32)` | +1.377 |
| tight | `0` | `All_30` (`30` dự án) | **`NamedModeCap`** | `30/30` | 75.497 | 2.549 (17.15) | 24.525 | `6/60` | +1.376 |
| tight | `0` | `All_30` (`30` dự án) | `NamedQuota_Plus_AdminBan` | `30/30` | 79.879 | 1.738 (10.72) | 29.109 | `6/60` | +1.783 |
| tight | `0` | `All_30` (`30` dự án) | `NamedQuota_PersTax_NonNegTau` | `30/30` | 75.536 | 2.660 (17.15) | 24.407 | `6/60` | +1.168 |
| tight | `0` | `All_30` (`30` dự án) | `Focal_AdminBan_Opt` | `30/30` | 79.879 | 1.738 (10.72) | 29.109 | `6/60` | +1.783 |
| tight | `0` | `All_30` (`30` dự án) | `Focal_Untolled_Stack_Opt` | `30/30` | 75.945 | 2.576 (17.15) | 23.217 | `9/60` | +1.685 |
| tight | `0` | `All_30` (`30` dự án) | `Focal_FirstBest` | `30/30` | 85.210 | 2.549 (17.15) | 26.987 | `6/60` | +2.883 |
| tight | `0` | `All_30` (`30` dự án) | `B6b1_Proactive_SAA` | `30/30` | 75.609 | 2.549 (17.15) | 24.827 | `5/60` | +1.199 |
| tight | `1/4` | `Set1_14` (`14` đồ thị) | **`NamedModeCap`** | `14/14` | 99.506 | 5.520 (23.74) | 31.852 | `0/28` | +0.316 |
| tight | `1/4` | `Set1_14` (`14` đồ thị) | `NamedQuota_Plus_AdminBan` | `14/14` | 112.817 | 1.245 (10.34) | 36.941 | `0/28` | -0.264 |
| tight | `1/4` | `Set1_14` (`14` đồ thị) | `NamedQuota_PersTax_NonNegTau` | `14/14` | 100.454 | 6.080 (23.74) | 31.950 | `0/28` | -0.399 |
| tight | `1/4` | `Set1_14` (`14` đồ thị) | `Focal_AdminBan_Opt` | `14/14` | 112.817 | 1.245 (10.34) | 36.941 | `0/28` | -0.264 |
| tight | `1/4` | `Set1_14` (`14` đồ thị) | `Focal_Untolled_Stack_Opt` | `14/14` | 100.456 | 6.610 (23.74) | 25.679 | `1/28` | +0.479 |
| tight | `1/4` | `Set1_14` (`14` đồ thị) | `Focal_FirstBest` | `14/14` | 123.472 | 5.633 (23.74) | 38.110 | `0/28` | +2.979 |
| tight | `1/4` | `Set1_14` (`14` đồ thị) | `B6b1_Proactive_SAA` | `14/14` | 99.439 | 5.520 (23.74) | 32.007 | `0/28` | +0.383 |
| tight | `1/4` | `Set5` (**`5` cụm mạng**) | **`NamedModeCap`** | `5/5 (16/16)` | 109.864 | 0.000 (0.00) | 35.928 | `15.83% (3/32)` | +2.444 |
| tight | `1/4` | `Set5` (**`5` cụm mạng**) | `NamedQuota_Plus_AdminBan` | `5/5 (16/16)` | 110.241 | 0.000 (0.00) | 34.919 | `15.83% (3/32)` | +2.285 |
| tight | `1/4` | `Set5` (**`5` cụm mạng**) | `NamedQuota_PersTax_NonNegTau` | `5/5 (16/16)` | 110.241 | 0.000 (0.00) | 34.919 | `15.83% (3/32)` | +2.285 |
| tight | `1/4` | `Set5` (**`5` cụm mạng**) | `Focal_AdminBan_Opt` | `5/5 (16/16)` | 110.241 | 0.000 (0.00) | 34.919 | `15.83% (3/32)` | +2.285 |
| tight | `1/4` | `Set5` (**`5` cụm mạng**) | `Focal_Untolled_Stack_Opt` | `5/5 (16/16)` | 115.041 | 0.000 (0.00) | 36.332 | `15.83% (3/32)` | +1.194 |
| tight | `1/4` | `Set5` (**`5` cụm mạng**) | `Focal_FirstBest` | `5/5 (16/16)` | 126.325 | 0.000 (0.00) | 38.322 | `15.83% (3/32)` | +2.171 |
| tight | `1/4` | `Set5` (**`5` cụm mạng**) | `B6b1_Proactive_SAA` | `5/5 (16/16)` | 109.659 | 0.000 (0.00) | 35.789 | `15.83% (3/32)` | +2.358 |
| tight | `1/4` | `All_30` (`30` dự án) | **`NamedModeCap`** | `30/30` | 106.065 | 2.576 (23.74) | 33.777 | `3/60` | +0.922 |
| tight | `1/4` | `All_30` (`30` dự án) | `NamedQuota_Plus_AdminBan` | `30/30` | 112.339 | 0.581 (10.34) | 35.983 | `3/60` | +0.625 |
| tight | `1/4` | `All_30` (`30` dự án) | `NamedQuota_PersTax_NonNegTau` | `30/30` | 106.570 | 2.837 (23.74) | 33.655 | `3/60` | +0.562 |
| tight | `1/4` | `All_30` (`30` dự án) | `Focal_AdminBan_Opt` | `30/30` | 112.339 | 0.581 (10.34) | 35.983 | `3/60` | +0.625 |
| tight | `1/4` | `All_30` (`30` dự án) | `Focal_Untolled_Stack_Opt` | `30/30` | 107.371 | 3.085 (23.74) | 30.963 | `4/60` | +0.790 |
| tight | `1/4` | `All_30` (`30` dự án) | `Focal_FirstBest` | `30/30` | 123.754 | 2.629 (23.74) | 37.760 | `3/60` | +2.068 |
| tight | `1/4` | `All_30` (`30` dự án) | `B6b1_Proactive_SAA` | `30/30` | 105.931 | 2.576 (23.74) | 33.780 | `3/60` | +0.910 |
| calibrated | `0` | `Set1_14` (`14` đồ thị) | **`NamedModeCap`** | `14/14` | 16.050 | 0.484 (2.09) | 7.592 | `5/28` | +0.342 |
| calibrated | `0` | `Set1_14` (`14` đồ thị) | `NamedQuota_Plus_AdminBan` | `14/14` | 17.957 | 0.546 (3.22) | 8.697 | `5/28` | +2.737 |
| calibrated | `0` | `Set1_14` (`14` đồ thị) | `NamedQuota_PersTax_NonNegTau` | `14/14` | 15.629 | 0.450 (2.09) | 7.343 | `5/28` | +1.006 |
| calibrated | `0` | `Set1_14` (`14` đồ thị) | `Focal_AdminBan_Opt` | `14/14` | 18.007 | 0.403 (2.09) | 8.596 | `5/28` | +3.134 |
| calibrated | `0` | `Set1_14` (`14` đồ thị) | `Focal_Untolled_Stack_Opt` | `14/14` | 17.894 | 1.431 (6.78) | 5.856 | `6/28` | -0.284 |
| calibrated | `0` | `Set1_14` (`14` đồ thị) | `Focal_FirstBest` | `11/14` | 21.626 | 0.252 (1.54) | 6.972 | `7/22` | -1.565 |
| calibrated | `0` | `Set1_14` (`14` đồ thị) | `B6b1_Proactive_SAA` | `14/14` | 15.278 | 0.524 (2.09) | 7.083 | `5/28` | +1.033 |
| calibrated | `0` | `Set5` (**`5` cụm mạng**) | **`NamedModeCap`** | `5/5 (16/16)` | 17.014 | 0.005 (0.10) | 7.332 | `35.83% (10/32)` | +3.876 |
| calibrated | `0` | `Set5` (**`5` cụm mạng**) | `NamedQuota_Plus_AdminBan` | `5/5 (16/16)` | 17.014 | 0.005 (0.10) | 7.332 | `35.83% (10/32)` | +3.876 |
| calibrated | `0` | `Set5` (**`5` cụm mạng**) | `NamedQuota_PersTax_NonNegTau` | `5/5 (16/16)` | 16.905 | 0.000 (0.00) | 7.248 | `35.83% (10/32)` | +3.546 |
| calibrated | `0` | `Set5` (**`5` cụm mạng**) | `Focal_AdminBan_Opt` | `5/5 (16/16)` | 17.065 | 0.029 (0.58) | 7.341 | `35.83% (10/32)` | +4.425 |
| calibrated | `0` | `Set5` (**`5` cụm mạng**) | `Focal_Untolled_Stack_Opt` | `5/5 (16/16)` | 17.065 | 0.029 (0.58) | 7.341 | `35.83% (10/32)` | +4.425 |
| calibrated | `0` | `Set5` (**`5` cụm mạng**) | `Focal_FirstBest` | `5/5 (16/16)` | 17.065 | 0.029 (0.58) | 7.341 | `35.83% (10/32)` | +4.425 |
| calibrated | `0` | `Set5` (**`5` cụm mạng**) | `B6b1_Proactive_SAA` | `5/5 (16/16)` | 16.524 | 0.000 (0.00) | 7.007 | `35.83% (10/32)` | +3.087 |
| calibrated | `0` | `All_30` (`30` dự án) | **`NamedModeCap`** | `30/30` | 16.846 | 0.229 (2.09) | 7.727 | `15/60` | +2.175 |
| calibrated | `0` | `All_30` (`30` dự án) | `NamedQuota_Plus_AdminBan` | `30/30` | 17.736 | 0.258 (3.22) | 8.242 | `15/60` | +3.293 |
| calibrated | `0` | `All_30` (`30` dự án) | `NamedQuota_PersTax_NonNegTau` | `30/30` | 16.592 | 0.210 (2.09) | 7.568 | `15/60` | +2.250 |
| calibrated | `0` | `All_30` (`30` dự án) | `Focal_AdminBan_Opt` | `30/30` | 17.801 | 0.207 (2.09) | 8.208 | `15/60` | +3.837 |
| calibrated | `0` | `All_30` (`30` dự án) | `Focal_Untolled_Stack_Opt` | `30/30` | 17.749 | 0.687 (6.78) | 6.930 | `16/60` | +2.242 |
| calibrated | `0` | `All_30` (`30` dự án) | `Focal_FirstBest` | `27/30` | 19.253 | 0.124 (1.54) | 7.503 | `17/54` | +2.000 |
| calibrated | `0` | `All_30` (`30` dự án) | `B6b1_Proactive_SAA` | `30/30` | 16.175 | 0.244 (2.09) | 7.286 | `15/60` | +1.957 |
| calibrated | `1/4` | `Set1_14` (`14` đồ thị) | **`NamedModeCap`** | `14/14` | 25.867 | 0.570 (2.69) | 10.184 | `2/28` | +1.506 |
| calibrated | `1/4` | `Set1_14` (`14` đồ thị) | `NamedQuota_Plus_AdminBan` | `14/14` | 28.298 | 0.530 (2.41) | 11.618 | `2/28` | -0.514 |
| calibrated | `1/4` | `Set1_14` (`14` đồ thị) | `NamedQuota_PersTax_NonNegTau` | `14/14` | 25.071 | 0.595 (2.69) | 9.821 | `3/28` | +2.235 |
| calibrated | `1/4` | `Set1_14` (`14` đồ thị) | `Focal_AdminBan_Opt` | `14/14` | 30.169 | 0.879 (2.84) | 11.946 | `2/28` | -2.321 |
| calibrated | `1/4` | `Set1_14` (`14` đồ thị) | `Focal_Untolled_Stack_Opt` | `14/14` | 30.120 | 0.795 (4.53) | 10.197 | `3/28` | -2.664 |
| calibrated | `1/4` | `Set1_14` (`14` đồ thị) | `Focal_FirstBest` | `13/14` | 33.766 | 0.309 (2.69) | 10.920 | `3/26` | -3.435 |
| calibrated | `1/4` | `Set1_14` (`14` đồ thị) | `B6b1_Proactive_SAA` | `14/14` | 24.413 | 0.406 (2.69) | 9.311 | `3/28` | +1.670 |
| calibrated | `1/4` | `Set5` (**`5` cụm mạng**) | **`NamedModeCap`** | `5/5 (16/16)` | 26.302 | 0.000 (0.00) | 10.365 | `20.83% (7/32)` | -0.086 |
| calibrated | `1/4` | `Set5` (**`5` cụm mạng**) | `NamedQuota_Plus_AdminBan` | `5/5 (16/16)` | 26.302 | 0.000 (0.00) | 10.365 | `20.83% (7/32)` | -0.086 |
| calibrated | `1/4` | `Set5` (**`5` cụm mạng**) | `NamedQuota_PersTax_NonNegTau` | `5/5 (16/16)` | 26.302 | 0.000 (0.00) | 10.365 | `20.83% (7/32)` | -0.086 |
| calibrated | `1/4` | `Set5` (**`5` cụm mạng**) | `Focal_AdminBan_Opt` | `5/5 (16/16)` | 26.856 | 0.000 (0.00) | 10.738 | `20.83% (7/32)` | -0.640 |
| calibrated | `1/4` | `Set5` (**`5` cụm mạng**) | `Focal_Untolled_Stack_Opt` | `5/5 (16/16)` | 26.856 | 0.000 (0.00) | 10.738 | `20.83% (7/32)` | -0.640 |
| calibrated | `1/4` | `Set5` (**`5` cụm mạng**) | `Focal_FirstBest` | `5/5 (16/16)` | 26.856 | 0.000 (0.00) | 10.738 | `20.83% (7/32)` | -0.640 |
| calibrated | `1/4` | `Set5` (**`5` cụm mạng**) | `B6b1_Proactive_SAA` | `5/5 (16/16)` | 25.752 | 0.000 (0.00) | 9.915 | `20.83% (7/32)` | +0.464 |
| calibrated | `1/4` | `All_30` (`30` dự án) | **`NamedModeCap`** | `30/30` | 26.104 | 0.266 (2.69) | 10.434 | `9/60` | +0.567 |
| calibrated | `1/4` | `All_30` (`30` dự án) | `NamedQuota_Plus_AdminBan` | `30/30` | 27.239 | 0.247 (2.41) | 11.103 | `9/60` | -0.375 |
| calibrated | `1/4` | `All_30` (`30` dự án) | `NamedQuota_PersTax_NonNegTau` | `30/30` | 25.733 | 0.278 (2.69) | 10.264 | `10/60` | +0.907 |
| calibrated | `1/4` | `All_30` (`30` dự án) | `Focal_AdminBan_Opt` | `30/30` | 28.480 | 0.410 (2.84) | 11.504 | `9/60` | -1.587 |
| calibrated | `1/4` | `All_30` (`30` dự án) | `Focal_Untolled_Stack_Opt` | `30/30` | 28.458 | 0.371 (4.53) | 10.688 | `10/60` | -1.747 |
| calibrated | `1/4` | `All_30` (`30` dự án) | `Focal_FirstBest` | `29/30` | 30.035 | 0.139 (2.69) | 11.029 | `10/58` | -1.960 |
| calibrated | `1/4` | `All_30` (`30` dự án) | `B6b1_Proactive_SAA` | `30/30` | 25.058 | 0.189 (2.69) | 9.726 | `10/60` | +1.011 |

Trên `Core-30`, sự đối lập giữa `Set1_14` và `Set5` (`5` cụm) càng rõ nét: trên `Set5` Tight, hầu như không có xung đột ưu tiên gây hại chéo (`TeamHarm_raw = 0.000–0.233` NCU), trong khi trên `Set1_14` Tight, mở khóa $\beta_i > 0$ ở `NamedModeCap` giảm `J_pess` mạnh (`80.11 → 70.75` và `112.82 → 99.51` NCU) nhưng đẩy `TeamHarm_raw` từ `3.39 → 5.13` (`λ=0`) và `1.24 → 5.52` NCU (`λ=1/4`, `4.44×`), với `Joint IR OK = 0/28` (`0.0%`). Toàn bộ các dòng `All_30` khớp tuyệt đối `0.0` với `v1_4_audit/tables/audit_03_core30_missing_ir_voi.csv`.

## 4. Tách Nhân Tố Cấu Trúc, Mệnh Đề `P2` / `P2b`, Độ Nhạy $\varepsilon$-NE Trên `Focal_*` & Quyền Hạn (`V14-S1`, `V14-S3`, `V14-S4`, `V14-M2`, `V14-M3`)

### Bảng 4A. Chuỗi tách nhân tố `NQ_Only → NQ+AdminBan → NamedModeCap → NQ+PersTax` trên `Fresh_All_150` (`n = 150`)

| Chế độ | `λ` | So sánh ghép cặp (`Δ = A − B`) | `W/T/L` | `mean Δ` (`%`) | `median Δ` | `worst Δ` | `CI 95%` bootstrap |
| --- | :---: | --- | :---: | ---: | ---: | ---: | :---: |
| tight | `0` | `NQ+AdminBan` − `NQ_Only` | `27/86/37` | +1.156 (+1.47%) | +0.000 | +38.876 | `[+0.081, +2.298]` |
| tight | `0` | **`NamedModeCap` − `NQ+AdminBan`** | `44/103/3` | -2.577 (-3.22%) | +0.000 | +3.389 | `[-3.633, -1.636]` |
| tight | `0` | `NQ+PersTax` − `NamedModeCap` (H2) | `3/132/15` | +0.266 (+0.34%) | +0.000 | +11.495 | `[+0.056, +0.514]` |
| tight | `0` | **`NamedModeCap` − `2D_Unique`** (Quantities vs Prices — phân tách hậu H2) | `136/8/6` | -40.232 (-34.19%) | -41.494 | +6.175 | `[-44.474, -35.974]` |
| tight | `1/4` | `NQ+AdminBan` − `NQ_Only` | `29/86/35` | +1.627 (+1.47%) | +0.000 | +50.261 | `[+0.264, +3.116]` |
| tight | `1/4` | **`NamedModeCap` − `NQ+AdminBan`** | `46/102/2` | -3.552 (-3.15%) | +0.000 | +1.967 | `[-4.987, -2.270]` |
| tight | `1/4` | `NQ+PersTax` − `NamedModeCap` (H2) | `4/127/19` | +0.449 (+0.41%) | +0.000 | +9.616 | `[+0.198, +0.739]` |
| tight | `1/4` | **`NamedModeCap` − `2D_Unique`** (Quantities vs Prices — phân tách hậu H2) | `139/8/3` | -56.998 (-34.33%) | -54.383 | +5.097 | `[-63.003, -50.969]` |
| calibrated | `0` | `NQ+AdminBan` − `NQ_Only` | `41/78/31` | -0.378 (-1.95%) | +0.000 | +7.940 | `[-0.814, +0.019]` |
| calibrated | `0` | **`NamedModeCap` − `NQ+AdminBan`** | `27/117/6` | -0.398 (-2.09%) | +0.000 | +3.373 | `[-0.647, -0.180]` |
| calibrated | `0` | `NQ+PersTax` − `NamedModeCap` (H2) | `47/82/21` | -0.144 (-0.77%) | +0.000 | +4.925 | `[-0.293, +0.011]` |
| calibrated | `0` | **`NamedModeCap` − `2D_Unique`** (Quantities vs Prices — phân tách hậu H2) | `148/1/1` | -15.239 (-45.02%) | -13.402 | +0.917 | `[-16.780, -13.769]` |
| calibrated | `1/4` | `NQ+AdminBan` − `NQ_Only` | `54/72/24` | -1.165 (-3.87%) | +0.000 | +6.770 | `[-1.765, -0.628]` |
| calibrated | `1/4` | **`NamedModeCap` − `NQ+AdminBan`** | `20/120/10` | -0.360 (-1.25%) | +0.000 | +5.979 | `[-0.647, -0.094]` |
| calibrated | `1/4` | `NQ+PersTax` − `NamedModeCap` (H2) | `24/93/33` | +0.254 (+0.89%) | +0.000 | +6.809 | `[-0.022, +0.547]` |
| calibrated | `1/4` | **`NamedModeCap` − `2D_Unique`** (Quantities vs Prices — phân tách hậu H2) | `147/0/3` | -18.530 (-39.33%) | -16.610 | +1.057 | `[-20.705, -16.449]` |

### Mục 4A-2. Tính duy nhất trong mẫu vs. ngoài mẫu, không ép đơn tử (`0%` covert `C1`) & giải phẫu `2/300` nhánh rỗng OOS của `NamedModeCap` (`V14-S3`)

- **Không phải chỉ định tập trung ngầm (`0%` đơn tử):** Trên toàn bộ `1,200` nhánh của `Fresh_All_150`, `NamedModeCap` có **`0/1,200` (`0.0%`)** nhánh chứa hợp đồng đơn tử (`|A_contract| = 1`); số hồ sơ hợp đồng trung bình đạt `9.25–12.35` (trung vị `9–12` hồ sơ, tương đương `14.6%–15.9%` tập khả thi). Các đội vẫn giữ toàn quyền tự quyết có chi trả phí giảm nhẹ hay không.
- **Phát biểu chính xác về tính duy nhất cân bằng (thay cho phát biểu tuyệt đối ở `v1.4`):** Mã `_solve_named_mode_cap` (`v1_4/src/solver_named_quota.py:628-642`) **không** gắn bộ lọc cứng `len(eq_in) == 1`; tuy vậy trong mẫu trên `Core-30`, `360/360` trạng thái của `NamedModeCap` tự nhiên có `eq_count == 1` (nhờ tính đơn điệu suất, Hệ quả `P2.2`). **Ngoài mẫu** trên `Fresh_All_150`, tỷ lệ `E_OOS == {a*}` của `NamedModeCap` đạt **`99.0%`** (`Tight λ=0`) và **`99.67%`** (`Tight λ=1/4`), nhưng giảm xuống **`66.33%`** (`Calibrated λ=0`, kèm `12.67%` đa cân bằng OOS) và **`66.67%`** (`Calibrated λ=1/4`, kèm `12.33%` đa cân bằng OOS) — tương đương `NQ+AdminBan` (`67.67%` / `69.00%`).
- **Giải phẫu `2/300` (`0.67%`) nhánh rỗng cân bằng thuần OOS ở `Fresh Calibrated λ=0`:** (1) **`MSLIB_Set3_01421` (`x=1`, `Set3_Fresh`):** Hợp đồng $u=1, w^{\text{cap}}=(2, 1, 1), \beta^{\text{cap}}=(0, 1, 0)$ (`18` hồ sơ, $a^*=(3, 2, 1)$) phát sinh chu trình nhẹ dưới `2H` (`min_eps_oos = 0.02211` NCU); hồ sơ $\min\varepsilon$ giữ nguyên $a^*$ (`J_pess = 35.95072` NCU), nhưng cận dự phòng `WorstFeasFB = J_worst_contract` vọt lên **`137.39531` NCU** (`a_worst = (0,0,0)`). (2) **`MSLIB_Set4_03041` (`x=0`, `Set4_Fresh`):** Hợp đồng $u=1, w^{\text{cap}}=(2, 1, 1), \beta^{\text{cap}}=(0, 1, 1)$ (`27` hồ sơ, $a^*=(3, 2, 2)$) mở đồng thời $\beta=1$ cho Đội 2 và Đội 3, tạo đúng trò chơi ưu tiên $2 \times 2$ mất cân bằng thuần dưới `2H` (`min_eps_oos = 0.18459` NCU; `J_pess = 24.37479` NCU; `WorstFeasFB = J_worst_contract = 64.88505` NCU) — minh họa thực nghiệm trực tiếp cho cảnh báo lý thuyết `(A2.2)` tại `THEORY_V14_REMEDIATED.md` §2.2.

### Bảng 4B. Kiểm chứng số Mệnh đề `P2` & tỷ lệ trạng thái thỏa `100%` tiên đề `(A2.1)` chặt trên `Core-30` (`V14-M2`)

| Chế độ | `λ` | Tầng (`n_state_u`) | `% NoPureGNE` | `% Đa cân bằng` | `mean #E` | `% GNE vét trần` | `monotone_share` (gồm `max_w=0`) | **`(A2.1)` pair share chặt** | **`% trạng thái thỏa 100% (A2.1)`** | `mean(Pess − Opt)` NCU |
| --- | :---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tight | `0` | `Set1_14` (`84`) | 0.0% | 96.43% | 5.845 | 100.0% | 0.9549 | **0.9592** | **67.86%** | **28.6251** |
| tight | `0` | `Set5_16` (`96`) | 0.0% | 100.0% | 5.927 | 100.0% | 1.0 | **1.0** | **100.0%** | **21.3499** |
| tight | `1/4` | `Set1_14` (`84`) | 0.0% | 96.43% | 5.94 | 100.0% | 0.972 | **0.9746** | **73.81%** | **39.2907** |
| tight | `1/4` | `Set5_16` (`96`) | 0.0% | 100.0% | 5.948 | 100.0% | 1.0 | **1.0** | **100.0%** | **32.2173** |
| calibrated | `0` | `Set1_14` (`84`) | 8.33% | 73.81% | 3.69 | 88.31% | 0.7857 | **0.8024** | **22.62%** | **16.0218** |
| calibrated | `0` | `Set5_16` (`96`) | 0.0% | 98.96% | 5.177 | 96.7% | 0.9495 | **0.954** | **62.5%** | **12.4285** |
| calibrated | `1/4` | `Set1_14` (`84`) | 7.14% | 84.52% | 4.417 | 97.44% | 0.8412 | **0.8559** | **33.33%** | **26.3869** |
| calibrated | `1/4` | `Set5_16` (`96`) | 0.0% | 100.0% | 5.74 | 100.0% | 0.9862 | **0.9878** | **86.46%** | **23.125** |

Báo cáo song song theo `V14-M2` làm rõ cơ chế phân rã giữa hai chế độ: trên `Set5 Tight`, `100.0%` trạng thái thỏa trọn vẹn `(A2.1)` nên `100.0%` GNE vét trần và sinh đa cân bằng (`mean #E = 5.93–5.95`, `Pess − Opt = 21.35–32.22` NCU); ngược lại trên `Set1 Calibrated`, chỉ `22.62%–33.33%` trạng thái thỏa `100%` `(A2.1)`, giải thích trực tiếp vì sao số cân bằng giảm còn `3.69–4.42` và tỷ lệ `pct_astar_in_eq_oos` tụt xuống `~66–69%`.

### Bảng 4B-2. Phản thực tế ngoài mô hình cho Mệnh đề `P2b`: Tinh lọc giá ẩn Rosen & Trần mềm phạt tuyến tính trên $M^K = 125$ (`V14-S4`)

Bên cạnh chứng minh đại số Mệnh đề `P2b` dưới trần vật lý `(A2b.1)` ($R_{D^{\text{feas}}} = E$), bảng dưới tổng hợp phép kiểm chứng phản thực tế trên không gian đầy đủ $M^K = 125$ hồ sơ (`12` dự án đại diện: `6 Set1 + 6 Set5`, `96` nhánh; `v1_4_audit/tables/audit_06_p2b_rosen_softcap_counterfactual.csv`):

| Chế độ | `λ` | `% Rosen R_M ≠ ∅` (`avail`) | `mean #E` Rosen (in) | `J_Rosen` OOS | `J_SoftCap (π=15)` OOS (`#E` OOS) | `J_2D_Unique` OOS | **`J_NamedModeCap`** OOS | `Rosen − NMC` | `SoftCap − NMC` |
| --- | :---: | :---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: |
| tight | `0` | 100.0% (`12/12`) | 1.25 | 112.00 | 79.98 (`1.083`) | 105.01 | **75.61** | **`+36.39`** | **`+4.37`** |
| tight | `1/4` | 95.83% (`11/12`) | 1.522 | 160.74 | 112.15 (`1.292`) | 152.77 | **106.24** | **`+54.01`** | **`+5.92`** |
| calibrated | `0` | 100.0% (`12/12`) | 1.708 | 24.36 | 21.23 (`2.542`) | 26.89 | **16.60** | **`+7.76`** | **`+4.63`** |
| calibrated | `1/4` | 100.0% (`12/12`) | 1.792 | 31.65 | 30.09 (`2.625`) | 40.00 | **25.99** | **`+5.67`** | **`+4.10`** |

**Kết luận `P2b`:** Cả giá ẩn biến phân Rosen (`+5.67` đến `+54.01` NCU tệ hơn `NamedModeCap`) lẫn trần mềm phạt vượt trần tuyến tính $\pi_{\text{over}}=15$ NCU/suất (`+4.10` đến `+5.92` NCU tệ hơn) đều không khắc phục được sự yếu kém ngoài mẫu của định giá ẩn danh trước hạn ngạch đích danh. *(Lưu ý mẫu số ghép cặp: tại `tight λ=1/4`, Rosen có `avail = 11/12` dự án, nên cột `Rosen − NMC = +54.01` tính ghép cặp trên đúng `11` dự án khả dụng [`160.74 − 106.73`], còn cột `J_NamedModeCap = 106.24` và `SoftCap − NMC = +5.92` tính trên đủ `12/12` dự án.)*

### Bảng 4C. Tỷ lệ tự cưỡng chế ngoài mẫu của `Focal_*` tại $\varepsilon = 0$ trên `Fresh_All_150` (`300` nhánh/ô)

| Chế độ | `λ` | Cơ chế | `n_branches` | `% a* ∈ E_OOS` | `% E_OOS == {a*}` | `% E_OOS = ∅` | `Pess` mean (nhánh) | `InSample a*` mean |
| --- | :---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| tight | `0` | `NamedQuota_Plus_AdminBan` | 300 | **100.0%** | 100.0% | 0.0% | 80.008 | 80.008 |
| tight | `0` | `NamedModeCap` | 300 | **99.0%** | 99.0% | 0.0% | 77.432 | 77.364 |
| tight | `0` | `Focal_AdminBan_Opt` | 300 | **100.0%** | 0.0% | 0.0% | 80.008 | 80.008 |
| tight | `0` | `Focal_Untolled_Stack_Opt` | 300 | **96.67%** | 0.33% | 0.0% | 78.784 | 77.740 |
| tight | `0` | `Focal_FirstBest` | 300 | **80.33%** | 0.0% | 0.0% | 83.907 | 77.314 |
| tight | `1/4` | `NamedQuota_Plus_AdminBan` | 300 | **100.0%** | 100.0% | 0.0% | 112.600 | 112.600 |
| tight | `1/4` | `NamedModeCap` | 300 | **99.67%** | 99.67% | 0.0% | 109.048 | 109.048 |
| tight | `1/4` | `Focal_AdminBan_Opt` | 300 | **100.0%** | 0.0% | 0.0% | 112.600 | 112.600 |
| tight | `1/4` | `Focal_Untolled_Stack_Opt` | 300 | **96.0%** | 0.0% | 0.0% | 111.509 | 109.563 |
| tight | `1/4` | `Focal_FirstBest` | 300 | **74.67%** | 0.0% | 0.0% | 121.257 | 108.982 |
| calibrated | `0` | `NamedQuota_Plus_AdminBan` | 300 | **67.67%** | 67.67% | 0.0% | 19.011 | 18.131 |
| calibrated | `0` | `NamedModeCap` | 300 | **66.33%** | 66.33% | 0.67% | 18.614 | 17.834 |
| calibrated | `0` | `Focal_AdminBan_Opt` | 300 | **67.67%** | 1.0% | 0.0% | 19.508 | 18.131 |
| calibrated | `0` | `Focal_Untolled_Stack_Opt` | 300 | **63.33%** | 1.33% | 1.67% | 20.720 | 18.159 |
| calibrated | `0` | `Focal_FirstBest` | 291 | **51.2%** | 0.69% | 1.37% | 22.339 | 17.930 |
| calibrated | `1/4` | `NamedQuota_Plus_AdminBan` | 300 | **69.0%** | 69.0% | 0.0% | 28.940 | 28.026 |
| calibrated | `1/4` | `NamedModeCap` | 300 | **66.67%** | 66.67% | 0.0% | 28.580 | 27.686 |
| calibrated | `1/4` | `Focal_AdminBan_Opt` | 300 | **69.0%** | 1.0% | 0.0% | 30.289 | 28.026 |
| calibrated | `1/4` | `Focal_Untolled_Stack_Opt` | 300 | **61.33%** | 1.33% | 2.67% | 32.144 | 28.192 |
| calibrated | `1/4` | `Focal_FirstBest` | 293 | **49.15%** | 1.02% | 2.73% | 34.749 | 28.088 |

*(Lưu ý `V14-S4`: `Focal_FirstBest` có `291/300` và `293/300` nhánh hợp lệ ở Calibrated, tương ứng `141/150` và `143/150` dự án đủ cả hai nhánh ở Bảng 3A-3, 3A-4.)*

### Bảng 4C-2. Phép phá giả thiết độ nhạy $\varepsilon$-cân bằng trên `Focal_*` (`Fresh_All_150`, $\varepsilon \in \{0, 0.1, 0.5, 1.0\}$ NCU — đóng `V14-S1`)

Trên `97/300` (`λ=0`) và `93/300` (`λ=1/4`) nhánh Calibrated mà `Focal_AdminBan_Opt` rời cân bằng thuần chính xác (`ε = 0`), hối tiếc lệch đơn phương cực nhỏ: `Calibrated λ=0` có `p25 = 0.24388`, **`median = 0.52144`**, `p75 = 0.6554`, **`max = 1.02136` NCU** (`96.91% ≤ 1.0` NCU); `Calibrated λ=1/4` có `p25 = 0.36758`, **`median = 0.77083`**, `p75 = 1.05289`, **`max = 1.46612` NCU** (`73.12% ≤ 1.0` NCU). Bảng 4C-2 đối chiếu `H3` và `NamedModeCap vs Focal_*` dưới cả mô hình bất đối xứng (`4A`: chỉ `Focal` hưởng độ ì $\varepsilon$) và mô hình đối xứng (`4B`: cả hai cơ chế trong `C3m` đều hưởng độ ì $\varepsilon$):

| So sánh & Mô hình | Chế độ | `λ` | `ε = 0` (`mean Δ`, `W/T/L`, `p`) | `ε = 0.1` (`mean Δ`, `W/T/L`, `p`) | `ε = 0.5` (`mean Δ`, `W/T/L`, `p`) | `ε = 1.0` (`mean Δ`, `W/T/L`, `p`) |
| --- | --- | :---: | --- | --- | --- | --- |
| **`H3` (`4A`: `NQ+AB(0)` vs `Focal_AB(ε)`)** | tight | `0` | `+0.000` (`0/150/0`, `p_H=1.0000`) | `+0.000` (`0/150/0`, `p_H=1.0000`) | `+0.000` (`0/150/0`, `p_H=1.0000`) | `+0.000` (`0/150/0`, `p_H=1.0000`) |
| **`H3` (`4A`: `NQ+AB(0)` vs `Focal_AB(ε)`)** | tight | `1/4` | `+0.000` (`0/150/0`, `p_H=1.0000`) | `+0.000` (`0/150/0`, `p_H=1.0000`) | `+0.000` (`0/150/0`, `p_H=1.0000`) | `+0.000` (`0/150/0`, `p_H=1.0000`) |
| **`H3` (`4A`: `NQ+AB(0)` vs `Focal_AB(ε)`)** | calibrated | `0` | `-0.497` (`50/86/14`, `p_H=8.82e-05`) | `-0.276` (`44/86/20`, `p_H=0.1065`) | `+0.248` (`20/80/50`, `p_H=1.0000`) | `+0.852` (`2/57/91`, `p_H=1.0000`) |
| **`H3` (`4A`: `NQ+AB(0)` vs `Focal_AB(ε)`)** | calibrated | `1/4` | `-1.349` (`66/78/6`, `p_H=6.11e-11`) | `-1.008` (`60/78/12`, `p_H=3.54e-06`) | `-0.084` (`39/78/33`, `p_H=1.0000`) | `+0.670` (`12/71/67`, `p_H=1.0000`) |
| **`H3` (`4B` đối xứng: `NQ+AB(ε)` vs `Focal_AB(ε)`)** | calibrated | `0` | `-0.497` (`50/86/14`, `p_H=8.82e-05`) | `-0.395` (`45/92/13`, `p_H=0.0008`) | `-0.276` (`21/126/3`, `p_H=0.0053`) | `-0.020` (`2/148/0`, `p_H=0.7978`) |
| **`H3` (`4B` đối xứng: `NQ+AB(ε)` vs `Focal_AB(ε)`)** | calibrated | `1/4` | `-1.349` (`66/78/6`, `p_H=6.11e-11`) | `-1.155` (`61/84/5`, `p_H=9.18e-10`) | `-0.584` (`41/107/2`, `p_H=3.24e-08`) | `-0.158` (`14/135/1`, `p_H=0.0188`) |
| `NMC(0)` vs `Focal_AB(ε)` (`4A`) | tight | `0` | `-2.577` (`44/103/3`, `p_2s=2.89e-11`) | `-2.577` (`44/103/3`, `p_2s=2.89e-11`) | `-2.577` (`44/103/3`, `p_2s=2.89e-11`) | `-2.577` (`44/103/3`, `p_2s=2.89e-11`) |
| `NMC(0)` vs `Focal_AB(ε)` (`4A`) | tight | `1/4` | `-3.552` (`46/102/2`, `p_2s=7.82e-13`) | `-3.552` (`46/102/2`, `p_2s=7.82e-13`) | `-3.552` (`46/102/2`, `p_2s=7.82e-13`) | `-3.552` (`46/102/2`, `p_2s=7.82e-13`) |
| `NMC(0)` vs `Focal_AB(ε)` (`4A`) | calibrated | `0` | `-0.894` (`69/66/15`, `p_2s=4.68e-08`) | `-0.673` (`64/66/20`, `p_2s=4.00e-05`) | `-0.150` (`41/61/48`, `p_2s=0.2235`) | `+0.454` (`19/46/85`, `p_2s=4.01e-07`) |
| `NMC(0)` vs `Focal_AB(ε)` (`4A`) | calibrated | `1/4` | `-1.709` (`76/59/15`, `p_2s=9.39e-12`) | `-1.369` (`70/59/21`, `p_2s=1.44e-07`) | `-0.444` (`51/59/40`, `p_2s=0.1696`) | `+0.309` (`28/53/69`, `p_2s=0.0017`) |
| `NMC(ε)` vs `Focal_Untolled(ε)` (`4B` đối xứng) | tight | `0` | `-1.353` (`28/114/8`, `p_2s=0.0001`) | `-0.713` (`26/116/8`, `p_2s=0.0008`) | `-0.391` (`24/117/9`, `p_2s=0.0130`) | `-0.377` (`23/118/9`, `p_2s=0.0184`) |
| `NMC(ε)` vs `Focal_Untolled(ε)` (`4B` đối xứng) | tight | `1/4` | `-2.462` (`32/107/11`, `p_2s=0.0007`) | `-2.367` (`32/107/11`, `p_2s=0.0007`) | `-1.194` (`30/108/12`, `p_2s=0.0085`) | `-0.733` (`29/109/12`, `p_2s=0.0174`) |
| `NMC(ε)` vs `Focal_Untolled(ε)` (`4B` đối xứng) | calibrated | `0` | `-2.106` (`71/61/18`, `p_2s=3.78e-08`) | `-1.676` (`66/64/20`, `p_2s=1.31e-06`) | `-0.599` (`46/93/11`, `p_2s=0.0001`) | `-0.345` (`31/111/8`, `p_2s=0.0012`) |
| `NMC(ε)` vs `Focal_Untolled(ε)` (`4B` đối xứng) | calibrated | `1/4` | `-3.564` (`90/48/12`, `p_2s=2.26e-13`) | `-3.505` (`88/52/10`, `p_2s=5.20e-13`) | `-1.476` (`69/73/8`, `p_2s=2.47e-09`) | `-0.710` (`48/96/6`, `p_2s=3.69e-06`) |

### Bảng 4C-3. Mô hình `4C` (Đối kháng trên `Core-30`): Bảo hiểm chống sụp đổ phối hợp dưới tập $\varepsilon$-NE

| Chế độ | `λ` | `ε` (NCU) | `AdminBan` (`#ε-NE` / `J_worst` NCU) | `NQ+AdminBan` (`#ε-NE` / `J_worst` NCU) | **`NamedModeCap`** (`#ε-NE` / `J_worst` NCU) | Thiệt hại bị chặn (`AB − NMC`) |
| --- | :---: | :---: | :---: | :---: | :---: | ---: |
| tight | `0` | `0.0` | `6` / `97.70` | `1` / `79.88` | **`1` / `75.50`** | **`+22.21`** |
| tight | `0` | `0.1` | `6` / `97.70` | `1` / `79.88` | **`1` / `75.50`** | **`+22.21`** |
| tight | `0` | `0.5` | `6` / `97.70` | `1` / `79.88` | **`1` / `75.50`** | **`+22.21`** |
| tight | `0` | `1.0` | `6` / `97.70` | `1` / `79.88` | **`1.117` / `76.59`** | **`+21.11`** |
| tight | `1/4` | `0.0` | `6` / `140.01` | `1` / `112.34` | **`1` / `106.06`** | **`+33.95`** |
| tight | `1/4` | `0.1` | `6` / `140.01` | `1` / `112.34` | **`1` / `106.06`** | **`+33.95`** |
| tight | `1/4` | `0.5` | `6` / `140.01` | `1` / `112.34` | **`1` / `106.06`** | **`+33.95`** |
| tight | `1/4` | `1.0` | `6` / `140.01` | `1` / `112.34` | **`1.017` / `106.09`** | **`+33.92`** |
| calibrated | `0` | `0.0` | `3` / `24.40` | `1.133` / `17.74` | **`1.167` / `16.85`** | **`+7.55`** |
| calibrated | `0` | `0.1` | `3.5` / `24.67` | `1.233` / `17.75` | **`1.25` / `16.89`** | **`+7.78`** |
| calibrated | `0` | `0.5` | `5.783` / `25.80` | `1.75` / `18.93` | **`1.783` / `18.01`** | **`+7.79`** |
| calibrated | `0` | `1.0` | `9.6` / `27.71` | `2.417` / `20.33` | **`2.55` / `19.25`** | **`+8.45`** |
| calibrated | `1/4` | `0.0` | `4.033` / `37.32` | `1.1` / `27.24` | **`1.1` / `26.10`** | **`+11.21`** |
| calibrated | `1/4` | `0.1` | `4.317` / `37.73` | `1.133` / `27.24` | **`1.15` / `26.10`** | **`+11.62`** |
| calibrated | `1/4` | `0.5` | `5.283` / `38.69` | `1.467` / `27.61` | **`1.583` / `26.56`** | **`+12.12`** |
| calibrated | `1/4` | `1.0` | `6.617` / `40.11` | `1.9` / `28.78` | **`2.1` / `27.81`** | **`+12.30`** |

**Khung kết luận chuẩn hóa cho `H3` (`V14-S1`):** Khi đội có độ ì hợp lý $\varepsilon \in [0.5, 1.0]$ NCU, khuyến nghị tiêu điểm `Focal_AdminBan_Opt` đạt chi phí kỳ vọng tương đương hạn ngạch cứng cùng chế độ (`H3` sụp về `0/4` ô tại $\varepsilon = 0.5$ NCU ở `4A` và tại $\varepsilon = 1.0$ NCU ở cả `4B` đối xứng; tại $\varepsilon = 2.0$ NCU hai bên trùng khít `0/150/0`). Do đó, đúng theo `PREREGISTRATION_V14.md:48`, đóng góp khoa học vững chắc của **`NamedModeCap`** so với khuyến nghị tiêu điểm dưới quyền hạn đơn điệu `C3m` gồm đúng **2 vế**: **(i) Bảo hiểm chọn cân bằng / chống sụp đổ phối hợp** — ghim tập $\varepsilon$-NE quanh `1.00–2.55` hồ sơ thay vì `3.00–9.60` hồ sơ của `AdminBan`, chặn rủi ro tổn thất `7.55–33.95` NCU (Calibrated `7.55–12.30` NCU; Tight `21.11–33.95` NCU) khi phối hợp tiêu điểm gãy (`4C`); và **(ii) Mở khóa trần ưu tiên cá nhân hóa ở chế độ Tight** — `NamedModeCap` thắng `Focal_AdminBan_Opt` **`−2.577 / −3.552` NCU (`p_2s ≤ 2.89e-11`) bất biến với mọi $\varepsilon \ge 0$**, và thắng `Focal_Untolled_Stack_Opt` trong mô hình đối xứng `4B` ở cả Calibrated lẫn Tight (`−0.345` đến `−3.564` NCU trên toàn lưới $\varepsilon \le 1.0$).

### Bảng 4D. Thu gọn `EACGR` thành bảng ánh xạ quyền tổ chức → lớp cơ chế khả dụng (ghi chú nhất quán `NE` vs `GNE` — đóng `V14-M3`)

| Chế độ quyền hạn tổ chức (Agile Governance) | Quyền cấp cho Leader | Lớp cơ chế khả dụng đại diện | Ghi chú `v1.4` & đối chiếu mã nguồn |
| --- | --- | --- | --- |
| `C1` Tập trung (*Centralized Mandate*) | Chỉ định trực tiếp chế độ từng đội | `B0`, `B6a`, `B6b1`, `B6b2` | Mốc tham chiếu *first-best*, không khả dụng cho đội tự chủ |
| `C2` Định giá ẩn danh (`NoFocal`) | Phí/thưởng ẩn danh `1D/2D`, cấm trần đích danh | `AdminBan`, `1D_Tau`, `2D_TauSigma` | Mong manh OOS do ràng buộc chung sinh đa cân bằng (`GNE`, `B3`) |
| `C3` Hạn ngạch đích danh (`Strict BB`) | Phân bổ trần đích danh $(w_i, \beta_i)$ + thuế nội bộ | `NQ_Only`, `NQ+AdminBan`, **`NamedModeCap`**, `NQ+PersTax` | `C3` gốc cấm `Focal_*` (`X-M1` không đơn điệu — chỉ giữ cho hồi quy `v1.3`) |
| **`C3m` Đơn điệu quyền (`MonotoneFocal`)** | `C3` **+** công bố khuyến nghị tiêu điểm `Focal_*` | `23` cơ chế (`C3` **+** `Focal_AdminBan_Opt`, `Focal_Untolled_Stack_Opt`, `Focal_FirstBest`) | **Chuẩn so sánh công bằng `v1.4` (`X-M1`):** bật đồng thời cả `NE` (`B1`) và `GNE` (`B3`) |
| `C3b` Chia sẻ chi phí (`Weak BB`) | `C3` **+** chuyển giao đội $\to$ Leader (`WBB`) | Thêm `NQ_PersTax_WBB_IR` | Đóng gói thành mệnh đề giới hạn **P4** (không đề xuất làm giải pháp OOS IR) |

> **Ghi chú đối chiếu thuật ngữ `NE` vs `GNE` (`V14-M3`):** Theo Bổ đề `P3.0` (`THEORY_V14_REMEDIATED.md` §3.3), trò chơi con hợp đồng dưới `NamedQuota_*` và `NamedModeCap` là cân bằng Nash chuẩn (**`NE`, trục `B1`**) trên tích Descartes $\prod_i M_i(q_i)$ vì ràng buộc trần chung không còn tác động trực tiếp vào tập hành động khả thi. Trong mã đã niêm phong `v1_4/src/eacgr_live_gate.py:335-417, 581`, chuỗi phân loại kế thừa `"family": "Stackelberg-GNE"` và đánh giá `follower_subgame_given_uL` theo nhãn `"GNE"` được giữ nguyên để không đột biến `v1_4/`. Cách gắn nhãn kế thừa này **không làm thay đổi tập `23` cơ chế hợp lệ của `C3m`** (xác nhận trên `30/30` dự án tại `v1_4_audit/tables/audit_08_post_zero_mutation_and_c3m.json`).

## 5. Kiểm Định Tương Đương `TOST` & Price of Autonomy (`H4`, `H2-TOST`, `R2` & TOST cho `NamedModeCap` — đóng `V14-S3`)

### Bảng 5A. Price of Autonomy (`Fresh_All_150`, `n = 150`, CI 95% bootstrap `10,000` mẫu) & kết quả `TOST` đầy đủ

| Chế độ | `λ` | Cặp so sánh (`Δ = Prop − Comp`) | `W/T/L` | `mean Δ` (`%` Comp) | `median Δ` | `CI 95%` bootstrap | Biên `±1` / `±2%` (NCU) | `p_TOST (abs / rel)` | `p_Holm / p_TOST` |
| --- | :---: | --- | :---: | ---: | ---: | :---: | :---: | :---: | ---: |
| tight | `0` | `NQ+PersTax` − `B6b1` (**H4**, xác nhận) | `7/123/20` | +0.383 (+0.50%) | +0.000 | `[+0.133, +0.676]` | `1.0` / `1.546` | `1.26e-17` / `7.96e-20` | `8.82e-17` (Holm) |
| tight | `0` | **`NamedModeCap` − `B6b1`** *(TOST hậu H2)* | `4/138/8` | +0.117 (+0.15%) | +0.000 | `[+0.003, +0.282]` | `1.0` / `1.546` | `2.18e-29` / `2.08e-29` | `2.18e-29` (chưa Holm) |
| tight | `0` | `NQ+PersTax` − `NamedModeCap` (**H2-TOST**, xác nhận) | `3/132/15` | +0.266 (+0.34%) | +0.000 | `[+0.056, +0.514]` | `1.0` / `1.549` | `9.53e-22` / `4.49e-23` | `7.62e-21` (Holm) |
| tight | `0` | `NamedModeCap` − `B6b2_SAA_S1` *(TOST hậu H2)* | `44/67/39` | -0.861 (-1.10%) | +0.000 | `[-1.379, -0.351]` | `1.0` / `1.566` | `0.0093` / `0.0035` | `0.0093` (chưa Holm) |
| tight | `1/4` | `NQ+PersTax` − `B6b1` (**H4**, xác nhận) | `9/118/23` | +0.514 (+0.47%) | +0.000 | `[+0.240, +0.822]` | `1.0` / `2.180` | `4.33e-12` / `2.05e-18` | `2.17e-11` (Holm) |
| tight | `1/4` | **`NamedModeCap` − `B6b1`** *(TOST hậu H2)* | `5/138/7` | +0.065 (+0.06%) | +0.000 | `[-0.011, +0.190]` | `1.0` / `2.180` | `6.68e-31` / `5.78e-31` | `6.68e-31` (chưa Holm) |
| tight | `1/4` | `NQ+PersTax` − `NamedModeCap` (**H2-TOST**, xác nhận) | `4/127/19` | +0.449 (+0.41%) | +0.000 | `[+0.198, +0.739]` | `1.0` / `2.181` | `5.41e-15` / `3.64e-20` | `3.25e-14` (Holm) |
| tight | `1/4` | `NamedModeCap` − `B6b2_SAA_S1` *(TOST hậu H2)* | `39/82/29` | -0.678 (-0.62%) | +0.000 | `[-1.157, -0.217]` | `1.0` / `2.195` | `1.68e-07` / `4.54e-09` | `1.68e-07` (chưa Holm) |
| calibrated | `0` | `NQ+PersTax` − `B6b1` (**H4**, xác nhận) | `17/57/76` | +0.543 (+3.03%) | +0.055 | `[+0.398, +0.697]` | `1.0` / `0.359` | `9.37e-10` / `0.9656` | `1.0000` (Holm) |
| calibrated | `0` | **`NamedModeCap` − `B6b1`** *(TOST hậu H2)* | `17/43/90` | +0.687 (+3.83%) | +0.566 | `[+0.536, +0.838]` | `1.0` / `0.359` | `2.29e-06` / `0.9999` | `0.9999` (chưa Holm) |
| calibrated | `0` | `NQ+PersTax` − `NamedModeCap` (**H2-TOST**, xác nhận) | `47/82/21` | -0.144 (-0.77%) | +0.000 | `[-0.293, +0.011]` | `1.0` / `0.372` | `2.50e-20` / `3.43e-08` | `1.03e-07` (Holm) |
| calibrated | `0` | `NamedModeCap` − `B6b2_SAA_S1` *(TOST hậu H2)* | `69/25/56` | -0.894 (-4.58%) | +0.000 | `[-1.411, -0.382]` | `1.0` / `0.390` | `0.2155` / `0.8155` | `0.8155` (chưa Holm) |
| calibrated | `1/4` | `NQ+PersTax` − `B6b1` (**H4**, xác nhận) | `10/49/91` | +0.874 (+3.12%) | +0.343 | `[+0.672, +1.093]` | `1.0` / `0.559` | `0.0017` / `0.6196` | `1.0000` (Holm) |
| calibrated | `1/4` | **`NamedModeCap` − `B6b1`** *(TOST hậu H2)* | `24/47/79` | +0.619 (+2.22%) | +0.248 | `[+0.320, +0.910]` | `1.0` / `0.559` | `0.0018` / `0.6316` | `0.6316` (chưa Holm) |
| calibrated | `1/4` | `NQ+PersTax` − `NamedModeCap` (**H2-TOST**, xác nhận) | `24/93/33` | +0.254 (+0.89%) | +0.000 | `[-0.022, +0.547]` | `1.0` / `0.572` | `1.31e-12` / `1.08e-10` | `4.34e-10` (Holm) |
| calibrated | `1/4` | `NamedModeCap` − `B6b2_SAA_S1` *(TOST hậu H2)* | `54/29/67` | -0.721 (-2.46%) | +0.000 | `[-1.228, -0.234]` | `1.0` / `0.586` | `0.0188` / `0.0794` | `0.0794` (chưa Holm) |

**Kết luận `TOST` (`V14-S3`):** Tương tự `H4`, kiểm định TOST hậu `H2` cho **`NamedModeCap − B6b1`** (`audit_02_shadow_namedmodecap_checks.csv`) đạt tương đương cực chặt ở chế độ Tight (`+0.15%` / `+0.06%`, `p_TOST = 2.18e-29` và `6.68e-31`, `t`-TOST tham số `≤ 1.50e-23`), nhưng **thất bại hoàn toàn ở biên tương đối `±2%` tại Calibrated** (`+3.83%`, `p_TOST_rel = 0.9999` ở `λ=0`; `+2.22%`, `p_TOST_rel = 0.6316` ở `λ=1/4`, dù vẫn đạt biên tuyệt đối `±1` NCU với `p_TOST_abs = 2.29e-6` và `0.0018`). Tái phân tích `R2` trên `v1.3` (`REANALYSIS_R1_R2_REMEDIATED.md`) xác nhận `0/128` ô tương đương với `B6b2_Reactive_SAA_S1` sau Holm, nên bài báo báo cáo trực tiếp độ lớn Price of Autonomy kèm CI 95% mà không tuyên bố tương đương tổng quát.

## 6. Giới Hạn Của Chuyển Giao Trọn Gói Tĩnh (`Mệnh đề P4` / `H6` — Đóng Khung Không Rò Rỉ `V14-S4`)

Mệnh đề **P4** (`THEORY_V14_REMEDIATED.md` §4) chứng minh điều kiện cần và đủ để tồn tại khoản trọn gói tĩnh cân bằng ngân sách đóng ($\sum_{p \in \mathcal{N}} s_p = 0$) bảo đảm IR bền vững trên tập mơ hồ $\mathcal{P}$ là $S_{\text{rob}} = \sum_{p \in \mathcal{N}} \min_{P \in \mathcal{P}} \Delta_p(P) \ge 0$. **Đóng khung chống hiểu nhầm rò rỉ (`V14-S4`):** Trong Bảng `6A`, tập mơ hồ $\mathcal{P}_6 = \{1\text{H}, 5\text{ eval bank } 2\text{H}\}$ chứa sẵn các bank đánh giá `2H` nên **chỉ là phép kiểm chứng cơ chế hậu nghiệm (*oracle diagnostic*)** nhằm tách hai nguyên nhân thất bại (Hệ quả `P4.2` & `P4.3`), **tuyệt đối không trình bày $s^{\text{rob}}$ như một giải pháp triển khai bảo đảm IR ngoài mẫu**. Bảng `6B` báo cáo song song phép đối chứng **tiền nghiệm không rò rỉ `1H`-bootstrap** (`0%` chạm `2H`) từ `v1_4_audit/tables/audit_05_06_summary.json`.

### Bảng 6A. Kiểm chứng cơ chế hậu nghiệm (Oracle trên $\mathcal{P}_6$) của `P4` / `P4.2` / `P4.3` (`H6`, `Core-30`)

| Chế độ | `λ` | Cơ chế | Tầng | `P4 ok` (`%`) | `JOK OOS` (`%`) | `Proj BF` (`%`) | `EqShift` (`%`) | `Ch1 / Ch2` worst | `s_rob` oracle rescue (`ok/feas`) | `P4→JFail` (Sens/Spec) | `P4.2→JFail` (Sens/Spec) | `P4→BF` proj (Sens/Spec) |
| --- | :---: | --- | --- | ---: | ---: | ---: | ---: | :---: | :---: | :---: | :---: | :---: |
| tight | `0` | `NQ_WBB_IR` | `All_30` | 83.33% | 40.0% | 36.67% | 0.0% | -4.40 / 0.00 | 27 (`50/50`) | 0.25 / 0.96 | 1.00 / 0.58 | 0.45 / 0.84 |
| tight | `0` | `NQ_WBB_IR` | `Set1_14` | 82.14% | 21.43% | 35.71% | 0.0% | -4.97 / 0.00 | 18 (`23/23`) | 0.18 / 0.83 | 1.00 / 0.67 | 0.00 / 0.67 |
| tight | `0` | `NQ_WBB_IR` | `Set5_16` | 84.38% | 56.25% | 37.5% | 0.0% | -3.91 / 0.00 | 9 (`27/27`) | 0.36 / 1.00 | 1.00 / 0.56 | 0.83 / 1.00 |
| tight | `0` | `2D_Unique_IR` | `All_30` | 15.0% | 0.0% | 33.33% | 80.0% | -4.30 / -11.98 | 9 (`9/9`) | 0.85 / — | 1.00 / — | 0.90 / 0.00 |
| tight | `0` | `2D_Unique_IR` | `Set1_14` | 21.43% | 0.0% | 42.86% | 71.43% | -5.19 / -10.62 | 6 (`6/6`) | 0.79 / — | 1.00 / — | 0.83 / 0.00 |
| tight | `0` | `2D_Unique_IR` | `Set5_16` | 9.38% | 0.0% | 25.0% | 87.5% | -3.52 / -13.17 | 3 (`3/3`) | 0.91 / — | 1.00 / — | 1.00 / 0.00 |
| tight | `1/4` | `NQ_WBB_IR` | `All_30` | 81.67% | 50.0% | 43.33% | 0.0% | -6.84 / 0.00 | 18 (`48/49`) | 0.37 / 1.00 | 1.00 / 0.63 | 0.62 / 0.94 |
| tight | `1/4` | `NQ_WBB_IR` | `Set1_14` | 78.57% | 32.14% | 57.14% | 0.0% | -8.34 / 0.00 | 12 (`21/22`) | 0.32 / 1.00 | 1.00 / 0.56 | 0.38 / 0.83 |
| tight | `1/4` | `NQ_WBB_IR` | `Set5_16` | 84.38% | 65.62% | 31.25% | 0.0% | -5.53 / 0.00 | 6 (`27/27`) | 0.45 / 1.00 | 1.00 / 0.67 | 1.00 / 1.00 |
| tight | `1/4` | `2D_Unique_IR` | `All_30` | 15.0% | 0.0% | 30.0% | 80.0% | -6.46 / -17.68 | 9 (`9/9`) | 0.85 / — | 1.00 / — | 0.89 / 0.05 |
| tight | `1/4` | `2D_Unique_IR` | `Set1_14` | 21.43% | 0.0% | 42.86% | 64.29% | -8.18 / -14.28 | 6 (`6/6`) | 0.79 / — | 1.00 / — | 0.83 / 0.12 |
| tight | `1/4` | `2D_Unique_IR` | `Set5_16` | 9.38% | 0.0% | 18.75% | 93.75% | -4.95 / -20.65 | 3 (`3/3`) | 0.91 / — | 1.00 / — | 1.00 / 0.00 |
| calibrated | `0` | `NQ_WBB_IR` | `All_30` | 78.33% | 46.67% | 56.67% | 21.67% | -4.51 / -0.22 | 21 (`47/47`) | 0.34 / 0.93 | 1.00 / 0.61 | 0.59 / 0.85 |
| calibrated | `0` | `NQ_WBB_IR` | `Set1_14` | 89.29% | 32.14% | 64.29% | 14.29% | -4.37 / -0.19 | 16 (`25/25`) | 0.16 / 1.00 | 1.00 / 0.33 | 0.22 / 0.80 |
| calibrated | `0` | `NQ_WBB_IR` | `Set5_16` | 68.75% | 59.38% | 50.0% | 28.12% | -4.64 / -0.24 | 5 (`22/22`) | 0.62 / 0.89 | 1.00 / 0.74 | 1.00 / 0.88 |
| calibrated | `0` | `2D_Unique_IR` | `All_30` | 40.0% | 6.67% | 46.67% | 100.0% | -4.27 / -5.40 | 19 (`21/23`) | 0.61 / 0.50 | 1.00 / 0.00 | 0.86 / 0.06 |
| calibrated | `0` | `2D_Unique_IR` | `Set1_14` | 53.57% | 10.71% | 35.71% | 100.0% | -4.29 / -4.58 | 13 (`14/14`) | 0.44 / 0.33 | 1.00 / 0.00 | 0.60 / 0.11 |
| calibrated | `0` | `2D_Unique_IR` | `Set5_16` | 28.12% | 3.12% | 56.25% | 100.0% | -4.26 / -6.11 | 6 (`7/9`) | 0.74 / 1.00 | 1.00 / 0.00 | 1.00 / 0.00 |
| calibrated | `1/4` | `NQ_WBB_IR` | `All_30` | 86.67% | 45.0% | 26.67% | 26.67% | -7.67 / -0.38 | 24 (`51/52`) | 0.24 / 1.00 | 0.97 / 0.44 | 0.38 / 0.82 |
| calibrated | `1/4` | `NQ_WBB_IR` | `Set1_14` | 89.29% | 32.14% | 50.0% | 25.0% | -7.58 / -0.42 | 16 (`25/25`) | 0.16 / 1.00 | 1.00 / 0.33 | 0.29 / 1.00 |
| calibrated | `1/4` | `NQ_WBB_IR` | `Set5_16` | 84.38% | 56.25% | 6.25% | 28.12% | -7.75 / -0.35 | 8 (`26/27`) | 0.36 / 1.00 | 0.93 / 0.50 | 1.00 / 0.73 |
| calibrated | `1/4` | `2D_Unique_IR` | `All_30` | 56.67% | 8.33% | 23.33% | 96.67% | -7.08 / -6.12 | 28 (`33/34`) | 0.47 / 1.00 | 1.00 / 0.40 | 1.00 / 0.39 |
| calibrated | `1/4` | `2D_Unique_IR` | `Set1_14` | 75.0% | 7.14% | 21.43% | 96.43% | -7.34 / -5.45 | 18 (`20/21`) | 0.27 / 1.00 | 1.00 / 0.50 | 1.00 / 0.73 |
| calibrated | `1/4` | `2D_Unique_IR` | `Set5_16` | 40.62% | 9.38% | 25.0% | 96.88% | -6.85 / -6.71 | 10 (`13/13`) | 0.66 / 1.00 | 1.00 / 0.33 | 1.00 / 0.08 |

### Bảng 6B. Đối chứng tiền nghiệm không rò rỉ (`1H`-bootstrap) vs. Oracle hậu nghiệm $\mathcal{P}_6$ trên `NQ_WBB_IR` (`Core-30`, `60` nhánh/ô — đóng `V14-S4`)

| Chế độ | `λ` | `s^code` OOS Joint IR | `1H`-boot khả thi | **`1H`-boot $s^{\text{rob}}$ OOS Joint IR (tiền nghiệm, `0%` rò rỉ)** | Nhánh cứu được (`1H`-boot) | **Nhánh vỡ mới (`1H`-boot)** | Oracle $\mathcal{P}_6$ $s^{\text{rob}}$ OOS Joint IR (hậu nghiệm) | Nhánh cứu được (Oracle $\mathcal{P}_6$) |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| tight | `0` | 40.0% | 90.0% | **85.0%** | 27 | **0** | 85.0% | 27 |
| tight | `1/4` | 50.0% | 88.33% | **75.0%** | 16 | **1** | 80.0% | 18 |
| calibrated | `0` | 46.67% | 98.33% | **73.33%** | 20 | **4** | 81.67% | 21 |
| calibrated | `1/4` | 45.0% | 100.0% | **76.67%** | 21 | **2** | 85.0% | 24 |

**Kết luận `P4/H6` (định lý giới hạn):** Trên `NQ_WBB_IR`, quy tắc tĩnh `s^code` đặt biên an toàn bằng `0` cho bên bị thiệt (Hệ quả `P4.2`, dự báo độ nhạy `0.97–1.00`) nên vỡ OOS Joint IR ở `50%–60%` nhánh. Khi xây $s^{\text{rob}}$ thuần tiền nghiệm từ `1H`-bootstrap (không rò rỉ `2H`), tỷ lệ đạt OOS Joint IR tăng lên **`73.33%–85.00%`** (cứu được **`84` nhánh**, gần bằng `90` của oracle $\mathcal{P}_6$), **nhưng làm vỡ mới `7` nhánh vốn đạt dưới `s^code` và vẫn thất bại `15%–27%` nhánh OOS** vì dịch phân phối thực `1H → 2H` vượt ra ngoài bao lồi mẫu `1H`. Còn dưới `2D_TauSigma_Unique_IR`, dịch cân bằng OOS bùng nổ (`80.0%–100%`, `Ch2 = −11.98..−17.68` NCU ở Tight) làm bản thân điều kiện tồn tại `P4` sụp đổ ở `85.0%` nhánh Tight (`90.6%` trên `Set5_16`). Do đó chuyển giao trọn gói tĩnh chỉ là **giới hạn lý thuyết** chứ không phải lời giải IR ngoài mẫu.

## 7. Giá Trị Thông Tin Bayes-Nhất Quán (`X2` / `H5` / `P5`) & Phân Rã Viễn Vọng 3 Kênh (`V14-M1`)

Thay thế hoàn toàn `Information-Pure NetVOI` sai định nghĩa của `v1.3` (`X-S2`). Trên `5,760` dòng (`30` dự án lõi × `2` chế độ × `2` mức `λ` × `6` mức nhiễu `η ∈ {0, 1/20, 3/20, 3/10, 9/20, 1/2}` × `8` cơ chế), toàn bộ bất biến tiền đăng ký `H5` đạt `100%`: `eta_half_violations = 0` và `b6b1_blackwell_monotonicity_violations = 0/120`.

### Bảng 7A. Đường cong `GrossVOI` (trong mẫu & OOS, kèm CI 95% bootstrap `19` cụm trên `All_30`)

| Chế độ | `λ` | Cơ chế | `η = 0` (`in` / `OOS [CI95]`) | `η = 3/20` (`in` / `OOS [CI95]`) | `η = 3/10` (`in` / `OOS [CI95]`) | `η = 1/2` (`in` / `OOS`) |
| --- | :---: | --- | --- | --- | --- | :---: |
| tight | `0` | `B6b1_Proactive_SAA` | `+0.86` / `+0.90` `[-0.10, +1.98]` | `+0.47` / `+0.31` `[-0.61, +1.30]` | `+0.18` / `-0.25` `[-0.88, +0.41]` | `+0.00` / `+0.00` |
| tight | `0` | `NamedModeCap` | `+0.85` / `+0.99` `[-0.03, +2.08]` | `+0.45` / `+0.30` `[-0.62, +1.28]` | `+0.16` / `-0.20` `[-0.82, +0.44]` | `+0.00` / `+0.00` |
| tight | `0` | `NamedQuota_PersTax_NonNegTau` | `+0.50` / `+0.66` `[-0.24, +1.61]` | `+0.13` / `-0.33` `[-1.11, +0.53]` | `+0.10` / `-0.26` `[-0.87, +0.37]` | `+0.00` / `+0.00` |
| tight | `0` | `NamedQuota_Plus_AdminBan` | `+0.67` / `+1.63` `[+0.57, +2.81]` | `+0.28` / `+0.26` `[-0.34, +0.97]` | `+0.12` / `-0.00` `[-0.47, +0.57]` | `+0.00` / `+0.00` |
| tight | `0` | `2D_TauSigma_Unique` | `+0.76` / `+4.66` `[-2.11, +12.69]` | `+0.22` / `+3.81` `[-1.84, +9.86]` | `+0.10` / `+3.09` `[+0.53, +6.27]` | `+0.00` / `+0.00` |
| tight | `0` | `AdminBan_Pess` | `+0.06` / `+1.34` `[+0.27, +2.54]` | `+0.01` / `+0.93` `[+0.16, +1.85]` | `-0.03` / `+0.33` `[-0.01, +0.90]` | `+0.00` / `+0.00` |
| tight | `0` | `Focal_AdminBan_Opt` | `+0.67` / `+1.63` `[+0.57, +2.81]` | `+0.28` / `+0.26` `[-0.34, +0.97]` | `+0.12` / `-0.00` `[-0.47, +0.57]` | `+0.00` / `+0.00` |
| tight | `1/4` | `B6b1_Proactive_SAA` | `+1.26` / `+0.90` `[-0.72, +2.73]` | `+0.55` / `+0.55` `[-0.52, +1.82]` | `+0.14` / `+0.27` `[-0.21, +1.02]` | `+0.00` / `+0.00` |
| tight | `1/4` | `NamedModeCap` | `+1.23` / `+0.88` `[-0.79, +2.72]` | `+0.56` / `+0.91` `[-0.01, +2.09]` | `+0.13` / `+0.27` `[-0.21, +1.02]` | `+0.00` / `+0.00` |
| tight | `1/4` | `NamedQuota_PersTax_NonNegTau` | `+1.20` / `+0.31` `[-1.37, +2.18]` | `+0.44` / `+0.17` `[-1.08, +1.60]` | `+0.23` / `+0.28` `[-0.67, +1.36]` | `+0.00` / `+0.00` |
| tight | `1/4` | `NamedQuota_Plus_AdminBan` | `+0.80` / `+0.41` `[-0.29, +1.32]` | `+0.39` / `+0.22` `[-0.32, +0.93]` | `+0.11` / `+0.05` `[-0.35, +0.65]` | `+0.00` / `+0.00` |
| tight | `1/4` | `2D_TauSigma_Unique` | `+0.34` / `-3.51` `[-18.02, +9.94]` | `+0.22` / `-4.08` `[-11.12, +2.50]` | `+0.32` / `-4.44` `[-11.27, +1.31]` | `+0.00` / `+0.00` |
| tight | `1/4` | `AdminBan_Pess` | `+0.45` / `+0.69` `[-0.04, +1.76]` | `+0.24` / `+0.53` `[-0.07, +1.39]` | `+0.06` / `+0.16` `[-0.15, +0.63]` | `+0.00` / `+0.00` |
| tight | `1/4` | `Focal_AdminBan_Opt` | `+0.80` / `+0.41` `[-0.29, +1.32]` | `+0.39` / `+0.22` `[-0.32, +0.93]` | `+0.11` / `+0.05` `[-0.35, +0.65]` | `+0.00` / `+0.00` |
| calibrated | `0` | `B6b1_Proactive_SAA` | `+0.89` / `+1.57` `[+0.18, +2.96]` | `+0.46` / `+0.65` `[-0.41, +1.80]` | `+0.16` / `+0.11` `[-0.70, +0.98]` | `+0.00` / `+0.00` |
| calibrated | `0` | `NamedModeCap` | `+0.88` / `+1.27` `[-0.28, +2.93]` | `+0.39` / `+0.21` `[-1.06, +1.62]` | `+0.09` / `-0.41` `[-1.35, +0.58]` | `+0.00` / `+0.00` |
| calibrated | `0` | `NamedQuota_PersTax_NonNegTau` | `+0.88` / `+1.67` `[+0.11, +3.25]` | `+0.45` / `+0.48` `[-0.78, +1.82]` | `+0.16` / `+0.10` `[-0.76, +1.03]` | `+0.00` / `+0.00` |
| calibrated | `0` | `NamedQuota_Plus_AdminBan` | `+0.78` / `+3.04` `[+1.33, +4.66]` | `+0.30` / `+2.07` `[+0.63, +3.51]` | `+0.07` / `+0.71` `[-0.29, +1.80]` | `+0.00` / `+0.00` |
| calibrated | `0` | `2D_TauSigma_Unique` | `+0.36` / `-0.95` `[-3.26, +1.77]` | `+0.23` / `-0.90` `[-3.25, +1.73]` | `-0.03` / `+0.83` `[-0.94, +2.81]` | `+0.00` / `+0.00` |
| calibrated | `0` | `AdminBan_Pess` | `-0.12` / `+0.81` `[+0.08, +1.63]` | `-0.23` / `+0.24` `[-0.26, +0.74]` | `-0.10` / `+0.47` `[+0.04, +0.94]` | `+0.00` / `+0.00` |
| calibrated | `0` | `Focal_AdminBan_Opt` | `+0.78` / `+3.47` `[+1.60, +5.27]` | `+0.30` / `+2.47` `[+0.83, +4.16]` | `+0.07` / `+1.04` `[-0.11, +2.29]` | `+0.00` / `+0.00` |
| calibrated | `1/4` | `B6b1_Proactive_SAA` | `+0.49` / `+1.35` `[+0.27, +2.58]` | `+0.13` / `+0.93` `[+0.19, +1.87]` | `+0.02` / `+0.03` `[+0.00, +0.08]` | `+0.00` / `+0.00` |
| calibrated | `1/4` | `NamedModeCap` | `+0.54` / `+1.09` `[-0.59, +2.84]` | `+0.17` / `+0.80` `[-0.46, +2.06]` | `+0.04` / `+0.15` `[-0.49, +0.79]` | `+0.00` / `+0.00` |
| calibrated | `1/4` | `NamedQuota_PersTax_NonNegTau` | `+0.51` / `+1.62` `[+0.18, +3.20]` | `+0.15` / `+1.19` `[+0.13, +2.27]` | `+0.03` / `+0.30` `[-0.34, +0.92]` | `+0.00` / `+0.00` |
| calibrated | `1/4` | `NamedQuota_Plus_AdminBan` | `+0.04` / `-0.40` `[-1.54, +0.75]` | `+0.05` / `-0.46` `[-1.50, +0.53]` | `+0.01` / `+0.05` `[-0.57, +0.68]` | `+0.00` / `+0.00` |
| calibrated | `1/4` | `2D_TauSigma_Unique` | `+0.25` / `-3.86` `[-6.19, -1.74]` | `+0.11` / `-2.27` `[-3.71, -1.01]` | `+0.02` / `-1.82` `[-4.23, -0.10]` | `+0.00` / `+0.00` |
| calibrated | `1/4` | `AdminBan_Pess` | `+0.11` / `-0.09` `[-0.54, +0.31]` | `-0.02` / `-0.31` `[-0.68, -0.06]` | `-0.05` / `-0.24` `[-0.61, -0.00]` | `+0.00` / `+0.00` |
| calibrated | `1/4` | `Focal_AdminBan_Opt` | `+0.04` / `-1.88` `[-4.36, +0.18]` | `+0.05` / `-1.10` `[-3.04, +0.37]` | `+0.01` / `-0.17` `[-1.06, +0.61]` | `+0.00` / `+0.00` |

### Bảng 7B. Đính chính phân rã viễn vọng 3 kênh của VOI OOS âm tại $\eta = 0$ (`Core-30`, cố định hợp đồng Leader — đóng `V14-M1`)

Trong `v1_4/tools/run_sensitivity_pack.py:829-831`, cờ `decisions_identical_across_x` chỉ kiểm tra `(u, action)` trùng nhau và bỏ sót việc thay đổi cặp thuế $(\tau, \sigma)$. Bảng 7B sử dụng phân rã viễn vọng cố định hợp đồng `masked` của Leader (`v1_4_audit/tables/audit_05_voi_telescopic_decomp.csv`): $\text{GrossVOI}_{\text{OOS}} = (J_{\text{masked}} - J^{\text{fix-L}}_{\text{evid}}) + (J^{\text{fix-L}}_{\text{evid}} - J_{\text{evid}})$:

| Chế độ | `λ` | Cơ chế | `% giữ (u, a)` | **`% giữ trọn hợp đồng`** | `% đổi thuế khi giữ (u, a)` | `GrossVOI_OOS` (All-30) | `Kênh 1: Đội` | **`Kênh 2: Leader đổi HĐ`** | Nhóm giữ `(u, a)`: `VOI` (`Đội` / `Leader thuế`) |
| --- | :---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| tight | `0` | **`2D_TauSigma_Unique`** | 43.33% | **0.0%** | 43.33% | +7.985 | +7.783 | **+0.201** | `+3.193` (`+3.230` / `-0.037`) |
| tight | `0` | **`NamedModeCap`** | 33.33% | **33.33%** | 0.0% | +1.376 | +0.000 | **+1.376** | `+0.000` (`+0.000` / `+0.000`) |
| tight | `0` | `NamedQuota_PersTax_NonNegTau` | 40.0% | **23.33%** | 16.67% | +1.168 | +0.000 | **+1.168** | `+0.000` (`+0.000` / `+0.000`) |
| tight | `0` | `AdminBan_Pess` | 46.67% | **46.67%** | 0.0% | +1.621 | -0.043 | **+1.663** | `-0.011` (`-0.011` / `+0.000`) |
| tight | `0` | `B6b1_Proactive_SAA` | 33.33% | **33.33%** | 0.0% | +1.199 | +0.000 | **+1.199** | `+0.000` (`+0.000` / `+0.000`) |
| tight | `1/4` | **`2D_TauSigma_Unique`** | 43.33% | **0.0%** | 43.33% | -3.820 | +2.153 | **-5.973** | `-3.291` (`+11.993` / `-15.284`) |
| tight | `1/4` | **`NamedModeCap`** | 43.33% | **43.33%** | 0.0% | +0.922 | +0.000 | **+0.922** | `+0.000` (`+0.000` / `+0.000`) |
| tight | `1/4` | `NamedQuota_PersTax_NonNegTau` | 40.0% | **13.33%** | 26.67% | +0.562 | +0.000 | **+0.562** | `+0.000` (`+0.000` / `+0.000`) |
| tight | `1/4` | `AdminBan_Pess` | 63.33% | **63.33%** | 0.0% | +0.397 | +0.000 | **+0.397** | `+0.000` (`+0.000` / `+0.000`) |
| tight | `1/4` | `B6b1_Proactive_SAA` | 40.0% | **40.0%** | 0.0% | +0.910 | +0.000 | **+0.910** | `+0.000` (`+0.000` / `+0.000`) |
| calibrated | `0` | **`2D_TauSigma_Unique`** | 33.33% | **0.0%** | 33.33% | -0.113 | +2.526 | **-2.639** | `-0.863` (`-0.219` / `-0.644`) |
| calibrated | `0` | **`NamedModeCap`** | 33.33% | **33.33%** | 0.0% | +2.175 | +0.320 | **+1.856** | `+0.444` (`+0.444` / `+0.000`) |
| calibrated | `0` | `NamedQuota_PersTax_NonNegTau` | 33.33% | **3.33%** | 30.0% | +2.250 | +0.281 | **+1.969** | `+0.299` (`+0.436` / `-0.137`) |
| calibrated | `0` | `AdminBan_Pess` | 53.33% | **53.33%** | 0.0% | +0.348 | +0.157 | **+0.192** | `+0.158` (`+0.158` / `+0.000`) |
| calibrated | `0` | `B6b1_Proactive_SAA` | 30.0% | **30.0%** | 0.0% | +1.957 | +0.000 | **+1.957** | `+0.000` (`+0.000` / `+0.000`) |
| calibrated | `1/4` | **`2D_TauSigma_Unique`** | 46.67% | **0.0%** | 46.67% | -4.971 | -1.286 | **-3.686** | `-2.062` (`-1.469` / `-0.592`) |
| calibrated | `1/4` | **`NamedModeCap`** | 63.33% | **60.0%** | 3.33% | +0.567 | -0.285 | **+0.853** | `-0.583` (`-0.583` / `+0.000`) |
| calibrated | `1/4` | `NamedQuota_PersTax_NonNegTau` | 63.33% | **23.33%** | 40.0% | +0.907 | -0.115 | **+1.022** | `-0.461` (`-0.570` / `+0.110`) |
| calibrated | `1/4` | `AdminBan_Pess` | 73.33% | **73.33%** | 0.0% | +0.197 | +0.197 | **+0.000** | `+0.365` (`+0.365` / `+0.000`) |
| calibrated | `1/4` | `B6b1_Proactive_SAA` | 63.33% | **63.33%** | 0.0% | +1.011 | +0.000 | **+1.011** | `+0.000` (`+0.000` / `+0.000`) |

**Đính chính cơ chế VOI âm (`V14-M1`):** Trên `2D_TauSigma_Unique`, **`0/30` (`0.0%`)** dự án giữ nguyên cặp thuế $(\tau, \sigma)$ qua tín hiệu $x$ ở mọi ô. Tại `Calibrated λ=1/4` (`mean_All30 GrossVOI_oos = −4.971` NCU; trung bình 19 cụm `−3.86 [−6.19, −1.74]` NCU), **Kênh 2 (Leader đổi cặp thuế $(\tau, \sigma)$ theo tín hiệu nhiễu) chiếm tới `74.1%` (`−3.686 / −4.971` NCU)** tổng mức VOI âm; ngay trong `14/30` dự án giữ nguyên `(u, action)`, mức lỗ `−2.062` NCU chia thành `−1.469` NCU (`71.3%`) từ phản ứng phân nhánh của đội và **`−0.592` NCU (`28.7%`) do chính Leader nhiễu thuế $(\tau, \sigma)$**. Ở `Tight λ=1/4`, trên nhóm giữ `(u, action)`, Kênh 1 dương `+11.993` NCU nhưng bị Kênh đổi thuế của Leader kéo sập **`−15.284` NCU**. Trái lại, Kênh Leader của **`NamedModeCap`** dương trên cả `4/4` ô (`+0.853` đến `+1.856` NCU) — củng cố trực tiếp cơ chế *"quantities beat prices"* rằng định giá 2D bị quá khớp mạnh hơn hẳn hạn ngạch cứng khi cập nhật theo tín hiệu yếu. Trong kiến trúc bản thảo *JSS*, VOI được đặt làm phân tích phụ trợ do biên độ nhỏ (`~1–2%` của `J_sys`).

## 8. Độ Bền Rủi Ro (`S1`), Biên Đệm LP (`S2`) & Construct Validity 3 Pha (`S3`)

### Bảng 8A. Quét độ bền rủi ro `S1` (`α_CVaR ∈ {4/5, 9/10, 19/20} × λ ∈ {0, 1/4, 1, 4}`, Tight, cấp cụm)

| Tầng (`cụm`) | `α` | `λ` | `B6b1` | `2D_Unique` | `NQ+AdminBan` | **`NamedModeCap`** | `NQ+PersTax` | `NMC − 2D` (`W/T/L`) | `PT − NMC` (`W/T/L`) | `NMC − B6b1` |
| --- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: | ---: |
| `Set1_14` (`14`) | `4/5` | `0` | 70.75 | 95.91 | 80.11 | **70.75** | 70.81 | `-25.15` (`12/1/1`) | `+0.05` (`2/9/3`) | `+0.00` |
| `Set1_14` (`14`) | `4/5` | `1/4` | 97.59 | 132.54 | 109.77 | **97.30** | 97.96 | `-35.24` (`12/2/0`) | `+0.66` (`2/6/6`) | `-0.30` |
| `Set1_14` (`14`) | `4/5` | `1` | 173.10 | 233.80 | 193.18 | **173.10** | 173.88 | `-60.70` (`12/1/1`) | `+0.78` (`3/8/3`) | `+0.00` |
| `Set1_14` (`14`) | `4/5` | `4` | 468.13 | 602.83 | 521.51 | **468.13** | 484.47 | `-134.69` (`12/1/1`) | `+16.33` (`1/7/6`) | `+0.00` |
| `Set1_14` (`14`) | `9/10` | `0` | 70.75 | 95.91 | 80.11 | **70.75** | 70.81 | `-25.15` (`12/1/1`) | `+0.05` (`2/9/3`) | `+0.00` |
| `Set1_14` (`14`) | `9/10` | `1/4` | 99.44 | 135.01 | 112.82 | **99.51** | 100.45 | `-35.50` (`12/1/1`) | `+0.95` (`2/6/6`) | `+0.07` |
| `Set1_14` (`14`) | `9/10` | `1` | 180.09 | 239.59 | 201.19 | **180.09** | 181.77 | `-59.50` (`13/1/0`) | `+1.68` (`2/8/4`) | `+0.00` |
| `Set1_14` (`14`) | `9/10` | `4` | 498.29 | 690.59 | 552.99 | **498.29** | 511.99 | `-192.30` (`12/1/1`) | `+13.70` (`0/7/7`) | `+0.00` |
| `Set1_14` (`14`) | `19/20` | `0` | 70.75 | 95.91 | 80.11 | **70.75** | 70.81 | `-25.15` (`12/1/1`) | `+0.05` (`2/9/3`) | `+0.00` |
| `Set1_14` (`14`) | `19/20` | `1/4` | 101.20 | 144.72 | 114.67 | **101.26** | 102.35 | `-43.46` (`12/1/1`) | `+1.09` (`1/7/6`) | `+0.07` |
| `Set1_14` (`14`) | `19/20` | `1` | 187.37 | 244.68 | 207.75 | **187.37** | 190.40 | `-57.32` (`12/1/1`) | `+3.03` (`1/7/6`) | `+0.00` |
| `Set1_14` (`14`) | `19/20` | `4` | 525.90 | 684.50 | 580.67 | **525.90** | 540.06 | `-158.59` (`12/2/0`) | `+14.16` (`0/8/6`) | `+0.00` |
| `Set5_5clusters` (`5`) | `4/5` | `0` | 78.25 | 113.48 | 78.11 | **78.03** | 78.11 | `-35.45` (`5/0/0`) | `+0.09` (`0/4/1`) | `-0.22` |
| `Set5_5clusters` (`5`) | `4/5` | `1/4` | 107.50 | 168.35 | 108.13 | **107.66** | 108.13 | `-60.69` (`5/0/0`) | `+0.46` (`0/4/1`) | `+0.16` |
| `Set5_5clusters` (`5`) | `4/5` | `1` | 193.08 | 292.29 | 191.70 | **193.45** | 191.70 | `-98.84` (`5/0/0`) | `-1.75` (`1/4/0`) | `+0.37` |
| `Set5_5clusters` (`5`) | `4/5` | `4` | 521.61 | 831.57 | 522.57 | **522.57** | 522.57 | `-309.00` (`5/0/0`) | `+0.00` (`0/5/0`) | `+0.96` |
| `Set5_5clusters` (`5`) | `9/10` | `0` | 78.25 | 113.48 | 78.11 | **78.03** | 78.11 | `-35.45` (`5/0/0`) | `+0.09` (`0/4/1`) | `-0.22` |
| `Set5_5clusters` (`5`) | `9/10` | `1/4` | 109.66 | 174.00 | 110.24 | **109.86** | 110.24 | `-64.13` (`5/0/0`) | `+0.38` (`0/4/1`) | `+0.20` |
| `Set5_5clusters` (`5`) | `9/10` | `1` | 200.60 | 308.87 | 200.85 | **200.98** | 200.85 | `-107.88` (`5/0/0`) | `-0.13` (`1/4/0`) | `+0.39` |
| `Set5_5clusters` (`5`) | `9/10` | `4` | 552.88 | 870.38 | 553.88 | **553.88** | 553.88 | `-316.50` (`5/0/0`) | `+0.00` (`0/5/0`) | `+1.00` |
| `Set5_5clusters` (`5`) | `19/20` | `0` | 78.25 | 113.48 | 78.11 | **78.03** | 78.11 | `-35.45` (`5/0/0`) | `+0.09` (`0/4/1`) | `-0.22` |
| `Set5_5clusters` (`5`) | `19/20` | `1/4` | 113.50 | 176.26 | 112.20 | **113.21** | 112.20 | `-63.05` (`5/0/0`) | `-1.01` (`1/4/0`) | `-0.29` |
| `Set5_5clusters` (`5`) | `19/20` | `1` | 206.83 | 321.03 | 207.19 | **207.34** | 207.19 | `-113.69` (`5/0/0`) | `-0.15` (`1/4/0`) | `+0.51` |
| `Set5_5clusters` (`5`) | `19/20` | `4` | 577.19 | 896.70 | 578.59 | **578.59** | 578.59 | `-318.11` (`5/0/0`) | `+0.00` (`0/5/0`) | `+1.40` |

Thứ hạng lõi bất biến trên toàn dải ác cảm rủi ro đến `λ = 4`, `α = 19/20`: `NamedModeCap` thắng `2D_TauSigma_Unique` trên `12–13/14` cụm `Set1` (`−134.7` đến `−192.3` NCU tại `λ=4`) và `5/5` cụm `Set5` (`−309.0` đến `−318.1` NCU), đồng thời vượt `PersTax` tới `−13.7..−16.3` NCU trên `Set1_14` tại `λ=4`. Vì cơ chế chính `NamedModeCap` không dùng LP thuế (`S2`), siêu tham số biên đệm `m` bị loại bỏ hoàn toàn khỏi cơ chế đề xuất.

### Bảng 8B. Construct Validity (`S3`): Phân vùng 3 pha trên lưới `efficacy × cost_mult` (`α = 9/10`, `λ = 0`, Tight, cấp cụm)

| Tầng (`cụm`) | `eff` | `cost×` | `B0` | `AdminBan` (`avail`) | `NQ+AB` | **`NamedModeCap`** | `NQ+PT` | `B6b1` | `AB − B0` | `NQ+AB − AB` | `PT − NMC` |
| --- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Set1_14` (`14`) | `1` | `1` | 128.06 | 97.98 (`14/14`) | 80.11 | **70.75** | 70.81 | 70.75 | `-30.08` | `-17.87` | `+0.05` |
| `Set1_14` (`14`) | `1` | `4` | 128.06 | 100.47 (`14/14`) | 90.74 | **81.68** | 82.54 | 79.27 | `-27.59` | `-9.73` | `+0.86` |
| `Set1_14` (`14`) | `1` | `8` | 128.06 | 121.62 (`13/14`) | 125.72 | **103.45** | 101.24 | 90.28 | `-5.64` | `+3.12` | `-2.21` |
| `Set1_14` (`14`) | `1` | `16` | 128.06 | 128.06 (`14/14`) | 128.06 | **121.66** | 118.28 | 111.48 | `+0.00` | `+0.00` | `-3.38` |
| `Set1_14` (`14`) | `1/2` | `1` | 128.06 | 112.88 (`14/14`) | 104.39 | **92.38** | 92.26 | 92.26 | `-15.18` | `-8.49` | `-0.11` |
| `Set1_14` (`14`) | `1/2` | `4` | 128.06 | 124.40 (`13/14`) | 126.75 | **106.97** | 101.47 | 100.87 | `-3.61` | `+2.21` | `-5.51` |
| `Set1_14` (`14`) | `1/2` | `8` | 128.06 | 128.06 (`14/14`) | 128.06 | **116.48** | 112.85 | 112.08 | `+0.00` | `+0.00` | `-3.63` |
| `Set1_14` (`14`) | `1/2` | `16` | 128.06 | 128.06 (`14/14`) | 128.06 | **126.36** | 126.23 | 126.14 | `+0.00` | `+0.00` | `-0.13` |
| `Set1_14` (`14`) | `1/4` | `1` | 128.06 | 120.50 (`14/14`) | 118.35 | **104.12** | 103.80 | 103.64 | `-7.56` | `-2.15` | `-0.32` |
| `Set1_14` (`14`) | `1/4` | `4` | 128.06 | 128.06 (`14/14`) | 128.06 | **114.15** | 112.32 | 112.31 | `+0.00` | `+0.00` | `-1.83` |
| `Set1_14` (`14`) | `1/4` | `8` | 128.06 | 128.06 (`14/14`) | 128.06 | **121.48** | 121.03 | 120.98 | `+0.00` | `+0.00` | `-0.45` |
| `Set1_14` (`14`) | `1/4` | `16` | 128.06 | 128.06 (`14/14`) | 128.06 | **127.32** | 127.32 | 127.18 | `+0.00` | `+0.00` | `+0.00` |
| `Set5_5clusters` (`5`) | `1` | `1` | 125.71 | 96.56 (`16/16`) | 78.11 | **78.03** | 78.11 | 78.25 | `-29.15` | `-18.45` | `+0.09` |
| `Set5_5clusters` (`5`) | `1` | `4` | 125.71 | 97.52 (`16/16`) | 85.70 | **85.70** | 85.70 | 84.65 | `-28.19` | `-11.82` | `+0.00` |
| `Set5_5clusters` (`5`) | `1` | `8` | 125.71 | 116.60 (`16/16`) | 115.58 | **115.58** | 107.84 | 93.63 | `-9.11` | `-1.02` | `-7.75` |
| `Set5_5clusters` (`5`) | `1` | `16` | 125.71 | 125.71 (`16/16`) | 125.71 | **125.71** | 119.89 | 112.83 | `+0.00` | `+0.00` | `-5.82` |
| `Set5_5clusters` (`5`) | `1/2` | `1` | 125.71 | 110.77 (`16/16`) | 101.34 | **101.34** | 101.34 | 101.29 | `-14.94` | `-9.43` | `+0.00` |
| `Set5_5clusters` (`5`) | `1/2` | `4` | 125.71 | 120.21 (`16/16`) | 120.80 | **120.80** | 114.01 | 108.54 | `-5.50` | `+0.60` | `-6.79` |
| `Set5_5clusters` (`5`) | `1/2` | `8` | 125.71 | 125.71 (`16/16`) | 125.71 | **125.71** | 119.78 | 118.14 | `+0.00` | `+0.00` | `-5.93` |
| `Set5_5clusters` (`5`) | `1/2` | `16` | 125.71 | 125.71 (`16/16`) | 125.71 | **125.71** | 125.94 | 126.27 | `+0.00` | `+0.00` | `+0.23` |
| `Set5_5clusters` (`5`) | `1/4` | `1` | 125.71 | 118.25 (`16/16`) | 114.59 | **114.59** | 114.40 | 114.36 | `-7.46` | `-3.66` | `-0.18` |
| `Set5_5clusters` (`5`) | `1/4` | `4` | 125.71 | 125.71 (`16/16`) | 125.71 | **125.71** | 121.60 | 121.62 | `+0.00` | `+0.00` | `-4.11` |
| `Set5_5clusters` (`5`) | `1/4` | `8` | 125.71 | 125.71 (`16/16`) | 125.71 | **125.71** | 125.84 | 125.94 | `+0.00` | `+0.00` | `+0.14` |
| `Set5_5clusters` (`5`) | `1/4` | `16` | 125.71 | 125.71 (`16/16`) | 125.71 | **125.71** | 125.71 | 125.71 | `+0.00` | `+0.00` | `+0.00` |

**Phân vùng 3 pha cơ chế (`S3`):** (1) *Pha tranh chấp trần* (`cost × 1`; `eff=1, cost × 4`): `NamedModeCap` trội nhất và không cần thuế. (2) *Pha ngoại ứng dương chi phí cao* (`eff=1, cost × 8..16`; `eff=1/2, cost × 4..8`; `eff=1/4, cost × 4`): lợi ích riêng nhỏ hơn chi phí nhưng lợi ích xã hội vẫn dương (`B6b1 < B0`), trần cứng $w_i \le q_i$ bất lực trước hiện tượng bỏ mua suất nên **`NQ+PersTax` (nhờ trợ cấp biên $\sigma_i > 0$) vượt `NamedModeCap` `−3.38` đến `−7.75` NCU (`5/5` cụm `Set5`)**. (3) *Pha chi phí cấm đoán* (`eff=1/4, cost × 8..16`; `eff=1/2, cost × 16` trên `Set5`): mọi cơ chế hội tụ về `B0`. Kiểm chứng hậu kiểm toán (`audit_05_06_summary.json`) xác nhận `4/6,000` ô `AdminBan` `NoPureGNE` (`MSLIB_Set1_06`, `Set1_10`) khi điền đủ `14/14` bằng dự phòng $\min\varepsilon$ (`= B0`) chỉ làm dịch nhẹ `NMC − AB` từ `−20.74 → −19.37` và `−18.44 → −17.73` NCU (`0` méo mó kết luận).

## 9. Threats to Validity & Giới Hạn Công Bố Trung Thực Cho Bản Thảo *JSS / COR*

1. **Thông tin đầy đủ & lập luận thể chế (`Q1` / `X-M2`):** Leader biết hàm rủi ro vật lý $\varphi_i$ của mọi đội (không có thông tin tư nhân). Lý do không chỉ định tập trung `C1` là ràng buộc quản trị tự chủ đội Agile (Leader được phân bổ hạn mức nguồn lực chung và quy tắc ưu tiên nhưng không ra lệnh chế độ nội bộ đội). Mở rộng sang thông tin tư nhân là hướng nghiên cứu kế tiếp.
2. **Cỡ mẫu cụm thực nghiệm nhỏ (`Set5 = 5` cụm, `TAWOS = 3` cụm):** Bằng chứng có ý nghĩa thống kê (`p_Holm ≤ 1.89e-22`) đến từ `150` mạng tổng hợp độc lập `Fresh_All_150` (`MSLIB1–4`); `Set5` (`5` cụm mạng phần mềm) và `Track A` (`3` cụm dự án Jira, `15/16` không cạnh FS, `0` dự án mở rộng `≥ 5` sprint trong `TAWOS.sql`) đóng vai trò xác nhận hướng hiệu ứng và *feasibility case study*.
3. **Kiểm soát *garden of forking paths* (`X-M5`):** Công bố thẳng thất bại của Cổng 2 cũ (`v1.0–v1.3` trên `2D_Unique`), niêm phong `Fresh_All_150` trước khi chạy, và giữ nguyên trong bảng chính cả 3 giả thuyết thất bại (`H2`, `H3`, `H4`) cùng độ nhạy $\varepsilon$-NE của `H3`.
4. **Ngoại ứng phân phối `TeamHarm_raw` khi mở khóa $\beta_i > 0$ (`V14-S2`) và giới hạn chuyển giao tĩnh (`P4`):** Bản thảo nêu rõ việc `NamedModeCap` giảm `J_sys` và `LeaderHarm` ở Tight đi kèm tăng `TeamHarm_raw` cá biệt lên đội không được ưu tiên trên mạng khan hiếm nhân lực, và chuyển giao trọn gói tĩnh không thể bảo đảm `Joint Pareto-IR` OOS (cả tiền nghiệm `1H`-bootstrap vẫn thất bại `15%–27%` nhánh).
5. **Độ mỏng của `2/300` (`0.67%`) nhánh rỗng OOS của `NamedModeCap` ở `Calibrated λ=0` (`V14-S3`):** Khi mở $\beta_i > 0$ cho nhiều đội dưới độ lỏng lớn, dịch phân phối `1H → 2H` có thể kích hoạt chu trình $2 \times 2$ làm `WorstFeasFB = J_worst_contract` tăng vọt (`137.40`, `64.89` NCU), nên cần báo cáo kèm cả `Pess` lẫn `WorstFeasFB` / `J_worst_contract`.
6. **Cầu nối `TAWOS → MSLIB` (`X-M4`):** Tín hiệu rủi ro `TAWOS` có kỹ năng Brier khiêm tốn (`~1.3%`) và được chiếu lên trạng thái chung $z$ của mạng MSLIB; đánh giá OOS là dịch phân phối nhiễu `1H → 2H` trên cùng đồ thị mạng.

## 10. Phạm Vi Chỉnh Sửa Hậu Kiểm Toán & Nhật Ký `Deviations D1–D11`

- **Phạm vi `v1_4_remediation` (0 thay đổi mô hình/solver/seed):** Toàn bộ `11` sai lệch sau niêm phong `D1–D11` của `v1.4` (`v1_4/V1_4_TECHNICAL_REPORT.md` §10) giữ nguyên không đổi và đã được `v1_4_audit` xác minh không ảnh hưởng họ xác nhận (tái chạy cục bộ `760/760` dòng `D11` cho `max_float_diff = 0.0`). Gói `v1_4_remediation` chỉ thực hiện: (i) khôi phục chỉ-đọc các cột `IR/VOI` bị bỏ sót trên `Fresh_All_150` & `Core-30` (`max_abs_diff = 0.0`), (ii) chuẩn hóa khung lập luận & tích hợp toàn bộ bảng đối chứng của `v1_4_audit`, (iii) sửa `4/4` dòng bảng GFM vỡ cột, bổ sung thư mục SE/OR và niêm phong manifest sạch `PACK_MANIFEST_V14_REMEDIATION.json`.

## 11. Thư Mục Tài Liệu Tham Khảo Chuẩn Bản Thảo (Lý Thuyết Trò Chơi / Rủi Ro + Công Nghệ Phần Mềm / Lập Lịch Dự Án — đóng `V14-M6`)

### 11.1. Công nghệ phần mềm, Lập lịch dự án dưới bất định (`MS-RCPSP` / `CCPM`) & Bộ dữ liệu (`10` tài liệu đã xác minh DOI/ISBN)

- Davari, M., & Demeulemeester, E. (2019). The proactive and reactive resource-constrained project scheduling problem. *Journal of Scheduling*, 22, 211–237. https://doi.org/10.1007/s10951-017-0553-x
- Goldratt, E. M. (1997). *Critical Chain*. North River Press. (ISBN 978-0-88427-153-6.)
- Herroelen, W., & Leus, R. (2001). On the merits and pitfalls of critical chain scheduling. *Journal of Operations Management*, 19(5), 559–577. https://doi.org/10.1016/S0272-6963(01)00054-7
- Herroelen, W., & Leus, R. (2005). Project scheduling under uncertainty: Survey and research potentials. *European Journal of Operational Research*, 165(2), 289–306. https://doi.org/10.1016/j.ejor.2004.04.002
- Leach, L. P. (2014). *Critical Chain Project Management* (3rd ed.). Artech House. (ISBN 978-1-60807-734-2.)
- Shen, X.-N., Minku, L. L., Bahsoon, R., & Yao, X. (2016). Dynamic software project scheduling through a proactive-rescheduling method. *IEEE Transactions on Software Engineering*, 42(7), 658–686. https://doi.org/10.1109/TSE.2015.2512266
- Snauwaert, J., & Vanhoucke, M. (2023). A classification and new benchmark instances for the multi-skilled resource-constrained project scheduling problem. *European Journal of Operational Research*, 307(1), 1–19. https://doi.org/10.1016/j.ejor.2022.05.049
- Tawosi, V., Al-Subaihin, A., Moussa, R., & Sarro, F. (2022). A versatile dataset of agile open source software projects. In *Proceedings of the 19th International Conference on Mining Software Repositories (MSR '22)* (pp. 707–711). ACM. https://doi.org/10.1145/3524842.3528029
- Tukel, O. I., Rom, W. O., & Eksioglu, S. D. (2006). An investigation of buffer sizing techniques in critical chain scheduling. *European Journal of Operational Research*, 172(2), 401–416. https://doi.org/10.1016/j.ejor.2004.10.019
- van den Houten, K., Planken, L., Freydell, E., Tax, D. M. J., & de Weerdt, M. (2024/2025). Proactive and reactive constraint programming for stochastic project scheduling with maximal time-lags. *arXiv:2409.09107* (AAAI 2025).

### 11.2. Lý thuyết trò chơi, Tối ưu Stackelberg / GNEP, Cơ chế phân bổ & Độ đo rủi ro (`20` tài liệu đã xác minh `20/20` bởi `v1_4_audit`)

- Acerbi, C., & Tasche, D. (2002). On the coherence of expected shortfall. *Journal of Banking & Finance*, 26(7), 1487–1503.
- Artzner, P., Delbaen, F., Eber, J.-M., & Heath, D. (1999). Coherent measures of risk. *Mathematical Finance*, 9(3), 203–228.
- Başar, T., & Olsder, G. J. (1999). *Dynamic Noncooperative Game Theory* (2nd ed.). SIAM.
- Bassan, B., Gossner, O., Scarsini, M., & Zamir, S. (2003). Positive value of information in games. *International Journal of Game Theory*, 32(1), 17–31.
- Blackwell, D. (1951). Comparison of experiments. In *Proceedings of the Second Berkeley Symposium on Mathematical Statistics and Probability* (pp. 93–102). University of California Press.
- Blackwell, D. (1953). Equivalent comparisons of experiments. *Annals of Mathematical Statistics*, 24(2), 265–272.
- Facchinei, F., & Kanzow, C. (2007). Generalized Nash equilibrium problems. *4OR*, 5(3), 173–210.
- Harker, P. T. (1991). Generalized Nash games and quasi-variational inequalities. *European Journal of Operational Research*, 54(1), 81–94.
- Hirshleifer, J. (1971). The private and social value of information and the reward to inventive activity. *American Economic Review*, 61(4), 561–574.
- Kamien, M. I., Tauman, Y., & Zamir, S. (1990). On the value of information in a strategic conflict. *Games and Economic Behavior*, 2(2), 129–153.
- Leitmann, G. (1978). On generalized Stackelberg strategies. *Journal of Optimization Theory and Applications*, 26(4), 637–643.
- Loridan, P., & Morgan, J. (1996). Weak via strong Stackelberg problem: New results. *Journal of Global Optimization*, 8(3), 263–287.
- Neyman, A. (1991). The positive value of information. *Games and Economic Behavior*, 3(3), 350–355.
- Rockafellar, R. T., & Uryasev, S. (2000). Optimization of conditional value-at-risk. *Journal of Risk*, 2(3), 21–41.
- Rockafellar, R. T., & Uryasev, S. (2002). Conditional value-at-risk for general loss distributions. *Journal of Banking & Finance*, 26(7), 1443–1471.
- Rosen, J. B. (1965). Existence and uniqueness of equilibrium points for concave n-person games. *Econometrica*, 33(3), 520–534.
- Schrijver, A. (1986). *Theory of Linear and Integer Programming*. Wiley. (Bổ đề Farkas và định lý lựa chọn của Gale.)
- von Stackelberg, H. (1934). *Marktform und Gleichgewicht*. Springer.
- Wakker, P. (1988). Nonexpected utility as aversion of information. *Journal of Behavioral Decision Making*, 1(3), 169–175.
- Weitzman, M. L. (1974). Prices vs. quantities. *Review of Economic Studies*, 41(4), 477–491.

---
*Hồ sơ kết thúc tại đây. Mọi phán quyết xác nhận đóng `10/10` mã lỗi thuộc phiên kiểm tra độc lập hậu chỉnh sửa theo `HANDOFF_FOR_AUDITOR_V14_REMEDIATION.md`.*
