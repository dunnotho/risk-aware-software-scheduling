# Gói phân tích bổ sung (`v1_4_addendum`)

Gói `redo/baseline/versions/v1_4_addendum/` tách biệt các phân tích bổ sung mang tính thăm dò được trích dẫn trong khóa luận `thesis_antigr_v5/` thành một gói Builder tái lập độc lập, tuân thủ tuyệt đối nguyên tắc **Zero-Mutation** đối với `v1_3/`, `v1_4/`, `v1_4_remediation/` và mọi thư mục `*_audit*`.

## 1. Lý do tồn tại (xử lý `C-M1`, `A-m3`)

Trong bản khóa luận `v4`, bốn nhóm kết quả thăm dò trình bày ở Chương 4 và Phụ lục C (phản thực tế Rosen vGNE và Soft-Cap; phân rã hai kênh VOI và tỷ trọng kênh Leader 74,1%; kiểm nhạy gán bù `min-eps` cho ô `NoPureGNE` của S3; và kiểm nhạy đổi mốc tham chiếu IR từ `a_pess` sang `a_opt`) trước đây chỉ được sinh bởi các script nằm trong thư mục kiểm toán (`v1_4_audit/` và `thesis_antigr_v2_audit_r3/`). Theo kỷ luật tách vai Builder/Auditor trong `AGENTS.md`, mọi số liệu đưa vào chính văn và phụ lục phải tái lập được trực tiếp từ gói nghiên cứu Builder mà không phụ thuộc vào thư mục kiểm toán. Gói `v1_4_addendum/` đóng gói lại chính xác logic tính toán của hai script này ở dạng độc lập, chỉ đọc trên `v1_4/` và `v1_3/`, và ghi toàn bộ đầu ra vào `v1_4_addendum/tables/`.

## 2. Nguồn gốc từng script trong `tools/`

| Tệp trong `v1_4_addendum/tools/` | Nguồn gốc | Thay đổi so với bản gốc | Đầu ra chính trong `tables/` |
| :--- | :--- | :--- | :--- |
| `addendum_voi_rosen_softcap.py` | Chép từ `redo/baseline/versions/v1_4_audit/audit_04_voi_s3_theory_tawos.py` | Chỉ đổi đường dẫn `AUDIT_DIR` (`parents[1]`, giữ `V14_DIR`/`V13_DIR` trỏ `../v1_4` và `../v1_3`) và đổi tiền tố 3 tệp đầu ra từ `audit_` sang `addendum_`. Không đổi logic tính. | `addendum_05_voi_telescopic_decomp.csv`, `addendum_06_p2b_rosen_softcap_counterfactual.csv`, `addendum_05_06_summary.json` |
| `addendum_ir_ref_ablation.py` | Chép từ `thesis_antigr_v2_audit_r3/audit_d3_ir_and_softcap_ablation.py` | Chỉ đổi `ROOT` (`parents[5]`) và `OUT` (`tables/addendum_ir_ref_ablation.txt`). Không đổi logic tính. | `addendum_ir_ref_ablation.txt` |
| `run_addendum.py` | Viết mới | Gọi tuần tự 2 script trên qua `subprocess.run(..., timeout=...)` với `-B` và `PYTHONDONTWRITEBYTECODE=1` (`timeout=1800` s và `600` s), ghi nhật ký vào `logs/`. | `logs/addendum_voi_rosen_softcap.log`, `logs/addendum_ir_ref_ablation.log`, `logs/run_addendum_summary.json` |
| `parity_addendum.py` | Viết mới | Đối chiếu 100% đầu ra mới với 4 tệp bản gốc (bỏ qua các trường thời gian như `elapsed_s` và dòng `Elapsed:`). | `tables/addendum_parity.json` |

## 3. Lệnh chạy và thời gian chạy thực tế

