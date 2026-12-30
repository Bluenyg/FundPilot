<div align="center">

<img src="frontend/public/pilot.svg" width="340" alt="FundPilot Logo — 戴着飞行护目镜的小狗乘纸飞机飞向金币" />

<h1>FundPilot</h1>

<p>
  <strong>面向个人小额资金的目标约束型基金定投监控、多模型机会观察、历史回放与研究账本系统</strong><br/>
  <sub>Goal-Based Mutual Fund SIP Monitor · Multi-Model Decision Engine (<code>target-2.0</code>) · Local-First Offline Inference</sub>
</p>

<p>
  <img src="https://img.shields.io/badge/Decision_Engine-target--2.0-3781ff?style=flat-square" alt="Decision Engine target-2.0" />
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/FastAPI-Single_Process-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-18-61dafb?style=flat-square&logo=react&logoColor=202c49" alt="React 18" />
  <img src="https://img.shields.io/badge/Models-Chronos--3%20%7C%20LightGBM%20%7C%20FinBERT-ffa43d?style=flat-square" alt="Offline ML Models" />
  <img src="https://img.shields.io/badge/Mode-Paper_Only_·_No_Auto_Trading-2bb88a?style=flat-square" alt="Paper Only" />
</p>

<p>
  <a href="#-核心亮点">核心亮点</a> ·
  <a href="#-系统全景架构">系统架构</a> ·
  <a href="#-核心决策框架与算法详解target-20">决策算法</a> ·
  <a href="#-历史回测与前瞻验证体系">回测与前瞻</a> ·
  <a href="#-快速开始">快速开始</a> ·
  <a href="#-核心-http-api">API 说明</a>
</p>

</div>

---

> [!CAUTION]
> **合规与使用边界声明**
> - 本项目仅用于个人情景测算、手工回执账本管理与站内复核提醒，**不连接任何真实交易平台或券商接口，不自动下单、不代客理财**。
> - 系统不收集真实证券/基金账户号、身份信息或支付凭证；演示环境请使用独立测试用户名和随机密码。
> - 所有压力预算约束与机器学习模型分位数均为研究与风控辅助工具，**不构成任何收益保证，亦不保证实际最大亏损不超过设定上限**；实际成交净值、开放日、费率分档与到账时间以销售渠道和基金公告为准。

---

## ✨ 核心亮点

| 维度 | 设计与工程实现 |
| :--- | :--- |
| **🧭 三层解耦决策架构** | 将 **市场客观观察（Layer 1）**、**多模型融合排序（Layer 2）** 与 **个人账户风控（Layer 3）** 彻底隔离：行情研究不受账户余额污染，高分模型也绝不能越过风险预算与条款门禁。 |
| **🛡️ 严格样本外门控（OOS Gating）** | 所有在线排序与试投信号必须先通过净化滚动验证（Purged Walk-Forward）并击败基线模型才允许启用；未通过验证的模型只展示实验指标，严禁参与线上决策。 |
| **💰 压力预算与九级确定性状态机** | 以可承受亏损、压力跌幅、保留现金、预留退出期和 FIFO 赎回费为硬约束，按 9 级严格优先级判定每日动作，支持多只定投基金共享现金与风险预算序贯扣减。 |
| **🔒 纯本地离线推理 & 单包交付** | Chronos-3 Base、LightGBM LambdaRank、中文 FinBERT、TabICLv2 全部本地 CPU 离线运行（SHA-256 权重校验，不上传用户数据）；前端经 `esbuild` 内联为单 HTML 响应（ETag + GZip + 严格 CSP）。 |

---

## 🗺️ 系统全景架构

FundPilot 覆盖 **80 只** 公开披露基金（划分为 **11 个板块组**：大盘与小盘、红利与国企、科技与通信、消费与农业、医药健康、金融与地产、制造与基建、能源与材料、海外与港股、黄金与商品、债券），前端提供 7 个核心驾驶舱视图：**每日监控、基金雷达、消息中心、历史回测、方案比较、复盘账本、模型实验**。

<p align="center">
  <img src="docs/assets/architecture.svg" width="100%" alt="FundPilot 系统全景架构图" />
</p>

---

## 🧠 核心决策框架与算法详解（`target-2.0`）

`target-2.0` 的核心理念是**“市场观察追求客观全面，账户执行坚持确定性风控”**。任何一笔复核建议都必须依次穿过三层漏斗与九级优先级状态机：

