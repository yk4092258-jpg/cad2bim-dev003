# PNG2SVG 工具链（初赛线，classical-CV 基线）

两大赛道之一 PNG2SVG 的本地提取 + 评测工具。**不依赖比赛平台提交**，全部本地可复现。

## 文件

| 文件 | 作用 |
|---|---|
| `tools/png2svg/extract.py` | 位图 → 合法 SVG（line/circle/text，几何无 transform） |
| `tools/png2svg_eval.py` | 本地评测器（对 sample 的 reference.svg 打分） |
| `tools/_prelim_rest.py` | 批量补跑 prelim 20 题输出（跳过已存在） |

## 快速开始

```powershell
# 环境（含 OCR 需要 rapidocr-onnxruntime；不装则自动跳过文字层）
.\.venv\Scripts\python -m pip install opencv-python-headless rapidocr-onnxruntime

# 提取单题
.\.venv\Scripts\python tools\png2svg\extract.py data\sample_png2svg\001\input\drawing.png out\001.svg

# 批量（--no-ocr 更快；--all 目录含 <题号>/input/drawing.png）
.\.venv\Scripts\python tools\png2svg\extract.py --all data\sample_png2svg --cand artifacts\cand

# 评测（reference 只用于对照，绝不作为输入）
.\.venv\Scripts\python tools\png2svg_eval.py --ref data\sample_png2svg --cand artifacts\cand --out eval.json
```

## 算法流水线（extract.py）

1. **二值化**：灰度 <160 为墨迹。
2. **连通域分流**：文字密集区字形删除（保尺寸线）、实心方块候选（柱）、其余进线检测。
3. **线提取**：水平/垂直用形态学（结构元腐蚀，参考件 83~86% 轴对齐）；斜线用 HoughLinesP（>8° 才取）。
4. **合并**：角度 1.5° × 偏移 2px 分桶，桶内沿方向合并，跨桶包含去重（重合线只画一次）。
5. **圆**：HoughCircles + 同半径成簇过滤（轴号气泡），其余丢弃。
6. **分类**（宁缺勿滥，误标不存在的类别会进宏平均分母）：
   - `grid`：跨画幅长线 + 同向等间距（CV≤0.35）+ 轴号气泡；
   - `stairs`：≥5 条等距平行重叠线段；
   - `concrete_column`：小闭合矩形（≥10 个才启用）重标 4 边；
   - `elevator`：矩形框 + 角到角对角线（≤20px 贴角）；
   - `annotation`（<60px）/ `wall`（其余）。
7. **文字**：分块 OCR（tile 1200/stride 1000，绕开 RapidOCR 默认 736px 缩图），输出 `text-anchor=middle` 视觉中心锚点。

## 当前分数（sample 10 题，本评测器口径）

`mean_total 0.489 = 0.40*geom_iou(0.695) + 0.35*cat(0.100) + 0.15*text(0.508) + 0.10*format(1.0)`

**重要**：官方单题 = 100 × 所涉类别平均 F1，对应本评测器的 `category_f1_macro`（≈10 分量级），
不是 mean_total。门槛快照（12-20 第 10 名）= 83.47。差距在"类别图案库"（门弧/洁具/梁/钢筋），
不是几何提取。

## 评测器踩过的坑（改动前必读）

1. **采样密度**：类别匹配必须按空间步长（2px）采样长线；固定 24 点会把完全重合的长线判成不匹配（grid/wall F1 恒 0 的元凶）。
2. **transform 链序**：SVG `transform="A B"` = 矩阵 A·B（B 先作用点）；链序反了会把参考文字投到画布外。
3. **自对照冒烟**：任何评测器改动，先跑 `--cand` = reference 自身拷贝，10 题必须全 1.0 才可用。

## 已证伪并停用的判据（代码留档）

- Canny+Hough 全斜线（v1，IoU 0.059）
- 双线配对判墙 / 等距平行判楼梯的 v6 版（坏评测器时期误判，楼梯已用新分组复活）
- glass 紧贴双线对（003/005 得分但净负）
- 点划线逐行直扫（家具行误判，IoU 0.695→0.520）
- 柱格阵（lattice）门、OCR 梁号结构图门（误杀真柱）
- 002 整图旋转校正（逆变换数学已验证，但插值误差净负）
