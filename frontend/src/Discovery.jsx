import React,{useState} from 'react'
import {ArrowRight,ChartNoAxesCombined,ListFilter,Compass} from 'lucide-react'
import {SectorBoard,FundLens} from './Outlook'

const fmt=x=>Number.isFinite(x)?(x>0?'+':'')+x.toFixed(2)+'%':'待更新'
function Validation({analysis}){
 const e=analysis.experiment
 const forward=analysis.forward||[]
 return <details className="validation"><summary>查看模型验证和上线后跟踪结果</summary>
 {e?<><p><b>LightGBM 排序模型 · {e.enabled?'参与综合排序':'仅保留研究结果'}</b>　截至 {e.day}，覆盖 {e.count} 只同日境内权益基金。按时间先后做了四轮训练与检验，每轮都只使用当时已有完整结果的训练样本。</p>
 <p>在 {e.dates} 个检验日，模型排名与后续涨跌排名平均相关性为 {e.ic}，只按过去 20 日涨幅排序为 {e.trendIC}。正数表示靠前的基金之后通常表现更好。{e.enabled?'通过整体排序门槛。':'未超过零和动量基准，不用于个人投入。'}</p>
 <div className="evalCards"><div><small>低位组前 1/3</small><strong>{fmt(e.selectedMean)}</strong></div><div><small>全部低位样本</small><strong>{fmt(e.baseMean)}</strong></div><div><small>领先轮次</small><strong>{e.wins} / 4</strong></div></div>
 <p>{e.lowDates} 个有至少 3 只低位基金的检验日，选出 {e.picked} 条记录。从信号后的下一个净值日开始，比较之后 20 个净值日的平均回报，先按日等权再跨日平均。使用当前基金池回看历史，存在存续偏差，未计交易费用、开放状态与到账延迟。只检验排序模型，不能当作整套策略业绩。</p>
 {e.folds.map(v=><small key={v.start}>{v.start} 至 {v.end}　低位组前 1/3 相对整组差值 {v.excess==null?'无样本':v.excess+' 个百分点'}</small>)}</>:<p>排序模型尚无匹配版本，仅使用可用的预测区间。</p>}
 <p><b>上线后跟踪</b>　每日保留每只基金同一净值日的首次低位记录。从记录日期之后首个披露净值起算，满 20 个净值日再填入实际涨跌。</p>
 {forward.length?forward.map(t=><small key={t.signal}>{t.signal==='rebound'?'低位回升观察':'低位待确认'} · {t.n} 条，已到期 {t.completed} 条，{t.completed?'平均涨跌 '+fmt(t.mean):'等待后续净值'}</small>):<small>暂无记录</small>}
 </details>
}
function CompareFunds({feed,group,setGroup,inspect}){
 const {analysis:a,funds}=feed
 const [filter,change]=useState('全部'),[page,more]=useState(6)
 const all=a.order||[]
 const keys=all.filter(k=>!group||funds[k].group===group)
 const filtered=keys.filter(k=>{const r=a.checks[k];return filter==='全部'||(filter==='低位回升'?r.rebound:filter==='低位待确认'?r.lowZone&&!r.rebound:!r.errors.length)})
 return <section className="box compareFunds" id="opportunities">
 <div className="heading"><h2><ListFilter/>02　基金比较</h2>
 <select aria-label="按板块比较" value={group} onChange={e=>{setGroup(e.target.value);change('全部');more(6)}}><option value="">全部板块</option>{a.groups.map(g=><option key={g.group}>{g.group}</option>)}</select></div>
 <p>按风险调整后的多周期预测排序。排名衡量相对表现，靠前也可能亏损。点开任意一行查看建仓、退出和新闻依据。</p>
 <div className="scopes">{['全部','低位回升','低位待确认','通过初筛'].map(x=><button key={x} aria-pressed={filter===x} onClick={()=>{change(x);more(6)}}>{x}</button>)}</div>
 <div className="researchHead"><span>基金与板块</span><span>60 日区间位置</span><span>20 日预测中位</span><span>20 日偏弱情景</span><span>当前状态</span></div>
 {filtered.slice(0,page).map(k=>{
 const x=funds[k],r=a.checks[k]
 return <button key={k} className="researchRow" onClick={()=>inspect(k)}>
 <span><b>{x.sector} · {k}</b><small>{x.group} · {x.day}</small></span>
 <span><small>区间位置</small>{r.position==null?'—':r.position+'%'}<progress max="100" value={r.position||0}/></span>
 <span><small>20 日中位</small>{fmt(r.mid)}</span><span><small>偏弱情景</small>{fmt(r.low)}</span>
 <span><b>{r.phase} ›</b><small>{r.trade.length?'交易条件受限':r.errors.length?'仅观察':'通过产品初筛'}</small></span>
 </button>})}
 {!filtered.length&&<p className="planPreview">本组暂无符合该条件的样本。可切换「全部」查看其他走势。</p>}
 {filtered.length>page&&<button className="more" onClick={()=>more(page+10)}>继续查看 · 剩余 {filtered.length-page} 只</button>}
 <details><summary>本次可比 {all.length} 只，为什么有些基金排在前面？</summary>
 <p>对 5、20、60 个净值日的 Chronos 预测，分别用中位收益除以中位数与偏弱情景的差值，分母最低 0.25 个百分点。将各周期排名折算为百分位，取平均。经时间外验证的排序模型才可加入，近似同分时先看风险标题数和 FinBERT 语气。已终止、过期或缺少完整预测的记录不参与排名。</p>
 <p>60 日位置表示净值回报曲线在近期最低与最高点之间的位置。位置不超过 35% 且从高点下跌至少 3% 记为低位。20 日模型中位数为正，且 5 日或 60 日也为正，列入低位回升观察。低位不等于估值便宜，也不能确认已见底。</p></details>
 <Validation analysis={a}/>
 </section>
}
export function Discovery({feed,open}){
 const [group,filter]=useState(''),[choice,pick]=useState(''),[visit,reset]=useState(0)
 const low=feed.analysis.order.filter(k=>feed.analysis.checks[k].rebound)
 function go(id){requestAnimationFrame(()=>document.getElementById(id)?.scrollIntoView({block:'start'}))}
 function compare(group){filter(group);reset(x=>x+1);go('opportunities')}
 function inspect(k){pick(k);go('personalLens')}
 return <>
 <div className="discoveryNav">{[[ChartNoAxesCombined,'板块方向','sectors'],[ListFilter,'基金比较','opportunities'],[Compass,'个人决策','personalLens']].map(([Icon,title,id])=><button key={id} onClick={()=>go(id)}><Icon size={18}/>{title}<ArrowRight size={15}/></button>)}</div>
 {low.length>0&&<div className="reboundStrip"><b>低位回升观察 · {low.length} 只</b>{low.slice(0,4).map(k=><button key={k} onClick={()=>inspect(k)}>{feed.funds[k].sector}　{k} ›</button>)}<small>点开看依据，观察信号不代表可以建仓。</small></div>}
 <SectorBoard feed={feed} open={inspect} compare={compare}/>
 <CompareFunds key={visit} feed={feed} group={group} setGroup={filter} inspect={inspect}/>
 <FundLens key={choice+':'+visit} feed={feed} open={open} preferred={choice} onChoose={pick}/>
 </>
}