<p align="center">
  <img src="docs/assets/decision-flow.svg" width="100%" alt="target-2.0 三层解耦决策与九级风控状态机" />
</p>

---

### Layer 1：板块广度、点时新闻与基金状态识别

#### 1. 同日同组板块广度与 6 类阶段（`backend/outlook.py::sectors`）

按 11 个板块组聚合标的，仅纳入**数据新鲜、有效观测 ≥ 20 天、具备同日有效模型区间且对齐组内最新净值日**的产品。计算组内样本数 `n`、近 20 日上涨占比 `u / n`、近 5 日回报中位数 `med(r5)`、近 20 日回报中位数 `med(r20)`、Chronos 20 日预测中位数 `med(m20)` 以及低位回升数量 `n_rebound`：

| 板块阶段（按前端展示优先级） | 精确判定条件 |
| :--- | :--- |
| **低位分化回升** | `n ≥ 2`，不满足趋势延续，且 `n_rebound ≥ 2` 且 `3 × n_rebound ≥ n` |
| **趋势延续** | `n ≥ 2`，且 `med(r5) > 0`、`med(r20) > 0`、`u / n ≥ 60%`、`med(m20) > 0` |
| **短期回暖** | `n ≥ 2`，且 `med(r5) > 0` 且 `med(r20) ≤ 0` |
| **信号分化** | `n ≥ 2`，且 `med(r5) ≤ 0` 且 `med(r20) > 0`（或其他混合情形） |
| **仍在走弱** | `n ≥ 2`，且 `med(r5) ≤ 0` 且 `med(r20) ≤ 0` |
| **样本不足** | `n < 2` |

每个板块同时产出两类参考标的：**可投代表（`representative`）**从通过全部初筛的未终止标的中按 `(-risks, q10_20, peer_score, r20)` 选取；**观察焦点（`watch`）**按全池排名优先突出 `rebound`（低位回升观察）标的。

#### 2. 点时（Point-in-Time）新闻与公告匹配（`backend/outlook.py::match_news`）

- **防未来信息泄露**：严格校验 `published ≤ now` 且 `seen ≤ now`，财经标题窗口为近 **72 小时**，单基金公告窗口为近 **7 天**；强制校验 `https://` 链接，去除标点后去重。
- **基金交易公告解析**：正则识别暂停申购/定投/赎回、清算报告或终止基金合同（`BLOCK`），若存在更新的恢复公告（`RECOVER`）则解除拦截，否则直接触发交易警告。
- **中文 FinBERT 情绪增强（`research/news_tone.py`）**：本地离线运行 `yiyanghkust/finbert-tone-chinese`（SHA-256 校验 `model.safetensors`，关闭远程代码），计算情绪边际：

```math
\mathrm{margin} = P(\mathrm{Positive}) - P(\mathrm{Negative}) \in [-1, 1]
```

当 `margin < -0.5` 时，原本正则归类为「相关报道」的标题会自动升级为「风险线索」。

> [!NOTE]
> **新闻使用硬边界**：正面新闻**绝不触发买入**；负面风险线索仅用于同分打破，以及当近 72 小时风险线索 `≥ 2` 条且 Chronos 5 日预测中位数 `< 0` 时暂停新增。

#### 3. 单基金 60 日低位区与 6 阶段识别（`backend/opportunity.py::signal`）

基于近 60 个净值日的复权净值曲线 `C[t-59..t]`，计算区间分位 `position` 与高点回撤 `draw`：

```math
\mathrm{position} = \frac{C_t - \min(C)}{\max(C) - \min(C)} \times 100, \qquad \mathrm{draw} = \left(\frac{C_t}{\max(C)} - 1\right) \times 100
```

- **低位区（`lowZone`）**：`position ≤ 35%` 且 `draw ≤ -3%`（仅表示相对 60 日区间的回落状态，不代表底部确认）。
- **低位回升观察（`rebound`）**：处于 `lowZone`，`q50(20) > 0`，且 `q50(5) > 0` 或 `q50(60) > 0`。
- **6 阶段状态映射**：`等待更新` → `低位回升观察` → `低位待确认` → `趋势延续`（`q50(20) > 0` 且 `r20 > 0` 且 `r5 > 0`）→ `方向转暖`（`q50(20) > 0`）→ `方向偏弱`（`q50(20) ≤ 0`）。

---

### Layer 2：多模型离线推理、严格样本外门控与 Borda 融合排序

