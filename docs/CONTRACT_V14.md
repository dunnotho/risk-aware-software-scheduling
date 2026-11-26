# CONTRACT `v1.4` — QUY CHUẨN MÔ HÌNH, CƠ CHẾ, ĐÁNH GIÁ & SAI LỆCH SO VỚI `v1.3`

- **Phiên bản:** `v1.4.0` (`redo/baseline/versions/v1_4/`)
- **Mục tiêu:** Đóng dứt điểm các lỗ hổng thiết kế suy luận và khung khái niệm do phản biện chéo khác họ mô hình (`redo/baseline/versions/v1_3_audit/CROSS_MODEL_OPUS_REVIEW.md`) chỉ ra (`X-S1`, `X-S2`, `X-S3`, `X-M1`, `X-M5`, `X-M7`, `X-M8`, `X-m1..X-m3`), tái định vị bài báo theo câu chuyện *"Quantities beat prices out-of-sample"* (Weitzman, 1974) cho tạp chí đích *Journal of Systems and Software* (dự phòng *Computers & Operations Research*).
- **Bảo toàn lịch sử (Zero-Mutation):** Không sửa, xóa hay ghi đè bất kỳ tệp nào thuộc `v0_1..v1_3`, `v1_0_audit..v1_3_audit`, `data/`, `data_generation/`, `output/`, `sources_library/`, `vendor/`. Tách vật lý tuyệt đối `data/` (`decision_inputs`) khỏi `data/evaluator_only/` (`truth`).
- **Tiền đăng ký & toàn vẹn:** Giả thuyết xác nhận (`H1a`, `H1b`, `H2`, `H3`, `H4`, `H2-TOST`) cùng danh sách `150 + 80` instance holdout mới được niêm phong tại `PREREGISTRATION_V14.md` và `prereg_seal.json` (`sealed_utc = 2026-11-25T01:13:07.457060+00:00`) trước khi chạy dữ liệu xác nhận. Mọi thay đổi mã/cấu hình sau thời điểm niêm phong được ghi thành *deviation* tường minh trong `V1_4_TECHNICAL_REPORT.md` và `HANDOFF_FOR_AUDITOR_V14.md`.

---

## 1. Kế thừa không đổi từ `CONTRACT_V13.md`

Toàn bộ các khóa nền tảng của `v1.3` (`config.json` khóa `v1.3`) được giữ **trùng khít 100%** (đã kiểm hồi quy sai khác `0.0` trên core 30 Tight/Calibrated và Holdout `Set1_15..28`):

- `CLEAN_5_MODES` đơn ánh trên $(w, \beta)$: `{(0,0), (1,0), (1,1), (2,0), (2,2)}`.
- `Dynamic MS-RCPSP` (Kuhn bitmask Parallel SGS, `0` việc vô chủ, `0` sai số mốc), chặn cứng 3 dự án xây dựng `Set5_{4,5,6}`.
- Độ đo rủi ro mạch lạc $\rho_\lambda(Z) = \mathbb{E}[Z] + \lambda\,\text{CVaR}_{\alpha}(Z)$ với mặc định $\alpha = 9/10$, $\lambda \in \{0, 1/4\}$, quy ước $\gamma = 1 + \lambda$ (Mệnh đề **P1**, `THEORY_V14.md` §1).
- Chế độ Tight (`slack = 21/20`, `fee = 46 NCU`) và Calibrated (`slack = 3/2`, `fee = 20% B0_train`, `0%` rò rỉ truth), đơn vị `NCU_Norm100`.
- Cầu nối `TAWOS` Option A (tích phân WIP nội-sprint chính xác), toàn bộ tập dự án lõi `v1.3`, hạt giống `v1.3` và ngưỡng Cổng 1–2 `v1.3`.

---

## 2. Các thay đổi & khóa định nghĩa mới trong `v1.4` (khớp 100% mã nguồn)

