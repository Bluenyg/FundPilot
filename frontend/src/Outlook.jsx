import {Scenario} from './Scenario'
import React,{useState} from 'react'
import {ChartNoAxesCombined,Newspaper,Compass} from 'lucide-react'
import {yuan} from './common'
const pct=n=>Number.isFinite(n)?(n>0?'+':'')+n.toFixed(2)+'%':'待更新'
const price=n=>Number.isFinite(n)?n.toFixed(4):'待确认'
const phases={
 '低位分化回升':'多只基金仍在低位，但模型预期出现回升。先看下行风险。',
 '趋势延续':'短中期同向，先检查费用、预算与风险情景。',
 '短期回暖':'近 5 日回升，先看低位候选的预测是否一致。',
 '信号分化':'同组表现或模型方向不一致，暂不追涨。',
 '仍在走弱':'短中期都偏弱，等待趋势改善。',
 '样本不足':'可比样本过少，暂不判断方向。'
}
function Story({item}){
 return <a className="lensStory" href={item.url} target="_blank" rel="noreferrer"><span>{item.tone?'FinBERT '+item.tone.label+' · ':''}{item.tag} · {item.source} · {item.published.slice(0,16)}</span>{item.headline} ↗</a>
}
export function SectorBoard({feed,open,compare}){
 const [expanded,toggle]=useState(false)
 const {funds,analysis}=feed
 const groups=[...(analysis?.groups||[])].sort((a,b)=>b.recovering-a.recovering),strong=groups.filter(g=>g.phase==='趋势延续').length
 const hidden=new Set(feed.mark?.schedules?.filter(s=>s.stopped).map(s=>s.code))
 return <section className="box watchFlight sectorPanel" id="sectors">
 <div className="heading"><h2><ChartNoAxesCombined/>01　板块方向</h2><button onClick={()=>toggle(!expanded)}>{expanded?'收起':'查看全部 '+groups.length+' 组'}</button></div>
 <p>扫描 {Object.keys(funds).length} 只基金 · {groups.length} 组。{strong} 组趋势延续，{analysis.order.filter(k=>analysis.checks[k].rebound).length} 只处于低位且预测转暖。先看市场方向，再核对个人条件。</p>
  <div className="sectorGrid">{groups.slice(0,expanded?groups.length:3).map(g=>{
 const f=funds[g.watch],idea=analysis.checks[g.watch]
 const ok=g.phase==='趋势延续'||g.phase==='低位分化回升'
 const visible=g.codes.filter(k=>!hidden.has(k))
 return <article key={g.group} className={'sectorCard '+(ok?'positive':'')}>
 <div><b>{g.group}</b><span>{g.phase}</span></div>
 <small>近 20 日上涨 {g.up} / {g.n} 只　{g.day}</small>
 <progress className="trendWidth" value={g.up} max={g.n} aria-label="近20日上涨占比"/>
 <div className="sectorNumbers">{[['近 5 日',g.r5],['近 20 日',g.r20],['模型 20 日',g.mid]].map(([t,n])=><div key={t}><small>{t}</small><b>{pct(n)}</b></div>)}</div>
 <p>{phases[g.phase]}</p>
 <small>低位 {g.lows} 只 · 其中回升观察 {g.recovering} 只</small>
 {f?<button onClick={()=>open(f.code)}>{idea.phase} · {f.sector} {f.code} ›<small>{idea.trade.length?'交易条件受限 · 仅观察':idea.errors.length?'信号待确认':'通过产品初筛'} · 20 日中位 {pct(idea.mid)}</small></button>:<small>暂无包含完整多周期预测的可选样本</small>}
 <button className="compareGroup" onClick={()=>compare(g.group)}>比较这个板块的基金 ›</button>
  {g.event&&<Story item={g.event}/>}
 {!!visible.length&&<details><summary>查看组内基金</summary>{visible.map(k=><button key={k} onClick={()=>open(k)}>{funds[k].sector} · {k}　{pct(funds[k].r20)} ›</button>)}</details>}
 </article>})}</div>
 {!groups.length&&<p>缺少同日净值或模型结果，等待数据更新。</p>}
 <details><summary>板块是怎么比较的？</summary><p>每组只统计最新同一净值日、数据有效的样本。近 5 日和 20 日回报取组内中位数，模型列取各基金 20 日预测中位数的中位数。至少两只样本、三项均为正且近 20 日上涨占比不低于 60%，标为趋势延续。至少两只且三分之一以上样本出现低位回升信号时，可标为低位分化回升。先按低位回升观察数量，再按阶段、上涨比例和近 20 日回报排序。</p>
 <p>优先展示低位回升候选，若没有则展示组内综合排名靠前的基金。即使交易受限仍可研究。已终止定投的产品不作为候选。行业分组包含不同指数，样本可能重叠，趋势可能反转。</p></details>
 </section>
}