#### 离线模型矩阵总览

| 模型模块 | 算法与版本 | 输入 → 输出 | 样本外验证与启用门禁（Gating） | 线上职责 |
| :--- | :--- | :--- | :--- | :--- |
| `research/live_models.py` | **Chronos-3 Base** | 近 256 日对数收益 → 未来 5 / 20 / 60 日累计收益的 `q10 / q50 / q90` | 权重 SHA-256 校验；须对齐最新净值日且单调有限（`q10 ≤ q50 ≤ q90`） | 下行风险门禁、趋势确认与 Borda 基础分 |
| `research/recovery.py` | **LightGBM LambdaRank** (`recovery-2`) | 境内权益基金 41 维截面特征 → 未来 20 期相对收益排序分 | 4 个连续 240 日净化滚动块（Purged Walk-Forward）双级门禁 | 通过 `enabled` 参与 Borda 排序；通过 `reversal` 解锁 1/4 低位试投 |
| `research/sector_model.py` | **L2 正则逻辑回归** (`peer-logit-1`) | 8 维单品+同组特征 → 未来 20 日上涨概率 | 540 天时间外非重叠验证，Brier Score 须同时击败单品收缩先验与全池先验 | 仅在通过验证时参与板块代表基金同分排序 |
| `research/live_models.py` | **TabICLv2 + LightGBM** (`pilot-2.2`) | 8 维价格特征 + 方案编码 → 90 日达标/触线概率 | 400 天时间外验证集输出 Brier 对比 | 仅展示一次投入 vs 分批投入触线投票参考，**不触发决策** |
| `research/news_tone.py` | **中文 FinBERT** | 近 72h 财经标题 → 三分类概率与 `margin` | 权重 SHA-256 校验，本地离线推理 | 隐性风险线索识别与同分打破 |

#### 1. LightGBM LambdaRank 截面排序与净化滚动验证（`research/recovery.py`）

- **样本池与防穿越标签**：选取境内权益基金（剔除港股/恒生跨境标的），对齐 `005658` 净值日历且历史长度 `> 120` 日。信号日 `t` 收盘后才可见，故收益标签严格从 `t + 1` 起算至 `t + 21`（20 个净值日），按同日截面收益等分为 `0~4` 五档相关性标签。
- **4 折净化滚动验证（Purged Walk-Forward）**：
  - 取最近 960 个可用信号日分为 4 个连续 240 日区段，每段每隔 20 日抽取 12 个无重叠评估截面；
  - 训练截面每隔 5 日取样，并强制**训练标签结束日严格早于验证区段起点**（`end < before`），消除标签重叠泄露。
- **两级启用门禁**：
  1. **全池排序门禁（`enabled`）**：有效截面 `≥ 40`，且平均 Spearman Rank IC 大于 `0` 并高于 20 日动量基线的 Rank IC；
  2. **低位反转门禁（`reversal`）**：满足 `enabled`，且低位有效截面 `≥ 16`、至少 3 / 4 个区段超额收益为正、且低位组前 1/3 日均等权组合回报大于 `0` 并高于低位全组等权基准。

<details>
<summary><b>展开查看 LambdaRank 完整 41 维截面特征构成</b></summary>

1. **19 维单基金特征**（仅使用截至信号日 `t` 的公开净值）：
   - 多周期累计对数收益（7 维）：`1, 3, 5, 10, 20, 60, 120` 日
   - 滚动高点回撤（3 维）：`20, 60, 120` 日
   - 滚动区间位置（3 维）：`20, 60, 120` 日
   - 滚动收益波动率（3 维）：`5, 20, 60` 日
   - 动量差与微观结构（3 维）：`r5 - r20 / 4`、`vol5 / max(1e-4, vol20)`、近 20 日上涨天数占比
2. **3 维同组相对特征**：所属板块组 20 日收益中位数、组内上涨占比、相对板块超额 `r20 - med_group(r20)`
3. **19 维横截面分位秩**：将上述 19 维单基金特征在同日全池内做横截面百分位标准化

</details>

#### 2. 多尺度 Borda 排名融合（`backend/opportunity.py::rank_candidates`）

对所有数据新鲜、未终止且具备有效 5/20/60 日 Chronos 分位数的标的：

1. 计算各期限下行风险调整得分（最小分母保护 `0.25` 个百分点）：

```math
s_n = \frac{q_{50}^{(n)}}{\max\!\left(0.25,\; q_{50}^{(n)} - q_{10}^{(n)}\right)}, \qquad n \in \{5, 20, 60\}
```