### Khóa V14-1 (`X-S3`, `X1a`) — Đối chứng hành chính cá nhân hóa `NamedModeCap`
- **Cài đặt:** `src/solver_named_quota.py::_solve_named_mode_cap`.
- **Định nghĩa:** Mỗi đội $i$ nhận cặp trần cứng đích danh $(w_i^{\text{cap}}, \beta_i^{\text{cap}})$ với $\sum_i w_i^{\text{cap}} \le B(u)$ và **không có bất kỳ thuế hay chuyển giao nào** ($t_i \equiv 0$, $s_i \equiv 0$). Tập hành động hợp đồng của đội $i$ là:
  $$M_i(w_i^{\text{cap}}, \beta_i^{\text{cap}}) = \{x \in M : w(x) \le w_i^{\text{cap}},\ \beta(x) \le \beta_i^{\text{cap}}\}.$$
- Leader tối ưu $(u^*, w^{\text{cap}*}, \beta^{\text{cap}*})$ theo giá trị Stackelberg bi quan trong mẫu $\max_{e \in E_{\text{in}}} J_{\text{sys}}(u, e)$.
- **Tính lồng ghép:** `NamedModeCap` lồng chặt `NamedQuota_Plus_AdminBan` ($\beta_i^{\text{cap}} \equiv 0$) nên trong mẫu luôn thỏa $J_{\text{in}}(\text{NamedModeCap}) \le J_{\text{in}}(\text{NQ+AdminBan})$.

### Khóa V14-2 (`X-M1`, `X1b`) — Đối chứng khuyến nghị tiêu điểm (`Focal_*`) & Hiến chương đơn điệu `C3m`
- **Cài đặt:** `src/baselines_external.py`, `src/evaluator_v13.py::_resolve_deployed_oos_equilibria`, `src/eacgr_live_gate.py`.
- **Ba cơ chế mới:**
  1. `Focal_AdminBan_Opt`: Leader công bố $a^*$ của `AdminBan_Opt` trên miền hợp đồng `AdminBan` ($\beta = 0$, trần chung $B(u)$).
  2. `Focal_Untolled_Stack_Opt`: Leader công bố $a^*$ của `Untolled_Stack_Opt` trên miền không thuế, trần chung $B(u)$.
  3. `Focal_FirstBest`: Leader công bố $a_{\text{fb}}$ của `B6b1_Proactive_SAA` trên miền không thuế, trần chung $B(u)$ (nếu $a_{\text{fb}} \notin E_{\text{in}}$, $J_{\text{in}}$ gán bằng giá trị GNE bi quan).
- **Quy tắc đánh giá OOS (tự cưỡng chế):** Với mọi cơ chế `Focal_*`, nếu $a^* \in E_{\text{OOS}}$ thì `a_pess := a*`; ngược lại lấy cân bằng bi quan trên $E_{\text{OOS}}$ (hoặc tập $\min\varepsilon$ khi $E_{\text{OOS}} = \emptyset$).
- **Chẩn đoán OOS toàn danh mục:** Khối `oos_regret` (gồm `pct_astar_in_eq_oos`, `pct_exact_astar_unique_oos`, `pct_eq_oos_eq0`) và bảng thô theo nhánh `{prefix}_branch_raw.csv` được xuất cho **toàn bộ 28 cơ chế phân tán** (tổng catalog mở rộng từ `29` lên **`33`** cơ chế thực; `24` lên **`28`** cơ chế phân tán).
- **Hiến chương đơn điệu `C3m_Autonomous_NamedQuota_MonotoneFocal`:** Bổ sung `focal_equilibrium_coordination = True` vào `C3` (sửa lỗi không đơn điệu quyền `X-M1`; giữ nguyên `C3` cũ cho hồi quy; tổng `7` hiến chương). Trong thân bài báo, `EACGR` được thu gọn về bảng ánh xạ "quyền tổ chức → tập cơ chế khả dụng" (không dùng đếm cơ chế hay tỷ lệ tiết kiệm giải làm luận cứ khoa học).

