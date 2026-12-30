import React,{useState} from 'react'
import {Wallet,CalendarDays,Trash2,PauseCircle,PlayCircle} from 'lucide-react'
import {yuan} from './common'

const names={cash:'调整可用现金',stop:'终止定投',resume:'恢复定投',delete:'删除监控计划'}
export function PlanBar({config:c,form,busy}){
 return <section className="planBar box" aria-label="资金与计划管理">
 <div><Wallet size={21}/><div><small>可用现金</small><strong>{yuan(c.cash)}</strong></div>
 <button disabled={busy} onClick={()=>form('cash')}>调整现金</button></div>
 {c.additional?.length>0?<div><CalendarDays size={21}/><div><small>每日监控已开启 · 定投中 {[c,...c.additional].filter(r=>!r.stopped).length} 只</small><b>账户目标 {yuan(c.goal)} · 用款日 {c.due}</b></div><button onClick={()=>form('edit')}>账户设置</button></div>:<div><CalendarDays size={21}/><div><small>每日监控已开启 · {c.stopped?'定投已终止':c.instalment?'定投复核已启用':'每期金额为零'}</small>
 <b>{c.stopped?'继续跟踪持仓与风险':('每 '+c.interval+' 天复核 · 每期 '+yuan(c.instalment))}</b></div>
 {!c.stopped&&<button disabled={busy} onClick={()=>form('stop')}><PauseCircle size={16}/>终止定投</button>}</div>}
 <button className="erasePlan" disabled={busy} onClick={()=>form('delete')}><Trash2 size={16}/>{c.additional?.length>0?'删除全部监控计划':'删除监控计划'}</button>
 </section>
}

export function PlanForm({mode,feed,close,save,busy}){
 const [snapshot]=useState(()=>({config:feed.config,revision:feed.revision}))
 const {config:c,revision}=snapshot,today=feed.asof.slice(0,10)
 const [target,setTarget]=useState(''),[next,setNext]=useState(c.next>today&&c.next<=c.due?c.next:today),[confirm,setConfirm]=useState('')
 const cash=mode==='cash',resume=mode==='resume',remove=mode==='delete',stale=revision!==feed.revision
 const delta=Math.round(+target*100)-Math.round(c.cash*100),amount=Math.abs(delta)/100
 const net=(Math.round(c.principal*100)+delta)/100
 const invalid=stale||busy||(cash&&(!target||!delta||amount>10000000))||(resume&&(today>=c.due||!c.instalment||!next||next<today||next>c.due))||(remove&&confirm!=='删除')
 function submit(e){
 e.preventDefault()
 if(invalid)return
 const payload=cash?{action:delta>0?'deposit':'withdraw',amount}:resume?{action:mode,next}:remove?{action:mode,confirm}:{action:mode}
 save({...payload,code:c.code,revision})
 }
 return <form className="box planForm" onSubmit={submit}>
 <div className="heading"><h2>{names[mode]}</h2><button type="button" onClick={close} disabled={busy}>返回</button></div>
 <p>{feed.funds[c.code].name} · {c.code} <span>用款日 {c.due}</span></p>
 {cash?<><div className="planAmount">当前可用现金 <strong>{yuan(c.cash)}</strong></div>
 <label>调整后的可用现金（元）<input autoFocus name="balance" type="number" required step=".01" min="0" inputMode="decimal" placeholder="输入希望显示的现金余额" value={target} onChange={e=>setTarget(e.target.value)}/></label>
 {target!==''&&<div className="planPreview" role="status">{!delta?'余额没有变化':<><b>{delta>0?'追加本金':'外部提款'} {yuan(amount)}</b>　净入金将变为 {yuan(net)}。本次调整不计入投资损益。
 {net<0&&<p>累计提款将超过累计入金，净入金会显示为负数。</p>}
 {amount>10000000&&<p>单次调整最多 1,000 万元。</p>}
 {+target<c.reserve&&<p>调整后低于保留现金 {yuan(c.reserve)}，可能暂停新增或提示减仓。请核对计划。</p>}
 </>}</div>}
 <p>适用于把资金转入或转出这份计划。若因买卖、分红或回款而改变余额，请用「登记回执」，避免重复记账。这里只改本站记录。</p></>:remove?<><div className="deleteWarning"><b>删除后无法撤销</b><p>将停止本账户全部 {(c.additional?.length||0)+1} 只基金的监控，清除现金、持仓、登记流水和每日决策记录。登录账号和历史回测会保留。</p>
 <p>现金 {yuan(c.cash)} · 持仓 {c.lots.length} 批 · 申购冻结 {yuan(c.frozen)} · 赎回在途 {yuan(c.transit)}</p>
 {(c.lots.length>0||c.frozen>0||c.transit>0)&&<b>仍有持仓或未结算款项，请先核对并保留所需记录。</b>}</div>
 <p>只想停止新增时，选择「终止定投」即可。删除不会赎回基金或取消销售平台的扣款。</p>
 <label>请输入“删除”确认<input name="confirm" autoComplete="off" value={confirm} required onChange={e=>setConfirm(e.target.value)}/></label></>:<>
 <div className="planPreview">每期 {yuan(c.instalment)} · 每 {c.interval} 天复核</div>
 {resume?<><p>从选定日期重新检查定投条件，不补投已跳过的期数，保留历史风险记录。</p>
 {today>=c.due||!c.instalment?<p className="error">请返回「修改计划」，先设置未来的用款日和大于零的每期金额。</p>:<label>重新开始复核的日期<input name="next" type="date" required min={today} max={c.due} value={next} onChange={e=>setNext(e.target.value)}/></label>}</>:<p>停止本站的定投提示。已登记的现金、持仓、流水和定投设置会保留。每日继续检查风险、止盈与用款时间，之后可以恢复定投。</p>}
 <p>此操作仅影响 FundPilot。若在销售平台签约了自动扣款，需到该平台单独管理。</p></>}
 {stale&&<p className="error">账户已更新，请返回后重新核对。</p>}
 <div className="actions"><button type="submit" disabled={invalid} className={remove?'confirmErase':'primary'}>{cash?'确认调整':remove?(c.additional?.length>0?'确认删除全部监控计划':'确认删除监控计划'):'确认'+names[mode]}</button><button type="button" disabled={busy} onClick={close}>取消</button></div>
 </form>
}
