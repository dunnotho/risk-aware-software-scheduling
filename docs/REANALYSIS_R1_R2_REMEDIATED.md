# v1.4-remediation — Phân tích lại R1/R2/R3 trên bảng kết quả v1.3 đã niêm phong (ấn bản sạch GFM, đóng `V14-M6`)

> *Ghi chú chỉnh sửa:* Giữ nguyên `100%` nội dung và số liệu từ `v1_4/REANALYSIS_R1_R2.md`; sửa triệt để lỗi vỡ cột GFM tại dòng bảng `MixedLM` (`1|cluster` → `$\Delta \sim 1 + (1 \mid \text{cluster})$`) và ghi nhận kết quả đối chiếu Cholesky REML độc lập của `v1_4_audit`.

Ngày: 25/11/2026. Vai trò: `Builder`. Tài liệu này **không** tự kết luận "đủ chuẩn"; nghiệm thu thuộc phiên `Adversarial Auditor` sạch ngữ cảnh.

- Công cụ: [`tools/reanalysis_v13_tables.py`](tools/reanalysis_v13_tables.py) (numpy 2.4.4, scipy 1.17.1, Python 3.14; không gọi solver).
- Đầu vào: **chỉ** CSV trong `v1_3/tables/` (đọc, không sửa). SHA-256 từng file nằm trong `tables/reanalysis_run_receipt.json`. Hash chỉ chứng minh đúng file đầu vào, không phải bằng chứng khoa học.
- Đầu ra: `tables/reanalysis_r1_cluster_level.csv` (918 dòng), `tables/reanalysis_r2_tost.csv` (256 dòng), `tables/reanalysis_r3_holm_summary.csv`, `tables/reanalysis_cluster_map.csv`, `tables/reanalysis_run_receipt.json`.
- Quy ước dấu: `Δ = J_sys(đề xuất) − J_sys(đối chứng)` (NCU). `Δ < 0` = cơ chế đề xuất tốt hơn (thắng). Track B dùng cột `<m>_Jsys` (= `Actual_EOOS_Pess`, đúng giá trị v1.3 dùng cho Wilcoxon). Track A dùng `<m>_Jsys_held` (`TrackA_Held`) và `<m>_Jsys_real` (`TrackA_Realized`).

## 0. Kiểm tra toàn vẹn và tái lập

| Kiểm tra | Kết quả |
| --- | --- |
| Tái lập p cấp dự án so với 4 bảng Wilcoxon v1.3 (`mslib`, `calibrated`, `track_a`, `track_a_realized`), 2 cơ chế đề xuất | **304/304** dòng khớp `n`, W/T/L, `p` (sai khác < 1e-12) và `mean Δ` |
| Sanity X-S1: `Set5` Tight `λ=0`, `NQ_PersTax` vs `B6a` | `n=16`: `p = 0.00763`; `5` cụm: `p = 0.125`, W/T/L cụm `4/0/1`. Cụm thua: `Set5_net_1_8_9_23`, `+0.764` NCU. **Khớp review.** |
| Sanity X-S1: cùng tầng, vs `AdminBan_Pess` | `p = 3.05e-05` → `p = 0.0625` ở cấp cụm. **Khớp review.** |
| MixedLM | `statsmodels` **không có** trong interpreter (không tải gói nào). Dùng REML profile-likelihood giải tích cho mô hình $\Delta \sim 1 + (1 \mid \text{cluster})$. Tự kiểm trên thiết kế cân bằng: trùng ước lượng ANOVA (`σ²_e`, `σ²_u`, `SE(μ)`) — PASS; đối chiếu Cholesky REML độc lập của `v1_4_audit` trên `568` cấu hình không suy biến khớp với `max_reml_mu_diff = 2.59e-6`, `max_reml_se_diff = 2.34e-6`, `max_reml_pt_diff = 7.89e-8`. Mã có nhánh tự đối chiếu với `statsmodels.MixedLM` nếu gói được cài sau này. |

Tham số khai báo trước (ghi trong mã và receipt): seed bootstrap `2026112502`, `10000` lần lấy mẫu lại cụm, `α = 0.05`, ngưỡng hòa `1e-9`. Biên TOST: `±1 NCU` và `±2%` trung bình `J_sys` của đối chứng (cấp dự án, cùng tầng).

## 1. Định nghĩa cụm

