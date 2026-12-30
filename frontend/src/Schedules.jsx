import React,{useState} from 'react'
import {Layers,Plus} from 'lucide-react'
import {yuan} from './common'

export function ScheduleBoard({feed,form,open,busy,save}){
 const {mark:m,config:c,funds}=feed, rows=m.schedules
 if(!rows)return null
 const codes=new Set(rows.map(r=>r.code))
 const other=[...new Set([...c.lots.map(l=>l.code),...Object.keys(c.pending||{}),...Object.keys(c.proceeds||{})])].filter(k=>funds[k]&&!codes.has(k))
 const previous=[...new Set(feed.journal.filter(r=>['start','edit'].includes(r.action)).map(r=>r.code))].filter(k=>funds[k]&&!codes.has(k)&&!other.includes(k))
 const current=rows.filter(r=>!r.stopped),archive=rows.filter(r=>r.stopped),multi=rows.length>1
 return <section className="box sipBoard">
 <div className="heading"><h2><Layers/>我的定投 · {current.length} 只</h2><button disabled={busy||codes.size===Object.keys(funds).length} className="primary" onClick={()=>form('add_sip')}><Plus size={16}/>新增定投</button></div>
 {current.length>1&&<div className="sipSummary"><b>今日可复核合计 {yuan(m.review)}</b><span>共用现金和风险预算。先看复核日，日期相同按添加顺序分配。</span></div>}
 {!current.length&&<p className="sipEmpty">暂无进行中的定投。已登记持仓和风险仍在监控中。</p>}
 <div className="sipRows">{current.map(r=>{
 const code=r.code, f=funds[code],pending=c.pending?.[code]??(c.pendingCode===code?c.frozen:0),transit=c.proceeds?.[code]||0
 return <article className="sipRow" key={code} data-fund={code}>
 <div className="sipInfo"><button className="sipName" onClick={()=>open(code)}>{f.name}<small>{code} · {f.sector} · 净值 {f.day}</small></button>
 <div><small>每 {r.interval} 天</small><b>{yuan(r.instalment)}</b></div>
 <div><small>下次复核</small><b>{r.stopped?'已终止':r.window>=m.last?'先核对用款':r.window}</b></div>
 <div><small>持仓市值</small><b>{yuan(r.value)}</b></div>
 <div><small>今日可复核</small><b>{yuan(r.review)}</b></div></div>
 <div className="sipFoot"><details><summary className={r.review?'canReview':''}>{r.stopped?'已终止定投':r.title}</summary><ul>{r.reasons.map(a=><li key={a}>{a}</li>)}</ul></details>
 <div className="sipTools">
 <button onClick={()=>form('receipt',code)}>登记回执</button>
 <button onClick={()=>form('edit_sip',code)}>修改定投</button>
 {!r.stopped&&m.date>=r.next&&!pending&&!transit&&['sip','wait','pause'].includes(r.action)&&<button disabled={busy} onClick={()=>save({action:'skip',code})}>跳过本期</button>}
 {multi&&<><button onClick={()=>form(r.stopped?'resume':'stop',code)}>{r.stopped?'恢复定投':'终止定投'}</button><button onClick={()=>form('remove_sip',code)}>移除</button></>}
 </div></div>
 {!!(pending||transit)&&<small>申购待确认 {yuan(pending)} · 赎回待到账 {yuan(transit)}</small>}
 </article>})}</div>
 {archive.length>0&&<details className="sipArchive"><summary>已终止的定投 · {archive.length} 只</summary>
 <p>不计入进行中的定投。恢复前不会再提示新增。若有持仓，仍会监控风险和止盈。</p>
 {archive.map(r=><div className="sipFoot" key={r.code} data-archived={r.code}><div><b>{funds[r.code].name}</b><small>{r.code} · 每 {r.interval} 天 {yuan(r.instalment)} · 持仓 {yuan(r.value)}</small></div>
 <div className="sipTools"><button onClick={()=>form('resume',r.code)}>恢复定投</button><button onClick={()=>form('edit_sip',r.code)}>修改设置</button>{multi&&<button onClick={()=>form('remove_sip',r.code)}>移除</button>}</div></div>)}</details>}
 {other.length>0&&<div className="extraSips"><b>其他持仓或在途基金 · 未设定投</b>{other.map(k=><button key={k} onClick={()=>form('add_sip',k)}>＋ {funds[k].name} · {k}</button>)}</div>}
 {previous.length>0&&<details className="extraSips"><summary>曾经关注的其他基金 · 未启用</summary>{previous.map(k=><button key={k} onClick={()=>form('add_sip',k)}>＋ {funds[k].name} · {k}</button>)}</details>}
 <small>保存即开始监控。到了复核日，交易日 09:00–14:45 之间条件通过才提示金额。确认买入或跳过本期后，该基金才进入下一期。本站不自动扣款。</small>
 </section>
}

