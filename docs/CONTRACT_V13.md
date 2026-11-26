# CONTRACT `v1.3` — 12 KHÓA ĐỊNH NGHĨA & QUY CHUẨN TOÁN HỌC CHUẨN TẠP CHÍ KHỚP 100% MÃ NGUỒN

**Phiên bản:** `v1.3.0` (`redo/baseline/versions/v1_3/`)  
**Mục tiêu chốt bản:** Đóng dứt điểm toàn bộ **`9/9` phát hiện (`4 SEVERE`: `V12-S1..S4`; `5 MINOR`: `V12-M1..M5`)** từ biên bản kiểm toán đối kháng độc lập `v1.2` (`redo/baseline/versions/v1_2_audit/AUDIT_REPORT.md`) — tuân thủ tuyệt đối kỷ luật *Anti-Cherry-Picking* (giữ nguyên `100%` tập dự án lõi `30` Track B + `14` Holdout + `6` Scalability + `5` dự án TAWOS, toàn bộ hạt giống ngẫu nhiên, tham số vật lý, `clean_5_modes`, và ngưỡng cổng Meta-Audit gốc).  
**Chính sách toàn vẹn:** Bảo toàn tuyệt đối lịch sử (**Zero-Mutation** đối với `v0_1..v1_2`, `v1_0_audit..v1_2_audit`, `v0_9_stress_audit/`, `v0_9_meta_audit/`, `data/`, `data_generation/`, `output/`, `sources_library/`, `vendor/`). Tách vật lý tuyệt đối `data/` (`decision_inputs`, `0%` trường hậu kiểm) khỏi `data/evaluator_only/` (`truth`).

---

## 1. Hệ Trục Taxonomy Chuẩn Hóa (`Le et al., 2026` Table 5 & `EACGR v1.2.1`)

**Trích dẫn chuẩn bắt buộc (đối chiếu 100% trang 1 PDF gốc `le_et_al_2026.pdf`):**
- **Le, C. P., Huynh, T. Q., Vu, T.-H.-G., Ngo, S. T., & Nguyen, S. K. T. (2026).** *A systematic survey of Nash equilibrium variants and their solution methods and applications in multi-agent problems*. **Discover Computing**, 29:686 (`DOI: 10.1007/s10791-026-10651-7`).
- **Quy đổi ký hiệu đề cương nội bộ:** Ký hiệu rút gọn `A2×B1` trong bản thảo nội bộ đề cập trò chơi chiến lược dùng tín hiệu hậu nghiệm công khai (không phải Bayesian game thông tin tư nhân); ký hiệu `EACGR-R` chỉ phần mở rộng rủi ro trên hạt nhân chuẩn khóa SHA-256 **`EACGR v1.2.1`** (`10.5281/zenodo.22696107`). Mọi bảng và mục phương pháp dùng mã chính thức Table 5 dưới đây:

