# 日常监控 V2

登录后先填可用现金和已有份额成本之和，随后逐笔登记已有份额。每日监控按最新公开净值估值，账户仅依赖用户回执，未同步销售账户。原有目标回测、模拟账本和每日口径分开。不要输入平台账号、真实姓名或支付信息。独立密码仅用于本站。演示隧道有第三方 HTTPS 终止，生产使用前需自有域名、数据许可、访问控制和资质评估。

## 数据

data/live.sqlite3 使用 WAL，fund 为最新产品，releases 保留采集时间版本，navs 为日净值及涨幅，news 存标题和来源链接，inference 保存量化结果，checks 为任务状态。monitors 为用户当前设置和持仓，journal 保留幂等键、原始回执及变更前状态，briefs 保存每次检查。用 SQLite backup 接口连同 accounts.sqlite3、forward.sqlite3 分别备份。data/live 保存净值和费率原文的哈希归档。产品池见 ops/feeds.py。来源为东方财富及天天基金的公开披露页面。新闻只提供索引，公告标题缺失时退回来源摘要，不能充当获授权的商业数据流。

定时器 fundpilot-news 每小时 05 分更新新闻，fundpilot-quotes 在北京时间 07:35、12:35、18:35、21:35、23:35 更新全部产品状态及公告，净值日有变化时运行独立进程推理并按户生成复核记录。可用 systemctl --user start fundpilot-quotes.service 立即复核；journalctl --user -u fundpilot-quotes 查看日志。bash ops/live_timer.sh 安装定时器。模型缺失时不开放新增提醒。网站仅在站内显示，每日复核不会替用户执行或发送外部消息。

## 模型与边界

.ml 环境用 research/model-requirements.txt，PyTorch CPU 来自官方 CPU wheel 索引。models/chronos 下载 amazon/chronos-3-base 修订 b65dbfd2bd25406babf520e5da5a13a5e94beca2 的 config.json 和 model.safetensors。models/tabicl.ckpt 取 jingang/TabICL 修订 4dcd344ece2c00be9e831fdd35bed57b5ad83e19 的 tabicl-classifier-v2-20260212.ckpt。执行 .ml/bin/python -m research.live_models，权重校验值在代码内。本地数值推理不上传账户。Chronos-3 Base 对最近 256 个净值日对数收益预测 5、20、60 日总和的分位数。TabICLv2 和 LightGBM 在按披露涨幅构造的复权路径上，使用回测引擎的固定 90 天目标和触线标签，只比较一次及三次投入。训练结束与时间外评估隔离。未经前瞻验证，不提供个人精确成功概率。

风险预算只对自设计划做否决或缩量。估值与真实结算可能不同，复核日只按自然日，退出预警按普通基金 6、海外 10 个工作日预留，未覆盖节假日。卖出按 FIFO 手工确认，净回款到账单列。每次只允许一笔未确认申购。账户从登记日开始监控，不能还原建账前的触线历史。原始条款可能变化，复杂分档不估算费用。暂不接入真实下单、自动扣款、个人化代客投顾或自动新闻交易。