| Tầng | Số dự án | Số cụm | `p` Wilcoxon hai phía nhỏ nhất đạt được ở cấp cụm |
| --- | --- | --- | --- |
| `Set1_14` | 14 | 14 (mỗi đồ thị một cụm) | `1.22e-04` |
| `Set5_16` | 16 | **5** mạng: `{1,8,9,23}`, `{2,12,13,27}`, `{3,16,17,31}`, `{7}`, `{35,36,39}` | **`0.0625`** |
| `All_30` | 30 | 19 (14 + 5) | `3.81e-06` |
| `Holdout_Set1_15_28` | 14 | 14 | `1.22e-04` |
| `TrackA_2H_ALL` | 16 sprint | **3** dự án Jira: `DM` (9), `MULE` (6), `XD` (1) | **`0.25`** |

Bản đồ cụm `Set5` lấy từ X-S1 (băm `pred`). Công cụ này không băm lại MSLIB.

## 2. R1 — Phân tích cấp cụm

### 2.1 Kết quả chính

1. **`Set5_16`: không một phép so sánh nào đạt `p < 0.05` ở cấp cụm.** Điều này đúng cho cả 2 cơ chế, 2 chế độ, 2 mức `λ` và mọi đối chứng. Với 5 cụm, `p = 0.0625` là sàn toán học. Ở cấp dự án (chưa hiệu chỉnh), mỗi tầng `Set5` có 17–19 phép thắng có ý nghĩa trên 26–29 đối chứng; ở cấp cụm còn `0`.
2. **Hướng hiệu ứng trên `Set5` vẫn nhất quán.** Ví dụ `NQ_PersTax` vs `B6a`:

   | Chế độ | `λ` | Dự án: W/T/L, `p` | Cụm: W/T/L, mean Δ, `p` | Bootstrap 95% cụm | MixedLM `p` (z) / (t, df=4) | ICC |
   | --- | --- | --- | --- | --- | --- | --- |
   | Tight | 0 | `13/0/3`, `0.0076` | `4/0/1`, `−4.67`, `0.125` | `[−7.00, −1.62]` | `0.011` / `0.064` | 0.17 |
   | Tight | 1/4 | `16/0/0`, `3.1e-05` | `5/0/0`, `−6.88`, `0.0625` | `[−10.2, −3.78]` | `4.9e-04` / `0.025` | 0.49 |
   | Calibrated | 0 | `16/0/0`, `3.1e-05` | `5/0/0`, `−14.2`, `0.0625` | `[−20.9, −7.81]` | `2.3e-04` / `0.021` | 0.54 |
   | Calibrated | 1/4 | `14/2/0`, `1.2e-04` | `5/0/0`, `−25.3`, `0.0625` | `[−39.5, −11.0]` | `0.0017` / `0.035` | 0.67 |

   Cảnh báo khi đọc bảng này:
   - Bootstrap trên 5 cụm chỉ có `126` tập lặp khác nhau. Khoảng tin cậy thô và thường quá hẹp. Không dùng nó làm bằng chứng ý nghĩa.
   - `p` (z) của MixedLM là con số `statsmodels` sẽ báo. Với 5 cụm, nó lạc quan. Khi ICC chạm biên `0`, MixedLM quay về sai số chuẩn của kiểm định giả lặp. Dùng cột `p` (t, df = k−1) nếu cần một con số tham số.
3. **`Set1_14` và Holdout:** cụm = thể hiện, nên `p` không đổi. Bằng chứng mạnh nhất của dự án nằm ở 28 đồ thị tổng hợp độc lập này.
4. **`All_30` (19 cụm):** nhiều phép so sánh vẫn có ý nghĩa ở cấp cụm. Tuy nhiên 14/19 cụm là `Set1`. Kết quả `All_30` vì vậy chủ yếu phản ánh `Set1`, không phải dữ liệu phần mềm.
5. **Track A (3 cụm, sàn `p = 0.25`):** không có kết luận cấp cụm nào. Ở cấp dự án, nhánh `Held` thắng `AdminBan_Pess` `16/0/0` (`p = 3.1e-05`). Nhánh `Realized` thì không: vs `AdminBan_Pess` chỉ `10/0/6` (`p = 0.30`), cấp cụm `2/0/1` và trung bình cụm **`+5.97`** NCU (NQ kém hơn). Kết luận Track A không vượt qua được bước chuyển từ mô hình bằng chứng sang dữ liệu thực hiện.