2. 将各期限得分在同日可比池中映射为中点百分位秩 `p_n ∈ [0, 1]`；若 `recovery-2` 通过 `enabled` 门禁，追加其权益池排名百分位 `p_lgb = (M - rank) / max(1, M - 1)` 共同进入证据集合 `E`，等权平均并缩放到百分制：

```math
p_n(i) = \frac{\bigl|\{j : s_n(j) < s_n(i)\}\bigr| + 0.5 \cdot \bigl|\{j : s_n(j) = s_n(i)\}\bigr|}{N}
```

```math
\mathrm{score} = \mathrm{round}\!\left(100 \times \frac{1}{|E|} \sum_{e \in E} e,\; 1\right)
```

3. 最终排序键：`(-score, risks, -netTone, code)`（综合分降序 → 风险新闻数升序 → FinBERT 净情绪降序 → 基金代码升序）。

---

### Layer 3：标的准入初筛、压力预算数学模型与九级优先级状态机

#### 1. 标的硬门禁初筛（`backend/decision.py::inspect`）

任何标的进入可投候选前必须全部通过 4 组检查（赎回费分档拒绝任何缺口、重叠或月/年单位的外推）：

- **交易与条款门禁**：有效净值观测 `≥ 20` 天；净值日期与抓取时间新鲜；境内标的（排除跨境/港股/恒生自动建议）；公告完整且无未恢复的申赎暂停/清算公告；`开放申购` + `开放赎回` + `支持定投` + `无限额` + `T+1` 确认 + `0 申购费` + 已知定投起点及持有 0 天（`f_early`）与 20 天（`f_20`）的准确赎回费率。
- **扣费模型风险门禁**：同日有效 Chronos 20 日分位数满足 `q10(20) ≥ -stress` 且 `q50(20) > 0`，且计入 20 天持有期赎回费 `f_20` 后仍满足：

```math
\left(1 + \frac{q_{50}^{(20)}}{100}\right)(1 - f_{20}) > 1, \qquad \left(1 + \frac{q_{10}^{(20)}}{100}\right)(1 - f_{20}) \ge 1 - \frac{\mathrm{stress}}{100}
```

- **双路径入场条件**：
  - **趋势主路径（100% 计划上限）**：近 5 日与近 20 日回报同为正（`r5 > 0` 且 `r20 > 0`）；
  - **低位试投分支（25% 保守上限）**：仅当趋势路径未满足且标的处于 `lowZone` 时触发，须同时满足 `rebound = True`、Chronos 5/20/60 日中位数全正、`recovery-2` 同时通过 `enabled` 与 `reversal`、低位组标的 `≥ 3` 只且位于低位组前 1/3。

#### 2. 压力预算与动态可投额度数学模型（`backend/decision.py::decide`）

记压力跌幅 `s = stress / 100`（默认 `10%`，范围 `5%–60%`），现金 `cash`、保留现金 `reserve`、累计净入金 `principal`、容亏额 `loss`、安全缓冲 `buffer`、持仓市值 `value`、申购冻结 `frozen`、赎回在途 `transit`、按各持仓批次持有天数实时估算的退出费 `fees`：

```math
\mathrm{exposure} = \mathrm{value} + \mathrm{frozen}, \qquad \mathrm{wealth} = \mathrm{cash} + \mathrm{exposure} + \mathrm{transit}
```

```math
\mathrm{pnl} = \mathrm{wealth} - \mathrm{principal}, \qquad \mathrm{net} = \mathrm{pnl} - \mathrm{fees}
```

```math
\mathrm{remaining} = \max\bigl(0,\; \mathrm{loss} + \min(0, \mathrm{pnl}) - \mathrm{buffer} - \mathrm{fees}\bigr), \qquad \mathrm{excess} = \max\!\left(0,\; \mathrm{exposure} - \frac{\mathrm{remaining}}{s}\right)
```

扣除同日已排期其他定投预留的现金 `allocated` 与压力空间 `risk` 后，为新增份额预留压力跌幅与短持赎回费 `f_early`（向下取分）：

```math
\mathrm{free} = \max(0,\; \mathrm{cash} - \mathrm{reserve} - \mathrm{allocated}), \qquad \mathrm{space} = \max(0,\; \mathrm{remaining} - \mathrm{exposure} \cdot s - \mathrm{risk})
```