### Khóa V14-3 (`X-m1`, `X-m2`) — Chỉnh sửa định nghĩa `WorstFeasFB`, `J_worst_contract` và phân loại `NE` vs `GNE`
- **Phân tách hai cận xấu nhất (`src/evaluator_v13.py:176-197`):**
  - `WorstFeasFB` (`a_worst_fb`): **cận fallback khi rỗng** — bằng `a_pess` khi $E_{\text{OOS}} \neq \emptyset$, và bằng $\arg\max_{p \in \mathcal{A}_{\text{contract}}} J_{\text{sys}}(u^*, p)$ khi $E_{\text{OOS}} = \emptyset$ (giữ nguyên ngữ nghĩa cũ để hồi quy `v1.3`).
  - `J_worst_contract` (`a_worst_contract`, mới ở `v1.4`): $\max_{p \in \mathcal{A}_{\text{contract}}} J_{\text{sys}}(u^*, p)$ trên **toàn hợp đồng triển khai**, bất kể $E_{\text{OOS}}$ có rỗng hay không.
- **Phân loại cân bằng dưới `NamedQuota_*` (`X-m2`, Bổ đề P3.0):** Do $\sum_i w(x_i) \le \sum_i q_i \le B(u^*)$ với mọi hồ sơ trong tích Descartes $\prod_i M_i(q_i)$, ràng buộc hạn mức chung không còn ràng buộc trò chơi con; trò chơi con hợp đồng là **cân bằng Nash (`NE`, trục `B1`)** ghép qua hàm chi phí (vẫn giữ ghép nối lịch nhân sự `Dynamic MS-RCPSP` bên trong hàm tổn thất $\ell_i$), không còn là `GNE` (`B3`) theo ràng buộc khả thi chung.

### Khóa V14-4 (`X-S2`, `X2`, Mệnh đề P5) — Bỏ `Information-Pure NetVOI`, thay bằng VOI Bayes-nhất quán
- **Loại bỏ hoàn toàn** chỉ số `Information-Pure NetVOI` và nhãn "Goodhart / signal gaming" khỏi lập luận khoa học của `v1.4` vì niềm tin quyết định lệch kênh làm chỉ số dương giả ngay cả với tín hiệu thuần nhiễu.
- **Định nghĩa thay thế (`tools/run_sensitivity_pack.py::_bayes_voi_worker`):** Với mỗi mức làm mờ đối xứng $\eta \in \{0, 1/20, 3/20, 3/10, 9/20, 1/2\}$, kênh tín hiệu là $Q_\eta = (1-\eta) Q + \eta (1-Q)$. Cả bước giải quyết định (cập nhật hậu nghiệm $P(z \mid x; Q_\eta)$) lẫn bước đánh giá OOS đều dùng **cùng kênh $Q_\eta$**.
- **Bất biến bắt buộc (kiểm bằng `Fraction` trong worker):** Tại $\eta = 1/2$, hậu nghiệm mọi nhánh trùng tiên nghiệm, quyết định các nhánh trùng nhau và $\text{GrossVOI}_{\text{in-sample}} \equiv 0$. Với người ra quyết định Bayes đơn lẻ (`B6b1_Proactive_SAA`), $\text{GrossVOI}_{\text{in-sample}}(\eta) \ge 0$ và không tăng trên $[0, 1/2]$ (P5). Đường cong VOI OOS báo cáo kèm cluster bootstrap (`19` cụm trên core 30).

