import React from 'react'
import {RefreshCw,ChevronRight,ScanSearch} from 'lucide-react'
import {yuan,Hero} from './common'

const labels={stopped:'已终止定投',sip:'定投',profit:'止盈',trim:'减仓',exit:'退出',wait:'等待',pause:'暂缓',settle:'等回款或确认',cash:'保留现金',done:'已兑现'}
const pct=n=>n==null?'待更新':n.toFixed(2)+'%'
export function Decision({feed,form,refresh,busy,open,save}){
 const {config:c,mark:m,funds}=feed,d=m.decision,x=funds[d?.focus.code||c.code],active=m.schedules.filter(r=>!r.stopped),multi=active.length>1,none=!active.length
 if(!d)return <section className="box"><button onClick={refresh}>刷新今日决策</button></section>
 const selling=d.sale.length>0,buy=d.action==='sip'
 const prior=feed.history.find(a=>a.date<m.date && a.action)
 const changed=prior&&(prior.action!==d.action||prior.review!==m.review||prior.watch!==x.code)
 const tone=['exit','trim'].includes(d.action)?'alert':buy||['profit','done'].includes(d.action)?'green':'sky'
 const saleFee=d.sale.some(a=>a.fee==null)?null:d.sale.reduce((s,a)=>s+a.fee,0)
 const fee=buy?(d.newFees??m.review*d.focus.early):selling?saleFee:m.fees
 return <>
 <section className={'box today flight '+tone}>
 <div className="heading"><b className="flightLabel">今日决策　·　{labels[d.action]}</b><button disabled={busy} onClick={refresh}><RefreshCw size={14}/>{d.checkTime.slice(11,16)} 刷新</button></div>
 <div className="briefHead"><h1 aria-live="polite">{m.title}{buy?' '+yuan(m.review):''}</h1>
 <p>{selling?(d.full?'复核全部已确认份额':'计划减少约 '+yuan(d.cut)+' 市值'):none?'暂无进行中的定投':multi?('共 '+active.length+' 只 · 本期新增 '+yuan(m.review)):'本期新增 '+yuan(m.review)+'　·　'+x.sector+' '+x.code}</p>
 {changed&&<small>上次记录　{prior.date} · {prior.title} {prior.review>0?yuan(prior.review):''}</small>}<Hero small/></div>
 <div className="flightMetrics">{[['目标净赚',c.goal],['扣费后估算损益',m.net],['离目标还差',d.netGap],[buy?'新投短持赎回费':selling?'本次预计赎回费':'全部退出预计费用',fee]].map(([t,v])=><div key={t}><small>{t}</small><strong>{yuan(v)}</strong></div>)}</div>
 <div className="whyFlight"><b>为什么这样做</b><ul>{m.reasons.map(a=><li key={a}>{a}</li>)}</ul>
 {d.sale.map(s=><button className="flightSale" key={s.code} onClick={()=>open(s.code)}><b>{funds[s.code].name} · {s.code}</b><span>{s.warnings.length?'待核对':'测算赎回'} {s.quantity} / {s.held} 份</span><small>{s.warnings.length?s.warnings.join(' · '):'预计到手 '+yuan(s.proceeds)+' · 费用 '+yuan(s.fee)}　查看详情 ›</small></button>)}
 <div className="flightNext"><b>接下来　</b>{d.future}</div>
 {d.feeDrop&&<p><b>费率复核日 {d.feeDrop.day}</b>　若净值不变，届时全部赎回预计少付 {yuan(d.feeDrop.saving)}。期间净值可能下跌，实际费率请以平台为准。</p>}
 {!none&&<p>{multi?'本次重点复核':'关注'} {x.name} · {x.code}　净值日 {x.day}　{multi?'各基金复核日见上表':none?'仅监控，不新增定投':'每 '+active[0]?.interval+' 天复核'}</p>}
 <div className="flightDates">{selling?<span>赎回复核 {d.nextScan}</span>:!multi&&!none&&['wait','pause','sip'].includes(d.action)&&d.nextWindow<m.last&&<span>定投复核 {d.nextWindow} 09:00–14:45</span>}<span>退出预警 {m.last}</span><span>用款日 {c.due}</span></div>
 <details><summary>看懂这笔钱的风险和费用</summary>
 <p>若持仓和待确认申购连同本次新增一起下跌 {c.stress}%，扣除估算费用后，账户损益约 {yuan(d.afterStress)}。你填写的可承受亏损为 {yuan(c.loss)}，实际损失可能更大。</p>
 {d.required>0&&<p>假设资金不再变化，按现有持仓和本次新增金额粗算，离目标还需上涨约 {d.required}%。这个数字只衡量目标难度。</p>}
 {!none&&<p>近 5 / 20 个净值日回报 {pct(d.focus.r5)} / {pct(d.focus.r20)}。模型对未来 20 个净值日的中位估计为 {pct(d.focus.mid)}，偏弱情景为 {pct(d.focus.low)}。模型可能判断错误。</p>}
 <p>以平台实际确认日、到账日和费率为准。北京时间 14:45 是本站保守截止时间。按境内交易日预留 6 天，涉及跨境基金预留 10 天。未知费用或净值滞后时用「—」标记。</p>
 </details></div>
 <div className="actions"><button className="primary" onClick={()=>form('receipt')}>登记回执</button><button onClick={()=>form('edit')}>修改计划</button>{!none&&<button onClick={()=>open(x.code)}>查费用与操作步骤<ChevronRight size={15}/></button>}{m.schedules.length===1&&!c.stopped&&m.date>=c.next&&!selling&&!c.frozen&&!c.transit&&['sip','pause','wait'].includes(d.action)&&<button disabled={busy} onClick={()=>save({action:'skip',code:c.code})}>跳过本期</button>}</div>
 <small>按你的计划和已登记回执测算。只在实际操作后登记，本站不自动交易，不保证收益。{m.date} · {d.version}</small>
 </section></>
}
