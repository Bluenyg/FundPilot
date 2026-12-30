<p align="center">
  <img src="frontend/public/pilot.svg" width="360" alt="FundPilot Logo - 戴着飞行护目镜的小狗乘纸飞机飞向金币" />
</p>

<h1 align="center">FundPilot</h1>

<p align="center">
  <strong>面向个人小额资金的目标约束型基金定投监控、多模型机会观察、历史回放与研究账本系统</strong><br/>
  <sub>当前决策内核版本：<code>target-2.0</code> · 覆盖 80 只基金 / 11 个板块组 · 纯本地离线推理</sub>
</p>

> **合规与使用边界**
> - 本项目仅用于个人情景测算、持仓手账核对与站内复核提醒，**不连接任何真实交易平台或券商接口，不自动下单、不代客理财**。
> - 系统不收集真实证券/基金账户号、身份信息或支付凭证；演示环境请使用独立测试用户名和随机密码。
> - 所有风险预算约束与模型分位数均为研究与风控辅助工具，**不构成收益保证，也不保证实际亏损不超过设定上限**；实际成交净值、开放日、费率分档与到账时间均以销售渠道及基金公告为准。

---

## 目录

- [1. 系统总览与总体架构](#1-系统总览与总体架构)
- [2. 核心决策框架与算法详解（target-2.0）](#2-核心决策框架与算法详解target-20)
  - [2.1 三层解耦决策架构](#21-三层解耦决策架构)
  - [2.2 Layer 1：板块广度、点时新闻与基金状态识别](#22-layer-1板块广度点时新闻与基金状态识别)
  - [2.3 Layer 2：多模型离线推理、严格样本外门控与 Borda 融合排序](#23-layer-2多模型离线推理严格样本外门控与-borda-融合排序)
  - [2.4 Layer 3：标的准入初筛、压力预算数学模型与优先级决策机](#24-layer-3标的准入初筛压力预算数学模型与优先级决策机)
  - [2.5 多基金共享预算序贯调度与退出测算](#25-多基金共享预算序贯调度与退出测算)
- [3. 历史回测引擎与离线基准研究](#3-历史回测引擎与离线基准研究)
- [4. 功能模块与目录结构](#4-功能模块与目录结构)
- [5. 本地部署、运行与测试](#5-本地部署运行与测试)
- [6. 定时采集与离线推理运维链路](#6-定时采集与离线推理运维链路)
- [7. 核心 HTTP API 说明](#7-核心-http-api-说明)
- [8. 延伸文档与参考资料](#8-延伸文档与参考资料)

---

## 1. 系统总览与总体架构

FundPilot 覆盖 **80 只** 公开披露基金（划分为 **11 个板块组**，涵盖宽基、风格、行业、股票、混合、海外、商品与债券），前端提供 7 个核心视图：**每日监控、基金雷达、消息中心、历史回测、方案比较、复盘账本、模型实验**。

系统将数据采集、离线模型推理、规则风控决策与前后端交互严格分层，避免实时请求阻塞与模型信息泄露：

```mermaid
flowchart TD
    subgraph Data["1. 数据采集与存储层 (ops/ & data/)"]
        F["ops/feeds.py<br/>80只基金净值 / 条款费率 / 公告 / 72h财经标题"]
        DB[("data/live.sqlite3 (WAL)<br/>fund · navs · releases · news<br/>monitors · journal · briefs")]
        PQ[("Parquet 历史快照<br/>accounts.sqlite3 · forward.sqlite3")]
        F --> DB
    end

    subgraph ML["2. 离线推理与样本外验证层 (research/)"]
        NT["news_tone.py<br/>中文 FinBERT 标题情绪"]
        LM["live_models.py<br/>Chronos-3 Base (5/20/60日分位数)<br/>TabICLv2 + LightGBM (90日评估)"]
        SM["sector_model.py<br/>同组正则逻辑回归 peer-logit-1"]
        RC["recovery.py<br/>LightGBM LambdaRank 截面排序 recovery-2"]
        FW["forward.py<br/>低位观察 20 期前瞻结算 forward_checks"]
        DB --> NT & LM & SM & RC
        NT & LM & SM & RC --> DB
        DB --> FW --> DB
    end

    subgraph Decision["3. 三层决策与组合协调层 (backend/)"]
        L1["Layer 1: outlook.py<br/>点时新闻匹配 · 板块广度 · 保本/目标净值反推"]
        L2["Layer 2: opportunity.py<br/>6阶段信号识别 · 门控校验 · Borda 排名融合"]
        L3["Layer 3: decision.py<br/>硬门禁初筛 · 压力预算数学模型 · 9级状态机 · FIFO 减仓"]
        SCH["schedules.py & portfolio.py<br/>多基金共享现金/风险预算序贯调度 · 回执账本"]
        DB --> L1 --> L2 --> L3 --> SCH
    end

    subgraph Backtest["4. 历史回测与基准实验"]
        ENG["engine.py & market.py<br/>DuckDB + Parquet 4策略净值回放"]
        BM["research/benchmark.py<br/>90天滚动折外评估 & Bootstrap"]
        PQ --> ENG --> BM
    end

    subgraph App["5. Web 服务与前端交互 (FastAPI + React 18)"]
        API["main.py / live.py / auth.py<br/>单进程 Uvicorn · 幂等键 · 乐观锁 · CSP"]
        UI["frontend/src (esbuild 内联单包)<br/>每日监控 · 基金雷达 · 消息中心 · 回测与账本"]
        SCH & ENG --> API --> UI
    end
```

---

## 2. 核心决策框架与算法详解（`target-2.0`）

### 2.1 三层解耦决策架构

`target-2.0` 的核心设计原则是**将“市场客观观察”与“个人账户风控”彻底解耦**，同时对所有机器学习信号施加**严格时间外验证门禁（Out-of-Sample Gating）**——未经样本外验证通过的模型只展示研究数据，不参与线上排序或交易决策。

```mermaid
flowchart LR
    A["Layer 1: 市场与板块观察<br/>(outlook.py / opportunity.py)"] -->|"板块广度、低位区间、点时新闻情绪<br/>不受账户余额与交易限制影响"| B["Layer 2: 跨基金信号与融合排序<br/>(opportunity.py / research/)"]
    B -->|"Chronos 分位数风险收益比<br/>+ 通过验证的 LambdaRank 截面排名<br/>+ FinBERT 风险标题同分打破"| C["Layer 3: 个人账户约束与动作决策<br/>(decision.py / schedules.py)"]
    C -->|"硬门禁初筛 + 压力预算上限<br/>+ 上交所日历/退出窗口 + 9级优先级状态机"| D["输出可复核动作<br/>sip / wait / pause / trim / profit / exit / settle / done"]
```

---

### 2.2 Layer 1：板块广度、点时新闻与基金状态识别

#### 1. 同日同组板块广度与阶段划分（`backend/outlook.py::sectors`）

按 11 个板块组（`group`）聚合标的，仅纳入**数据新鲜、观测值 $\ge 20$ 天、具备同日有效模型区间且对齐组内最新净值日**的产品，统计组内样本数 $n$、20 日上涨占比 $u/n$、近 5 日回报中位数 $\tilde{r}_5$、近 20 日回报中位数 $\tilde{r}_{20}$、Chronos 20 日预测中位数 $\tilde{m}_{20}$ 以及低位回升数量 $n_{\text{rebound}}$：

| 板块阶段（按前端展示优先级） | 精确判定条件 |
| --- | --- |
| **低位分化回升** | $n \ge 2$，不满足趋势延续，且 $n_{\text{rebound}} \ge 2$ 且 $3 \cdot n_{\text{rebound}} \ge n$ |
| **趋势延续** | $n \ge 2$，且 $\tilde{r}_5 > 0 \;\land\; \tilde{r}_{20} > 0 \;\land\; u/n \ge 60\% \;\land\; \tilde{m}_{20} > 0$ |
| **短期回暖** | $n \ge 2$，且 $\tilde{r}_5 > 0 \;\land\; \tilde{r}_{20} \le 0$ |
| **信号分化** | $n \ge 2$，且 $\tilde{r}_5 \le 0 \;\land\; \tilde{r}_{20} > 0$（或其他混合情况） |
| **仍在走弱** | $n \ge 2$，且 $\tilde{r}_5 \le 0 \;\land\; \tilde{r}_{20} \le 0$ |
| **样本不足** | $n < 2$ |

每个板块另选出两类参考标的：
- **可投代表（`representative`）**：从组内通过全部初筛且未终止的标的中，按 `(-风险标题数, 20日模型下沿, 已验证peer得分, r20)` 最大化选取；
- **观察焦点（`watch`）**：按全池综合排名优先挑选处于 `rebound`（低位回升观察）的标的，便于研究跟踪（即使暂不可买）。

#### 2. 点时（Point-in-Time）新闻与公告匹配（`backend/outlook.py::match_news`）

- **防未来信息泄露**：仅读取 `published <= now` 且 `seen <= now` 的已采集记录，市场财经标题窗口为近 **72 小时**，单基金公告窗口为近 **7 天**；所有链接强制校验 `https://`，标题去除标点后去重。
- **基金公告解析**：通过正则识别暂停申购/定投/赎回、清算报告或终止基金合同（`BLOCK`），同时识别更新的恢复公告（`RECOVER`）；若仍处于受限状态，直接输出交易拦截警告。
- **中文 FinBERT 情绪增强（`research/news_tone.py`）**：
  - 本地离线运行 `yiyanghkust/finbert-tone-chinese`（SHA-256 校验 `model.safetensors`，关闭远程代码），计算标题情绪边际：
    $$\text{margin} = P(\text{Positive}) - P(\text{Negative}) \in [-1, 1]$$
  - 正则关键词匹配区分「风险线索 / 积极线索 / 相关报道」；若 FinBERT 给出 $\text{margin} < -0.5$，原本的「相关报道」自动升级为「风险线索」。
- **使用边界**：正面新闻**绝不触发买入**；风险线索仅用于同分打破，以及当近 72 小时风险线索 $\ge 2$ 条且 Chronos 5 日预测中位数 $< 0$ 时触发暂停新增。

#### 3. 单基金低位区间与 6 阶段识别（`backend/opportunity.py::signal`）

基于近 60 个净值日的复权回报曲线 $C_{t-59:t}$ 计算相对区间分位与高点回撤：
$$\text{position} = \frac{C_t - \min(C)}{\max(C) - \min(C)} \times 100\%, \qquad \text{draw} = \left(\frac{C_t}{\max(C)} - 1\right) \times 100\%$$
- **低位区定义（`lowZone`）**：$\text{position} \le 35\%$ 且 $\text{draw} \le -3\%$（不构成“抄底确认”，仅表示相对 60 日区间的回落状态）。
- **低位回升观察（`rebound`）**：处于 `lowZone`，且 Chronos 20 日中位数 $q_{50}^{(20)} > 0$，同时 5 日或 60 日中位数至少有一个 $> 0$。
- **6 阶段状态映射**：
  1. `等待更新`：缺少同日有效 $q^{(20)}$；
  2. `低位回升观察`：满足 `rebound`；
  3. `低位待确认`：处于 `lowZone` 但不满足 `rebound`；
  4. `趋势延续`：$q_{50}^{(20)} > 0 \;\land\; r_{20} > 0 \;\land\; r_5 > 0$；
  5. `方向转暖`：$q_{50}^{(20)} > 0$ 但短期/中期历史回报尚未全转正；
  6. `方向偏弱`：$q_{50}^{(20)} \le 0$。

---

### 2.3 Layer 2：多模型离线推理、严格样本外门控与 Borda 融合排序

#### 离线模型矩阵总览

| 模型模块 | 算法与权重 | 输入与输出 | 样本外验证与启用门禁（Gating） | 在决策中的职责 |
| --- | --- | --- | --- | --- |
| `research/live_models.py` | **Chronos-3 Base**（`amazon/chronos-3-base`） | 最近 256 个净值日对数收益 $\rightarrow$ 未来 5 / 20 / 60 日累计收益的 $q_{10}, q_{50}, q_{90}$ | 权重 SHA-256 校验；输出需对齐最新净值日、有限且单调有序（$q_{10} \le q_{50} \le q_{90}$） | 提供趋势/下行风险门禁与 Borda 排序基础分 |
| `research/recovery.py` | **LightGBM LambdaRank**（`recovery-2`） | 境内权益基金 41 维截面特征 $\rightarrow$ 未来 20 期相对收益排序分 | 4 个连续 240 日净化滚动块（Purged Walk-Forward）双级门禁（见下） | 通过全池门禁后参与 Borda 排序；通过低位门禁后解锁 1/4 试投分支 |
| `research/sector_model.py` | **L2 正则逻辑回归**（`peer-logit-1`） | 8 维单品+同组相对特征 $\rightarrow$ 未来 20 日上涨概率 | 540 天时间外非重叠验证，Brier Score 须同时低于收缩单品先验与全池先验 | 仅在通过验证时参与板块代表基金的同分排序 |
| `research/live_models.py` | **TabICLv2 + LightGBM**（`pilot-2.2`） | 8 维价格统计特征 + 方案编码 $\rightarrow$ 固定 90 天达标/触线概率 | 400 天时间外验证集输出 Brier 对比 | 仅展示一次投入 vs 分批投入的触线投票参考，**不直接触发下单** |
| `research/news_tone.py` | **中文 FinBERT**（`finbert-tone-chinese`） | 近 72h 公开财经标题 $\rightarrow$ 三分类概率与 `margin` | 权重 SHA-256 校验，纯本地离线推理 | 识别隐性风险标题，辅助同分打破与短线暂停 |

#### 1. LightGBM LambdaRank 截面排序与净化滚动验证（`research/recovery.py`）

- **样本池与日历对齐**：选取境内权益基金（宽基/行业/风格/股票/混合，剔除名称含“港股/恒生”的跨境标的），统一对齐 `005658` 的净值日历，要求单只基金历史长度 $> 120$ 个净值日。
- **41 维特征构造**（严格仅用截至信号日 $t$ 的公开净值）：
  - **19 维单基金特征**：1/3/5/10/20/60/120 日对数收益（7 维）、20/60/120 日高点回撤（3 维）、20/60/120 日区间位置（3 维）、5/20/60 日波动率（3 维）、短中期动量差 $r_5 - r_{20}/4$、波动率比 $\sigma_5 / \max(10^{-4}, \sigma_{20})$、近 20 日上涨天数占比（3 维）；
  - **3 维同组相对特征**：所属板块组 20 日收益中位数、组内上涨占比、相对板块超额 $r_{20} - \tilde{r}_{20,\text{group}}$；
  - **19 维横截面分位秩**：将上述 19 维单基金特征在同日全池内做横截面分位标准化。
- **标签与防穿越机制**：信号日 $t$ 收盘后才可见，因此入场严格从 $t+1$ 起算，持有 20 个净值日至 $t+21$，按同日真实收益等分为 `0~4` 五档相关性标签用于 `lambdarank` 训练。
- **4 折净化滚动验证（Purged Walk-Forward）**：
  - 取最近 960 个可用信号日划分为 4 个连续 240 日区段；每段每隔 20 日抽取 12 个无重叠评估截面；
  - 训练集每隔 5 日取样，并强制约束**训练样本的标签结束日严格早于对应验证区段起点**（`end < before`），杜绝标签重叠泄露。
- **两级启用门禁**：
  1. **全池排序门禁（`enabled`）**：总有效评估日期 $\ge 40$，且平均 Spearman Rank IC $> \max(0, \text{IC}_{\text{20日动量}})$；
  2. **低位反转门禁（`reversal`）**：在通过 `enabled` 的前提下，低位有效截面 $\ge 16$、至少 3 个区段相对低位等权基准有正超额、且低位组前 $1/3$ 日均组合平均回报 $> \max(0, \text{低位全组等权均值})$。

#### 2. 多尺度 Borda 排名融合（`backend/opportunity.py::rank_candidates`）

对所有数据新鲜、未终止且同时具备有效 5/20/60 日 Chronos 分位数的基金进行跨池比较：
1. 计算各期限的下行风险调整得分（以中位数到 10% 分位下沿的距离作为下行风险度量，最小分母保护为 $0.25$ 个百分点）：
   $$s_n = \frac{q_{50}^{(n)}}{\max\bigl(0.25,\; q_{50}^{(n)} - q_{10}^{(n)}\bigr)}, \quad n \in \{5, 20, 60\}$$
2. 将每个期限 $s_n$ 在当前可比池内映射为中点百分位秩 $p_n \in [0, 1]$：
   $$p_n(i) = \frac{|\{j : s_n(j) < s_n(i)\}| + 0.5 \cdot |\{j : s_n(j) = s_n(i)\}|}{N}$$
3. 若该基金具备通过 `enabled` 门禁的 `recovery-2` 截面排名 $r_{\text{lgb}} \in [1, M]$，追加第 4 项证据：
   $$p_{\text{lgb}} = \frac{M - r_{\text{lgb}}}{\max(1, M - 1)}$$
4. 对所有有效证据等权平均并缩放到百分制（保留 1 位小数）：
   $$\text{score} = \text{round}\left(100 \times \frac{1}{|E|}\sum_{e \in E} e,\; 1\right)$$
5. 最终排序键：`(-score, risks, -netTone, code)` —— 综合分降序，同分优先风险新闻少、FinBERT 净情绪高的标的。

---

### 2.4 Layer 3：标的准入初筛、压力预算数学模型与优先级决策机

#### 1. 标的硬门禁初筛（`backend/decision.py::inspect`）

任何标的若要进入可投入候选，必须同时通过以下 4 组检查（缺一不可，费率分档拒绝任何缺口、重叠或非自然日单位的外推）：

- **数据与交易条款门禁**：
  - 有效净值观测 $\ge 20$ 天；净值日期在允许时效内（境内最近 1 个交易日，海外最近 3 个交易日）且抓取时间距今 $\le 1$ 天；
  - 境内产品（跨境/港股/恒生需单独确认交易日与到账周期，不进入自动定投建议）；
  - 公告列表完整且无未恢复的暂停申赎/清算公告；
  - `开放申购` + `开放赎回` + `支持定投` + `无限额` + `T+1` 申赎确认 + `零申购费` + 已知定投起点 + 已知持有 0 天（$f_{\text{early}}$）与 20 天（$f_{20}$）的准确赎回费率。
- **模型区间与扣费风险门禁**：
  - 同日有效 Chronos 20 日分位数满足 $q_{10}^{(20)} \ge -\text{stress}$ 且 $q_{50}^{(20)} > 0$；
  - 计入 20 天持有期赎回费 $f_{20}$ 后仍需满足：
    $$\left(1 + \frac{q_{50}^{(20)}}{100}\right)(1 - f_{20}) > 1, \qquad \left(1 + \frac{q_{10}^{(20)}}{100}\right)(1 - f_{20}) \ge 1 - \frac{\text{stress}}{100}$$
- **新闻风险门禁**：若近 72 小时风险线索 $\ge 2$ 条且 $q_{50}^{(5)} < 0$，暂停新增并提示核实原文。
- **双路径入场门禁**：
  - **趋势主路径**：近 5 日与近 20 日回报同为正（$r_5 > 0 \land r_{20} > 0$）；
  - **低位试投分支（`trial`）**：仅当趋势路径未满足且标的处于 `lowZone` 时可触发，要求同时满足：`rebound = True`、Chronos 5/20/60 日中位数全为正、`recovery-2` 同时通过 `enabled` 与 `reversal` 门禁、当前低位组标的数 $\ge 3$ 且该基金位列低位组前 $1/3$。试投分支的**单期金额上限强制压缩至原定投额的 $1/4$**。

#### 2. 压力预算与动态可投额度模型（`backend/decision.py::decide`）

记压力跌幅参数 $s = \text{stress} / 100$（支持 5%–60%，默认 10%），账户现金 $\text{cash}$、保留现金 $\text{reserve}$、累计净入金 $\text{principal}$、可承受亏损 $\text{loss}$、安全缓冲 $\text{buffer}$、持仓市值 $\text{value}$、冻结申购 $\text{frozen}$、赎回在途 $\text{transit}$、按各持仓批次持有天数实时估算的当前退出费 $\text{fees}$：

1. **实时估值与净盈亏**：
   $$\text{exposure} = \text{value} + \text{frozen}, \qquad \text{wealth} = \text{cash} + \text{exposure} + \text{transit}$$
   $$\text{pnl} = \text{wealth} - \text{principal}, \qquad \text{net} = \text{pnl} - \text{fees}$$
2. **剩余容亏空间与超限市值**：
   $$\text{remaining} = \max\Bigl(0,\; \text{loss} + \min(0, \text{pnl}) - \text{buffer} - \text{fees}\Bigr)$$
   $$\text{excess} = \max\left(0,\; \text{exposure} - \frac{\text{remaining}}{s}\right)$$
3. **可用自由现金与剩余压力空间**（扣除同日已排期其他定投预留的 `allocated` 与 `risk`）：
   $$\text{free} = \max(0,\; \text{cash} - \text{reserve} - \text{allocated}), \qquad \text{stress\_space} = \max(0,\; \text{remaining} - \text{exposure}\cdot s - \text{risk})$$
4. **单只基金动态可投上限与本期建议额**（为新增份额预先预留压力跌幅 $s$ 与短持赎回费 $f_{\text{early}}$，向下取分）：
   $$\text{cap} = \frac{1}{100}\left\lfloor 100 \cdot \min\left(\text{free},\; \frac{\text{stress\_space}}{s + f_{\text{early}}}\right) \right\rfloor$$
   $$\text{amount} = \frac{1}{100}\left\lfloor 100 \cdot \min\bigl(\alpha \cdot \text{instalment},\; \text{cap}\bigr) \right\rfloor, \quad \alpha = \begin{cases} 0.25, & \text{低位试投分支} \\ 1.0, & \text{趋势主路径} \end{cases}$$

#### 3. 九级确定性优先级状态机（Decision State Machine）

`decide()` 按严格优先级自上而下判定当日动作（高优先级风控状态无条件压制低优先级买入信号）：

| 优先级 | 动作 `action` | 触发条件 | 核心行为与护栏说明 |
| :---: | :---: | --- | --- |
| 1 | `done` | 无持仓、无冻结、无在途，且 $\text{pnl} \ge \text{goal}$ | 目标已以现金兑现，停止新增并核对用款期限 |
| 2 | `exit` / `settle` / `cash` | 到达退出预警日（境内用款日前 6 个交易日，跨境前 10 个交易日）**或**历史/当日已触及亏损线（$\text{pnl} \le -\text{loss}$，永久不可逆锁死买入）**或**刚性用款/零容亏且仍有持仓 | 有持仓则生成**全额清仓方案**（必要退出不等待费率降档）；无持仓则核对在途或保留现金 |
| 3 | `profit` | 有持仓、无冻结/在途，且扣费后预计净收益 $\text{net} \ge \text{goal}$ | 提示整笔止盈复核（若仅账面达标而扣费未达标，则不触发止盈并暂停新增） |
| 4 | `trim` | 有持仓、净值与费率可信，且超限市值 $\text{excess} \ge 0.01$ 或 $\text{cash} < \text{reserve}$ | 按需减仓额 $\text{cut} = \min(\text{value}, \max(\text{excess}, \text{reserve} - \text{cash} + \text{fees}))$ 生成减仓计划 |
| 5 | `settle` | 存在未确认申购（`frozen > 0`）或未到账赎回（`transit > 0`） | 先等待回执确认与到账，严禁重复交易或提前复投 |
| 6 | `stopped` | 当前基金定投已手动终止 | 停止新增提示，但继续执行已有持仓、现金与用款日监控 |
| 7 | `pause` | 任一账户护栏（如超出 2026–2027 上交所休市日历、距退出预警日不足 20 个交易日、额度不足定投起点等）或标的 `inspect` 门禁未通过 | 暂缓本期新增，展示完整未通过原因列表与改善条件 |
| 8 | `wait` | 所有风控与信号均通过，但尚未到达复核日或不在北京时间交易日 **09:00–14:45** 窗口 | 等待下一有效交易窗口并按届时最新数据重新判断 |
| 9 | `sip` | 全部条件通过且处于有效复核窗口 | 给出本期建议复核金额（满额 / 预算缩量 / 1/4 低位试投），提示下单前人工核对公告与代码 |

---

### 2.5 多基金共享预算序贯调度与退出测算

- **多定投共享账本调度（`backend/schedules.py::evaluate`）**：
  - 账户内所有定投计划共享同一份 `cash`、`reserve` 和总压力容亏上限；
  - 每日评估时按 `(next_review_date, 添加顺序)` 稳定排序依次调用 `decide()`；
  - 只有当某只基金产生正向复核金额 `review > 0` 时，才累加扣减后续基金的 `allocated += review` 和 `risk += review * (s + f_early)`，不会修改已登记账面余额，确保多基金并发复核时总风险绝不突破账户上限。
- **按比例 + FIFO 减仓计划（`backend/decision.py::sale_plan`）**：
  - 多产品持仓按当前市值等比例分配减仓额；
  - 单产品内严格按 **先进先出（FIFO）** 计算各批次持有天数与赎回费，并自动校验 `minSell`（最低赎回份额）与 `minKeep`（最低保留份额）——若减仓后剩余份额低于最低保留份额，自动上调为该产品全额清仓。
- **费率降档日与保本/目标参考净值**：
  - `next_fee_drop`：假设净值不变，向前逐日扫描未来 30 个自然日内（且不超过退出预警日）首个能降低赎回费的交易日及预计节省金额；
  - `outlook.py::thresholds`：将某基金剩余各批次按各自赎回费率折算为有效份额 $U_{\text{eff}} = \sum_i q_i (1 - r_i)$，反推：
    $$\text{保本净值} = \frac{\sum_i \text{cost}_i}{U_{\text{eff}}}, \qquad \text{账户目标参考净值} = \frac{\text{当前预计净回款} + \text{账户净收益缺口}}{U_{\text{eff}}}$$

---

## 3. 历史回测引擎与离线基准研究

1. **历史净值回放引擎（`backend/engine.py` & `backend/market.py`）**
   - 通过 DuckDB 读取版本化 Parquet 快照（历史对照标的：`005658`、`006382`、`012644`），同起点并行比较 4 种规则策略：`cash`（保留现金）、`once`（一次投入）、`split`（等额分 3 批）、`trend`（20 日趋势过滤分批）。
   - 完整模拟次日受理、T+1 确认、T+3+delay 到账、现金分红、FIFO 短期赎回费（默认持有不满 7 天 1.5%）、亏损触线强制退出、追踪止盈与最晚退出窗口。
   - **历史净达标定义**：按时结算（无逾期在途/未清仓）、最终净收益 $\ge \text{goal}$ 且全周期从未触及亏损线的账户数除以全部启动账户数。
2. **离线滚动基准评估（`research/benchmark.py`）**
   - 固定 1,000 元、90 天、目标 20 元、容亏 30 元账户，按每月首个净值日滚动回放，采用 **36 个月训练 + 6 个月 Platt 校准 + 6 个月验证 + 最长 6 个月测试** 的无泄露切分，比较逻辑回归与浅层 LightGBM，并用随机种子 42 做 2,000 次按月分块 Bootstrap 检验（3 月 / 6 月块长）。
   - 结果归档于 `research/oof.json` 与 `research/report.json`，前端「模型实验」页透明展示——当前未将该 90 天预测模型用于实盘决策。
3. **低位信号前瞻验证表（`research/forward.py`）**
   - 每次模型刷新时将首次观察到的低位信号（`rebound` / `wait`）追加写入 `forward_checks` 表，**不以事后数据覆写首次记录**；待记录日之后经过完整 20 个净值日涨跌幅后自动结算毛收益，持续在前端反馈真实前瞻统计。

---

## 4. 功能模块与目录结构

```text
FundPilot/
├── backend/                     # FastAPI 后端与核心决策/回测引擎
│   ├── main.py                  # 应用入口、CSP/GZip/限流中间件、前端单包内联、回测接口
│   ├── live.py                  # /live、/live/update 实时监控与手工回执接口（幂等+乐观锁）
│   ├── auth.py                  # Scrypt 密码派生与 HttpOnly/SameSite=Strict 会话管理
│   ├── decision.py              # target-2.0 核心决策引擎（初筛、压力预算、8级状态机、FIFO减仓）
│   ├── opportunity.py           # 6阶段信号识别、离线模型挂载、Borda 多尺度排名融合
│   ├── outlook.py               # 点时新闻/公告匹配、板块广度与阶段划分、保本/目标净值反推
│   ├── schedules.py             # 多基金定投共享现金与压力预算的序贯协调器
│   ├── portfolio.py             # 80只基金行情组装、手工回执状态机、批量落盘 briefs
│   ├── engine.py                # 历史回测撮合引擎（FIFO、在途、追踪退出、净达标统计）
│   ├── market.py                # DuckDB 读取 Parquet 快照并生成同起点策略对照
│   ├── store.py                 # accounts.sqlite3（用户/会话/不可变回测记录与幂等表）
│   └── warehouse.py             # live.sqlite3（WAL）表结构迁移与审计日志
├── research/                    # 离线机器学习推理、样本外验证与前瞻跟踪
│   ├── live_models.py           # Chronos-3 Base（5/20/60日分位数）+ TabICLv2/LightGBM
│   ├── recovery.py              # LightGBM LambdaRank 41维截面排序与4折净化滚动验证
│   ├── sector_model.py          # 同组 8 维特征正则逻辑回归（peer-logit-1）
│   ├── news_tone.py             # 中文 FinBERT 离线标题情绪打分
│   ├── forward.py               # 低位信号首次记录与 20 期前瞻收益结算
│   └── benchmark.py             # 固定 90 天历史对照的离线滚动评估脚本
├── frontend/
│   ├── src/                     # React 18 源码（Cockpit/Decision/Schedules/Discovery/Outlook/Markets/Planner/Compare/Ledger/Guide 等）
│   └── public/                  # 样式、原创矢量插画与 esbuild 打包产物 app.js
├── ops/                         # 数据抓取、定时刷新、Web 启动与隧道脚本
│   ├── feeds.py                 # 80只基金公开净值、交易条款、公告与财经新闻抓取
│   ├── fetch.py                 # 回测 Parquet 历史快照抓取
│   ├── refresh.sh               # 全链路刷新编排（抓取 → FinBERT → 模型推理 → 排序 → 前瞻 → 账户评估）
│   ├── live_timer.sh            # 安装 systemd --user 定时任务（quotes & news）
│   ├── web.sh / install.sh / schedule.sh / tunnel.sh
├── docs/                        # 专题设计、边界与运维文档
│   ├── decisions.md             # target-2.0 三层决策、信号边界与复现说明
│   ├── live.md                  # 日常监控 V2 数据表、模型校验与操作约束
│   └── operations.md            # 服务器运维、数据假设与研究登记规范
├── models/                      # 本地离线权重目录（chronos / tabicl.ckpt / finbert-zh，不入库）
├── tests/                       # Python 单元测试（decision/controls/engine/live/outlook/research/api/speed）与 Playwright 浏览器冒烟测试
├── requirements.txt             # Python 依赖锁定清单
└── package.json                 # React / lucide-react / esbuild / Playwright 前端依赖
```

---

## 5. 本地部署、运行与测试

从项目根目录运行。服务端默认部署在单进程 Uvicorn（仅监听 `127.0.0.1:18670`），前端资源由 `backend/main.py` 自动内联打包为单 HTML 响应（带 ETag、GZip 与严格 CSP）。

### 1. 基础环境与前端构建

```bash
# Python 运行环境（部署环境为 Python 3.14 + Node 18，单进程 Uvicorn）
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install httpx

# 前端依赖与构建（产出 frontend/public/app.js）
npm ci
npm run build
```

> 如需运行本地离线深度学习推理（`Chronos-3 Base`、`TabICLv2`、`FinBERT-zh`），需在独立的 `.ml` 环境中安装 PyTorch CPU、Transformers、Chronos 与 TabICL，并按 [docs/live.md](docs/live.md) 与 [docs/decisions.md](docs/decisions.md) 的修订哈希下载权重至 `models/chronos/`、`models/tabicl.ckpt` 与 `models/finbert-zh/`。若权重缺失，系统会自动阻断新增定投提醒，保证安全降级。

### 2. 数据初始化、测试与启动

```bash
# 抓取回测 Parquet 快照与 80 只基金实时数据
.venv/bin/python -m ops.fetch
.venv/bin/python -m ops.feeds

# 运行全套后端单元测试（决策、风控、回测、接口、研究模型等）
.venv/bin/python -m unittest discover -s tests

# 运行固定 90 天离线基准实验（生成 research/oof.json 与 research/report.json）
.venv/bin/python -m research.benchmark

# 启动 Web 服务（默认 http://127.0.0.1:18670）
bash ops/web.sh
```

Windows 端可通过根目录的 `FundPilot-Local.cmd` 自动拉起 PuTTY 本地端口转发（`127.0.0.1:18670 -> 远端 127.0.0.1:18670`）并在探活成功后打开浏览器。

---

## 6. 定时采集与离线推理运维链路

生产环境通过 `systemd --user`（执行 `bash ops/live_timer.sh` 安装）调度 `ops/refresh.sh`（带 `flock` 防重入锁）：

| 定时任务 | 触发时间（Asia/Shanghai） | 执行内容 |
| --- | --- | --- |
| `fundpilot-news.timer` | 每小时 `xx:05` | `ops.feeds --news` 抓取最新财经标题与基金公告 $\rightarrow$ `research.news_tone` 离线运行中文 FinBERT 情绪打分 |
| `fundpilot-quotes.timer` | 每日 `07:35, 09:35, 12:35, 14:35, 18:35, 21:35, 23:35` | `ops.feeds` 更新 80 只基金净值/费率/公告 $\rightarrow$ `news_tone` $\rightarrow$ `live_models`（Chronos-3 + TabICLv2/LGBM）$\rightarrow$ `sector_model` $\rightarrow$ `recovery`（LambdaRank）$\rightarrow$ `forward` 前瞻结算 $\rightarrow$ `backend.portfolio` 按户重算并写入 `briefs` |
| `fundpilot-daily.timer` | 每日 `07:15` | 抓取回测快照并登记次日起 90 天前瞻对照（详见 [docs/operations.md](docs/operations.md)） |

任一模型进程超时或失败时，`ops/refresh.sh` 仍会继续执行 `backend.portfolio` 记录最新风控状态并写入 `checks` 审计表，避免因模型异常导致风控失明。

---

## 7. 核心 HTTP API 说明

- **安全与一致性约束**：
  - 所有写入接口仅接受同源 `application/json`（单请求上限 8 KiB，滑动窗口限流 100 次/分钟），认证采用 Scrypt 哈希 + `HttpOnly; SameSite=Strict` 会话 Cookie。
  - 状态变更接口强制校验 `Idempotency-Key`（重试幂等；同键绑定不同载荷返回 `409`）；`/live` 写入额外校验 `revision` 乐观锁，防止多标签页或后台定时任务并发覆盖。

| 方法与路径 | 用途 | 关键说明 |
| --- | --- | --- |
| `POST /register` / `POST /login` / `POST /logout` | 用户注册、登录与登出 | 支持 `?start=1` 登录后直接返回聚合首屏数据 |
| `GET /health` | 匿名探活 | 返回当前已收录实时基金数与回测快照数 |
| `GET /start` | 首屏聚合加载 | 一次性返回用户信息、压缩实时监控数据、最近计划/回放与研究报告 |
| `GET /live` | 获取实时监控与全池分析 | 支持 `compact=true&known=<hash>` 增量比对；返回 `analysis`（板块、排序、初筛、前瞻）、`mark`（多基金决策结果）、`history`、`journal`、`jobs` |
| `POST /live` / `POST /live/update` | 登记监控计划与手工回执 | 支持 `start`/`edit`/`budget`/`add_sip`/`edit_sip`/`remove_sip`/`stop`/`resume`/`skip`/`opening`/`deposit`/`withdraw`/`dividend`/`freeze`/`cancel`/`buy`/`sell`/`paid`/`undo`/`delete` 全部动作 |
| `GET /me` | 获取个人回测索引与目录 | 返回用户历史计划与模拟回放索引 |
| `POST /plans` | 创建历史回测目标方案 | 需附 `Idempotency-Key`，到期日限未来 7–365 天，返回 4 策略历史对照 |
| `POST /simulate` | 执行指定起点完整回放 | 需附 `Idempotency-Key`，绑定 `plan`、`snapshot`、`start` 与 `strategy`（`cash`/`once`/`split`/`trend`） |
| `GET /decisions/{id}` / `GET /ledger/{id}` | 读取不可变计划与回放账本 | 仅限本人访问 |
| `GET /research` | 读取离线基准研究报告 | 展示 `research/report.json` |

---

## 8. 延伸文档与参考资料

- **项目内专题文档**：
  - [docs/decisions.md](docs/decisions.md) — `target-2.0` 三层决策细则、验证口径与日历依据
  - [docs/live.md](docs/live.md) — 日常监控 V2 数据库表结构、模型权重校验与边界说明
  - [docs/operations.md](docs/operations.md) — 服务器部署、快照备份/回滚与研究登记规范
- **方法与开源参考**：
  - 板块多尺度比较思路参考 [StockMixer (AAAI 2024)](https://ojs.aaai.org/index.php/AAAI/article/download/28681/29322)
  - 多来源事件信息约束思路参考 [FININ (Findings of EMNLP 2024)](https://aclanthology.org/2024.findings-emnlp.189/)
  - 预测评估与决策评估解耦参考 [FinBen (NeurIPS 2024)](https://proceedings.neurips.cc/paper_files/paper/2024/hash/adb1d9fa8be4576d28703b396b82ba1b-Abstract-Datasets_and_Benchmarks_Track.html)
  - 截面因子与 LambdaRank 时间划分参考 [Microsoft Qlib](https://github.com/microsoft/qlib) 与 [LightGBM](https://github.com/lightgbm-org/LightGBM)
  - 离线模型权重：[Chronos-3 Base](https://huggingface.co/amazon/chronos-3-base)、[TabICLv2](https://huggingface.co/jingang/TabICL)、[中文 FinBERT](https://huggingface.co/yiyanghkust/finbert-tone-chinese)
