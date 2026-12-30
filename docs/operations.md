# 运行与复核

项目可部署于任意本地目录（例如 `/path/to/FundPilot`），使用当前登录用户的 systemd 用户服务。网站仅绑定 127.0.0.1，tunnl.gg 采用专用 SSH 密钥的 stable 模式，不启用请求检查器。隧道断开后自动重试，免费线路有提示页、空闲和时长限制。公网并非私网，任何获得地址的人均可注册，请勿上传敏感资料。测试版没有找回密码、商业级防滥用或多机容灾。

    systemctl --user status fundpilot-web fundpilot-tunnel fundpilot-daily.timer
    journalctl --user -u fundpilot-web -u fundpilot-daily -n 60
    curl -fsS http://127.0.0.1:18670/health
    systemctl --user restart fundpilot-web
    systemctl --user disable --now fundpilot-tunnel

最后一条命令关闭公网。重新发布用 systemctl --user enable --now fundpilot-tunnel。安装脚本为 bash ops/install.sh 和 bash ops/schedule.sh，依赖 .private/tunl 与 .private/known_hosts，跨机部署时重新创建密钥、校验主机公钥，并在 tunnl.gg 绑定。切勿共享私钥。用户已启用 linger，SSH 退出后仍运行。

## 数据和假设

天天基金公开净值文件 https://fund.eastmoney.com/pingzhongdata/{code}.js ，标的为 005658、006382、012644。限个人研究，未获得商业再分发授权。数据以原始文件、Parquet 及 JSON 元数据保存。day 为净值日，price 为单位净值，event 为估算的每份分红，available 为当晚可见的研究假设，fetched 为实际抓取时间。没有公告级精确发布时间。历史复权差的增量按当日现金分红处理。分红权属、再投和实际到账未核实。没有使用未来价格填补空档。

每日北京时间 07:15 抓取截至前日的快照，失败时保留旧目录并写审计，不覆盖历史账户绑定版本。保留旧版原始文件和 Parquet，清理前核查 records 及 cohorts 的引用。监控 data 目录占用和 timer，剩余磁盘低于 2 GiB 时更新停止。备份使用 SQLite 在线 backup 接口分别复制 accounts.sqlite3 和 forward.sqlite3，再备份原始数据和对应代码，单独保管密钥。回滚优先在独立目录从 git 的稳定提交重建、跑测试，停服务后切换并核查账本，避免直接覆盖账户数据。

现金零利息，金额和份额按两位舍入。最低申购 1 元，申购费 0，未满 7 天赎回费默认 1.5%，满 7 天为零，适用于研究情景。按净值日历次日受理，之后 1 个净值日确认，赎回受理后 3 个净值日到账，可添加延迟。没有核验各渠道历史费率、暂停申赎、清盘和实际回款，未来估算仅跳过周末。部分赎回和拒单为引擎测试能力，网页默认全额确认及整体清仓。未来新增、真实持仓导入、自动下单均未开放。交易流水金额列显示各阶段相关金额，不可直接求和。

## 研究登记

首轮固定 1,000 元、90 天、净目标 20 元、容亏 30 元，无追加。历史窗口每月首次净值日启动。滚动折按同一日历切分，训练 36 个月、校准 6 个月、验证 6 个月、测试最长 6 个月，排除跨越边界的标签。逻辑回归与浅层 LightGBM 仅用固定账户下的价格特征和计划编码。每折从验证期规则中选对照，按月分块抽样 2,000 次，随机种子 42。折外预测及可靠性分组见 research。预训练模型、事件特征、多重校正、等暴露诊断仍未验收，不能据此推出模型优越性。

每日任务另在 forward.sqlite3 登记次日起 90 天四种规则对照，首次观察到的价格与哈希保留，窗口成熟后复算。该表不含注册用户资料。策略代码版本变化需人工复核。初始样本未成熟，尚无真实前瞻结论。后续模型需独立校准和风险验证，主指标配对区间下界大于零、触线和尾部损失等不恶化后才进入下一阶段。历史缺口、公告和模拟规则差异仍需专项复核。