### Khóa V14-5 (`X-S1`, `X-M5`, `X-M7`) — Suy luận cấp cụm, Holdout mới tiền đăng ký & TOST
- **Phân tích cấp cụm (`R1`, `REANALYSIS_R1_R2.md`):** `Set5_Software_16` chỉ có **`5` cụm mạng độc lập** (`{1,8,9,23}`, `{2,12,13,27}`, `{3,16,17,31}`, `{7}`, `{35,36,39}`); Track A có **`3` cụm dự án** (`DM`, `MULE`, `XD`). Cấm dùng $p$-value giả lặp cấp instance trên `Set5_16` hay cấp sprint trên Track A.
- **Holdout mới xác nhận (`Fresh_All_150`, `tools/draw_fresh_holdout.py`, `tools/run_track_b_mslib.py --mode fresh_holdout`):** `150` instance chưa từng thấy từ `MSLIB1`–`MSLIB4` (`60` Set1 + `30` mỗi Set2/3/4, mỗi instance có hash đồ thị `pred` duy nhất nên là một cụm độc lập), hạt giống rút mẫu `2026112501 + set_index`, hạt giống MC mới `2026112601 + idx`, quy tắc thay thế dự trữ theo thứ tự (thực tế `0/150` lỗi dựng).
- **Kiểm định xác nhận (`tools/analyze_v14_confirmatory.py`, PREREG §2–3):** Wilcoxon ghép cặp (`zero_method="wilcox"`) và TOST Wilcoxon trên `Δ ± δ` với **cả hai** biên `δ_abs = 1` NCU và `δ_rel = 2%` trung bình đối chứng; hiệu chỉnh Holm–Bonferroni tách riêng họ Wilcoxon (`16` phép) và họ TOST (`8` phép) tại $\alpha_{\text{FW}} = 0.01$. Mọi giả thuyết thất bại bắt buộc nằm trong bảng chính cùng lời giải thích theo đúng quy tắc tiền đăng ký.

### Khóa V14-6 (`X-M8`, Mệnh đề P2b) — Không cài vGNE kiểu Rosen
- Dưới trần vật lý $A(u) = \{a : \sum_i w_i \le B(u)\}$, hồ sơ vượt trần không tồn tại về mặt vật lý và miền độ lệch là $D_i^{\text{feas}}(a_{-i})$. Khi đó mọi GNE hữu hạn đều được hỗ trợ bởi nhân tử chung $\mu = 0$ và tinh lọc biến phân rời rạc trùng khớp toàn bộ tập GNE ($R_{D^{\text{feas}}}(u, \theta) = E(u, \theta)$, `THEORY_V14.md` §2.4b). Do đó họ "prices" giữ nguyên `1D_Tau_*` và `2D_TauSigma_*`.

### Khóa V14-7 (Mệnh đề P4 / H6, `S1`, `S3`, `T` — Thăm dò)
- **P4 / H6 (`tools/verify_propositions.py --part P4`):** Kiểm chứng điều kiện IR bền vững của khoản trọn gói tĩnh $\sum_{p \in \mathcal{N}} \min_{P \in \mathcal{P}} \Delta_p(P) \ge 0$ trên tập mơ hồ $\mathcal{P}_6 = \{1\text{H}, 5\text{ eval bank } 2\text{H}\}$ (và $\mathcal{P}_2 = \{1\text{H}, 2\text{H}_{\text{pooled}}\}$), điều kiện `code-StrictBB` (`P4-b`), tiêu chuẩn bền vững của $s^{\text{code}}$ (Hệ quả `P4.2`), phân tách 2 kênh dịch phân phối / dịch cân bằng (Hệ quả `P4.3`), và độ nhạy/độ đặc hiệu dự báo backfire OOS cho `*_WBB_IR` và `*_IR`. Không tuyên bố `WBB_IR` là cơ chế đề xuất; đóng gói thành mệnh đề giới hạn của chuyển giao tĩnh.
- **S1 (`risk_sweep`) & S3 (`construct`):** Quét $\alpha_{\text{CVaR}} \in \{4/5, 9/10, 19/20\} \times \lambda \in \{0, 1/4, 1, 4\}$ và lưới construct validity $\text{efficacy} \in \{1/4, 1/2, 1\} \times \text{cost\_mult} \in \{1, 4, 8, 16\}$ trên core 30 Tight (`tools/run_sensitivity_pack.py --part risk_construct`).
- **S2 (biên đệm LP $m$):** Tái dùng trực tiếp kết quả `v1_3_audit` (`audit05 stress_5b`), không thay $m = 0.75$ trong họ xác nhận.
- **T (`tawos_census`):** Tổng kiểm tra tính đủ điều kiện trên toàn bộ các dự án trong `TAWOS.sql` bằng đúng bộ lọc `v1.3` (không tính kết quả cơ chế).