```math
\mathrm{cap} = \frac{1}{100}\left\lfloor 100 \cdot \min\!\left(\mathrm{free},\; \frac{\mathrm{space}}{s + f_{\mathrm{early}}}\right)\right\rfloor
```

```math
\mathrm{amount} = \frac{1}{100}\left\lfloor 100 \cdot \min(\alpha \cdot \mathrm{instalment},\; \mathrm{cap})\right\rfloor, \qquad \alpha \in \{0.25,\; 1.0\}
```

#### 3. 九级确定性优先级状态机（`decide`）

高优先级风控状态无条件压制低优先级买入信号：

| 优先级 | 动作 `action` | 触发条件 | 核心行为与护栏说明 |
| :---: | :---: | :--- | :--- |
| 1 | `done` | 无持仓、无冻结、无在途，且 `pnl ≥ goal` | 目标已以现金兑现，停止新增并核对用款期限 |
| 2 | `exit` / `settle` / `cash` | 到达退出预警日（境内前 6 个交易日，跨境前 10 个交易日）**或**触及亏损线（`pnl ≤ -loss`，永久不可逆锁死买入）**或**刚性/零容亏且仍有持仓 | 有持仓生成全额清仓方案（必要退出不等费率降档）；无持仓核对在途或保留现金 |
| 3 | `profit` | 有持仓、无冻结/在途，且扣费预计净收益 `net ≥ goal` | 提示整笔止盈复核（若仅账面达标而扣费未达标，则暂停新增） |
| 4 | `trim` | 有持仓、净值费率可信，且 `excess ≥ 0.01` 或 `cash < reserve` | 按 `cut = min(value, max(excess, reserve - cash + fees))` 生成减仓方案 |
| 5 | `settle` | 存在未确认申购（`frozen > 0`）或赎回在途（`transit > 0`） | 等待回执确认与到账，严禁重复交易或提前复投 |
| 6 | `stopped` | 该基金定投已手动终止 | 停止新增提示，继续监控已有持仓、现金与用款期限 |
| 7 | `pause` | 任一账户护栏（如超出 2026–2027 上交所休市表、距退出预警日不足 20 个交易日、低于定投起点）或 `inspect` 门禁未通过 | 暂缓新增并列出全部未通过原因 |
| 8 | `wait` | 全部条件通过，但未到复核日或不在北京时间交易日 `09:00–14:45` | 等待下一有效复核窗口并按届时数据重判 |
| 9 | `sip` | 全部检查通过且处于复核窗口 | 输出本期建议复核额（满额 / 缩量 / 1/4 试投），下单前人工核对公告与代码 |

#### 4. 多基金共享预算调度与退出精算

- **共享账本序贯调度（`backend/schedules.py::evaluate`）**：账户内所有定投共享同一份现金与压力容亏额度，按 `(next_review_date, creation_order)` 稳定排序逐一调用 `decide()`；仅当产生正向复核金额 `review > 0` 时，累加扣减后续基金的 `allocated += review` 与 `risk += review × (s + f_early)`。
- **按比例 + FIFO 减仓（`backend/decision.py::sale_plan`）**：跨产品按市值等比例分摊减仓额，单产品内按先进先出（FIFO）估算各批次赎回费，并自动遵循 `minSell`（最小赎回份额）与 `minKeep`（最低保留份额，不足则自动转为全额清仓）。
- **费率降档日与保本/目标参考净值（`next_fee_drop` & `outlook.py::thresholds`）**：假设净值不变扫描未来 30 天内首个赎回费下降交易日；将剩余批次折算为有效份额 `U_eff = Σ q_i (1 - r_i)`，反推保本净值与账户目标参考净值：

```math
U_{\mathrm{eff}} = \sum_{i} q_i (1 - r_i), \qquad \mathrm{NAV}_{\mathrm{be}} = \frac{\sum_i \mathrm{cost}_i}{U_{\mathrm{eff}}}, \qquad \mathrm{NAV}_{\mathrm{target}} = \frac{\mathrm{proceeds} + \mathrm{netGap}}{U_{\mathrm{eff}}}
```

---

## 📊 历史回测与前瞻验证体系