### 2.2 Đóng góp riêng của `PersTax`

| So sánh `NQ_PersTax` vs … | Tầng | W/T/L, mean Δ, `p` | Holm theo tầng (cấp cụm) | Holm toàn cục cấp cụm (`v13set`, 380 phép) |
| --- | --- | --- | --- | --- |
| `NamedQuota_Only` | Tight `λ=0` `Set1_14` | `6/6/2`, `−3.27`, `0.109` | `0.33` | `1` |
| `NamedQuota_Only` | Calibrated `λ=0` `Set1_14` | `12/1/1`, `−3.94`, `7.3e-04` | `0.0029` | `0.198` |
| `NamedQuota_Only` | Calibrated `λ=1/4` `Set1_14` | `14/0/0`, `−4.44`, `1.2e-04` | `0.0012` | **`0.042`** |
| `NamedQuota_Only` | Holdout Tight `λ=0` | `12/1/1`, `−3.92`, `0.0012` | `0.0073` | `0.32` |
| `NamedQuota_Only` | `Set5_16` (mọi tầng) | Δ cụm từ `0` đến `−0.33` | `1` | `1` |
| `NamedQuota_Plus_AdminBan` | Tight `λ=0` `Set1_14` | `10/3/1`, `−9.31`, `0.002` | `0.0078` | `0.50` |
| `NamedQuota_Plus_AdminBan` | `Set5_16` Tight (cả 2 `λ`) | `0/16/0`, Δ = `0` (trùng hệt) | `1` | `1` |
| `NamedQuota_Plus_AdminBan` | Holdout Tight `λ=0` | `4/10/0`, `−1.61`, `0.125` | `0.375` | `1` |

Thêm một quan sát: trên `Set1` Tight, `NQ_Plus_AdminBan` **kém** `NamedQuota_Only` (`λ=0`: `4/0/10`, `+6.03` NCU; `p = 0.09`). Lệnh cấm hành chính làm hại khi cấu trúc điều phối thưởng cho ưu tiên.

## 3. R2 — TOST (giá của tính tự chủ)

TOST = hai kiểm định t một phía có ghép cặp. Tương đương khi `p_TOST < 0.05`, tức khoảng tin cậy 90% nằm gọn trong `±biên`. Holm toàn cục áp cho từng họ (cấp × loại biên). Mỗi họ có `64` phép: 2 cơ chế × 2 đối chứng × 16 tầng. Cột phụ `p_tost_wilcoxon` là bản phi tham số để đối chiếu.

Biên `2%` khá chặt ở chế độ Calibrated (khoảng `0.30–0.52` NCU, vì `J_sys` nhỏ). Ở Tight và Track A, biên này khoảng `1.1–2.3` NCU.

### 3.1 Đối chứng `B6b2_Reactive_SAA_S1` (cơ sở của câu "ngang tầm thống kê" trong v1.3)

- **`0/128` ô đạt tương đương sau Holm toàn cục** (2 cơ chế × 16 tầng × 2 biên × 2 cấp).
- Chưa hiệu chỉnh: `NQ_PersTax` chỉ đạt tương đương ở 4/32 ô (biên `2%`). Các ô đó là `Tight All_30 λ=0` cấp cụm, `Tight All_30 λ=1/4` cả hai cấp, và `TrackA_Held λ=1/4` cấp cụm. Ở biên `±1 NCU`: `0/32`.
- Phần lớn các ô còn lại là **không kết luận được**: khoảng tin cậy 90% rộng hơn biên. Đây đúng là trường hợp "không bác bỏ `H0`" mà X-M7 đã chỉ ra.
- Một ô đi theo hướng ngược: `Calibrated All_30 λ=0`, `NQ_PersTax` **tốt hơn** `SAA_S1`. Cấp cụm: `14/3/2`, Δ `−1.61`, `p = 0.0092`, CI 90% `[−2.77, −0.45]`. Kết quả này qua Holm theo tầng (`0.018`) nhưng không qua Holm toàn cục.
- `NQ_Plus_AdminBan` kém `SAA_S1` rõ trên `Set1` Tight: Δ `+8.8` (`λ=0`) và `+13.1` (`λ=1/4`) NCU.

### 3.2 Đối chứng `B6b1_Proactive_SAA`