| Trục `Le et al. (2026)` | Mã chuẩn `v1.3` | Định nghĩa vận hành & Ánh xạ `EACGR v1.2.1` |
|---|---|---|
| **A1. Player structure** | `A1.3` Leader–Follower (tầng quản trị); `A1.2` Multi-player (trò chơi con $K$ đội) | Leader $L$ chọn $(u_{\text{quota}}, \tau, \sigma)$ hoặc hạn mức đích danh $q$ kèm thuế cá nhân hóa $(\boldsymbol{\tau}, \boldsymbol{\sigma})$ (hoặc đối chứng hành chính thuần $q$ / $q + \beta=0$ không thuế); $K \in \{2,3,4,5\}$ đội tự chủ chọn đồng thời chế độ $a_i \in M_i$. Khớp vị từ $H$ (`system_stage` $H=\text{True}$, `follower_subgame` $H=\text{False}$). |
| **A2. Strategy domain** | `A2.2` Discrete (follower $M_i$); `A2.3` Mixed-integer (Leader $u \in \{0,1\}, (\tau,\sigma)\in\mathbb{R}^2$) | Miền hành động follower hữu hạn `5` chế độ đơn ánh trên $(w,\beta)$; Leader kết hợp quyết định rời rạc và công cụ giá liên tục. |
| **A3. Feasibility coupling** | `A3.2` Yes coupled (ràng buộc hạn mức chung $\sum_i w_i \le B(u)$ và nhân sự đa kỹ năng động) | Khớp vị từ $C=\text{True}$ của `EACGR v1.2.1`. Dưới `NamedQuota_*`, Leader tách ràng buộc hạn mức thành trần cá nhân $q_i^*$ với $\sum_i q_i^* \le B(u)$ (vẫn giữ ghép nối lịch nhân sự đa kỹ năng động). |
| **A4. Payoff structure** | `A4.1` Scalar utility + `A4.4` Pricing/Mechanism (`A4.5` cho nhánh không phí `Untolled` / `AdminBan` / `NamedQuota_Only` / `NamedQuota_Plus_AdminBan`) | Mỗi đội cực tiểu hóa thước đo rủi ro mạch lạc vô hướng $\rho_{i,\lambda}(\ell_i + t_i)$. Tách bạch tuyệt đối 2 chế độ ngân sách: **`Strict BB`** ($\sum_{i=1}^K t_i \equiv 0$, Hiến chương `C2`/`C3`) vs **`Weak BB`** ($\sum_{i=1}^K t_i + t_L \equiv 0$, chia sẻ phí mở rộng đội $\to$ Lãnh đạo, Hiến chương `C3b`). |
| **B. Equilibrium concept** | `B4` Stackelberg/bilevel (chính); `B3` GNE (trò chơi con); `B2` Approximate $\varepsilon$-GNE (`MinEps_GNE`) | Báo cáo đầy đủ **`Opt / Pess / Unique (\lvert E \rvert = 1)`** trong mẫu và đánh giá triển khai thực ngoài mẫu trên tập cân bằng **`E_OOS`** (công bố đầy đủ `Actual_EOOS_Pess`, `Actual_EOOS_Opt`, `NonEmpty`, và cận bảo thủ **`WorstFeasFB`** trên mọi bảng chính); `MinEps_GNE` báo cáo đồng thời chuẩn `max_i` (*Duguet et al. 2025*) và tổng Nikaido–Isoda $V_{\text{NI}} = \sum_i$ (*Harks & Schwarz 2025*). |
| **C. Primary solution method** | `C1` Reformulation/exact | Phân hoạch đa giác hữu tỷ 2D chính xác $P(a; u) \subset \mathbb{Q}^2$ + tâm đối xứng **`SymLP`** trên tế bào phân tách duy nhất $U(a^*)$ (xác thực ngược `Fraction` chính xác; cấm `AsymOwnLP`), và LP chuẩn L1 tối thiểu cho `NamedQuota_PersTax`. |
| **E1. Application domain** | `E1.4` Scheduling/Allocation | Lập lịch dự án phần mềm đa kỹ năng nhạy rủi ro (`TAWOS` Sprint thực 2H OOS & `MSLIB v2.2` phần mềm). |
| **E2. Contextual tags** | `E2.1, E2.2, E2.3, E2.4, E2.5, E2.8, E2.9, E2.12` | Ràng buộc chung, dung lượng, rời rạc tổ hợp, bất định, tái lập lịch 2 chặng (`B6b-2`), dữ liệu thực (`TAWOS + Set5`), chuẩn tổng hợp (`Set1`), đa tầng. |

---

## 2. 12 Khóa Định Nghĩa Bắt Buộc & Khớp 1–1 Với Mã Nguồn `v1.3`

### Khóa (i) — Bản chất biến Leader `u_quota`
- `u_quota` $\in \{0, 1\}$ (`code: u`) là quyết định **mở rộng hạn mức suất giảm nhẹ chung** $B(u) = B_0 + u\,\Delta B$ (`cap_base + cap_add * u`). Không đồng nhất hay gọi nhầm `u_quota` là nhân sự $C_r$.

