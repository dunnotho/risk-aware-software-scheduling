# THEORY_V14 — Năm mệnh đề lý thuyết (P1–P5) cho bản `v1.4`

**Trạng thái (`v1.4.0-remediation`):** Ấn bản chuẩn hóa hậu kiểm toán từ `v1_4/THEORY_V14.md` (giữ nguyên `100%` nội dung toán học các chứng minh `P1–P5`, `P2b` đã được Adversarial Auditor `v1_4_audit` xác nhận chặt chẽ), sửa triệt để `3` dòng bảng GFM lỗi ký tự `|` (`V14-M6`), bổ sung ghi chú đối chiếu thực nghiệm hậu kiểm toán (`V14-M2`, `V14-M3`, `V14-S4`) và bổ sung thư mục tham khảo Công nghệ phần mềm & Lập lịch dự án đã kiểm chứng (`V14-M6`). Theo `AGENTS.md`, phiên Builder không tự cấp phán quyết nộp tạp chí; tài liệu được bàn giao qua `HANDOFF_FOR_AUDITOR_V14_REMEDIATION.md` để xác nhận đóng gói.

**Phạm vi:** phát biểu và chứng minh chặt năm mệnh đề P1–P5 mà `redo/baseline/versions/v1_3_audit/CROSS_MODEL_OPUS_REVIEW.md` (Mục 3.3 và 3.5) đề xuất làm xương sống lý thuyết cho bài nộp *Journal of Systems and Software* với khung "Quantities beat prices out-of-sample".

**Nguồn mã đối chiếu (chỉ đọc):** `redo/baseline/versions/v1_3/src/`. Mọi số dòng dưới đây là số dòng trong thư mục đó, trừ khi ghi rõ khác. Tài liệu này **không** chứa mã và **không** chứa kết quả số. Kiểm tra số (tỷ lệ trạng thái thỏa giả thiết, biên đệm thực, tập mơ hồ) do một phiên khác thực hiện sau; Mục 6 liệt kê các phép kiểm cần làm.

**Quy ước trung thực:** mỗi mệnh đề có bốn phần: (i) giả thiết, (ii) phát biểu và chứng minh, (iii) ánh xạ sang mã, (iv) những điều **không** tuyên bố. Một mệnh đề đúng về toán không có nghĩa là dữ liệu thỏa giả thiết của nó. Việc dữ liệu thỏa giả thiết đến đâu là câu hỏi thực nghiệm, chưa được trả lời trong tài liệu này.

---

## 0. Mô hình và ký hiệu chung

### 0.1. Người chơi, chế độ, trần chung

- $K \ge 2$ đội, tập chỉ số $\mathcal{K} = \{1, \dots, K\}$. Một Leader, ký hiệu $L$. Tập mọi bên $\mathcal{N} = \mathcal{K} \cup \{L\}$, có $n = K + 1$ phần tử.
- Mỗi đội chọn một **chế độ** $a_i \in M$. Tập chế độ là `CLEAN_5_MODES` (`mslib_clean_adapter.py:24-25`):
  $$M = \{(0,0),\ (1,0),\ (1,1),\ (2,0),\ (2,2)\}, \qquad x = (w(x), \beta(x)),$$
  với $w(x) \in \{0,1,2\}$ là số **suất giảm nhẹ** (khóa `units`) và $\beta(x)$ là mức **ưu tiên** (khóa `priority_boost`). Ánh xạ $x \mapsto (w(x), \beta(x))$ là đơn ánh. Chỉ số mã của các chế độ là $0, \dots, 4$ theo đúng thứ tự trên.
- Hồ sơ hành động $a = (a_1, \dots, a_K) \in M^K$. Ký hiệu $a_{-i}$ là hồ sơ của các đội khác, $(x, a_{-i})$ là hồ sơ khi đội $i$ đổi sang $x$.
- Leader chọn mở rộng năng lực $u \in \{0, 1\}$. Trần chung là
  $$B(u) = b_0 + b_1 u, \qquad b_0 = \texttt{cap\_base},\ b_1 = \texttt{cap\_add}.$$
- Tập hồ sơ khả thi (ràng buộc chung): $A(u) = \{a \in M^K : \sum_{i} w(a_i) \le B(u)\}$ (`mslib_clean_adapter.py:598-613`).
- Phí mở rộng tất định $f \ge 0$ cho mỗi đơn vị $u$ (biến `fee`).
- Leader còn chọn tham số cơ chế $\theta$ (giá ẩn danh $(\tau, \sigma)$; hạn mức đích danh $q$; thuế cá nhân $(\tau_i, \sigma_i)_i$; khoản trọn gói $s$). Mỗi mệnh đề định nghĩa $\theta$ cụ thể.

### 0.2. Bất định và độ đo rủi ro

- Kịch bản ngẫu nhiên $y$ (thời lượng tác vụ) có phân phối $P$ hữu hạn điểm. Với hồ sơ $a$, đội $i$ chịu tổn thất vật lý $\ell_i(a, y)$. Tổn thất vật lý toàn hệ là $L_{\text{phys}}(a, y)$. Phần dư của Leader là $\ell_L(a, y) = L_{\text{phys}}(a, y) - \sum_{i} \ell_i(a, y)$ (`solver_2d_chebyshev.py:38-43`).
- Mức tin cậy $\alpha = 9/10$. **CVaR đuôi trên** theo công thức Rockafellar–Uryasev:
  $$\mathrm{CVaR}_\alpha^P(Z) = \min_{t \in \mathbb{R}} \Big\{ t + \tfrac{1}{1-\alpha}\, \mathbb{E}_P\big[(Z - t)^+\big] \Big\}.$$
  Với phân phối rời rạc, giá trị này bằng trung bình có trọng số của khối xác suất $1-\alpha$ lớn nhất, có chia nhỏ nguyên tử ở biên (Acerbi & Tasche, 2002). Đây đúng là phép tính của `exact_cvar` (`common_v13.py:94-108`).
- **Độ đo rủi ro của dự án:**
  $$\rho_\lambda^P(Z) = \mathbb{E}_P[Z] + \lambda\, \mathrm{CVaR}_\alpha^P(Z), \qquad \lambda \in \{0, \tfrac14\}$$
  (`common_v13.py:117-122`; cấu hình `lambdas=['0','1/4']`). Ký hiệu $\gamma = 1 + \lambda$.
- Khi không cần nhấn mạnh $P$, viết $\rho$ thay cho $\rho_\lambda^P$.
- Rủi ro vật lý của từng bên: $\varphi_i(a) = \rho(\ell_i(a,\cdot))$ (mảng `jt_phys[a][i]`, `solver_2d_chebyshev.py:28-35`), $\varphi_L(a) = \rho(\ell_L(a,\cdot))$ (`leader_rho_map`, `:38-43`).

### 0.3. Chuyển giao và hàm chi phí

- Chuyển giao $t_i(a; \theta) \in \mathbb{R}$ là **khoản đội $i$ trả** (dấu dương là trả). Chuyển giao là hàm tất định của hồ sơ hành động, không phụ thuộc kịch bản $y$. Mọi chuyển giao của `v1.3` cân bằng ngân sách giữa các đội: $\sum_i t_i(a;\theta) = 0$ với mọi $a$.
- Hai họ chuyển giao trong mã:
  - Giá ẩn danh 2D (`transfers_2d`, `solver_2d_chebyshev.py:46-61`):
    $$t_i(a) = \tau\Big(\beta_i - \tfrac{1}{K-1}\sum_{j \ne i}\beta_j\Big) - \sigma\Big(w_i - \tfrac{1}{K-1}\sum_{j\ne i} w_j\Big).$$
  - Thuế cá nhân hóa (`transfers_personalized_2d`, `solver_named_quota.py:38-56`):
    $$t_i(a) = \Big(\tau_i\beta_i - \tfrac{1}{K-1}\sum_{j\ne i}\tau_j\beta_j\Big) - \Big(\sigma_i w_i - \tfrac{1}{K-1}\sum_{j \ne i}\sigma_j w_j\Big).$$
  Ở đây $\beta_i = \beta(a_i)$, $w_i = w(a_i)$.
- Chi phí của đội $i$, Leader và hệ thống:
  $$J_i(a;\theta) = \rho\big(\ell_i(a,\cdot) + t_i(a;\theta)\big),\qquad J_L(a;\theta) = \rho\Big(\ell_L(a,\cdot) + f u - \sum_i t_i(a;\theta)\Big),$$
  $$J_{\text{sys}}(u, a) = \rho\big(L_{\text{phys}}(a,\cdot) + f u\big).$$
  Mệnh đề P1 chứng minh rằng các biểu thức này bằng các dạng khai triển mà mã dùng.

### 0.4. Khái niệm cân bằng

- **Độ lệch đơn phương.** Với đội $i$, hồ sơ $a$ và chế độ $x \ne a_i$, ký hiệu $\Delta\beta = \beta(x) - \beta(a_i)$ và $\Delta w = w(x) - w(a_i)$.
- **GNE (cân bằng Nash tổng quát).** Hồ sơ $a \in A(u)$ là GNE của trò chơi đội dưới $\theta$ nếu với mọi $i$ và mọi $x \in M$ sao cho $(x, a_{-i}) \in A(u)$, ta có $J_i(a;\theta) \le J_i(x, a_{-i};\theta)$. Độ lệch chỉ được xét **trong** tập khả thi chung (Facchinei & Kanzow, 2007). Ký hiệu tập GNE là $E(u,\theta)$.
- **NE.** Khi tập hành động là tích Descartes $\prod_i S_i$ (không có ràng buộc chung), cân bằng Nash là trường hợp riêng của định nghĩa trên với $A = \prod_i S_i$.
- **Giá trị Stackelberg bi quan và lạc quan** của Leader tại $(u,\theta)$:
  $$V^{\text{pess}}(u,\theta) = \max_{a \in E(u,\theta)} J_{\text{sys}}(u,a), \qquad V^{\text{opt}}(u,\theta) = \min_{a \in E(u,\theta)} J_{\text{sys}}(u,a).$$
  Đây là khái niệm Stackelberg yếu (bi quan) và mạnh (lạc quan) theo Leitmann (1978) và Loridan & Morgan (1996). Mã chọn `a_pess` và `a_opt` đúng theo hai công thức này (`evaluator_v13.py:157-168`; trong mẫu `solver_2d_chebyshev.py:1160-1199`, `solver_named_quota.py:351`).

---

## 1. Mệnh đề P1 — Tính đẳng biến tịnh tiến và hệ số quy đổi $\gamma$

### 1.1. Giả thiết

- (A1.1) $\alpha \in (0,1)$, $\lambda \ge 0$.
- (A1.2) Biến ngẫu nhiên $L$ có kỳ vọng hữu hạn dưới $P$ (luôn đúng với phân phối hữu hạn điểm).
- (A1.3) $c \in \mathbb{R}$ và $u$ là hằng số tất định (không phụ thuộc $y$).

### 1.2. Phát biểu

**Mệnh đề P1.** Với mọi $c, u, L$ thỏa (A1.1)–(A1.3):
$$\rho_\lambda(c u + L) = (1+\lambda)\, c u + \rho_\lambda(L) = \gamma\, c u + \rho_\lambda(L).$$

**Hệ quả P1.1 (quy đổi chuyển giao tất định).** Nếu chuyển giao $t_i(a;\theta)$ và khoản trọn gói $s_i$ là tất định, thì
$$J_i(a;\theta) = \varphi_i(a) + \gamma\, t_i(a;\theta), \qquad \rho\big(\ell_i + t_i + s_i\big) = J_i(a;\theta) + \gamma\, s_i,$$
$$J_L(a;\theta) = \varphi_L(a) + \gamma\Big(f u - \sum_i t_i(a;\theta)\Big), \qquad J_{\text{sys}}(u,a) = \gamma f u + \rho\big(L_{\text{phys}}(a,\cdot)\big).$$

**Hệ quả P1.2 (khoản trọn gói không đổi cân bằng).** Nếu $s = (s_i)_i$ là vector hằng số không phụ thuộc hành động, việc cộng $s_i$ vào chi phí của mọi đội không làm thay đổi tập GNE, tập NE, tập phản ứng tốt nhất và giá trị hối tiếc của bất kỳ hồ sơ nào.