- **历史净值回放引擎（`backend/engine.py` & `backend/market.py`）**：通过 DuckDB 读取版本化 Parquet 快照（`005658` / `006382` / `012644`），同起点并行比较 4 策略（`cash` 保留现金、`once` 一次投入、`split` 等额分 3 批、`trend` 20 日趋势过滤），完整模拟次日受理、T+1 确认、T+3+delay 到账、分红、FIFO 短期费率（< 7 天默认 1.5%）、亏损触线与追踪止盈。
- **固定 90 天滚动基准研究（`research/benchmark.py`）**：36 月训练 + 6 月 Platt 校准 + 6 月验证 + 最长 6 月测试，对比逻辑回归与浅层 LightGBM，并用种子 `42` 进行 2,000 次按月分块 Bootstrap 检验；结果透明展示于前端「模型实验」页（当前未将该 90 天模型用于实盘决策）。
- **低位信号真实前瞻记录（`research/forward.py`）**：首次低位观察追加写入 `forward_checks` 表且**永不用事后数据覆写**，待记录日后满 20 个净值日涨跌幅自动结算毛收益。

---

## 📁 项目结构

<details open>
<summary><b>目录与核心模块说明</b></summary>

```text
FundPilot/
├── backend/                     # FastAPI 服务、三层决策引擎与历史回测内核
│   ├── main.py                  # 应用入口、CSP/GZip/限流中间件、前端单包内联、回测 API
│   ├── live.py                  # /live & /live/update 实时监控与回执写入（幂等 + 乐观锁）
│   ├── auth.py                  # Scrypt 密码派生与 HttpOnly / SameSite=Strict 会话管理
│   ├── decision.py              # target-2.0 初筛、压力预算、九级状态机、FIFO 减仓与降档日
│   ├── opportunity.py           # 6 阶段信号识别、离线模型挂载、Borda 多尺度排名融合
│   ├── outlook.py               # 点时新闻/公告匹配、板块广度划分、保本/目标净值反推
│   ├── schedules.py             # 多基金定投共享现金与压力预算的序贯调度器
│   ├── portfolio.py             # 80 只基金行情组装、手工回执状态机与 briefs 落盘
│   ├── engine.py / market.py    # DuckDB + Parquet 历史回放引擎与 4 策略对照
│   └── store.py / warehouse.py  # accounts.sqlite3 & live.sqlite3 (WAL) 持久化与审计
├── research/                    # 离线 ML 推理、样本外验证与前瞻跟踪
│   ├── live_models.py           # Chronos-3 Base + TabICLv2 + LightGBM
│   ├── recovery.py              # LightGBM LambdaRank 41 维截面排序与 4 折净化滚动验证
│   ├── sector_model.py          # 同组 8 维正则逻辑回归 (peer-logit-1)
│   ├── news_tone.py             # 中文 FinBERT 离线标题情绪打分
│   ├── forward.py               # 低位观察 20 期前瞻结算 (forward_checks)
│   └── benchmark.py             # 固定 90 天滚动折外基准实验
├── frontend/
│   ├── src/                     # React 18 驾驶舱与回测组件
│   └── public/                  # 样式与原创矢量 Logo (pilot.svg)
├── ops/                         # 数据抓取、定时刷新、Web 服务与隧道运维脚本
├── docs/                        # 专题文档（decisions.md / live.md / operations.md）与卡通架构 SVG
├── tests/                       # Python 单元测试与 Playwright 浏览器冒烟测试
├── requirements.txt             # Python 核心运行依赖
└── package.json                 # React / lucide-react / esbuild / Playwright 依赖与构建脚本
```

</details>

---

## 🚀 快速开始

### 1. 安装依赖与构建前端

```bash
# Python 运行环境（推荐 Python 3.11+，单进程 Uvicorn）
python -m venv .venv
.venv/bin/pip install -r requirements.txt

# 前端依赖与打包（产出 frontend/public/app.js）
npm ci
npm run build
```

### 2. 初始化数据、运行测试与启动服务

```bash
# 抓取历史回测 Parquet 快照与 80 只基金实时披露数据
.venv/bin/python -m ops.fetch
.venv/bin/python -m ops.feeds

# 运行全套后端单元测试（决策、风控、回测、接口、研究模型等）
.venv/bin/python -m unittest discover -s tests

# 运行固定 90 天离线基准实验
.venv/bin/python -m research.benchmark

# 启动 Web 服务（仅监听 http://127.0.0.1:18670）
bash ops/web.sh
```

<details>
<summary><b>离线模型权重配置 &amp; systemd 定时运维链路</b></summary>