### Khóa (ii) — Phạt hạn tổng thể $D_{\text{proj}}$ (`LeaderOnly` mặc định + độ nhạy `TeamShare`)
- Mỗi lịch thực thi động (`Dynamic MS-RCPSP`) sinh thời điểm kết thúc từng tác vụ $F_j(a, y)$, mốc hoàn thành của đội $i$ là $C_i(a, y) = \max_{j \in \text{sinks}(V_i)} F_j(a, y) \equiv \max_{j \in V_i} F_j(a, y)$, và tổng thời gian dự án $C_{\max}(a, y) = \max_j F_j(a, y)$.
- Chi phí vật lý đội $i$:
  $$\ell_i(a, y) = c_i(a_i) + r_i^{\text{NCU}}\,\max\bigl(0,\, C_i(a, y) - D_i\bigr)$$
- Chi phí vật lý riêng của Leader (`LeaderOnly`, `q_proj_mode = "leader_only"`):
  $$\ell_L(a, y) = q_{\text{proj}}^{\text{NCU}}\,\max\bigl(0,\, C_{\max}(a, y) - D_{\text{proj}}\bigr)$$
- Chi phí vật lý tổng hệ thống:
  $$L_{\text{phys}}(a, y) = \sum_{i=1}^K \ell_i(a, y) + \ell_L(a, y)$$
  *(Nhánh độ nhạy `team_share` chia đều $q_{\text{proj}}^{\text{NCU}} / K$ vào mỗi $\ell_i$, khi đó $\ell_L \equiv 0$).*

### Khóa (iii) — Thống nhất hàm mục tiêu ở mọi $\lambda \in \{0, 1/4\}$
- Thước đo rủi ro mạch lạc (*coherent mean-CVaR*) tại mức $\alpha = 9/10$:
  $$\rho_{\lambda}(Z) = \mathbb{E}[Z] + \lambda\,\text{CVaR}_{0.90}(Z)$$
- Nhờ tính bất biến tịnh tiến (*translation equivariance*) của $\text{CVaR}_\alpha$, với hằng số $c_{\text{exp}} u$:
  $$J_{\text{sys}}(u, a) = \rho_{\lambda}\bigl(c_{\text{exp}} u + L_{\text{phys}}(a)\bigr) = (1 + \lambda)\,c_{\text{exp}}\,u + \mathbb{E}\bigl[L_{\text{phys}}(a)\bigr] + \lambda\,\text{CVaR}_{0.90}\bigl(L_{\text{phys}}(a)\bigr)$$
- Mọi cơ chế hệ thống (`B6b1_Proactive_SAA / FirstBest`, `2D_TauSigma`, `NamedQuota_*`, `B6a`, `B6b-2` Stage 1 & 2) sử dụng duy nhất thước đo $\rho_\lambda$ nhất quán này.

### Khóa (iv) — `VOI` trên $J_{\text{sys}}$, tín hiệu ngoại sinh & **`Information-Pure NetVOI`** trên đủ `All_30` + `Option B` (đóng `V12-S3`)
- Ở mọi $\lambda \ge 0$, giá trị thông tin `VOI` tính trực tiếp trên $J_{\text{sys}}$ (theo cân bằng triển khai thực `Actual_EOOS_Pess` cho cơ chế phân tán, đồng thời báo cáo song song cột chẩn đoán trên $a^*_{\text{train}}$):
  $$\text{Gross VOI}_{\text{cond}} = J_{\text{sys}}^{\text{masked}} - \sum_{x \in \{0,1\}} P(X=x)\,J_{\text{sys}}\bigl(u^*(x), a^{\text{deploy}}(x) \mid X=x\bigr)$$
  $$\text{Net VOI}_{1\times} = \text{Gross VOI} - c_{\text{evid}}, \qquad \text{Net VOI}_{(1+\lambda)\times} = \text{Gross VOI} - (1+\lambda)\,c_{\text{evid}}$$