**Hệ quả P1.3 (lợi ích của độ lệch).** Với giá ẩn danh 2D, khi đội $i$ đổi từ $a_i$ sang $x$:
$$J_i(a;\theta) - J_i(x, a_{-i};\theta) = \big[\varphi_i(a) - \varphi_i(x, a_{-i})\big] - \gamma\,(\tau\,\Delta\beta - \sigma\,\Delta w).$$
Với thuế cá nhân hóa, thay $(\tau,\sigma)$ bằng $(\tau_i, \sigma_i)$.

### 1.3. Chứng minh

*Kỳ vọng.* $\mathbb{E}[cu + L] = cu + \mathbb{E}[L]$ theo tính tuyến tính.

*CVaR.* Đặt $t' = t - cu$ trong công thức Rockafellar–Uryasev:
$$\mathrm{CVaR}_\alpha(cu + L) = \min_{t}\Big\{t + \tfrac{1}{1-\alpha}\mathbb{E}[(L - (t - cu))^+]\Big\} = cu + \min_{t'}\Big\{t' + \tfrac{1}{1-\alpha}\mathbb{E}[(L - t')^+]\Big\} = cu + \mathrm{CVaR}_\alpha(L).$$
Phép đổi biến $t \mapsto t'$ là song ánh trên $\mathbb{R}$, nên giá trị cực tiểu không đổi.

*Tổng hợp.* $\rho_\lambda(cu + L) = cu + \mathbb{E}[L] + \lambda(cu + \mathrm{CVaR}_\alpha(L)) = (1+\lambda)cu + \rho_\lambda(L)$. $\square$

*Hệ quả P1.1* là P1 áp dụng với hằng số $t_i(a;\theta)$, $s_i$, $fu - \sum_i t_i$ hoặc $fu$. *Hệ quả P1.2:* với mọi $x$ và $a_{-i}$, chi phí đội $i$ sau khi cộng $s_i$ là $J_i(x,a_{-i};\theta) + \gamma s_i$. Mọi hiệu chi phí giữa hai hành động của cùng đội $i$ (cùng $a_{-i}$) không đổi. Định nghĩa GNE, NE, phản ứng tốt nhất và hối tiếc chỉ dùng các hiệu này. *Hệ quả P1.3:* với giá ẩn danh, phần phụ thuộc hành động riêng của $t_i$ là $\tau\beta_i - \sigma w_i$. Phần còn lại chỉ phụ thuộc $a_{-i}$, nên bị triệt tiêu trong hiệu. Thuế cá nhân hóa tương tự với $(\tau_i, \sigma_i)$. $\square$

### 1.4. Ánh xạ mã

| Công thức | Vị trí trong `v1_3/src/` |
| --- | --- |
| $J_{\text{sys}}(u,a) = \gamma f u + \mathbb{E}[L_{\text{phys}}] + \lambda\,\mathrm{CVaR}_{0.9}(L_{\text{phys}})$ | `solver_2d_chebyshev.py:22-25` |
| Lợi ích độ lệch, Hệ quả P1.3 (`factor = 1 + lam`) | `solver_2d_chebyshev.py:84`; thuế cá nhân `solver_named_quota.py:84` |
| Chi phí ròng đội $\varphi_i + \gamma t_i$ | `solver_2d_chebyshev.py:766`, `:985` |
| Khoản trọn gói quy đổi $-h_p/\gamma$ | `solver_2d_chebyshev.py:1065`; kiểm OOS `evaluator_v13.py:651`, `:661` |
| Chi phí Leader ròng $\varphi_L + \gamma(fu - \sum t - \sum s)$ | `evaluator_v13.py:661` |
| CVaR rời rạc chính xác | `common_v13.py:94-108` |

### 1.5. Những điều không tuyên bố

- P1 là bổ đề chuẩn (Artzner et al., 1999), **không** phải đóng góp.
- P1 **không** đúng cho chuyển giao phụ thuộc kết quả ngẫu nhiên (thanh toán hậu nghiệm theo $y$). Khi đó $\rho(\ell_i + t_i(y)) \ne \varphi_i + \gamma\,\mathbb{E}[t_i]$ nói chung.
- $\rho_\lambda$ **không** cộng tính giữa các bên khi $\lambda > 0$. Theo tính dưới cộng tính, $\sum_{p \in \mathcal{N}} J_p \ge J_{\text{sys}}$ (xem Nhận xét 4.6). Vì vậy thặng dư hệ thống và tổng thặng dư cá nhân là hai đại lượng khác nhau.

---

## 2. Mệnh đề P2 — Đa cân bằng do trần chung

### 2.1. Ký hiệu riêng

- Cố định $(u, \theta)$. Với đội $i$, hồ sơ đối thủ $a_{-i}$ và mức suất $\omega \in \{0,1,2\}$, định nghĩa **chi phí tốt nhất tại mức $\omega$**:
  $$\psi_i(\omega; a_{-i}) = \min\{ J_i(x, a_{-i};\theta) : x \in M,\ w(x) = \omega \}.$$
  Tập chế độ ở mức $\omega$ là $M^\omega = \{x \in M : w(x) = \omega\}$: $M^0 = \{(0,0)\}$, $M^1 = \{(1,0),(1,1)\}$, $M^2 = \{(2,0),(2,2)\}$.
- Mức $\omega$ là **với tới được** đối với $a_{-i}$ nếu $\omega + \sum_{j \ne i} w(a_j) \le B(u)$.
- **Trò chơi con ưu tiên** $\Gamma^\beta(\mathbf{w})$ với phân bổ cố định $\mathbf{w} = (w_1, \dots, w_K)$: đội $i$ chọn $x_i \in M^{w_i}$ (tức là chỉ chọn $\beta$), chi phí $J_i(x;\theta)$.
- Tập **phân bổ vét trần**:
  $$W^*(B) = \Big\{\mathbf{w} \in \{0,1,2\}^K : \sum_i w_i = \min(B, 2K)\Big\}.$$

### 2.2. Giả thiết

- (A2.1, đơn điệu chặt theo suất — `A-Mono`) Với mọi $i$, mọi $a_{-i}$ sao cho $(\cdot, a_{-i})$ có ít nhất một hồ sơ khả thi, và mọi $\omega \in \{0,1\}$ sao cho $\omega + 1$ với tới được:
  $$\psi_i(\omega + 1; a_{-i}) < \psi_i(\omega; a_{-i}).$$
  Diễn giải: trong miền khả thi, đội luôn ưa thích nghiêm ngặt thêm một suất (với $\beta$ chọn tốt nhất), dưới cơ chế $\theta$ đang xét (đã tính cả chuyển giao).
- (A2.2, tồn tại cân bằng ưu tiên) Với mọi $\mathbf{w} \in W^*(B(u))$, trò chơi con $\Gamma^\beta(\mathbf{w})$ có ít nhất một NE thuần.

(A2.2) không tự động đúng: mỗi đội có tối đa hai lựa chọn $\beta$, và trò chơi $2 \times 2$ có thể không có NE thuần. Một điều kiện đủ: với mỗi đội và mỗi mức $w_i$, dấu của $J_i((w_i, \beta_{\text{cao}}), a_{-i}) - J_i((w_i, 0), a_{-i})$ không phụ thuộc $a_{-i}$ (khi đó mỗi đội có lựa chọn $\beta$ ưu thế).

### 2.3. Phát biểu

**Mệnh đề P2.** Giả sử (A2.1).

(a) *Đặc trưng.* Hồ sơ $a \in A(u)$ là GNE khi và chỉ khi đồng thời:
  1. $\mathbf{w}(a) = (w(a_1), \dots, w(a_K)) \in W^*(B(u))$, và
  2. $(a_1, \dots, a_K)$ là NE thuần của $\Gamma^\beta(\mathbf{w}(a))$.

(b) *Đa cân bằng.* Nếu thêm (A2.2), mọi phân bổ trong $W^*(B(u))$ đều được thực hiện bởi ít nhất một GNE. Số phân bổ là
  $$N(B, K) = \big|W^*(B)\big| = \sum_{j=0}^{\lfloor B/2 \rfloor} \binom{K}{j}\binom{K - j}{B - 2j} \quad (\text{với } B \le 2K),$$
  và $N(B,K) \ge 2$ khi và chỉ khi $0 < B < 2K$.

(c) *Giá trị bi quan.* Dưới (A2.1)–(A2.2):
  $$V^{\text{pess}}(u,\theta) = \max_{\mathbf{w} \in W^*(B(u))}\ \max\big\{J_{\text{sys}}(u,a) : \mathbf{w}(a) = \mathbf{w},\ a \in \mathrm{NE}(\Gamma^\beta(\mathbf{w}))\big\},$$
  tức là giá trị bi quan bằng giá trị của **phân bổ vét trần tệ nhất**. Tương tự, $V^{\text{opt}}$ bằng giá trị của phân bổ vét trần tốt nhất.

### 2.4. Chứng minh

*(a), chiều thuận.* Giả sử $a$ là GNE. Với mọi $i$, ta có $J_i(a) = \psi_i(w_i; a_{-i})$: nếu không, tồn tại $x \in M^{w_i}$ với chi phí nhỏ hơn, và $(x, a_{-i})$ khả thi vì cùng mức suất. Điều này mâu thuẫn với GNE. Vậy điều kiện 2 đúng.

Đặt độ dư $\Sigma = B(u) - \sum_j w_j \ge 0$. Giả sử $\mathbf{w}(a) \notin W^*$. Khi đó $\sum_j w_j < \min(B, 2K)$, nên $\Sigma \ge 1$ và có đội $i$ với $w_i \le 1$. Mức $w_i + 1$ với tới được vì $\Sigma \ge 1$. Theo (A2.1), $\psi_i(w_i + 1; a_{-i}) < \psi_i(w_i; a_{-i}) = J_i(a)$. Đội $i$ có độ lệch khả thi có lợi chặt, mâu thuẫn. Vậy điều kiện 1 đúng.

*(a), chiều nghịch.* Giả sử 1 và 2 đúng. Xét đội $i$ và độ lệch khả thi $x$.
- Nếu $w(x) > w_i$: khi $\sum_j w_j = B$, độ lệch này vi phạm trần, không khả thi. Khi $\sum_j w_j = 2K < B$, mọi $w_i = 2$, không có $w(x) > 2$. Vậy trường hợp này không xảy ra.
- Nếu $w(x) < w_i$: mọi mức $\omega \le w_i$ đều với tới được (giảm suất luôn khả thi). Áp dụng (A2.1) liên tiếp: $\psi_i(w(x)) > \psi_i(w(x)+1) > \dots > \psi_i(w_i)$. Do đó $J_i(x, a_{-i}) \ge \psi_i(w(x)) > \psi_i(w_i) = J_i(a)$. Đẳng thức cuối dùng điều kiện 2: trong $\Gamma^\beta(\mathbf{w})$, $a_i$ là phản ứng tốt nhất trên $M^{w_i}$, và chi phí của $\Gamma^\beta$ trùng $J_i$.
- Nếu $w(x) = w_i$: theo điều kiện 2, $J_i(x, a_{-i}) \ge J_i(a)$.

Vậy $a$ là GNE.

*(b).* Theo (A2.2), mỗi $\mathbf{w} \in W^*$ có một NE thuần $x^{\mathbf{w}}$ của $\Gamma^\beta(\mathbf{w})$. Theo (a), $x^{\mathbf{w}}$ là GNE. Các GNE ứng với các $\mathbf{w}$ khác nhau là khác nhau. Công thức đếm: chọn $j$ đội nhận 2 suất và $B - 2j$ đội (trong $K - j$ đội còn lại) nhận 1 suất.

Về $N \ge 2$: nếu $B = 0$ hoặc $B \ge 2K$ thì $W^*$ chỉ gồm $(0,\dots,0)$ hoặc $(2,\dots,2)$. Nếu $0 < B < 2K$, lấy $\mathbf{w} \in W^*$. Vì $\sum w_j = B < 2K$, có đội $i$ với $w_i < 2$. Vì $B > 0$, có đội với suất dương. Nếu tồn tại đội $j \ne i$ với $w_j > 0$, chuyển một suất từ $j$ sang $i$ cho phân bổ $\mathbf{w}' \ne \mathbf{w}$ vẫn trong $W^*$. Nếu không, mọi đội $j \ne i$ có $w_j = 0$. Do $K \ge 2$ có ít nhất một đội như vậy, và nó có $w_j = 0 < 2$; khi đó chuyển một suất từ $i$ (có $w_i = B > 0$) sang $j$. Cả hai trường hợp cho $N \ge 2$.

*(c).* Theo (a), $E(u,\theta) = \bigcup_{\mathbf{w} \in W^*} \{a : \mathbf{w}(a) = \mathbf{w},\ a \in \mathrm{NE}(\Gamma^\beta(\mathbf{w}))\}$, và mỗi thành phần khác rỗng theo (A2.2). Lấy max (hoặc min) của $J_{\text{sys}}$ trên hợp này cho đẳng thức. $\square$

**Hệ quả P2.1 (đối xứng và giá ẩn danh).** Nếu các đội đối xứng (hoán vị nhãn đội giữ nguyên mọi $\varphi_i$) và chuyển giao ẩn danh, thì $E(u,\theta)$ đóng dưới hoán vị. Khi đó một GNE duy nhất đòi hỏi một phân bổ đối xứng; với $0 < B < 2K$ và $B$ không chia hết cho $K$, không có phân bổ vét trần đối xứng. Vậy dưới (A2.1), giá ẩn danh không thể chọn ra một GNE duy nhất trong trường hợp này. *Chứng minh:* hoán vị biến GNE thành GNE; phân bổ đối xứng có mọi $w_i$ bằng nhau nên $\sum w_i = K w_1$. $\square$

**Hệ quả P2.2 (hạn mức đích danh cộng cấm ưu tiên).** Thay ràng buộc chung bằng hạn mức đích danh $q$ với $\sum_i q_i \le B(u)$, và cấm ưu tiên: đội $i$ chọn trong $M_i^{0}(q_i) = \{x \in M : w(x) \le q_i,\ \beta(x) = 0\}$, không chuyển giao. Giả sử:
- (A2.1$^0$) với mọi $i$, mọi $a_{-i} \in \prod_{j\ne i} M_j^0(q_j)$ và mọi $\omega < q_i$: $\varphi_i((\omega+1, 0), a_{-i}) < \varphi_i((\omega, 0), a_{-i})$.

Khi đó hồ sơ $a^q = ((q_1, 0), \dots, (q_K, 0))$ là NE duy nhất của trò chơi con, và nó ưu thế nghiêm ngặt. *Chứng minh:* tập hành động là tích Descartes, và $\sum_i w(x_i) \le \sum_i q_i \le B(u)$ với mọi hồ sơ trong tích, nên trần chung không bao giờ ràng buộc. Trên $M_i^0(q_i)$, ánh xạ $x \mapsto w(x)$ là đơn ánh, nên (A2.1$^0$) nói rằng $(q_i, 0)$ cho chi phí nhỏ nhất chặt với mọi $a_{-i}$. Hành động ưu thế nghiêm ngặt của mọi đội cho NE duy nhất. $\square$

Hệ quả P2.2 nối P2 với P3: trần chung sinh $N(B,K)$ cân bằng, còn hạn mức đích danh (cộng cấm ưu tiên) chọn đúng một phân bổ mà **không cần** chuyển giao, chừng nào (A2.1$^0$) còn đúng dưới phân phối đang xét.

### 2.4b. Mệnh đề P2b — Tinh lọc variational kiểu Rosen suy biến dưới trần vật lý

Quyết định thiết kế `v1.4`: **không** cài đối chứng GNE variational (chuẩn hóa) kiểu Rosen. P2b giải thích vì sao, và nêu rõ giả thiết mà lập luận dựa vào.

**Bối cảnh.** Trong trò chơi lồi liên tục, Rosen (1965) và Facchinei & Kanzow (2007) chọn trong tập GNE những cân bằng mà mọi người chơi dùng **chung** một nhân tử cho ràng buộc chung. Nhân tử đó đóng vai giá ẩn: nó định giá phần vượt trần, vì điều kiện bậc nhất của mỗi người chơi xét cả các dịch chuyển làm vượt trần. Trong trò chơi hữu hạn ở đây, phiên bản rời rạc tự nhiên là: thay ràng buộc bằng một giá chung $\mu \ge 0$ trên mỗi suất, cộng bù trừ bổ sung.

**Định nghĩa.** Cố định $(u, \theta)$ và một **miền độ lệch** $D_i(a_{-i}) \subseteq M$ cho mỗi đội. Hồ sơ $a \in A(u)$ được **hỗ trợ bởi $\mu \ge 0$ trên miền $D$** nếu:
1. với mọi $i$ và mọi $x \in D_i(a_{-i})$: $J_i(a;\theta) + \gamma\mu\, w(a_i) \le J_i(x, a_{-i};\theta) + \gamma\mu\, w(x)$, và
2. (bù trừ bổ sung) $\mu\,\big(B(u) - \sum_i w(a_i)\big) = 0$.

Ký hiệu $R_D(u,\theta)$ là tập hồ sơ được hỗ trợ bởi **một** $\mu \ge 0$ nào đó trên miền $D$. Hệ số $\gamma$ chỉ là quy đổi theo P1 (giá suất là khoản tất định) và không ảnh hưởng kết luận.

**Giả thiết (A2b.1, trần vật lý).** Hồ sơ vượt trần là bất khả thi về vật lý: tại mức mở rộng $u$, kho suất chung không có đủ suất để thực hiện hồ sơ $a \notin A(u)$. Vì vậy chi phí $J_i$ của hồ sơ vượt trần không được định nghĩa trong mô hình và **không bao giờ được đánh giá**. Miền độ lệch duy nhất có nghĩa là miền khả thi: $D_i^{\text{feas}}(a_{-i}) = \{x \in M : (x, a_{-i}) \in A(u)\}$.

**Mệnh đề P2b.** Dưới (A2b.1), với mọi $(u, \theta)$:
1. Mọi GNE được hỗ trợ bởi $\mu = 0$ trên $D^{\text{feas}}$.
2. $R_{D^{\text{feas}}}(u,\theta) = E(u,\theta)$. Tức là tinh lọc variational rời rạc chọn lại **đúng** toàn bộ tập GNE. Nó không loại cân bằng nào, nên không giảm được đa cân bằng của P2 và không đổi $V^{\text{pess}}$, $V^{\text{opt}}$.

*Chứng minh.* (1) Với $\mu = 0$, điều kiện 2 hiển nhiên, và điều kiện 1 trên $D^{\text{feas}}$ trùng từng chữ với định nghĩa GNE (Mục 0.4). Vậy $E \subseteq R_{D^{\text{feas}}}$.

(2) Cần chứng minh $R_{D^{\text{feas}}} \subseteq E$. Lấy $a$ được hỗ trợ bởi $\mu$. Nếu $\mu = 0$, $a$ là GNE theo (1). Nếu $\mu > 0$, bù trừ bổ sung buộc $\sum_i w(a_i) = B(u)$. Khi đó mọi độ lệch khả thi $x \in D_i^{\text{feas}}(a_{-i})$ có $w(x) \le w(a_i)$, vì tăng suất sẽ vượt trần. Từ điều kiện 1:
$$J_i(a;\theta) \le J_i(x, a_{-i};\theta) + \gamma\mu\,\big(w(x) - w(a_i)\big) \le J_i(x, a_{-i};\theta).$$
Bất đẳng thức cuối dùng $\mu > 0$, $\gamma > 0$ và $w(x) - w(a_i) \le 0$. Vậy $a$ là GNE. $\square$

**Nhận xét P2b.1 (vì sao suy biến).** Giá chung chỉ có sức chọn lọc khi nó phải ngăn những độ lệch **vượt trần** mà người chơi muốn làm. Dưới (A2b.1), các độ lệch đó bị loại về vật lý trước khi giá có tác dụng. Giá $\mu > 0$ chỉ còn làm độ lệch **giảm** suất hấp dẫn hơn, nên chỉ có thể thu hẹp tập hỗ trợ trong $E$, không mở rộng hay chọn ra một phần tử ưu tiên. Hợp theo mọi $\mu$ vì vậy là chính $E$.

**Nhận xét P2b.2 (giả thiết so với mã).** Trong `v1.3`, các thống kê `profile_stats[a]` chỉ phụ thuộc hồ sơ $a$, không phụ thuộc $u$, và `jt_phys` được tính trên toàn bộ $A(1)$ (`solver_2d_chebyshev.py:28-35`). Do đó tại $u = 0$, mã **có** con số cho các hồ sơ trong $A(1) \setminus A(0)$, nhưng trò chơi $u = 0$ không bao giờ dùng chúng: độ lệch bị giới hạn trong `feas_sets[0]` (`solver_2d_chebyshev.py:79-81`). Tại $u = 1$, hồ sơ vượt $B(1)$ không được tính. (A2b.1) là lựa chọn mô hình khớp với cách mã dùng các con số này. Nếu một thí nghiệm khác coi chi phí vượt trần là có nghĩa (ví dụ "vượt trần bằng làm thêm giờ có phạt"), thì miền độ lệch rộng hơn $D^{\text{feas}}$, tinh lọc không còn suy biến, và đó là **mô hình bài toán khác**. Theo `AGENTS.md`, nó phải được báo cáo như thí nghiệm riêng.

**Không tuyên bố.** P2b **không** nói rằng GNE variational của Rosen vô nghĩa nói chung, và **không** nói rằng mọi cách chọn cân bằng đều suy biến. Nó chỉ nói rằng phiên bản rời rạc với giá chung trên suất, dưới trần vật lý (A2b.1), chọn lại đúng tập GNE.

**Bổ sung thực nghiệm phản thực tế ngoài mô hình (`v1_4_audit`, trên không gian đầy đủ $M^K = 125$, `12` dự án đại diện `6 Set1 + 6 Set5`, `96` nhánh; `audit_06_p2b_rosen_softcap_counterfactual.csv`):** Khi nới trần vật lý để cho phép độ lệch vượt trần, (i) tinh lọc biến phân rời rạc kiểu Rosen $R_M(u, 0)$ (triển khai giá ẩn chung $\sigma = -\mu^*$) giảm số cân bằng trong mẫu xuống `1.25–1.79` nhưng sụp đổ ngoài mẫu, tệ hơn `NamedModeCap` từ **`+5.67` đến `+54.01` NCU** (`112.00 vs 75.61` Tight `λ=0`; `160.74 vs 106.73` Tight `λ=1/4`; `24.36 vs 16.60` Calibrated `λ=0`; `31.65 vs 25.99` Calibrated `λ=1/4`); (ii) trò chơi trần mềm phạt tuyến tính vượt trần ($\pi_{\text{over}} = 15$ NCU/suất) cũng thua `NamedModeCap` trên cả `4/4` ô từ **`+4.10` đến `+5.92` NCU** (sinh `2.54–2.63` cân bằng OOS ở Calibrated). Như vậy cả dưới trần vật lý (`P2b`) lẫn khi nới sang giá ẩn Rosen / trần mềm có phạt, định giá ẩn danh đều không cứu được hiệu năng ngoài mẫu trước hạn ngạch đích danh.

### 2.5. Ánh xạ mã

| Thành phần | Vị trí trong `v1_3/src/` |
| --- | --- |
| Tập khả thi $A(u)$, $B(u) = $ `cap_base + cap_add * u` | `mslib_clean_adapter.py:598-613` |
| Độ lệch chỉ xét trong tập khả thi chung (ngữ nghĩa GNE) | `solver_2d_chebyshev.py:79-81` (`if b not in feas_set: continue`) |
| Tập GNE chính xác $E(u,\tau,\sigma)$ | `solver_2d_chebyshev.py:99-101` |
| Chọn bi quan / lạc quan | `solver_2d_chebyshev.py:603`, `:1160-1199`; `evaluator_v13.py:157-168` |
| Chẩn đoán vét trần `hits_full_cap` | `solver_2d_chebyshev.py:1252`; `solver_named_quota.py:282`, `:372`, `:514` |
| Trò chơi con hạn mức + cấm ưu tiên (Hệ quả P2.2) | `solver_named_quota.py:292-379`; OOS `evaluator_v13.py:89-101` |

### 2.6. Những điều không tuyên bố

- **Không** tuyên bố (A2.1) đúng trên dữ liệu `MSLIB`/`TAWOS`. Tỷ lệ trạng thái thỏa (A2.1) là đại lượng thực nghiệm cần đo trên `jt_phys` (Mục 6). P2 chỉ giải thích được hiện tượng đa cân bằng (`X-M1`) ở những trạng thái thỏa (A2.1).
- **Không** tuyên bố giá ẩn danh luôn đa cân bằng. Leader có thể chọn $\theta$ làm (A2.1) sai, ví dụ đánh thuế suất ($\sigma < 0$ đủ lớn). Khi đó P2 không áp dụng. Hệ quả P2.1 chỉ đúng cho đội đối xứng; các đội `MSLIB` không đối xứng.
- **Không** tuyên bố P2 là "prices vs quantities" theo nghĩa Weitzman (1974). Weitzman so sánh theo độ dốc chi phí/lợi ích dưới bất định; lập luận ở đây dựa trên đa cân bằng do ràng buộc chung. Rosen (1965) chọn một cân bằng chuẩn hóa (variational) trong lớp trò chơi lồi liên tục; mô hình ở đây rời rạc, nên kết quả của Rosen không áp dụng trực tiếp. Phiên bản rời rạc của tinh lọc này suy biến dưới trần vật lý (P2b).

---

## 3. Mệnh đề P3 — Tách ràng buộc và triển khai bằng ưu thế nghiêm ngặt

### 3.1. Ký hiệu riêng

- Hồ sơ mục tiêu $a^* \in A(u^*)$. Hạn mức đích danh $q_i = w(a_i^*)$, nên $\sum_i q_i \le B(u^*)$.
- Tập hành động hợp đồng của đội $i$: $M_i(q_i) = \{x \in M : w(x) \le q_i\}$ (`solver_named_quota.py:411-415`). Với `CLEAN_5_MODES`: $M_i(0) = \{(0,0)\}$, $M_i(1) = \{(0,0),(1,0),(1,1)\}$, $M_i(2) = M$.
- **Trò chơi con hợp đồng** $\Gamma^q(\boldsymbol\tau, \boldsymbol\sigma)$: đội $i$ chọn $x_i \in M_i(q_i)$, chi phí $J_i(x; \boldsymbol\tau,\boldsymbol\sigma) = \varphi_i(x) + \gamma\, t_i(x)$ với $t_i$ là thuế cá nhân hóa (Mục 0.3).
- Với đội $i$ và độ lệch $x \in M_i(q_i) \setminus \{a_i^*\}$: $d_x = (\Delta\beta, \Delta w) = (\beta(x) - \beta(a_i^*),\ w(x) - w(a_i^*))$, chuẩn $\|d_x\| = \sqrt{\Delta\beta^2 + \Delta w^2}$. Vì $M$ đơn ánh trên $(w,\beta)$, $d_x \ne 0$ và $\|d_x\| \ge 1$.
- **Ngưỡng ưu thế xấu nhất:**
  $$r_i(x) = \frac{1}{\gamma}\max_{a_{-i} \in \prod_{j \ne i} M_j(q_j)} \big[\varphi_i(a_i^*, a_{-i}) - \varphi_i(x, a_{-i})\big].$$
- **Nửa mặt phẳng với biên đệm $m \ge 0$:**
  $$H_i(x; m) = \big\{(\tau_i, \sigma_i) \in \mathbb{R}^2 : \Delta\beta\,\tau_i - \Delta w\,\sigma_i \ge r_i(x) + m\,\|d_x\|\big\}.$$
- **Đa diện LP của đội $i$:** $\mathcal{T}_i(m) = \bigcap_{x \in M_i(q_i)\setminus\{a_i^*\}} H_i(x; m)$. Biến thể `NonNegTau`: $\mathcal{T}_i^+(m) = \mathcal{T}_i(m) \cap \{\tau_i \ge 0\}$. Khi $M_i(q_i) = \{a_i^*\}$, quy ước $\mathcal{T}_i(m) = \mathbb{R}^2$.

### 3.2. Giả thiết

- (A3.1) $\varphi_i$ xác định trên mọi hồ sơ của $\prod_i M_i(q_i)$ (đúng vì các hồ sơ này thuộc $A(u^*) \subseteq A(1)$, nơi mã tính `jt_phys`).
- (A3.2) Chuyển giao là thuế cá nhân hóa tất định, cân bằng ngân sách (Mục 0.3). Không có khoản trọn gói trong trò chơi con, hoặc khoản trọn gói không phụ thuộc hành động (khi đó áp dụng Hệ quả P1.2).

### 3.3. Phát biểu

**Bổ đề P3.0 (tách ràng buộc).** Mọi hồ sơ $x \in \prod_i M_i(q_i)$ thỏa trần chung $\sum_i w(x_i) \le B(u^*)$. Do đó trong trò chơi con hợp đồng, khái niệm GNE trùng khái niệm NE trên tập tích $\prod_i M_i(q_i)$.

**Mệnh đề P3 (triển khai bằng ưu thế nghiêm ngặt).** Giả sử (A3.1)–(A3.2), $m > 0$, và với mọi đội $i$, $(\tau_i, \sigma_i) \in \mathcal{T}_i(m)$. Khi đó:
1. Với mọi $i$, mọi $a_{-i} \in \prod_{j\ne i} M_j(q_j)$ và mọi $x \in M_i(q_i)\setminus\{a_i^*\}$:
   $$J_i(x, a_{-i}) - J_i(a_i^*, a_{-i}) \ge \gamma\, m\, \|d_x\| \ge \gamma m > 0.$$
   Tức là $a_i^*$ là chiến lược ưu thế nghiêm ngặt.
2. $a^*$ là NE duy nhất của $\Gamma^q(\boldsymbol\tau, \boldsymbol\sigma)$.
3. *(Ổn định dưới nhiễu.)* Thay $\varphi_i$ bằng $\tilde\varphi_i$ bất kỳ (ví dụ rủi ro ngoài mẫu) với $\max_{x \in \prod_j M_j(q_j)} |\tilde\varphi_i(x) - \varphi_i(x)| \le \varepsilon_i$. Nếu $2\varepsilon_i < \gamma m$ với mọi $i$, thì $a^*$ vẫn là NE duy nhất, ưu thế nghiêm ngặt, dưới $\tilde\varphi$.

**Mệnh đề P3-b (điều kiện cho $\tau_i \ge 0$).** Viết các ràng buộc của $\mathcal{T}_i(m)$ là $\Delta\beta_x\,\tau + e_x\,\sigma \ge c_x$ với $e_x = -\Delta w_x$ và $c_x = r_i(x) + m\|d_x\|$.
1. *(Đặc trưng Farkas.)* $\mathcal{T}_i^+(m) \ne \emptyset$ khi và chỉ khi **không** tồn tại $y \ge 0$ (chỉ số theo $x$) với
   $$\sum_x y_x e_x = 0, \qquad \sum_x y_x \Delta\beta_x \le 0, \qquad \sum_x y_x c_x > 0.$$
2. *(Điều kiện cần đơn giản.)* Nếu tồn tại $x \in M_i(q_i)$ với $w(x) = w(a_i^*)$ và $\beta(x) < \beta(a_i^*)$, thì $\mathcal{T}_i^+(m) \ne \emptyset$ kéo theo
   $$\min_{a_{-i}}\big[\varphi_i(x, a_{-i}) - \varphi_i(a_i^*, a_{-i})\big] \ge \gamma\, m\, \big(\beta(a_i^*) - \beta(x)\big).$$
   Nghĩa là đội phải **tự** ưa thích mức ưu tiên $\beta(a_i^*)$ hơn mức thấp hơn cùng số suất, với biên đệm, trước mọi đối thủ. Với `CLEAN_5_MODES`, điều kiện này áp dụng khi $a_i^* = (1,1)$ (so với $(1,0)$) và khi $a_i^* = (2,2)$ (so với $(2,0)$).
3. *(Trường hợp không mất tổng quát.)* Nếu $\beta(a_i^*) = 0$, thì $\mathcal{T}_i^+(m) \ne \emptyset \iff \mathcal{T}_i(m) \ne \emptyset$.

### 3.4. Chứng minh

*Bổ đề P3.0.* $\sum_i w(x_i) \le \sum_i q_i = \sum_i w(a_i^*) \le B(u^*)$. Vậy mọi độ lệch đơn phương trong tích đều khả thi chung, và định nghĩa GNE (Mục 0.4) trở thành định nghĩa NE trên tích. $\square$

*P3.1.* Theo Hệ quả P1.3 (dạng cá nhân hóa):
$$J_i(x, a_{-i}) - J_i(a_i^*, a_{-i}) = \big[\varphi_i(x, a_{-i}) - \varphi_i(a_i^*, a_{-i})\big] + \gamma\big(\tau_i\,\Delta\beta - \sigma_i\,\Delta w\big).$$
Theo định nghĩa $r_i(x)$, số hạng đầu $\ge -\gamma\, r_i(x)$. Vì $(\tau_i, \sigma_i) \in H_i(x;m)$, số hạng sau $\ge \gamma(r_i(x) + m\|d_x\|)$. Cộng lại được $\ge \gamma m \|d_x\| \ge \gamma m$. Lưu ý điều kiện của đội $i$ chỉ phụ thuộc $(\tau_i, \sigma_i)$: phần của $t_i$ chứa $(\tau_j, \sigma_j)_{j\ne i}$ chỉ phụ thuộc $a_{-i}$ và bị triệt tiêu. Vì vậy $K$ bài LP tách rời nhau.

*P3.2.* $a^*$ là NE vì mỗi $a_i^*$ là phản ứng tốt nhất chặt với mọi $a_{-i}$. Giả sử $\hat a \ne a^*$ là NE. Có đội $i$ với $\hat a_i \ne a_i^*$. Theo P3.1, $J_i(a_i^*, \hat a_{-i}) < J_i(\hat a)$, nên đội $i$ có độ lệch có lợi chặt, mâu thuẫn.

*P3.3.* Với $\tilde\varphi$, hiệu chi phí của độ lệch thay đổi tối đa $2\varepsilon_i$ (mỗi số hạng $\varphi_i$ lệch tối đa $\varepsilon_i$). Vậy hiệu mới $\ge \gamma m\|d_x\| - 2\varepsilon_i \ge \gamma m - 2\varepsilon_i > 0$. Áp dụng lại P3.2. $\square$

*P3-b.1.* Viết hệ dưới dạng $A z \ge b$ với $z = (\tau, \sigma)$ tự do, các dòng $(\Delta\beta_x, e_x)$ vế phải $c_x$, cộng thêm dòng $(1, 0)$ vế phải $0$ (ràng buộc $\tau \ge 0$). Theo bổ đề Farkas (dạng Gale), hệ vô nghiệm khi và chỉ khi tồn tại $(y, y_0) \ge 0$ với $y^\top A + y_0 (1,0) = 0$ và $y^\top c > 0$. Thành phần thứ hai cho $\sum_x y_x e_x = 0$. Thành phần thứ nhất cho $\sum_x y_x \Delta\beta_x = -y_0 \le 0$. Đây đúng là điều kiện nêu.

*P3-b.2.* Với $x$ cùng suất và $\beta$ thấp hơn: $\Delta w = 0$, $\Delta\beta = -(\beta(a_i^*) - \beta(x)) < 0$, $\|d_x\| = |\Delta\beta|$. Ràng buộc trở thành $-|\Delta\beta|\,\tau \ge r_i(x) + m|\Delta\beta|$. Với $\tau \ge 0$, vế trái $\le 0$, nên cần $r_i(x) + m|\Delta\beta| \le 0$. Thay định nghĩa $r_i(x)$ và nhân với $-\gamma$ được bất đẳng thức nêu. (Đây cũng là trường hợp riêng của P3-b.1 với $y$ đặt toàn bộ trọng số lên $x$.)

*P3-b.3.* Nếu $\beta(a_i^*) = 0$ thì $\Delta\beta_x = \beta(x) \ge 0$ với mọi $x$. Lấy $(\tau, \sigma) \in \mathcal{T}_i(m)$ với $\tau < 0$. Đặt $\tau' = 0$: $\Delta\beta_x\,\tau' = 0 \ge \Delta\beta_x\,\tau$, nên mọi vế trái không giảm và $(0, \sigma) \in \mathcal{T}_i^+(m)$. Chiều ngược lại hiển nhiên. $\square$

### 3.5. Ánh xạ mã

| Thành phần | Vị trí trong `v1_3/src/solver_named_quota.py` |
| --- | --- |
| $q = w(a^*)$, $M_i(q_i)$ | `:411-415` |
| $r_i(x)$: max theo mọi hồ sơ đối thủ, chia $\gamma$ | `:117-131` |
| Ràng buộc $\Delta\beta\,\tau - \Delta w\,\sigma \ge r + m\lVert d \rVert$ | `:136-145` (`req = rf + margin_try * norm`) |
| LP cực tiểu $\lvert \tau_i \rvert + \lvert \sigma_i \rvert$ | `:150-163` |
| Biên đệm lùi dần $m \in (0.75, 0.25, 0.05, 10^{-3})$ | `:133` |
| `NonNegTau`: $\tau_i \ge 0$ qua cận `tn = 0` | `:150-155` |
| Làm tròn hữu tỷ `limit_denominator(10000)` và kiểm chặt chính xác | `:166-182` |
| Trường hợp $\lvert M_i(q_i) \rvert \le 1$: $\tau_i = \sigma_i = 0$ | `:107-108` |
| Kiểm NE duy nhất bằng liệt kê (`eq_profiles != [a_cand]`) | `:439-449` |
| Ứng viên $a^*$ duyệt theo $J_{\text{sys}}$ tăng dần, lấy ứng viên đầu tiên qua kiểm | `:410`; thứ tự `:595` |
| OOS: tập cân bằng tính lại trên `jt_oos` trong trò chơi con hợp đồng | `evaluator_v13.py:131`, `:157` |

**Khớp và lệch giữa P3 và mã.**
- Mã giải LP bằng số thực dấu phẩy động với biên $m$, rồi làm tròn về phân số và chỉ kiểm bất đẳng thức **chặt** $\Delta\beta\,\tau - \Delta w\,\sigma > r_i(x)$ (`:175`). Biên thực sau làm tròn được báo cáo là `min_exact_margin` $= \min_x (\text{lhs} - r_i(x))/\|d_x\|$ (`:178-179`). P3.1 và P3.3 phải dùng biên thực này, ký hiệu $m_i^{\text{real}}$, chứ **không** dùng giá trị `margin_try` danh nghĩa. Với $m_i^{\text{real}} > 0$, P3 áp dụng nguyên vẹn (thay $m$ bằng $\min_i m_i^{\text{real}}$, hoặc dùng $m_i^{\text{real}}$ riêng từng đội trong P3.3).
- Phép kiểm liệt kê ở `:439-449` là thừa về logic khi P3 đúng, nhưng là phép kiểm độc lập có ích.
- Nếu đa diện chặt $\{\text{lhs} > r\}$ khác rỗng nhưng chỉ chứa điểm có biên nhỏ hơn $10^{-3}$, mã bỏ ứng viên. Vì vậy "mã không tìm thấy" **không** có nghĩa là "không triển khai được bằng ưu thế".

### 3.6. Những điều không tuyên bố

- P3 là một **điều kiện đủ kiểm tra được** để triển khai $a^*$. Nó **không** chứng minh $a^*$ là tối ưu trong mọi cơ chế, và **không** chứng minh $a^*$ tối ưu toàn cục cho Leader. Mã chọn ứng viên tốt nhất theo $J_{\text{sys}}$ trong mẫu **trong số những ứng viên vượt qua kiểm này**.
- Ưu thế nghiêm ngặt mạnh hơn mức cần cho NE duy nhất. LP rỗng **không** có nghĩa $a^*$ không thể là NE duy nhất dưới các thuế khác, chuyển giao phi tuyến, hoặc lớp cơ chế rộng hơn.
- Trò chơi con là **NE, không phải GNE**: hạn mức đích danh đã loại ràng buộc chung (Bổ đề P3.0). Đây chính là cơ chế "tách ràng buộc"; P3 không nói gì về trò chơi có ràng buộc chung.
- **Ghi chú đối chiếu mã nguồn (`V14-M3`):** Về mặt toán học (Bổ đề P3.0), trò chơi con hợp đồng dưới `NamedQuota_*` và `NamedModeCap` là trò chơi **NE (`B1`)** trên tích Descartes $\prod_i M_i(q_i)$. Trong mã nguồn đã niêm phong `v1_4/src/eacgr_live_gate.py:335-417, 581`, trường chuỗi kế thừa `"family": "Stackelberg-GNE"` và bước đánh giá `follower_subgame_given_uL` với nhãn `"GNE"` vẫn được giữ nguyên (do không chỉnh sửa mã nguồn để bảo toàn `Zero-Mutation`); điều này **không làm thay đổi tập `23` cơ chế hợp lệ của hiến chương đơn điệu `C3m`** vì `C3m` bật đồng thời cả `NE` lẫn `GNE`.
- Tính duy nhất **ngoài mẫu** chỉ được bảo đảm dưới điều kiện nhiễu của P3.3 ($2\varepsilon_i < \gamma\, m_i^{\text{real}}$). Khi dịch phân phối lớn hơn, tập cân bằng OOS có thể rỗng hoặc nhiều phần tử. Điều này khớp với tỷ lệ nhánh rỗng dương của `NQ+PersTax` ghi trong review (`X-S3`), nhưng việc khớp định lượng chưa được kiểm.
- P3-b.2 chỉ là điều kiện **cần**. P3-b.1 là điều kiện cần và đủ cho đa diện có biên $m$ cố định, không phải cho tập triển khai được nói chung.

---

## 4. Mệnh đề P4 — Tính hợp lý cá nhân bền vững của khoản trọn gói tĩnh

### 4.1. Ký hiệu riêng

- Cố định mức mở rộng $u$, cơ chế $\theta$ (gồm chuyển giao $t$) và một **quy tắc chọn cân bằng triển khai** $\bar a(P)$: với phân phối $P$, $\bar a(P)$ là hồ sơ thực sự được chơi (trong mã: `a_pess` trên tập cân bằng OOS, hoặc phương án dự phòng min-eps khi tập rỗng). Trong mẫu, $\bar a(P_{\text{train}}) = a^*$.
- **Tập mơ hồ** $\mathfrak{P}$: tập (hữu hạn hoặc vô hạn) các phân phối OOS có thể xảy ra. Giả sử $P_{\text{train}} \in \mathfrak{P}$ khi cần (Hệ quả P4.1).
- Chi phí của bên $p \in \mathcal{N}$ dưới $P$ trước khoản trọn gói (dạng P1):
  $$C_i(P) = \varphi_i^P(\bar a(P)) + \gamma\, t_i(\bar a(P)), \qquad C_L(P) = \varphi_L^P(\bar a(P)) + \gamma\Big(f u - \sum_i t_i(\bar a(P))\Big).$$
- Chi phí của bên $p$ dưới **phương án tham chiếu** (status quo dùng cho IR; trong mã là `ref_jt`, `ref_leader_rho`): $C_p^{\text{ref}}(P)$.
- **Thặng dư cá nhân:** $\Delta_p(P) = C_p^{\text{ref}}(P) - C_p(P)$. Thặng dư dương nghĩa là bên $p$ được lợi so với tham chiếu.
- **Khoản trọn gói tĩnh** $s = (s_p)_{p \in \mathcal{N}} \in \mathbb{R}^n$: số tiền tất định bên $p$ **trả** (dấu như `lump_sum_offsets`), không phụ thuộc hành động và không phụ thuộc $P$. Theo P1, chi phí sau khoản trọn gói là $C_p(P) + \gamma s_p$.
- **Cân bằng ngân sách đóng (BB):** $\sum_{p\in\mathcal{N}} s_p = 0$.
  **Cân bằng ngân sách yếu (WBB, không bơm tiền từ ngoài):** $\sum_{p} s_p \ge 0$. Viết theo dấu khoản hoàn $r_p = -s_p$ thì đây là $\sum_p r_p \le 0$.
- **IR bền vững:** $\Delta_p(P) - \gamma s_p \ge 0$ với mọi $p \in \mathcal{N}$ và mọi $P \in \mathfrak{P}$.
- **Thặng dư xấu nhất của từng bên:** $\underline{m}_p = \inf_{P \in \mathfrak{P}} \Delta_p(P)$.

Lưu ý về tên gọi trong mã: `compute_wbb_ir_rebate` (`budget_balance_mode = "weak_bb"`) thực hiện BB **đóng** trên $\mathcal{N}$ ($\sum_i s_i + s_L = 0$). `compute_conditional_ir_rebate` (`"strict_bb"`) cân bằng giữa các đội khi đủ thặng dư đội, và nếu không đủ thì Leader bù phần thiếu; đó là BB đóng trên $\mathcal{N}$ với thêm ràng buộc $s_L \ge 0$ (Leader chỉ trả, không nhận). Tài liệu này dùng tên BB/WBB theo nghĩa kinh tế ở trên, và gọi hai quy tắc của mã là `code-WBB` và `code-StrictBB`.

### 4.2. Giả thiết

- (A4.1) $s$ không phụ thuộc hành động và không phụ thuộc kịch bản hay phân phối.
- (A4.2) $\underline m_p > -\infty$ với mọi $p$ (luôn đúng khi $\mathfrak{P}$ hữu hạn).
- (A4.3) Quy tắc chọn $\bar a(\cdot)$ cố định, không phụ thuộc $s$.

### 4.3. Phát biểu

**Mệnh đề P4.** Dưới (A4.1)–(A4.3), ba khẳng định sau tương đương:
1. Tồn tại $s$ thỏa BB đóng và IR bền vững trên $\mathfrak{P}$.
2. Tồn tại $s$ thỏa WBB và IR bền vững trên $\mathfrak{P}$.
3. $\displaystyle \sum_{p \in \mathcal{N}} \underline m_p = \sum_{p\in\mathcal{N}} \inf_{P\in\mathfrak{P}} \Delta_p(P) \ge 0.$

Khi điều kiện 3 đúng, một nghiệm BB là $s_p^{\text{rob}} = \frac{1}{\gamma}\big(\underline m_p - \frac{1}{n}\sum_{p'} \underline m_{p'}\big)$.

**Mệnh đề P4-b (biến thể `code-StrictBB`).** Thêm ràng buộc $s_L \ge 0$ vào BB đóng. Tồn tại $s$ thỏa và IR bền vững khi và chỉ khi $\sum_{p\in\mathcal{N}} \underline m_p \ge 0$ **và** $\underline m_L \ge 0$. Nếu thêm $s_L = 0$ (BB thuần giữa các đội), điều kiện là $\sum_{i\in\mathcal{K}} \underline m_i \ge 0$ và $\underline m_L \ge 0$.

**Hệ quả P4.1 ($S_{\text{ind}}(P_{\text{train}}) \ge 0$ không đủ).** Đặt $S_{\text{ind}}(P) = \sum_p \Delta_p(P)$. Với $P_{\text{train}} \in \mathfrak{P}$, ta có $\sum_p \underline m_p \le \inf_{P} S_{\text{ind}}(P) \le S_{\text{ind}}(P_{\text{train}})$. Vậy $S_{\text{ind}}(P_{\text{train}}) \ge 0$ là điều kiện **cần** cho IR bền vững, nhưng **không đủ**. Thậm chí $\inf_P S_{\text{ind}}(P) \ge 0$ cũng không đủ.

*Phản ví dụ.* $\mathcal{N} = \{1, 2\}$, $\mathfrak{P} = \{P_{\text{train}}, P'\}$, $\Delta(P_{\text{train}}) = (2, -1)$, $\Delta(P') = (-1, 2)$. Khi đó $S_{\text{ind}}(P_{\text{train}}) = S_{\text{ind}}(P') = 1 > 0$, nhưng $\underline m = (-1, -1)$ và $\sum \underline m = -2 < 0$. Không có khoản trọn gói tĩnh nào bảo đảm IR cho cả hai phân phối. Khoản chuyển giao **phụ thuộc phân phối** (hậu nghiệm) thì có, vì điều kiện cho từng $P$ riêng là $S_{\text{ind}}(P) \ge 0$.

**Hệ quả P4.2 (quy tắc của mã không có biên an toàn).** Quy tắc `code-WBB` (`solver_2d_chebyshev.py:1061-1080`), tính trên $P_{\text{train}}$ với $h_p = \max(0, -\Delta_p(P_{\text{train}}))$, $g_p = \max(0, \Delta_p(P_{\text{train}}))$, $H = \sum_p h_p$, $G = \sum_p g_p$, đặt
$$s_p^{\text{code}} = \begin{cases} -h_p/\gamma & h_p > 0,\\ g_p H / (G\gamma) & g_p > 0,\\ 0 & \text{khác.}\end{cases}$$
Khi $S_{\text{ind}}(P_{\text{train}}) = G - H \ge 0$:
1. $\sum_p s_p^{\text{code}} = 0$, và trong mẫu: bên bị thiệt có thặng dư sau khoản trọn gói **đúng bằng 0**; bên được lợi giữ $g_p(1 - H/G) \ge 0$.
2. Dưới $P \in \mathfrak{P}$, IR của bên bị thiệt $p$ đúng khi và chỉ khi $\Delta_p(P) \ge \Delta_p(P_{\text{train}})$. Mọi dịch chuyển bất lợi dù nhỏ của bên bị thiệt đều phá IR.
3. Quy tắc của mã IR bền vững trên $\mathfrak{P}$ khi và chỉ khi $\underline m_p \ge \gamma s_p^{\text{code}}$ với mọi $p$. Điều kiện này có thể sai ngay cả khi điều kiện 3 của P4 đúng: tồn tại nghiệm bền vững ($s^{\text{rob}}$), nhưng mã không chọn nó.

**Hệ quả P4.3 (hai kênh backfire).** Phân tách độ lệch thặng dư OOS so với trong mẫu:
$$\Delta_p(P) - \Delta_p(P_{\text{train}}) = \underbrace{\big[\Delta_p(a^*; P) - \Delta_p(a^*; P_{\text{train}})\big]}_{\text{(I) kênh dịch phân phối}} + \underbrace{\big[\Delta_p(\bar a(P); P) - \Delta_p(a^*; P)\big]}_{\text{(II) kênh dịch cân bằng}},$$
với $\Delta_p(a; P)$ là thặng dư khi hồ sơ $a$ được chơi dưới $P$ (tham chiếu cũng tính dưới $P$). Kênh (I) bằng 0 khi phân phối không đổi. Kênh (II) bằng 0 khi $\bar a(P) = a^*$. Theo Hệ quả P1.2, khoản trọn gói **không** tác động lên $\bar a(P)$, nên không có thiết kế $s$ tĩnh nào loại được kênh (II); kênh này chỉ đi vào điều kiện qua $\underline m_p$.

### 4.4. Chứng minh

*Bước 0 (rút gọn).* Với mỗi $p$: [$\Delta_p(P) - \gamma s_p \ge 0$ với mọi $P \in \mathfrak{P}$] $\iff$ $\gamma s_p \le \underline m_p$. Chiều $\Leftarrow$: $\Delta_p(P) \ge \underline m_p \ge \gamma s_p$. Chiều $\Rightarrow$: $\gamma s_p$ là cận dưới của $\{\Delta_p(P)\}$, nên không vượt infimum. Theo (A4.1) và Hệ quả P1.2, việc thêm $s$ không đổi $\bar a(P)$ nên $\Delta_p(P)$ không phụ thuộc $s$ (dùng A4.3).

*$1 \Rightarrow 2$.* BB đóng là trường hợp riêng của WBB.

*$2 \Rightarrow 3$.* Cộng các bất đẳng thức của Bước 0: $\sum_p \underline m_p \ge \gamma\sum_p s_p \ge 0$, vì $\gamma > 0$ và WBB.

*$3 \Rightarrow 1$ (dựng trực tiếp).* Đặt $S = \sum_p \underline m_p \ge 0$ và $s^{\text{rob}}$ như trên. Khi đó $\sum_p s_p^{\text{rob}} = (S - S)/\gamma = 0$, và $\gamma s_p^{\text{rob}} = \underline m_p - S/n \le \underline m_p$. Theo Bước 0, IR bền vững đúng. $\square$

*Chứng minh thay thế bằng đối ngẫu LP (Farkas).* Bài toán WBB là: tìm $s \in \mathbb{R}^n$ với $\gamma I s \le \underline m$ và $-\mathbf{1}^\top s \le 0$. Theo định lý lựa chọn của Gale, hệ $Ax \le b$ vô nghiệm khi và chỉ khi tồn tại $y \ge 0$ với $y^\top A = 0$ và $y^\top b < 0$. Ở đây $y = (y_1,\dots,y_n, y_0) \ge 0$ với $\gamma y_p - y_0 = 0$ cho mọi $p$ và $\sum_p y_p \underline m_p < 0$. Từ đó $y_p = y_0/\gamma$ với mọi $p$; nếu $y_0 = 0$ thì $y = 0$, mâu thuẫn với bất đẳng thức chặt. Vậy $y_0 > 0$ và điều kiện là $(y_0/\gamma)\sum_p \underline m_p < 0$, tức $\sum_p \underline m_p < 0$. Với BB đóng, $y_0$ là biến tự do, nhưng $y_p = y_0/\gamma \ge 0$ buộc $y_0 \ge 0$, nên cho cùng điều kiện. $\square$

*P4-b.* Cần thêm $\gamma s_L \le \underline m_L$ với $s_L \ge 0$, nên $\underline m_L \ge 0$ là điều kiện cần; điều kiện tổng là cần như trước. Đủ: đặt $S_{\mathcal K} = \sum_{i} \underline m_i$. Nếu $S_{\mathcal K} \ge 0$, chọn $s_L = 0$ và áp dụng P4 cho riêng các đội. Nếu $S_{\mathcal K} < 0$, chọn $s_L = -S_{\mathcal K}/\gamma > 0$ và $s_i = \underline m_i/\gamma$ cho mọi đội. Khi đó $\gamma s_i = \underline m_i$ (IR đội đúng), $\sum_i s_i + s_L = S_{\mathcal K}/\gamma - S_{\mathcal K}/\gamma = 0$ (BB đóng), và $\gamma s_L = -S_{\mathcal K} \le \underline m_L$ theo điều kiện tổng (IR Leader đúng). Trường hợp $s_L = 0$ là P4 áp dụng cho $\mathcal{K}$, cộng điều kiện IR riêng của Leader $\underline m_L \ge 0$. $\square$

*Hệ quả P4.1.* $\sum_p \inf_P \Delta_p(P) \le \inf_P \sum_p \Delta_p(P)$ vì infimum của tổng không nhỏ hơn tổng các infimum. Phản ví dụ kiểm trực tiếp. Với chuyển giao phụ thuộc $P$, áp dụng P4 cho $\mathfrak{P} = \{P\}$ từng phần tử. $\square$

*Hệ quả P4.2.* (1) $\sum_p s_p^{\text{code}} = (-H + H\cdot G/G)/\gamma = 0$. Bên bị thiệt: $\Delta_p(P_{\text{train}}) - \gamma s_p^{\text{code}} = -h_p + h_p = 0$. Bên được lợi: $g_p - g_p H/G$. (2) Với bên bị thiệt, $\Delta_p(P) - \gamma s_p^{\text{code}} = \Delta_p(P) + h_p = \Delta_p(P) - \Delta_p(P_{\text{train}})$. (3) Là Bước 0 áp dụng cho $s^{\text{code}}$. Ví dụ cho thấy (3) có thể sai khi P4.3 đúng: $\mathcal N = \{1,2\}$, $\mathfrak{P} = \{P_{\text{train}}, P'\}$, $\Delta(P_{\text{train}}) = (3, -1)$, $\Delta(P') = (3, -1.5)$. Khi đó $\sum \underline m = 3 - 1.5 = 1.5 \ge 0$ nên $s^{\text{rob}}$ tồn tại. Nhưng $s_2^{\text{code}} = -1/\gamma$ cho bên 2 thặng dư $-1.5 + 1 = -0.5 < 0$ dưới $P'$. $\square$

*Hệ quả P4.3.* Cộng và trừ $\Delta_p(a^*; P)$; dùng $\bar a(P_{\text{train}}) = a^*$. Phát biểu về $s$ là Hệ quả P1.2. $\square$

**Nhận xét 4.5 (dung sai).** Bộ đánh giá coi IR OOS là đạt khi thiệt hại sau khoản trọn gói $\le 1/100$ (`evaluator_v13.py:664-665`). P4 với dung sai $\epsilon \ge 0$ (yêu cầu $\Delta_p(P) - \gamma s_p \ge -\epsilon$) có điều kiện $\sum_p \underline m_p \ge -n\epsilon$; chứng minh giống hệt sau khi thay $\underline m_p$ bằng $\underline m_p + \epsilon$.

**Nhận xét 4.6 (thặng dư hệ thống khác tổng thặng dư cá nhân).** Vì $L_{\text{phys}} + fu = \sum_i (\ell_i + t_i) + (\ell_L + fu - \sum_i t_i)$ và $\rho_\lambda$ dưới cộng tính (coherent), ta có $J_{\text{sys}} \le \sum_{p\in\mathcal N} C_p$. Khi $\lambda = 0$, đẳng thức xảy ra, nên $S_{\text{ind}} = J_{\text{sys}}^{\text{ref}} - J_{\text{sys}}$. Khi $\lambda > 0$, hai đại lượng khác nhau và có thể khác dấu, vì lợi ích đa dạng hóa của tham chiếu và của cơ chế khác nhau. Vì vậy $J_{\text{sys}}^{\text{ref}} \ge J_{\text{sys}}$ không kéo theo $S_{\text{ind}} \ge 0$. Mã đã ghi nhận điều này (`solver_2d_chebyshev.py:757-762`).

### 4.5. Ánh xạ mã

| Thành phần | Vị trí trong `v1_3/src/` |
| --- | --- |
| Chi phí ròng đội $\varphi_i + \gamma t_i$, thiệt $h_i$, lợi $g_i$ | `solver_2d_chebyshev.py:985`, `:1008-1009` |
| Thặng dư Leader $\Delta_L = \varphi_L^{\text{ref}} - \varphi_L - \gamma f u$ | `solver_2d_chebyshev.py:1012-1014` |
| $S_{\text{ind}}(P_{\text{train}}) = G - H$, cờ `wbb_pareto_feasible` | `solver_2d_chebyshev.py:1016-1019` |
| Quy tắc `code-WBB` $s^{\text{code}}$ (Hệ quả P4.2) | `solver_2d_chebyshev.py:1061-1080`; kiểm tổng 0 `:1082-1083` |
| Quy tắc `code-StrictBB` (Leader bù, kiểm IR Leader trực tiếp) | `solver_2d_chebyshev.py:742-957` |
| OOS: $s$ giữ cố định, chi phí đội và Leader tính lại dưới phân phối OOS | `evaluator_v13.py:643-675` |
| Cờ kênh dịch cân bằng (II): `a_pess != a_astar` | `evaluator_v13.py:645-646`; báo cáo `:745-746` |

Mã **không** tính $\underline m_p$ trên bất kỳ tập mơ hồ nào. Toàn bộ chứng nhận IR trong mẫu chỉ dùng $\mathfrak{P} = \{P_{\text{train}}\}$. Với tập đó, P4 nói rằng $S_{\text{ind}}(P_{\text{train}}) \ge 0$ là cần và đủ; nhưng chứng nhận này không mang thông tin gì về OOS (Hệ quả P4.1–P4.2).

### 4.6. Những điều không tuyên bố

- **Không** tuyên bố "bảo đảm Pareto-IR OOS". P4 chỉ nói khi nào một khoản trọn gói tĩnh **có thể** bảo đảm IR trên một tập mơ hồ cho trước. Chọn $\mathfrak{P}$ (ví dụ tập bootstrap theo cụm, quả cầu Wasserstein, hoặc chỉ $\{1H, 2H\}$) là một lựa chọn mô hình riêng, cần báo cáo như thí nghiệm riêng.
- **Không** tuyên bố $s^{\text{rob}}$ tốt hơn $s^{\text{code}}$ về $J_{\text{sys}}$: $s$ không đổi cân bằng, nên không đổi $J_{\text{sys}}$ (P1.2). Hai quy tắc chỉ khác nhau ở phân phối thặng dư.
- **Không** tuyên bố P4 dưới dạng định lý cho chuyển giao phụ thuộc hành động hoặc phụ thuộc kết quả. Khi đó khoản chuyển giao làm dịch cân bằng, và (A4.3) sai.
- Review (Mục 3.5) cấm phát biểu "$S_{\text{ind}} \ge 0$ là điều kiện cần và đủ" như định lý cho bài toán OOS. P4 đúng là cần và đủ **chỉ** với $\mathfrak{P} = \{P_{\text{train}}\}$, và bài báo phải nói rõ điều đó.

---

## 5. Mệnh đề P5 — Giá trị thông tin dưới garbling

### 5.1. Ký hiệu riêng

- Trạng thái ẩn $z \in Z$ hữu hạn (trong mã: trạng thái rủi ro của dự án), tiên nghiệm $\pi \in \Delta(Z)$.
- **Thí nghiệm** (kênh tín hiệu) $Q$: ma trận Markov $Z \to \Delta(X)$, $X$ hữu hạn. Xác suất biên $P_Q(x) = \sum_z \pi(z) Q(x|z)$, hậu nghiệm $\mu_x(z) = \pi(z)Q(x|z)/P_Q(x)$.
- **Garbling** (Blackwell, 1953): $Q'$ là garbling của $Q$ nếu tồn tại ma trận Markov $G: X \to \Delta(X')$ với $Q'(x'|z) = \sum_x Q(x|z) G(x'|x)$, viết $Q' = QG$.
- **Kênh lật đối xứng nhị phân** $G_\eta$ trên $X = \{0,1\}$: giữ $x$ với xác suất $1-\eta$, lật với xác suất $\eta$, $\eta \in [0,1]$. Đây đúng là `deg_ch = (1-eta)*ch + eta*(1-ch)` (`v1_3/tools/run_sensitivity_pack.py:550`).
- **Người quyết định đơn lẻ** chọn $d \in D$ hữu hạn (trong mã: quyết định tập trung $(u, a)$). Với mỗi $(d, z)$ có phân phối tổn thất $F_{d,z}$. Với niềm tin $\mu \in \Delta(Z)$, phân phối tổn thất là hỗn hợp $F_d^\mu = \sum_z \mu(z) F_{d,z}$ (trong mã: `sched.stats_for_weights(w0, w1)` với trọng số hậu nghiệm).
- Hàm giá trị một bước: $\phi(\mu) = \min_{d \in D} \rho(F_d^\mu)$, với $\rho = \rho_\lambda$ coi như hàm của phân phối.
- Hai mục tiêu có thông tin, khớp hai chỉ số của mã:
  - **Theo nhánh** (`J_sys_cond`): $V_C(Q) = \sum_x P_Q(x)\,\phi(\mu_x)$.
  - **Hỗn hợp, cam kết quy tắc trước** (`J_sys_mix`): $V_M(Q) = \min_{\delta: X \to D} \rho\big(\sum_z \pi(z) \sum_x Q(x|z) F_{\delta(x), z}\big)$.
  - Không thông tin: $V_0 = \phi(\pi)$.
- **Giá trị thông tin:** $\mathrm{VOI}_C(Q) = V_0 - V_C(Q)$, $\mathrm{VOI}_M(Q) = V_0 - V_M(Q)$. Chi phí bằng chứng tất định $c_{\text{ev}} \ge 0$; $\mathrm{NetVOI} = \mathrm{VOI} - \gamma c_{\text{ev}}$ (theo P1, chi phí tất định đi vào $\rho$ với hệ số $\gamma$).

### 5.2. Giả thiết

- (A5.1, Bayes-nhất quán) Người quyết định biết $Q$ (gồm cả $\eta$), cập nhật hậu nghiệm đúng theo Bayes với chính kênh đó, và tối ưu đúng mục tiêu được dùng để đánh giá.
- (A5.2, trong mô hình) Giá trị được đánh giá dưới chính tiên nghiệm $\pi$ và các $F_{d,z}$ mà người quyết định dùng. Không có dịch phân phối giữa lúc quyết định và lúc đánh giá.
- (A5.3) $\alpha \in (0,1)$, $\lambda \ge 0$, các phân phối hữu hạn điểm.

### 5.3. Phát biểu

**Bổ đề P5.0 (lõm theo hỗn hợp).** Với mọi phân phối $F_1, F_2$ và $\theta \in [0,1]$: $\rho(\theta F_1 + (1-\theta) F_2) \ge \theta\rho(F_1) + (1-\theta)\rho(F_2)$. Do đó $\mu \mapsto \rho(F_d^\mu)$ lõm trên $\Delta(Z)$, và $\phi$ lõm.

**Mệnh đề P5 (người quyết định đơn lẻ).** Dưới (A5.1)–(A5.3):
1. $\mathrm{VOI}_C(Q) \ge 0$ và $\mathrm{VOI}_M(Q) \ge 0$.
2. Nếu $Q' = QG$ là garbling của $Q$ thì $\mathrm{VOI}_C(Q') \le \mathrm{VOI}_C(Q)$ và $\mathrm{VOI}_M(Q') \le \mathrm{VOI}_M(Q)$.
3. Với $X = \{0,1\}$ và $Q_\eta = Q G_\eta$: hàm $\eta \mapsto \mathrm{VOI}(Q_\eta)$ (cả hai loại) không tăng trên $[0, \tfrac12]$, đối xứng $\mathrm{VOI}(Q_\eta) = \mathrm{VOI}(Q_{1-\eta})$, và $\mathrm{VOI}(Q_{1/2}) = 0$. Vậy $\mathrm{NetVOI}(Q_{1/2}) = -\gamma c_{\text{ev}}$.

**Mệnh đề P5-b (cơ chế phân tán: VOI có thể âm).** Tồn tại trò chơi 2 đội với Leader cố định lớp công cụ (hạn mức đích danh, không thuế), thỏa (A5.1)–(A5.3) cho mọi người chơi, sao cho VOI hệ thống của tín hiệu công khai là âm, và VOI tăng (về 0) khi garbling tăng. Trong cùng ví dụ, người quyết định tập trung có VOI bằng 0 (không âm), khớp P5.

### 5.4. Chứng minh

*Bổ đề P5.0.* Kỳ vọng tuyến tính theo hỗn hợp. Với CVaR, công thức Rockafellar–Uryasev cho $\mathrm{CVaR}_\alpha(F) = \min_t g(t, F)$ với $g(t,F) = t + \frac{1}{1-\alpha}\int (z-t)^+ dF(z)$ affine theo $F$ với mỗi $t$. Cực tiểu theo $t$ của họ hàm affine là hàm lõm. Tổng của hàm tuyến tính và $\lambda \ge 0$ nhân hàm lõm là lõm. Vì $\mu \mapsto F_d^\mu$ affine, hợp thành là lõm. $\phi$ là min của hữu hạn hàm lõm nên lõm. $\square$

*P5.1.* Theo Bayes, $\sum_x P_Q(x)\mu_x = \pi$. Theo bất đẳng thức Jensen cho hàm lõm $\phi$: $V_C(Q) = \sum_x P_Q(x)\phi(\mu_x) \le \phi(\pi) = V_0$. Với $V_M$: quy tắc hằng $\delta \equiv d$ cho phân phối $\sum_z \pi(z) F_{d,z} = F_d^\pi$, nên $V_M(Q) \le \min_d \rho(F_d^\pi) = V_0$. $\square$

*P5.2, mục tiêu theo nhánh.* Với $Q' = QG$, hậu nghiệm của $Q'$ là trung bình các hậu nghiệm của $Q$: $\mu'_{x'} = \sum_x \kappa(x|x')\mu_x$ với $\kappa(x|x') = P_Q(x)G(x'|x)/P_{Q'}(x')$, và $\sum_{x'} P_{Q'}(x')\kappa(x|x') = P_Q(x)$. Theo tính lõm:
$$V_C(Q') = \sum_{x'} P_{Q'}(x')\phi(\mu'_{x'}) \ge \sum_{x'} P_{Q'}(x')\sum_x \kappa(x|x')\phi(\mu_x) = \sum_x P_Q(x)\phi(\mu_x) = V_C(Q).$$

*P5.2, mục tiêu hỗn hợp.* Mọi quy tắc $\delta'$ trên $X'$ cảm sinh quy tắc ngẫu nhiên $\kappa(d|x) = \sum_{x'} G(x'|x)\mathbf{1}[\delta'(x') = d]$ trên $X$, với cùng phân phối tổn thất
$$F^\kappa = \sum_z \pi(z)\sum_x Q(x|z)\sum_d \kappa(d|x) F_{d,z}.$$
Tập các $\kappa$ là tích các đơn hình, các đỉnh là quy tắc tất định $\delta: X \to D$. Ánh xạ $\kappa \mapsto F^\kappa$ affine (tổng theo $x$ của các số hạng chỉ phụ thuộc $\kappa(\cdot|x)$, mỗi số hạng affine). Vậy $F^\kappa = \sum_\delta \omega_\delta F^\delta$ với trọng số lồi $\omega$. Theo Bổ đề P5.0, $\rho(F^\kappa) \ge \sum_\delta \omega_\delta \rho(F^\delta) \ge V_M(Q)$. Lấy min theo $\delta'$: $V_M(Q') \ge V_M(Q)$. $\square$