- Tương đương **qua Holm toàn cục** ở các ô sau:
  - Tight `λ=0` `Set1_14` (cả 2 biên): Δ `+0.05`, CI 90% `[−0.37, 0.47]`.
  - Tight `λ=0` `All_30` (cả 2 biên, cả 2 cấp).
  - Calibrated `λ=0` `All_30` (biên `±1 NCU`): cấp dự án `p_Holm = 0.009`, cấp cụm `0.049`.
  - Tight `λ=1/4` `All_30` (biên `2%`, cấp dự án).
  - `Set5` Tight (`λ=0` biên `2%`; `λ=1/4` cả 2 biên): **chỉ ở cấp dự án**. Ở cấp cụm, không ô `Set5` nào đạt sau Holm.
- Calibrated `λ=1/4` (mọi tầng) và `Set5` Calibrated `λ=0`: `NQ_PersTax` **kém** `Proactive_SAA` khoảng `+0.47` đến `+0.69` NCU ở cấp dự án, CI 90% nằm trên `0`. Biên `2%` bị vượt. Ở đây giá của tính tự chủ dương và đo được.
- Track A: không ô nào tương đương. Chỉ có 3 cụm, và CI cấp dự án rộng `±3` đến `±15` NCU.

## 4. R3 — Holm toàn cục so với Holm theo tầng

Có hai họ toàn cục:
- **`all`**: `918` phép, gồm mọi cột cơ chế trong bảng v1.3.
- **`v13set`**: `380` phép, chỉ giữ 10 đối chứng mà chính mã v1.3 khai báo, xét trên `20` tầng (chế độ × `λ` × tầng).

Holm hợp lệ với mọi cấu trúc phụ thuộc. Các tầng Tight/Calibrated × `λ` dùng lại cùng dự án nên không độc lập.

Số phép thắng có ý nghĩa của `NQ_PersTax` (họ `v13set`, 10 đối chứng mỗi tầng; các mục cách nhau bằng `/` là `raw / Holm theo tầng / Holm toàn cục`):

| Tầng | `λ` | Cấp dự án | Cấp cụm |
| --- | --- | --- | --- |
| Tight `Set1_14` | 0 / 1/4 | `7/7/4` · `8/6/4` | giống cấp dự án |
| Tight `Set5_16` | 0 / 1/4 | `6/6/4` · `6/6/5` | **`0/0/0` · `0/0/0`** |
| Tight `All_30` | 0 / 1/4 | `7/7/6` · `8/8/6` | `7/7/6` · `8/8/5` |
| Calibrated `Set1_14` | 0 / 1/4 | `8/8/6` · `7/7/4` | giống cấp dự án |
| Calibrated `Set5_16` | 0 / 1/4 | `6/6/5` · `5/5/5` | **`0/0/0` · `0/0/0`** |
| Calibrated `All_30` | 0 / 1/4 | `9/9/6` · `8/8/6` | `9/9/6` · `8/7/6` |
| Holdout Tight / Calibrated | 0 | `7/7/4` · `7/6/3` | giống cấp dự án |
| `TrackA_Held` | 0 / 1/4 | `7/6/5` · `7/7/4` | **`0/0/0` · `0/0/0`** |
| `TrackA_Realized` | 0 / 1/4 | `4/4/0` · `4/0/0` | **`0/0/0` · `0/0/0`** |

Hệ quả cơ học:
- Trong họ `v13set`, một phép trên `Set1` (14 cặp) chỉ qua Holm toàn cục khi thắng tuyệt đối `14/0/0`. Khi đó `p_Holm = 0.035` (họ cấp dự án) hoặc `0.042` (họ cấp cụm).
- Trong họ `all` (918 phép), **không** phép `Set1_14` hay Holdout nào qua (`p_Holm ≥ 0.0985`).
- Kết luận "có ý nghĩa" của v1.3 ở `Set1` vì vậy phụ thuộc vào cỡ họ được khai báo. Cỡ họ phải được đăng ký trước trong v1.4.

## 5. Khẳng định v1.3 nào còn đứng?