- Độ bền vững khi tín hiệu bị nhiễu hóa (`Goodhart`, $\eta \in \{0, 0.15, 0.30, 0.50\}$ trên kênh $[\eta, 1-\eta]$) đo trên **toàn tập `All_30` dự án lõi Track B** (xuất tách tầng `All_30`, `Set1_14`, `Set5_16`) cho đủ `4` tổ hợp `(Tight, Calibrated) × (λ=0, λ=1/4)`, đồng thời tính song song **`OptionB_Information_Pure_NetVOI`** ($\eta = 0$ vs $\eta = 0.50$) trong bảng cầu nối Option A vs Option B:
  $$\text{Information-Pure NetVOI} = \text{NetVOI}(\eta = 0) - \text{NetVOI}(\eta = 0.50)$$
- Khoanh vùng trung thực `RQ3`: khẳng định `Information-Pure NetVOI` dương bền vững ở chế độ trung tính rủi ro $\lambda = 0$ (cả Tight, Calibrated và dưới Option B) cùng Tight $\lambda = 1/4$, nhưng suy giảm mạnh và chuyển âm trên `Calibrated λ=1/4 Set5_16` do dịch cân bằng OOS ở nhánh $x = 0$; đồng thời định vị Track A ($n = 16$, $93,75\%\; x = 0$) là *small-sample external validation case study* bổ trợ cho `44` dự án Track B.

### Khóa (v) — Tích phân WIP nội-sprint chính xác & Tái dùng sạch Cache `TAWOS` `v1.2`
- Khóa quy ước một chiều duy nhất: điểm rủi ro hậu nghiệm $\hat{p}_j$ cao hơn và tín hiệu $X = 1$ **luôn** ứng với rủi ro vượt tiến độ cao hơn.
- Biến mục tiêu nội-sprint tính bằng **tích phân sweep-line điều hòa chính xác cắt trong cửa sổ `[Sprint.Start_Date, Sprint.End_Date]`** (`compute_within_sprint_wip_integral` trong `src/tawos_tier1_pipeline.py`):
  $$y_{\text{ws}, j} = \min\!\left(L_{\text{sprint}},\; \frac{1}{86400}\int_{\text{Start}}^{\text{End}} \frac{\mathbf{1}\{j \text{ In-Progress at } t\}}{c_{\text{dev}(j)}(t)}\,dt\right)$$
- Phiên bản `v1.3` tái dùng sạch `6` tệp cache rút trích SQL gốc đã kiểm chứng khớp `0.000000000` của `v1.2` qua `tools/sync_tawos_cache_v13.py` (kiểm tra SHA-256 `100%` so với `PACK_MANIFEST_V12.json`, tách vật lý tuyệt đối `data/` vs `data/evaluator_only/`, ghi biên nhận `tables/tawos_cache_reuse_receipt.json`) và tính mới `100%` toàn bộ tầng mô hình, cầu nối `1H/2H`, Track A, Track B, Holdout, Scalability và Sensitivity.

### Khóa (vi) — Danh mục sạch `5` chế độ đơn ánh + Chuyển giao 2D + Tách bạch **`Strict BB`** vs **`Weak BB (WBB)`** Pareto-IR (đóng `V12-S2`)
- `CLEAN_5_MODES` đơn ánh tuyệt đối trên $(w, \beta)$:
  `0: (0,0, cost=0, eff=0)`, `1: (1,0, cost=1, eff=1/2)`, `2: (1,1, cost=13/10, eff=1/2)`, `3: (2,0, cost=2, eff=1)`, `4: (2,2, cost=23/10, eff=1)`.
- Chuyển giao cân bằng ngân sách 2D đối xứng ẩn danh ($K \ge 2$, hệ số biên đúng bằng `1`):
  $$t_i(a; \tau, \sigma) = \tau\left(\beta_i - \frac{1}{K-1}\sum_{j \neq i}\beta_j\right) - \sigma\left(w_i - \frac{1}{K-1}\sum_{j \neq i} w_j\right), \qquad \sum_{i=1}^K t_i(a; \tau, \sigma) \equiv 0$$