export function FundLens({feed,code,open,preferred,onChoose}){
 const {analysis,config:c,mark:m,funds}=feed
 const [chosen,pick]=useState(preferred||'')
 const rows=m?.schedules||[]
 const active=rows.filter(r=>!r.stopped)
 const stopped=new Set(rows.filter(r=>r.stopped).map(r=>r.code))
 const held=new Set(m?.positions.map(r=>r.code))
 const options=Object.keys(funds).filter(k=>!stopped.has(k)||held.has(k))
 const k=code||(options.includes(chosen)?chosen:active.find(r=>r.review)?.code||active[0]?.code||[...held][0]||'')
 const f=funds[k],a=analysis?.checks[k],r=rows.find(r=>r.code===k)
 const t=m?.thresholds?.[k],sale=m?.decision.sale.find(v=>v.code===k)
 const reasons=r&&!r.stopped?r.reasons:a?.errors||[]
 const has=held.has(k),off=r?.stopped
 const peer=f?.peer
 const extras=f?.events
 const urgent=['profit','exit','trim','done','settle','cash'].includes(m?.decision.action)
 const status=off?'已终止，不再新增':urgent?m.title:r?.review?(has?'可复核本期加仓 ':'可复核首次建仓 ')+yuan(r.review):r?r.title:reasons.length?'暂缓建仓':'通过产品初筛，等待计划复核'
 const cta=r?.review?'先核对当日交易状态和实际费用。':off?'恢复后再按新复核日判断。':urgent?m.decision.future:!r?'设置定投日期和金额后再核对账户条件。':'到期且条件满足时才提示金额，未通过则继续等待。'
 return <section className="box lens" id={code?undefined:"personalLens"}>
 <h2><Compass/>{code?'建仓与退出参考':'03　个人决策'}</h2>
 {!code&&<label>选择想了解的基金<select aria-label="分析基金" value={k} onChange={e=>{pick(e.target.value);onChoose?.(e.target.value)}}><option value="" disabled>选择基金查看条件</option>{options.sort((a,b)=>Number(rows.some(r=>r.code===b))-Number(rows.some(r=>r.code===a))).map(k=><option key={k} value={k}>{k} · {funds[k].sector} · {funds[k].name}</option>)}</select></label>}
 {f&&a?<><p>{f.name} · {k}　净值 {price(f.price)}（{f.day}）</p>
 <div className="signalNote"><b>{a.phase}</b><span>{a.position==null?'60 日区间不足':'60 日区间位置 '+a.position+'% · 距高点 '+pct(a.draw)}</span><span>5 / 20 / 60 日预测中位　{pct(a.short)} / {pct(a.mid)} / {pct(a.long)}</span></div>
 {a.rebound&&!a.confirmed&&(a.r5<=0||a.r20<=0)&&<p className="studyOnly">低位且部分预测转暖，仅进入研究观察。{!analysis.experiment?.reversal?'当前排序模型未通过验证，低位试投关闭。':'还要核对同组排名、各周期方向与个人风险预算。'}</p>}
 <div className="lensSteps"><article><small>01　什么时候开始</small><h3>{status}</h3>
 {r&&!off&&r.window&&r.window<m.last&&!urgent&&<b>下次复核 {r.window} 09:00–14:45</b>}
 <p>{cta}</p>
 {!!reasons.length&&<ul>{reasons.map(t=><li key={t}>{t}</li>)}</ul>}
 <p>近 5 / 20 个净值日 {pct(a.r5)} / {pct(a.r20)}。模型对未来 20 日的中位估计 {pct(a.mid)}，偏弱情景 {pct(a.low)}。</p>
 <details><summary>建仓需要哪些条件？</summary><p>趋势路径要求近 5 日和 20 日回报为正。低位试投路径要求排序模型验证通过、位于低位组前 1/3，且 5、20、60 日模型中位数均为正，金额不超过计划的 1/4。两条路径都要 20 日中位估计覆盖赎回费，计费后下沿不低于 −{c?.stress??10}%。再核对交易限制、公告、零申购费、持有 20 天后的赎回费和定投起点 {yuan(a.minimum)}。账户还要留出现金、压力预算和退出时间。</p></details>
 </article><article><small>02　什么时候考虑卖出</small><h3>{sale?m.title:has?'持仓退出条件':'尚未登记这只基金的持仓'}</h3>
 {sale&&<p>{sale.warnings.length?sale.warnings.join(' · '):'测算赎回 '+sale.quantity+' 份，预计到手 '+yuan(sale.proceeds)}</p>}
 {t?<><b>剩余份额扣费损益 {yuan(t.gain)}</b><p>按当前费率，剩余份额保本净值约 {price(t.breakEven)}。{t.target!=null&&m.decision.netGap>0?'若只有这只基金变动，净值约到 '+price(t.target)+' 时，账户才可能达到净赚 '+yuan(c.goal)+' 的目标。':''}</p></>:has?<p>净值、费率或赎回状态待确认，暂不估算退出价。</p>:<p>实际建仓后登记确认日期、成本和份额，才能测算扣费后的保本净值。</p>}
 {c?<p>账户扣费后预计收益达到 {yuan(c.goal)} 时复核止盈。若先触及亏损线 {yuan(c.loss)}，或到退出预警日 {m.last}，优先核对退出。预算超限时复核减仓。</p>:<p>先设定账户目标、容亏和用款日，才可判断止盈与风险退出条件。</p>}
 <small>按公开费率和已披露净值估算。费率会变化，无法预知哪一天一定盈利。</small></article></div>
 <Scenario key={k} f={f} a={a} initial={r?.instalment}/>
 <div className="lensNews"><b><Newspaper size={17}/> 新闻与公告参考</b>
 {extras?.items.length?extras.items.map(i=><Story key={i.url} item={i}/>):<small>近 72 小时未匹配到相关报道，也没有命中重点公告。覆盖有限。</small>}
 <small>按基金代码查公告，按行业关键词关联新闻。已标注 FinBERT 的标题由本地中文模型识别语气，未标注时按关键词处理。两条以上不同风险标题与 5 日预测偏弱同时出现时暂缓新增。积极标题不能单独触发买入，标题含义请核对原文。</small></div>
 {peer&&<details><summary>同组基金模型验证 · {peer.enabled?'仅辅助同分排序':'未通过基准，不参与排序'}</summary>
 <p>预测未来 20 个净值日累计回报是否为正。{peer.split} 至 {peer.until} 前共 {peer.n} 个留出样本。Brier 误差越低越好，模型 {peer.brier}，单只基金历史频率基准 {peer.base}，全体频率基准 {peer.pooled}。当前基金池可能有存续偏差，结果未计交易费用，不代表策略收益。</p></details>}
 {!code&&<button className="primary" onClick={()=>open(k)}>查看费用和基金详情 ›</button>}</>:<p>选择一只基金，查看建仓条件、退出门槛和相关新闻。</p>}
 </section>
}