| # | Khẳng định v1.3 | Sau R1/R2/R3 |
| --- | --- | --- |
| 1 | `NQ_PersTax` vượt `B6a` trên "16 dự án phần mềm thực" `Set5` (`p = 0.0076`; `p_Holm ≤ 0.0305` theo tầng) | **Không đứng.** Cấp cụm `p = 0.125` (Tight `λ=0`), `1/5` cụm thua. Ở các tầng khác `p = 0.0625` (sàn). Chỉ còn được nói: "hướng nhất quán trên 5/5 hoặc 4/5 mạng, chưa có ý nghĩa thống kê". |
| 2 | `NQ_PersTax` vượt mọi đối chứng tầm thường (`AdminBan_Pess`, `1D_Tau_Pess`, `Untolled_Stack_Pess`, `B0`) trên `Set5` | **Không đứng** về ý nghĩa (`p = 0.0625`). Biên độ lớn (`−7` đến `−48` NCU, `5/5` mạng thắng). Đây là một mô tả đúng, nhưng là mô tả `n = 5`. |
| 3 | Thắng trên `Set1_14` / Holdout trước `AdminBan_Pess`, `B0`, `Untolled_Stack_Pess`, `1D_Tau_Pess` | **Đứng** với Holm theo tầng và Holm toàn cục `v13set` (thắng `14/0/0`, `p_Holm = 0.042` cấp cụm). Ngoại lệ: Holdout Calibrated vs `Untolled_Stack_Pess` (`13/0/1`, `p_Holm = 0.168`). **Không đứng** nếu họ là `all` (918 phép). |
| 4 | Thắng `B6a` trên `Set1_14` Tight | Đứng với Holm theo tầng (`0.0029`). Không đứng với Holm toàn cục (`0.134` cấp cụm `v13set`). Calibrated `Set1` (`14/0/0`) thì đứng (`0.042`). |
| 5 | `PersTax` có giá trị gia tăng so với `NamedQuota_Only` | **Chỉ trên `Set1`/Holdout**, chủ yếu ở chế độ Calibrated. Qua Holm toàn cục `v13set` ở đúng 1 ô `Set1` (Calibrated `λ=1/4`). Trên `Set5`: bằng 0. Trên `Set5` Tight: `NQ_PersTax ≡ NQ_Plus_AdminBan`. Kết luận "ablation, phụ thuộc cấu trúc" của X-M5/X-S1 được giữ. |
| 6 | "Ngang tầm thống kê" với `B6b2_Reactive_SAA_S1` | **Không đứng.** TOST: `0/128` ô tương đương sau Holm. Phần lớn không kết luận được. `NQ_Plus_AdminBan` kém rõ trên `Set1`. Có thể nói "không phát hiện khác biệt" và "một ô tốt hơn chưa hiệu chỉnh". Không được nói "tương đương". |
| 7 | Giá của tính tự chủ so với `B6b1_Proactive_SAA` nhỏ | **Đứng một phần.** Tương đương được chứng minh (TOST, Holm toàn cục) ở Tight `λ=0` `Set1_14`/`All_30` và Calibrated `λ=0` `All_30` (biên `±1`). Ở Calibrated `λ=1/4` và `Set5` Calibrated, `NQ` kém `+0.4` đến `+0.7` NCU. Ở cấp cụm `Set5`, không có kết luận nào. |
| 8 | Track A xác nhận kết quả Track B | **Không đứng** ở cấp cụm: 3 cụm, sàn `p = 0.25`. Nhánh `Realized` mất phần lớn ý nghĩa cấp dự án: `0/10` qua Holm toàn cục, so với `4–5/10` ở nhánh `Held`. |

## 6. Giới hạn

- Holdout `Set1_15..28` không có CSV theo thể hiện trong `v1_3/tables/`. R1 cho Holdout dùng dòng tổng hợp của v1.3, với cụm = thể hiện. Bootstrap, MixedLM và TOST cho Holdout **chưa tính được**. Cần v1.4 xuất bảng theo thể hiện.
- Biên TOST được cố định trong đề bài v1.4, **sau** khi kết quả v1.3 đã công bố. Đây là khai báo trước cho v1.4, không phải đăng ký trước cho v1.3.
- MixedLM với `k = 3–5` cụm không đáng tin, nhất là `p` (z). Bảng giữ nó để đối chiếu, không dùng làm căn cứ kết luận.
- Phân tích này chỉ hiệu chỉnh suy luận thống kê. Nó không kiểm tra lại tính đúng của mô hình, solver hay dữ liệu (`TAWOS.sql`, `MSLIB`). Các mục đó thuộc phiên Auditor.
- Tái lập 304/304 dòng chỉ chứng minh công cụ đọc đúng bảng v1.3. Nó không chứng minh bảng v1.3 đúng.