- **Chế độ 1 — `Strict BB` (`2D_TauSigma_Unique_IR`, `NamedQuota_PersTax_NonNegTau_IR`, `NamedQuota_PersTax_Unconstrained_IR`, Hiến chương `C2`/`C3`):**
  - Chuyển giao hoàn trả nội-đội bảo toàn $\sum_{i=1}^K s_i = 0$ (hoặc Leader chỉ được phép trợ cấp thêm $S_{\text{cash}} > 0$ nếu thỏa $\Delta J_{\text{leader}}^{\text{post-rebate}} \ge 0$ dưới `CVaR`), tuyệt đối không thu phí chia sẻ mở rộng từ đội về Leader. Do đó khi $u^* = 1$, Leader chịu toàn bộ $c_{\text{exp}} u^*$ dẫn tới vi phạm `Leader IR` phổ biến (`teams_ir_only_leader_pays_expansion` / `team_bb_team_ir_only_leader_pays_expansion`).
- **Chế độ 2 — `Weak BB` (`NamedQuota_PersTax_NonNegTau_WBB_IR`, Hiến chương riêng `C3b_Autonomous_NamedQuota_WBB`):**
  - Cho phép chuyển giao chia sẻ phí mở rộng theo ngân sách đóng toàn hệ thống (đội + Lãnh đạo, **0 tiền từ bên ngoài**):
    $$\sum_{i=1}^K t_i^{\text{tot}}(a) + t_L^{\text{tot}} \equiv 0 \quad \Longleftrightarrow \quad \sum_{i=1}^K s_i + s_L = 0 \quad (\text{kèm } \sum_{i=1}^K t_i^{\text{tax}}(a) \equiv 0)$$
  - Ký hiệu $\gamma = 1 + \lambda$, lợi ích tiền hoàn trả của đội $i$ là $g_i - h_i = J_i^{\text{phys}}(a_{\text{ref}}) - \bigl(J_i^{\text{phys}}(a^*) + \gamma t_i^{\text{tax}}(a^*)\bigr)$, và của Lãnh đạo là $\Delta_L^{\text{pre}} = \rho_\lambda(\ell_L(a_{\text{ref}})) - \rho_\lambda(\ell_L(a^*)) - \gamma c_{\text{exp}} u^* = g_L - h_L$.
  - Đặt $G_{\text{all}} = \sum_{i=1}^K g_i + g_L$, $H_{\text{all}} = \sum_{i=1}^K h_i + h_L$, và tổng thặng dư cá nhân $S_{\text{ind}} = G_{\text{all}} - H_{\text{all}}$.
  - **Điều kiện cần và đủ khả thi Pareto-IR (cả ở $\lambda > 0$ nhờ tính bất biến tịnh tiến của $\rho_\lambda$):** $S_{\text{ind}} \ge 0$. Khi $S_{\text{ind}} \ge 0$ và $H_{\text{all}} > 0$, áp quy tắc chia sẻ tỷ lệ tối thiểu (*Minimal Proportional Cost-Sharing*):
    $$s_p = \begin{cases} -h_p / \gamma & \text{nếu } h_p > 0 \\ +\dfrac{g_p\,H_{\text{all}}}{G_{\text{all}}\,\gamma} & \text{nếu } g_p > 0 \\ 0 & \text{ngược lại} \end{cases} \qquad \forall p \in \{1,\dots,K, L\}$$
    bảo đảm chính xác `Fraction`: $\sum_{i=1}^K s_i + s_L = 0$, $J_i^{\text{post}} \le J_i^{\text{ref}}\;\forall i$, và $J_L^{\text{post}} \le J_L^{\text{ref}}$. Nếu $S_{\text{ind}} < 0$, từ chối chứng nhận (`wbb_negative_individual_surplus_ir_impossible`, đặt $s_i = s_L = 0$).
  - Mọi cơ chế không mang nhãn `*_IR` khóa cứng $s_i = s_L \equiv 0$.
  - Báo cáo song song cả trong mẫu lẫn ngoài mẫu (`Actual E_OOS`) cho `Strict BB` vs `Weak BB`, bao gồm phân rã cơ chế **OOS IR Backfire** trên `2D_TauSigma_Unique_IR` (hoàn trả tĩnh tại $a^*_{\text{train}}$ phản tác dụng khi $a_{\text{pess}} \neq a^*_{\text{train}}$) và đánh đổi OOS dưới trượt phân phối `1H → 2H` trên `WBB_IR`.

