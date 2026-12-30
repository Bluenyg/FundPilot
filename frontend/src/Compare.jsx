import {Coach,Term,guide,GuideButton} from './Guide'
import React,{useState} from 'react'
import {ShieldCheck,ChartColumn,Play,ChevronRight} from 'lucide-react'
import {labels,yuan} from './common'
export function Compare({plan:x,run,busy,edit}){
 const [strategy,choose]=useState('split'),[start,date]=useState(x.example||x.latest),[non,set]=useState(false)
 const {params:p,decision:d,scores}=x
 const keys=Object.keys(labels).filter(k=>k==='cash'||d.cap>=1)
 const selected=keys.includes(strategy)?strategy:'cash'
 const selectedAmount=selected==='cash'?0:selected==='once'?d.cap:Math.floor(d.cap*100/3)/100
 const stats=s=>non?s.independent:s
 const candidates=keys.filter(k=>k!=='cash'&&stats(scores[k]).n)
 const best=candidates.sort((a,b)=>stats(scores[b]).wins-stats(scores[a]).wins||stats(scores[b]).tail-stats(scores[a]).tail)[0]
 const safest=candidates.sort((a,b)=>stats(scores[b]).tail-stats(scores[a]).tail)[0]
 return <><div className="heading"><h1>模拟意见</h1><button onClick={edit}>调整目标<ChevronRight size={16}/></button></div>
 <section className="box verdict"><div className="eyebrow">{p.created} · 决策快照</div><h2><ShieldCheck/>{d.action}，暂缓新增</h2>
 <p>{d.reasons.join('。')}。现有现金 {yuan(p.capital)}，按现金零收益计算，到期仍差 {yuan(p.goal)}。{d.required!=null?'若动用 '+yuan(d.cap)+'，需净赚 '+d.required+'%。':''}</p>
 <div className="pills"><span>新增申请 ¥0.00</span><span>预计费用 ¥0.00</span><span>最晚申请估算 {d.last}</span><span>模型预测 · 证据不足</span></div></section>
 <section className="box"><div className="heading"><h2><ChartColumn/>历史方案比较</h2><label className="check"><input type="checkbox" checked={non} onChange={e=>set(e.target.checked)}/>仅看非重叠窗口</label></div>
 <p>{x.source.name} · {d.days} 天 · 每月首个净值日启动，包含未交易、触线和逾期账户。</p>
 <div className="scroll"><table><thead><tr>{['方案','限期净达标','平均损益','最差 5% 均值','触线 / 逾期','参与账户'].map(t=><th key={t}><Term name={t}/></th>)}</tr></thead><tbody>{keys.map(k=>{
 const s=stats(scores[k]);return <tr key={k} onClick={()=>choose(k)} className={selected===k?'chosen':''}><td><input type="radio" readOnly checked={k===selected}/> {labels[k]}</td><td>{s.n?s.wins+' / '+s.n+' · '+(100*s.wins/s.n).toFixed(1)+'%':'样本不足'}</td><td>{yuan(s.avg)}</td><td>{yuan(s.tail)}</td><td>{s.breach} / {s.late}</td><td>{s.traded}</td></tr>
 })}</tbody></table></div>
 <small>仅为样本频数，重叠窗口共享行情。未核验历史开放状态及渠道费率，不代表预测胜率。</small>
 {best&&<p>按你的目标，{labels[best]}在风险方案中达标次数最多（{stats(scores[best]).wins} 次，含并列），最差 5% 的账户平均损益为 {yuan(stats(scores[best]).tail)}。{safest!==best?'更在意尾部损失时，可对比'+labels[safest]+'，同口径平均损益为 '+yuan(stats(scores[safest]).tail)+'。':''}{stats(scores[best]).breach?'该方案曾触线，建议先降低模拟投入上限再比较。':'历史结果不保证未来风险可控。'}</p>}
 <div className="simulation"><div><h3>{labels[selected]} · 单次历史回放</h3><p>首笔上限 {yuan(selectedAmount)}，首笔压力损失 {yuan(selectedAmount*p.stress/100)}。{selected==='trend'?'20 日涨幅非正时跳过该笔。':selected==='split'?'全周期分三次，风控可能缩量。':''}</p></div>
 <label>历史起点<input type="date" value={start} min={x.first} max={x.latest} onChange={e=>date(e.target.value)}/></label>
 <button className="primary" disabled={busy||!start||start<x.first||start>x.latest} onClick={()=>run({plan:x.id,snapshot:p.snapshot,strategy:selected,start})}><Play size={16}/>模拟并记账</button></div>
 <details><summary>查看快照与计算假设</summary><p>数据来自天天基金，{x.source.count} 个净值日，截至 {x.source.end}。夜间信号次一净值日受理，T+1 确认，T+{3+p.delay} 回款。假设申购费为零，持有不足 7 天赎回费 {p.fee}%，满 7 天为零。现金分红按累计净值与单位净值差额变化估算。未来日期只排除周末，未扣除节假日。{p.trail?'采用回吐退出。':'达标即申请退出。'}</p><small>快照 {p.snapshot} · {x.engine} / {x.revision} · {d.status}</small>
 <p>选中方案分年净达标次数</p>{Object.entries(scores[selected].years).map(([y,s])=><span key={y}>{y} 年 {s.wins}/{s.n}　</span>)}</details></section></>
}