*P5.3.* Với $0 \le \eta \le \eta' \le \tfrac12$ và $\eta < \tfrac12$, đặt $\zeta = (\eta' - \eta)/(1 - 2\eta) \in [0, \tfrac12]$. Xác suất lật của $G_\eta G_\zeta$ là $\eta(1-\zeta) + \zeta(1-\eta) = \eta + \zeta(1 - 2\eta) = \eta'$. Vậy $Q_{\eta'} = Q_\eta G_\zeta$ là garbling của $Q_\eta$, và P5.2 cho tính không tăng. (Khi $\eta = \tfrac12$ thì $\eta' = \tfrac12$, hiển nhiên.) Đối xứng: $G_{1-\eta} = G_\eta S$ với $S$ hoán đổi hai nhãn; đổi nhãn tín hiệu là song ánh trên quy tắc và không đổi hậu nghiệm (chỉ đổi tên), nên giá trị không đổi. Tại $\eta = \tfrac12$: $Q_{1/2}(x|z) = \tfrac12$ với mọi $z$, nên $\mu_x = \pi$ với mọi $x$ và $V_C = \phi(\pi) = V_0$. Với $V_M$: tín hiệu độc lập với $z$, nên $F^\delta = \sum_x \tfrac12 F^\pi_{\delta(x)}$; theo Bổ đề P5.0, $\rho(F^\delta) \ge \sum_x \tfrac12\rho(F^\pi_{\delta(x)}) \ge V_0$. Kết hợp P5.1 cho $\mathrm{VOI}_M = 0$. $\square$

*P5-b (ví dụ dựng).* Hai đội, $\lambda = 0$ (nên $\rho$ là kỳ vọng và mọi người chơi là Bayes kỳ vọng). Mỗi đội chọn $w_i \in \{0, 1\}$ với $\beta = 0$ (chế độ $(0,0)$ và $(1,0)$). Hạn mức đích danh $q = (1,1)$, trần $B = 2$, không chuyển giao, $u$ cố định, phí bằng 0. Trạng thái $z \in \{0,1\}$ với $\pi(z = 1) = \tfrac12$. Chi phí đội $i$:
$$J_i(w, z) = 10 + \kappa w_i - b_z w_i - e_z w_j, \qquad \kappa = \tfrac12,\ (b_0, b_1) = (3, -1),\ (e_0, e_1) = (0, 4),$$
với $j \ne i$. Diễn giải: suất giảm nhẹ tốn $\kappa$ cho đội dùng nó. Ở trạng thái 0, suất có lợi lớn cho chính đội. Ở trạng thái 1, suất làm chậm chính đội ($b_1 < 0$) nhưng giảm mạnh rủi ro đường găng của đội kia ($e_1 = 4$). Chi phí hệ thống $J_{\text{sys}} = J_1 + J_2$ (Leader không có tổn thất dư trong ví dụ).

- *Không tín hiệu.* $\mathbb{E}[b_z] = 1$, $\mathbb{E}[e_z] = 2$. Lợi ích riêng biên của suất là $\mathbb{E}[b_z] - \kappa = \tfrac12 > 0$, nên $w_i = 1$ ưu thế nghiêm ngặt. Kết quả $(1,1)$: $J_{\text{sys}} = 2(10 + \tfrac12 - 3) = 15$ ở $z=0$, và $2(10 + \tfrac12 + 1 - 4) = 15$ ở $z=1$. Kỳ vọng $15$.
- *Tín hiệu công khai hoàn hảo.* Ở $z = 0$: $b_0 - \kappa = \tfrac52 > 0$, chơi $(1,1)$, $J_{\text{sys}} = 15$. Ở $z = 1$: $b_1 - \kappa = -\tfrac32 < 0$, nên $w_i = 0$ ưu thế nghiêm ngặt, chơi $(0,0)$, $J_{\text{sys}} = 20$. Kỳ vọng $17.5$.
- *VOI phân tán* $= 15 - 17.5 = -2.5 < 0$. Leader chỉ có hạn mức (cận trên của $w_i$) nên không thể buộc $w_i = 1$ ở $z = 1$.
- *Người quyết định tập trung.* Lợi ích xã hội biên của một suất là $b_z + e_z - \kappa$: bằng $\tfrac52$ ở $z=0$ và $\tfrac52$ ở $z=1$. Vậy chọn $(1,1)$ trong mọi trường hợp, có hay không có tín hiệu, $\mathrm{VOI} = 0 \ge 0$, khớp P5.1.
- *Garbling.* Với tín hiệu $x$ qua kênh lật $\eta$ (tín hiệu gốc hoàn hảo), $P(z=1|x=1) = 1 - \eta$ và $P(z=1|x=0) = \eta$. Đội dùng suất khi $\mathbb{E}[b_z|x] - \kappa = 3 - 4P(z=1|x) - \tfrac12 > 0$, tức $P(z=1|x) < \tfrac58$. Với $\eta < \tfrac38$: sau $x = 1$ không đội nào dùng suất, sau $x = 0$ cả hai dùng. Khi không dùng suất, $J_{\text{sys}} = 20$ bất kể $z$; khi dùng, $J_{\text{sys}} = 15$. Vậy $\mathbb{E}[J_{\text{sys}}] = 15 + 5\,P(x=1) = 17.5$ và $\mathrm{VOI}(\eta) = -2.5$. Với $\eta \in (\tfrac38, \tfrac12]$: cả hai luôn dùng suất, $\mathrm{VOI}(\eta) = 0$. Tại $\eta = \tfrac38$ đội bàng quan, và VOI phụ thuộc cách phá thế hòa. Vậy VOI phân tán **không giảm** khi garbling tăng: ngược chiều với P5.3. $\square$

*Vì sao lập luận của P5 thất bại khi phân tán.* Chứng minh P5.1 dựa trên khả năng **tái tạo**: người quyết định có thông tin luôn có thể bỏ qua thông tin (quy tắc hằng). Khi tín hiệu đến cả các đội, Leader không thể bỏ qua thay cho các đội: thông tin làm đổi phản ứng tốt nhất của người theo, và lớp công cụ của Leader (ở đây chỉ có cận trên) có thể không đủ để khôi phục kết quả cũ. Đây là cơ chế chung được Hirshleifer (1971), Kamien, Tauman & Zamir (1990), Neyman (1991) và Bassan et al. (2003) phân tích. Nếu Leader có thêm trợ cấp suất (ví dụ thuế cá nhân với $\sigma_i > \tfrac32$ trong ví dụ, cân bằng ngân sách vì $t_i = -\sigma w_i + \sigma w_j$), Leader khôi phục được $(1,1)$ ở $z = 1$ và VOI không còn âm. Vậy dấu của VOI phân tán phụ thuộc độ giàu của lớp công cụ.

### 5.5. Ánh xạ mã

| Thành phần | Vị trí |
| --- | --- |
| VOI thô $= J_{\text{sys}}(\text{masked}) - J_{\text{sys}}(\text{evidence})$, hai loại `cond` và `mix` | `v1_3/src/evaluator_v13.py:813-840` |
| NetVOI với $c_{\text{ev}}$ (`ev_1x`) và $\gamma c_{\text{ev}}$ (`ev_scaled`) | `v1_3/src/evaluator_v13.py:817-818`, `:827-833` |
| Hậu nghiệm theo kênh **sạch** cho quyết định (`wmap` từ `chan`) | `v1_3/tools/run_sensitivity_pack.py:499-503` |
| Kênh nhiễu `deg_ch` chỉ dùng cho đánh giá | `v1_3/tools/run_sensitivity_pack.py:548-551` |
| Mức garbling $\eta \in \{0, 0.15, 0.30, 0.50\}$ | `v1_4/config.json` (`goodhart_flip_rates`, `bayes_voi_flip_rates`) |

**Vi phạm giả thiết trong `v1.3`.** Bộ phân tích độ nhạy `v1.3` giải quyết định bằng hậu nghiệm của kênh sạch, rồi đánh giá trên kênh nhiễu. Như vậy (A5.1) sai, và chỉ số `Information-Pure NetVOI` của `v1.3` **không** phải VOI theo nghĩa của P5 (review, phát hiện `X-S2`). P5 chỉ áp dụng cho đường cong VOI Bayes-nhất quán dự kiến xây ở `v1.4` (`X2`).

Theo P1, cách trừ chi phí bằng chứng nhất quán với $J_{\text{sys}}$ là $\gamma c_{\text{ev}}$ (`net_voi_*_1pluslam`), nếu chi phí bằng chứng là khoản tất định đi vào $\rho$ giống phí mở rộng. Cột `net_voi_*_1x` chỉ là chẩn đoán phụ.

### 5.6. Những điều không tuyên bố

- P5 là định lý **trong mô hình** (A5.2). VOI mà `v1.3`/`v1.4` đo là **ngoài mẫu**: quyết định tối ưu theo luật `1H`, đánh giá theo luật `2H`. Dưới dịch phân phối, VOI đo được có thể âm ngay cả với người quyết định tập trung Bayes-nhất quán. Điều đó không mâu thuẫn với P5.
- Tại $\eta = \tfrac12$, P5 dự đoán $\mathrm{VOI} = 0$ **trong mô hình**. Ngoài mẫu, giá trị đo được có thể lệch 0 do dịch phân phối và do nhiễu Monte Carlo; độ lệch này là một phép đo sàn nhiễu có ích.
- P5-b chỉ là ví dụ tồn tại. **Không** tuyên bố rằng NetVOI âm của `NQ` ở `Calibrated λ=1/4 Set5_16` là do cơ chế của P5-b. Muốn quy kết, cần (i) vượt sàn nhiễu ở cấp cụm và (ii) tách kênh dịch phân phối khỏi kênh chiến lược.
- Kênh lật đối xứng ngoại sinh **không** phải thao túng chỉ số kiểu Goodhart. Mô hình hóa thao túng cần tác nhân chiến lược báo cáo hoặc làm lệch tín hiệu; P5 không xét trường hợp đó.
- Với mục tiêu không phải kỳ vọng ($\lambda > 0$) và lựa chọn động không cam kết, giá trị thông tin có thể âm ngay cả cho một người quyết định (Wakker, 1988). P5 tránh điều này nhờ hai cấu trúc cụ thể: mục tiêu theo nhánh $V_C$ (lõm theo hậu nghiệm) và mục tiêu hỗn hợp với cam kết quy tắc trước $V_M$. P5 **không** áp dụng cho dạng mục tiêu khác.

---

## 6. Phép kiểm số đề xuất cho phiên xây kiểm tra (không thực hiện ở đây)

Các mục dưới đây là đầu vào cho một phiên khác. Chúng không phải kết quả.

1. **P1:** với mọi trạng thái, kiểm `jt_phys[a][i] + (1+lam)*t_i` khớp $\rho_\lambda(\ell_i + t_i)$ tính trực tiếp từ phân phối tổn thất đã cộng hằng số. Đây là kiểm tính toàn vẹn, không phải bằng chứng khoa học.
2. **P2:** tỷ lệ trạng thái (tách `Set1`, `Set5`, `TAWOS`; tách `λ`, `Tight/Calibrated`) thỏa (A2.1) dưới $\tau = \sigma = 0$ và dưới $(\tau,\sigma)$ triển khai; tỷ lệ thỏa (A2.2); so sánh $|E|$ đo được với $N(B(u), K)$ ở các trạng thái thỏa (A2.1); tỷ lệ thỏa (A2.1$^0$) dưới luật OOS cho `NQ+AdminBan`.
3. **P3:** với mỗi trạng thái `NQ+PersTax`, tính $\varepsilon_i = \max_x |\varphi_i^{\text{OOS}}(x) - \varphi_i^{\text{train}}(x)|$ trên tích $\prod_j M_j(q_j)$ và so với $\gamma\, m_i^{\text{real}}/2$. Báo cáo bảng chéo (điều kiện P3.3 đúng/sai) × (cân bằng OOS duy nhất bằng $a^*$ / khác). P3.3 dự đoán ô "đúng × khác" rỗng.
4. **P4:** với $\mathfrak{P} = \{1H, 2H\}$ (và các tập mơ hồ khác báo cáo riêng), tính $\underline m_p$, $\sum_p \underline m_p$, và phân tách hai kênh (I)/(II) của Hệ quả P4.3 cho `WBB_IR` và `StrictBB_IR`. Báo cáo tỷ lệ trạng thái mà nghiệm bền vững tồn tại nhưng $s^{\text{code}}$ thất bại.
5. **P5:** đường cong $\mathrm{VOI}(\eta)$ Bayes-nhất quán (quyết định với hậu nghiệm của $Q_\eta$), trong mô hình và ngoài mẫu, tách tập trung và phân tán, kèm khoảng tin cậy bootstrap theo cụm. Kiểm $\mathrm{VOI}_{\text{in-model}}(Q_{1/2}) = 0$ chính xác.

Theo `AGENTS.md`, mọi phép kiểm phải báo cáo trung bình, trung vị, Thắng/Hòa/Thua và tác động xấu nhất lên từng bên, tách `Set5`/`TAWOS` khỏi `Set1`, và đối chiếu `config.json`, bộ lọc, danh sách dự án, hạt giống với `v1.3`.

**Tóm tắt kết quả kiểm chứng số hậu kiểm toán (`v1_4/tables/` & `v1_4_audit/tables/`):**
- **P1:** Sai khác đẳng biến tịnh tiến chính xác bằng `0.0` (`audit_05_06_summary.json`).
- **P2 (`V14-M2`):** Dưới định nghĩa chặt `(A2.1)` (loại đơn tử `max_w = 0`), tỷ lệ cặp thỏa `(A2.1)` đạt `0.8024–1.0000`, nhưng **tỷ lệ trạng thái thỏa `100%` tiên đề `(A2.1)`** đạt `100.0%` trên `Set5 Tight`, `67.86%–73.81%` trên `Set1 Tight`, `62.50%–86.46%` trên `Set5 Calibrated`, và chỉ `22.62%–33.33%` trên `Set1 Calibrated` (giải thích trực tiếp vì sao đa cân bằng/vét trần giảm mạnh ở Calibrated).
- **P4 (`V14-S4`):** Tập $\mathcal{P}_6 = \{1\text{H}, 5\text{ eval bank } 2\text{H}\}$ chỉ là phép kiểm chứng cơ chế hậu nghiệm (*oracle*). Khi thay bằng tập mơ hồ **tiền nghiệm không rò rỉ `1H`-bootstrap**, $s^{\text{rob}}$ nâng `Joint Pareto-IR` OOS của `NQ_WBB_IR` từ `40.0%–50.0%` (`s^code`) lên `73.33%–85.00%` (cứu `84` nhánh nhưng làm vỡ mới `7` nhánh, vẫn thất bại `15%–27%` nhánh OOS), xác nhận P4 là định lý giới hạn chứ không phải cơ chế bảo đảm IR ngoài mẫu.
- **P5:** Đường cong VOI Bayes-nhất quán đạt `0` vi phạm tại $\eta = 1/2$ và `0/120` vi phạm tính không âm/đơn điệu Blackwell trên `B6b1`.

---

## 7. Tài liệu tham khảo

### 7.1. Nhóm tài liệu Lý thuyết trò chơi, Tối ưu & Đo lường rủi ro (đã xác minh `20/20`)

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

### 7.2. Nhóm tài liệu Công nghệ phần mềm, Lập lịch dự án (MS-RCPSP / CCPM) & Dữ liệu thực nghiệm (`V14-M6`)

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

*Ghi chú kiểm chứng thư mục (`V14-M6`):* Toàn bộ `20/20` mục tài liệu lý thuyết trò chơi & đo lường rủi ro ở Mục 7.1 đã được Adversarial Auditor `v1_4_audit` đối chiếu độc lập đúng `100%` năm/tập/số/trang (`0` tài liệu ma). Toàn bộ `10` mục tài liệu Công nghệ phần mềm & Lập lịch dự án ở Mục 7.2 đã được đối chiếu xác minh trực tiếp qua DOI/ISBN và kho nguồn `sources_library/SOURCES_MANIFEST.json`.