### Khóa (vii) — Đánh giá Triển khai Thực Ngoài Mẫu **`Actual E_OOS`** & Công Bố Đầy Đủ **`WorstFeasFB`** (đóng `V12-S4`)
- Mọi cơ chế tập trung (`5` cơ chế) áp đặt trực tiếp $(u^*, a^*)$. Toàn bộ **`24` cơ chế phân tán** (`21` của `v1.2` + `NamedQuota_Only`, `NamedQuota_Plus_AdminBan`, `NamedQuota_PersTax_NonNegTau_WBB_IR`) được đánh giá trực tiếp trên tập cân bằng triển khai thực ngoài mẫu $E_{\text{OOS}}(\pi_m(x); \text{pmf}_x)$ bằng số học `Fraction` chính xác.
- Khi $E_{\text{OOS}} = \emptyset$, tuyệt đối không loại ngầm khỏi mẫu số và công bố đồng thời trên **tất cả các bảng chính** (Track A, Track B Tight, Track B Calibrated, `4` bảng OOS Uniqueness, và Holdout `Set1_15..28`):
  1. Tỷ lệ nhánh rỗng `pct_eq_oos_eq0`,
  2. Chỉ số chính toàn mẫu `Actual_EOOS_Pess` (dùng tập tối thiểu hối tiếc $E_{\text{OOS}}^{\min\varepsilon}$) kèm `Actual_EOOS_Opt`,
  3. Trung bình nhánh có nghiệm `NonEmpty`, và
  4. Cận phạt bảo thủ **`WorstFeasFB`** $= \max_{p \in \mathcal{A}_{\text{contract}}} J_{\text{sys}}(u^*, p)$, kèm giải phẫu ca rỗng `1/60` của `NamedQuota` trên `MSLIB_Set1_03` (`Calibrated λ=1/4`, `x=1`).
- Kiểm định Wilcoxon ghép cặp (`src/common_v13.py`) **không làm tròn `round(p, 6)` về `0.0`** (`V12-M1`), lưu đầy đủ độ chính xác float trong CSV và hiển thị ký hiệu khoa học chính xác (`1.86e-09`, `7.45e-09`; `0` chuỗi `0.00e+00`).

### Khóa (viii) — Bộ đối chứng chuẩn ngoài văn liệu & tầm thường
- Giữ nguyên `15` PDF kiểm chứng SHA-256 trong `sources_library/SOURCES_MANIFEST.json`, bộ đối chứng `B0`, `B6a`, `B6b-1`, `B6b-2` (2 biến thể công bằng) và `AdminBan`, `MinEps_GNE`, đồng thời bổ sung `2` đối chứng hành chính bắt buộc của nhánh hạn ngạch (`NamedQuota_Only` và `NamedQuota_Plus_AdminBan`).

### Khóa (ix) — Cổng Chặn Tiền-Giải Thuật Sống `EACGR v1.2.1` (`29` cơ chế thực, `6` hiến chương, sửa CLI `V12-M2`)
- Hạt nhân chuẩn `vendor/eacgr_1_2_1/eacgr_metamorphic_checks.py` (`90/90` conformance, SHA-256 `50858c53...`), đúng **`29` cơ chế thực (`0` cơ chế giả)**.
- Tách bạch quyền `EACGR`:
  - `NamedQuota_Only`: chỉ cần `quota_allocation_authority` (không cần bất kỳ quyền định giá/chuyển giao nào).
  - `NamedQuota_Plus_AdminBan`: chỉ cần `quota_allocation_authority` + `priority_ban_authority` (không định giá).
  - `NamedQuota_PersTax_NonNegTau_WBB_IR`: cần `weak_budget_balance_cost_sharing_authority` riêng biệt — bị chặn `Prohibited` dưới `C3_Autonomous_NamedQuota_PersTax` (`Strict BB`) và chỉ được phép dưới **`C3b_Autonomous_NamedQuota_WBB`**.