export function ScheduleForm({feed,mode,code,save,busy,close}){
 const [original]=useState(feed)
 const rows=original.mark.schedules,c=original.config,edit=mode==='edit_sip',remove=mode==='remove_sip'
 const today=feed.asof.slice(0,10),row=rows.find(r=>r.code===code)
 const [fund,setFund]=useState(code||''),[amount,setAmount]=useState(row?.instalment??c.instalment)
 const [interval,period]=useState(row?.interval??c.interval),[next,setNext]=useState(row?.next>today&&row.next<=c.due?row.next:today)
 const stale=feed.revision!==original.revision
 const submit=e=>{
 e.preventDefault()
 if(stale||busy)return
 save({action:mode,code:fund,revision:original.revision,...(remove?{confirm:'删除'}:{interval,instalment:Number(amount),next})})
 }
 return <form id="startPlan" onSubmit={submit} className="box planForm sipForm">
 <div className="heading"><h2>{remove?'移除单只定投':edit?'修改定投':'新增定投'}</h2><button type="button" onClick={close}>返回</button></div>
 {remove?<div className="deleteWarning"><b>{feed.funds[fund].name} · {fund}</b><p>仅移除这只基金的定投安排。已登记持仓、现金和历史记录保留，持仓仍监控风险。不会赎回或停止外部扣款。</p></div>:<>
 <label>定投基金<select name="fund" required disabled={edit} value={fund} onChange={e=>setFund(e.target.value)}><option value="">选择一只基金</option>
 {Object.values(feed.funds).filter(x=>edit?x.code===code:!rows.some(r=>r.code===x.code)).map(x=><option value={x.code} key={x.code}>{x.code} · {x.sector} · {x.name}</option>)}</select></label>
 <label>每期计划金额（元）<input name="instalment" type="number" required min=".01" step=".01" max="10000000" value={amount} onChange={e=>setAmount(e.target.value)}/></label>
 <label>复核周期<select name="interval" value={interval} onChange={e=>period(+e.target.value)}>{[7,14,30].map(n=><option key={n} value={n}>每 {n} 天</option>)}</select></label>
 <label>下次复核日<input type="date" required name="next" min={today} max={c.due} value={next} onChange={e=>setNext(e.target.value)}/></label>
 <div className="planPreview">账户可用现金 {yuan(c.cash)} · 保留现金 {yuan(c.reserve)} · 用款日 {c.due}<br/>所有基金共用账户目标与预算。{row?.stopped?'保存后仍为已终止状态，请单独恢复。':'保存不会立即买入，也不会替换其他定投。'}</div>
 {today>=c.due&&<p className="error">请先修改账户用款日。</p>}</>}
 {stale&&<p className="error">账户已更新，返回后请重新核对。</p>}
 <div className="actions"><button disabled={busy||stale||(!remove&&today>=c.due)} className={remove?'confirmErase':'primary'}>{remove?'确认移除':edit?'保存定投':'确认新增定投'}</button><button type="button" onClick={close}>取消</button></div>
 </form>
}