1. **离线深度学习权重（可选，独立 `.ml` 环境）**：
   按 [docs/live.md](docs/live.md) 与 [docs/decisions.md](docs/decisions.md) 中锁定的修订版本与 SHA-256 校验值下载权重至 `models/chronos/`、`models/tabicl.ckpt` 与 `models/finbert-zh/`。模型缺失时系统自动阻断新增定投提醒，保证安全降级。
2. **定时刷新编排（`bash ops/live_timer.sh`）**：

| 定时任务 | 触发时间（Asia/Shanghai） | 执行内容 |
| :--- | :--- | :--- |
| `fundpilot-news.timer` | 每小时 `xx:05` | `ops.feeds --news` → `research.news_tone`（中文 FinBERT） |
| `fundpilot-quotes.timer` | 每日 `07:35, 09:35, 12:35, 14:35, 18:35, 21:35, 23:35` | `ops.feeds` → `news_tone` → `live_models` → `sector_model` → `recovery` → `forward` → `backend.portfolio` |
| `fundpilot-daily.timer` | 每日 `07:15` | 更新回测快照并登记次日起 90 天前瞻对照 |

`ops/refresh.sh` 内置 `flock` 防重入锁；任一离线模型超时或异常时，仍会继续执行 `backend.portfolio` 落盘最新风控评估并记录 `checks` 审计日志。

</details>

---

## 🔌 核心 HTTP API

> [!TIP]
> 所有写入接口仅接受同源 `application/json`（上限 8 KiB，限流 100 次/分钟），认证使用 Scrypt + `HttpOnly; SameSite=Strict` Cookie；状态变更接口强制校验 `Idempotency-Key`（冲突返回 `409`），`/live` 写入额外校验 `revision` 乐观锁防止并发覆盖。

| 方法与路径 | 用途 | 关键说明 |
| :--- | :--- | :--- |
| `POST /register` · `/login` · `/logout` | 账号注册、登录与登出 | 支持 `?start=1` 登录后直接返回聚合首屏数据 |
| `GET /health` | 匿名探活 | 返回当前已收录实时基金数与回测快照数 |
| `GET /start` | 首屏聚合加载 | 一次返回用户信息、压缩实时监控数据、最近计划/回放与研究报告 |
| `GET /live` | 实时监控与全池分析 | 支持 `compact=true&known=<hash>` 增量拉取；返回 `analysis`、`mark`、`history`、`journal`、`jobs` |
| `POST /live` · `/live/update` | 监控计划与手工回执写入 | 支持 `start`/`edit`/`budget`/`add_sip`/`edit_sip`/`remove_sip`/`stop`/`resume`/`skip`/`opening`/`deposit`/`withdraw`/`dividend`/`freeze`/`cancel`/`buy`/`sell`/`paid`/`undo`/`delete` |
| `GET /me` · `POST /plans` · `POST /simulate` | 回测方案创建与历史回放 | 需附 `Idempotency-Key`，支持 `cash`/`once`/`split`/`trend` 四策略对照 |
| `GET /decisions/{id}` · `/ledger/{id}` · `/research` | 不可变账本与研究报告 | 仅限本人访问对应计划与回放记录 |

---

## 📚 延伸文档与参考资料

- **项目内专题文档**：[docs/decisions.md](docs/decisions.md)（`target-2.0` 细则）· [docs/live.md](docs/live.md)（监控数据表与模型校验）· [docs/operations.md](docs/operations.md)（部署备份与研究登记）
- **方法与开源参考**：
  - 板块多尺度比较思路：[StockMixer (AAAI 2024)](https://ojs.aaai.org/index.php/AAAI/article/download/28681/29322)
  - 多来源事件信息约束：[FININ (Findings of EMNLP 2024)](https://aclanthology.org/2024.findings-emnlp.189/)
  - 预测与决策评估解耦：[FinBen (NeurIPS 2024)](https://proceedings.neurips.cc/paper_files/paper/2024/hash/adb1d9fa8be4576d28703b396b82ba1b-Abstract-Datasets_and_Benchmarks_Track.html)
  - 截面排序与时间划分：[Microsoft Qlib](https://github.com/microsoft/qlib) · [LightGBM](https://github.com/lightgbm-org/LightGBM)
  - 本地离线模型：[Chronos-3 Base](https://huggingface.co/amazon/chronos-3-base) · [TabICLv2](https://huggingface.co/jingang/TabICL) · [中文 FinBERT](https://huggingface.co/yiyanghkust/finbert-tone-chinese)