- Sửa triệt để CLI `--governed-charter` cho đủ các chế độ (`track_b_tight`, `track_b_calibrated`, `holdout_set1_15_28`, và `run_track_a_tawos.py`) kèm cờ `--governed-out-dir` an toàn Zero-Mutation (`V12-M2`), và sửa `fast_lam0=True` xuất đầy đủ `ir_oos` khớp `100%` `fast_lam0=False`.

### Khóa (x) — `mslib_clean_adapter` sạch + Tách `1-stage` vs `2-stage` + Mở rộng `K=2..5` + Holdout `Set1_15..28`
- Giữ nguyên 100% `Dynamic MS-RCPSP` (Kuhn bitmask Parallel SGS), `0` việc vô chủ, `0` sai số mốc, chặn cứng `Set5_{4,5,6}`.

### Khóa (xi) — Đơn vị chuẩn hóa `NCU_Norm100` & Hiệu chỉnh Đồng bộ Song song `(slack, fee)`
- Giữ nguyên 100% Regime A (`slack = 21/20 = 1,05`, `fee = 46 NCU`) và Regime B (`slack = 3/2 = 1,50`, `fee = 20% B0_train` sạch `0%` rò rỉ truth).

### Khóa (xii) — Phân Tách Nhân Tố Cấu Trúc & Định Vị Trung Thực Nhánh **`NamedQuota_PersTax`** (`V12-S1`)
- Nhánh `C3` (`NamedQuota_PersTax_NonNegTau`, mặc định $\tau_i \ge 0$) được định vị trung thực là **cơ chế lai ghép hạn ngạch định danh + thuế răn đe cá nhân hóa**:
  1. **Thành phần hạn ngạch định danh (`q_caps`, đối chứng `NamedQuota_Only` với $\tau_i = \sigma_i = 0$):** Đóng vai trò chủ đạo kiểm soát tổng lực và gánh `>99%` lợi ích OOS trên dữ liệu phần mềm thực `Set5_16`, đồng thời co hẹp không gian hành động khả thi (công bố tường minh `|contract_profs|` vs `|feas[u]|`, `%` trạng thái có $\ge 1$ đội $\lvert M_i \rvert = 1$, `p95 max(σ_i)`, `p95 max|transfer|`).
  2. **Đối chứng hành chính thuần tối đa (`NamedQuota_Plus_AdminBan`):** Leader chọn tối ưu $(u^*, q^*)$ trên toàn bộ lưới $q_i \in \{0,1,2\},\, \sum_i q_i \le B(u)$ kết hợp cấm cứng $\beta_i = 0$ (không dùng bất kỳ thuế/định giá nào) để cực tiểu hóa $\max_{e \in E_{\text{in}}(q, \beta=0)} J_{\text{sys}}(u, e)$.
  3. **Thành phần thuế răn đe cá nhân hóa ($\tau_i \ge 0, \sigma_i$ giải bằng LP chuẩn L1 tối thiểu):** Tạo giá trị kinh tế gia tăng thực chất trên các mạng tranh chấp chen hàng cao (`Set1_14`, Holdout `Set1_15..28`) bằng cách ổn định tính duy nhất cân bằng ngoài mẫu (triệt tiêu nhánh rỗng/đa nghiệm của `NamedQuota_Only`) và cho phép đội nút thắt sử dụng ưu tiên có chọn lọc $\beta_i > 0$ mà `NamedQuota_Plus_AdminBan` cấm cứng.