Chạy từ thư mục gốc workspace `<repo-root>` (Python 3.14, không tạo bytecode):

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONIOENCODING = 'utf-8'
python -B addendum/run_addendum.py
# Compare generated tables/ against committed addendum/tables/ reference files
```

Thời gian chạy đo thực tế ngày 26/11/2026 (xem `logs/run_addendum_summary.json`):

- `addendum_voi_rosen_softcap.py`: **1.369,10 s** (~22 phút 49 giây; mã thoát `0`, timeout đặt `1.800` s).
- `addendum_ir_ref_ablation.py`: **159,41 s** (~2 phút 39 giây; mã thoát `0`, timeout đặt `600` s).
- Tổng thời gian toàn bộ `run_addendum.py`: **1.528,51 s** (~25 phút 29 giây).

## 4. Kết quả đối chiếu parity (`tables/addendum_parity.json`)

Toàn bộ **4/4 tệp đầu ra đạt parity 100%** (0 sai lệch):

| Tệp đầu ra mới (`v1_4_addendum/tables/`) | Bản gốc đối chiếu | Phạm vi kiểm tra | Kết quả |
| :--- | :--- | :--- | :---: |
| `addendum_06_p2b_rosen_softcap_counterfactual.csv` | `v1_4_audit/tables/audit_06_p2b_rosen_softcap_counterfactual.csv` | 97/97 dòng, 1.649/1.649 ô | **100% khớp (0 lệch)** |
| `addendum_05_voi_telescopic_decomp.csv` | `v1_4_audit/tables/audit_05_voi_telescopic_decomp.csv` | 601/601 dòng, 9.015/9.015 ô | **100% khớp (0 lệch)** |
| `addendum_05_06_summary.json` | `v1_4_audit/tables/audit_05_06_summary.json` | Toàn bộ cây JSON (bỏ qua `elapsed_s`) | **100% khớp (0 lệch)** |
| `addendum_ir_ref_ablation.txt` | `thesis_antigr_v2_audit_r3/audit_d3_ablations.txt` | 30/30 dòng (bỏ qua dòng `Elapsed:`) | **100% khớp (0 lệch)** |

Mã băm `SHA-256` của toàn bộ tệp trong `tools/` và `tables/` được ghi tại `PACK_MANIFEST_ADDENDUM.json`. Theo `AGENTS.md`, mã băm chỉ là điều kiện cần về toàn vẹn kỹ thuật, không phải bằng chứng khoa học.

## 5. Nợ kỹ thuật `v1_4` (không sửa trong `v1_4` theo Zero-Mutation)

Ba điểm nợ kỹ thuật sau thuộc mã nguồn đóng băng `redo/baseline/versions/v1_4/`, nằm ngoài phạm vi sửa của `v5` và được ghi nhận minh bạch cho phiên bản mã nghiên cứu kế tiếp (`v1_5`):

1. **`C-m12` (vệ sinh rò rỉ trong TAWOS):** tại `redo/baseline/versions/v1_4/src/tawos_tier1_pipeline.py:1244`, trường `d_eff_days` từ dữ liệu thực hiện được gắn trên bản ghi của cả sprint kiểm tra; tuy bộ trích đặc trưng `extract_raw_features` (`:1288-1308`) chỉ đọc 6–7 biến có trước sprint nên **không có rò rỉ thực sự**, bản nghiên cứu sau nên bổ sung `assert` loại trừ tường minh `FORBIDDEN_DECISION_KEYS` khỏi `X_test`.
2. **`A-m4a` (bộ đếm phán quyết H2 khi đa số ca hòa):** tại `redo/baseline/versions/v1_4/tools/analyze_v14_confirmatory.py:121-122`, điều kiện đếm `cells_NamedModeCap_better` kiểm dấu `median_delta`; ở ô Tight $\lambda = 1/4$ có 127/150 ca hòa làm `median_delta = 0` (dù `mean_delta = +0,45` NCU, `p_Holm = 0,00245`), khiến `v14_confirmatory_verdicts.json` ghi `cells_NamedModeCap_better: 0`. Khóa luận đã báo cáo chính xác kết quả "Đảo chiều (NMC tốt hơn)" ở Bảng 4.3 và Bảng A.2, không cần sửa văn bản.
3. **`A-m4b` (nhãn mốc tham chiếu IR trong bộ đánh giá):** tại `redo/baseline/versions/v1_4/src/evaluator_v13.py:533-536`, bộ đánh giá lấy cân bằng bi quan `a_pess` ngoài mẫu của nhãn `Untolled_GNE_u0_Opt` làm mốc tham chiếu IR (trong khi 1H hiệu chuẩn theo `a_opt`). Khóa luận đã công bố bất nhất này tại Mục 4.1.3, Mục 4.5.3 và Phụ lục C.3 kèm kiểm nhạy `addendum_ir_ref_ablation.py`; đề xuất phiên hậu kiểm R6 đối chiếu riêng cách khóa luận mô tả mốc IR với dòng mã `evaluator_v13.py:533-536`.
