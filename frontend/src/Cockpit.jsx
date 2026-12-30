import {ScheduleBoard,ScheduleForm} from './Schedules'
import {PlanBar,PlanForm} from './PlanControls'
import {Decision} from './Decision'
import {Discovery} from './Discovery'
import {Coach,Term,guide,GuideButton} from './Guide'
import React,{useState,useEffect} from 'react'
import {Wallet,Target,CalendarDays,ShieldCheck,ArrowRight,ClipboardList,ChevronRight,RefreshCw,Radio,BellRing,CheckCircle2,Undo2} from 'lucide-react'
import {api,yuan,add,Hero} from './common'
import {Markets,News,Model,Strip,Product,clock} from './Markets'
const actions={opening:'建账时已有持仓',freeze:'申购申请冻结',buy:'申购确认',cancel:'拒单或取消解冻',sell:'赎回确认',paid:'赎回到账',deposit:'追加本金',withdraw:'外部提款',dividend:'现金分红',undo:'撤销上一笔'}
const titles={...actions,add_sip:'新增定投',edit_sip:'修改定投',remove_sip:'移除定投',budget:'修改账户目标',start:'开启监控',edit:'更新设置',skip:'跳过本期',stop:'终止定投',resume:'恢复定投'}
function options(feed){const funds=Object.values(feed.funds)
 return [...new Set(funds.map(x=>x.group))].map(g=><optgroup key={g||'其他'} label={g||'其他'}>{funds.filter(x=>x.group===g).map(x=><option key={x.code} value={x.code}>{x.sector} · {x.code} {x.name}</option>)}</optgroup>)}
function Setup({feed,code,save,busy,close}){
 const c=feed.config,today=feed.asof.slice(0,10),multi=c?.additional?.length>0
 const [data,set]=useState(c?{...c,code:c.code,next:c.next<today?today:c.next}:{amount:1000,goal:20,loss:30,stress:10,interval:30,instalment:100,buffer:0,reserve:700,next:today,due:add(today,90),code:code||'005658',rigid:false})
 function field(k,title,type='number',min=0){return <div className="learnField"><Term name={title.split('（')[0]}>{title}</Term><div className="field"><input type={type} aria-label={title} name={k} required min={min} max={type==='date'?undefined:k==='stress'?60:10000000} step={type==='date'||k==='stress'?1:.01} value={data[k]} onChange={e=>set({...data,[k]:type==='date'||e.target.value===''?e.target.value:+e.target.value})}/></div></div>}
 function submit(e){e.preventDefault();const body={action:multi?'budget':c?'edit':'start'};for(let k of ['goal','loss','reserve','buffer','stress','due','interval','instalment','code','rigid','next'])body[k]=data[k];if(!c)body.amount=data.amount;save(body)}
 const cap=Math.max(0,Math.min((c?.cash??data.amount)-data.reserve,(data.loss-data.buffer)*100/data.stress))
 return <div className="columns"><form id="startPlan" className="box" onSubmit={submit}><div className="heading"><h2><Target/>{c?'修改监控计划':'开启每日监控'}</h2>{c&&<button type="button" onClick={close}>返回</button>}</div>
 <p>{c?'目标、用款日与风险预算由所有基金共享。要调整单只基金，请在「我的定投」中选择「修改定投」。':'本金填可用现金加现有持仓的原始成本。建账后再按确认单录入每一批持仓。'}</p>
 <div className="grid">{!c&&field('amount','初始本金（元）','number',1)}{field('due','用款日','date',add(today,1))}{field('goal','目标净利润（元）','number',.01)}{field('loss','可承受亏损（元）')}{field('reserve','保留现金（元）')}{!multi&&field('instalment','每期计划金额（元）')}</div>
 {!multi&&<label><Term name="重点关注"/><select disabled={!!c} aria-label="重点关注" value={data.code} onChange={e=>set({...data,code:e.target.value})}>{options(feed)}</select></label>}
 <div className="grid spaced">{!multi&&<>{field('next',c?'下次复核日':'首次复核日','date',today)}<label><Term name="复核周期"/><select aria-label="复核周期" value={data.interval} onChange={e=>set({...data,interval:+e.target.value})}>{[7,14,30].map(n=><option key={n} value={n}>每 {n} 天</option>)}</select></label></>}
 {field('stress','压力跌幅（%）','number',5)}{field('buffer','费用与延迟预留（元）')}</div>
 <label className="check"><input type="checkbox" checked={data.rigid} onChange={e=>set({...data,rigid:e.target.checked})}/><Term name="刚性用款"/>，不增加风险</label>
 {Math.max(data.reserve,data.loss)>Math.max(0,c?.principal??data.amount)&&<div className="error">保留现金和可承受亏损都不能超过本金。请按你的实际情况调整。</div>}
 {!multi&&data.next>data.due&&<div className="error">首次复核日需在用款日当天或之前。</div>}
 <button className="primary wide" disabled={busy}>{c?'保存监控设置':'保存并开启监控'}<ArrowRight size={18}/></button></form>
 <aside className="stack"><section className="box"><h2><ShieldCheck/>预算预检</h2>{!c?<><small>建仓前的风险资金上限</small><div className="number">{yuan(data.rigid?0:cap)}</div><p>{cap&&!data.rigid?'若仅靠这部分资金完成目标，需净赚 '+(100*data.goal/cap).toFixed(2)+'%。':'当前约束下仅能保留现金。'}</p></>:<p>本次修改从下一次复核起生效，持仓仍按已登记份额计算。</p>}<div className="note">不关联交易账户，不会自动扣款。不要填写银行卡、证件或交易密码。复核日为自然日，遇休市请核对平台日历。</div></section>
 <section className="box"><h2>每天会检查什么？</h2><ol><li>用已披露净值重算持仓、损益和到期缺口。</li><li>检查申赎限制、压力损失、临近用款和模型风险区间。</li><li>站内保留每日记录。需由你在销售平台执行，并登记确认结果。</li></ol></section></aside></div>
}
function Receipt({feed,save,close,busy,code}){
 const c=feed.config,[kind,set]=useState('opening')
 const trade=['opening','buy','sell'].includes(kind)
 function submit(e){e.preventDefault();const x=Object.fromEntries(new FormData(e.target));if(x.amount)x.amount=+x.amount;if(x.qty)x.qty=+x.qty;save({...x,action:kind})}
 return <form onSubmit={submit} className="box receipt"><div className="heading"><h2>登记实际<Term name="回执"/></h2><button type="button" onClick={close}>取消</button></div>
 <p>仅登记已发生的事项，不会向销售平台发送指令。可用现金 {yuan(c.cash)}，在途 {yuan(c.transit)}，冻结 {yuan(c.frozen)}。</p>
 <div className="grid"><label>事项<select value={kind} onChange={e=>set(e.target.value)}>{Object.entries(actions).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><label>基金<select name="code" defaultValue={code||c.pendingCode||c.code}>{options(feed)}</select></label>
 {!['undo','cancel'].includes(kind)&&<label>{kind==='sell'?'确认净回款':trade?'实际总成本（含费）':'实际金额'}（元）<div className="field"><input key={kind} type="number" min=".01" step=".01" required name="amount"/></div></label>}
 {trade&&<><label>确认份额<div className="field"><input type="number" name="qty" min=".0001" step=".0001" required/></div></label><label>确认日期<input type="date" name="date" required max={kind==='opening'?c.created:feed.asof.slice(0,10)} defaultValue={kind==='opening'?c.created:feed.asof.slice(0,10)}/></label></>}</div>
 <p>{kind==='opening'?'已有持仓会按原始成本从建账本金中划出。':kind==='undo'?'将还原上一笔登记前的状态，撤销操作也会保留记录。':kind==='buy'?'如已冻结，未确认的差额将按退款处理，请核对到账。':kind==='sell'?'按先进先出核销份额，净款计入在途，实际到账后请另行登记。':'请核对金额和单位。'}</p><button className="primary" disabled={busy}>确认登记</button></form>
}
function Account({feed,open,form,save,busy,nav,refresh}){
 const {config:c,mark:m,funds}=feed,x=funds[m.decision?.focus.code||c.code]
 const hasActive=m.schedules.some(r=>!r.stopped)
 const days=new Set(),history=feed.history.filter(r=>!days.has(r.date)&&days.add(r.date))
 return <><PlanBar config={c} form={form} busy={busy}/><ScheduleBoard feed={feed} form={form} open={open} busy={busy} save={save}/><Decision feed={feed} open={open} form={form} save={save} busy={busy} refresh={refresh}/><div className="stats">{[[Wallet,'账户估值',yuan(m.wealth)],[Target,'经济损益',yuan(m.pnl)],[CalendarDays,'距用款日',m.days+' 天']].map(([I,t,v])=><div className="box stat" key={t}><i><I/></i><div><small><Term name={t}/></small><strong>{v}</strong></div></div>)}</div>
 <Discovery feed={feed} open={open}/><div className="columns"><div className="stack"><section className="box"><div className="heading"><h2><ClipboardList/>持仓与现金</h2><button disabled={busy} onClick={()=>form('cash')}>调整现金</button></div><div className="numbers">{[['可用现金',c.cash],['持仓市值',m.value],['申购冻结',c.frozen],['赎回在途',c.transit],['净入金',c.principal],['距目标',m.decision?m.decision.netGap:m.gap],['预计退出费',m.fees],['清算损益',m.net]].map(([t,v])=><div key={t}><small><Term name={t}/></small><b>{yuan(v)}</b></div>)}</div>
 <p>按下跌 {c.stress}% 估算损失 {yuan(m.stressLoss)}，容亏 {yuan(c.loss)}。预计费用仅适用于已识别的公开费率档。</p>
 {m.positions.length?m.positions.map((v,i)=><button key={i} className="row" onClick={()=>open(v.code)}><b>{funds[v.code].sector} {v.code}</b>{v.qty} 份 · {yuan(v.value)}<small>成本 {yuan(v.cost)} · 确认 {v.date} · 净值 {m.navDays[v.code]}</small></button>):<small>尚未登记持仓。可通过「登记回执」添加已有份额。</small>}</section></div>
 <aside className="stack">{hasActive&&<Model x={x}/>}<News feed={feed} code={hasActive?x.code:''} limit={2}/></aside></div>
 <section className="box"><h2>每日记录与流水</h2><details open><summary>每日最新复核</summary>{history.map(a=><div className="row" key={a.time}><b>{a.date} · {a.title}</b>{a.plans?<>{a.plans.map(([code,n])=>code+' '+yuan(n)).join(' · ')}　合计 {yuan(a.review)}</>:a.action&&<>关注 {a.watch}　新增 {yuan(a.review)}　{a.cut>0?'减仓约 '+yuan(a.cut):''}</>} 估值 {yuan(a.wealth)}　损益 {yuan(a.pnl)}<small>{a.reasons.join(' · ')}</small></div>)}</details><details><summary>登记历史</summary>{feed.journal.map((a,i)=><div className="row" key={i}>{titles[a.action]}　{a.code}　{a.amount>0?yuan(a.amount):''}　{a.qty>0?a.qty+' 份':''}<small>{clock(a.time)}</small></div>)}</details></section></>
}
export function Cockpit({page,nav,task,busy,feed,setFeed}){
 const [mode,view]=useState(''),[focus,point]=useState(''),[notice,notify]=useState('')
 const [target,aim]=useState('')
 const scroll=React.useRef(0)
 function form(s,k=''){aim(k);notify('');if(s==='product')scroll.current=window.scrollY;view(s);requestAnimationFrame(()=>window.scrollTo(0,s===''&&mode==='product'?scroll.current:0))}
 function merge(r){setFeed(old=>old?{...old,...r,received:Date.now()}:old)}
 function refresh(){task(async()=>merge(await api('live?compact=true&known='+feed.version)))}
 useEffect(()=>{view('');point('')},[page])
 const {config:c,funds}=feed
 function open(k){point(k);form('product')}
 function select(k){point(k);if(!c)form('edit');else {const plan=feed.mark.schedules.find(r=>r.code===k);form(plan?.stopped?'resume':plan?'edit_sip':'add_sip',k)}}
 function save(r){task(async()=>{
 const data=await api('live/update?known='+feed.version,{revision:feed.revision,...r})
 merge(data);nav(4);point('');form('')
 notify(({add_sip:'已新增定投，原有基金继续监控。',edit_sip:'已更新该基金的定投安排。',remove_sip:'已移除该定投，保留持仓与历史。',skip:'已跳过该基金本期定投。',stop:'定投已终止，继续每日监控。',resume:'已恢复定投复核。',delete:'监控计划和相关记录已删除，可以重新建账。',deposit:'可用现金已调整为 '+yuan(data.config?.cash),withdraw:'可用现金已调整为 '+yuan(data.config?.cash)})[r.action]||'')
 })}
 
 const selected=feed.mark?.schedules?.find(r=>r.code===target)
 const scoped=c&&target&&selected?{...feed,config:{...c,...selected}}:feed
 const latest=feed.jobs.find(a=>a.job==='funds')
 return <>{notice&&<div className="planNotice" role="status">{notice}<button onClick={()=>notify('')}>知道了</button></div>}{page===5&&<div className="radarWrap" hidden={!!mode}><Markets feed={feed} open={open}/></div>}{c&&['add_sip','edit_sip','remove_sip'].includes(mode)?<ScheduleForm key={mode+target} mode={mode} code={target} feed={feed} close={()=>form('')} save={save} busy={busy}/>:c&&['cash','stop','resume','delete'].includes(mode)?<PlanForm key={mode+target} mode={mode} feed={scoped} close={()=>form('')} save={save} busy={busy}/>:mode==='product'?<><div><button onClick={()=>{point('');form('')}}>← 返回</button></div><Product x={funds[focus]} feed={feed} select={select}/></>:mode==='receipt'&&c?<Receipt code={target} feed={feed} save={save} busy={busy} close={()=>form('')}/>:mode==='edit'?<Setup feed={feed} code={focus} save={save} busy={busy} close={()=>form('')}/>:page===5?null:page===6?<><h1>消息中心</h1><div className="columns"><News feed={feed} limit={15}/><aside className="stack"><section className="box"><h2><Radio/>更新状态</h2>{feed.jobs.map(j=><p key={j.job}>{({funds:'净值与费率',news:'财经新闻',AI:'模型计算',sector:'同组基金模型',rank:'基金排序验证',tone:'中文新闻语气'})[j.job]} · {j.status==='ok'?'正常':'需复核'}<small>{clock(j.time)}</small></p>)}<small>北京时间每小时更新新闻，每日七次检查基金数据。模型在净值日变化后运行。</small></section>{c&&<News feed={feed} code={c.code}/>}</aside></div></>:<>
 {!c&&<section className="hero liveHero"><div><div className="eyebrow">FUNDPILOT　/　DAILY</div><h1>{c?'今天的资金安排':'给你的基金设个观察计划'}</h1><p>{c?'跟踪实际确认份额，按披露净值更新。':'填好本金、目标和用款日，保存后就能看「今日决策」。已有基金请登记持仓，才能测算何时减仓或止盈。'}</p><div className="actions"><button onClick={()=>nav(5)}>浏览 {Object.keys(funds).length} 只基金 <ChevronRight size={16}/></button><button disabled={busy} onClick={refresh}><RefreshCw size={14}/>刷新</button></div></div><Hero small/></section>}
 {c?<Account refresh={refresh} nav={nav} feed={feed} form={form} open={open} save={save} busy={busy}/>:<><section className="firstSteps"><button onClick={()=>guide()}><b>01</b><div>第一次用？<small>跟小飞看图学记账</small></div></button><button onClick={()=>document.querySelector("#startPlan")?.scrollIntoView({block:"start"})}><b>02</b><div>我想管理一笔钱<small>先填本金和用款日</small></div></button><button onClick={()=>nav(0)}><b>03</b><div>只想练习一下<small>试算过去的行情</small></div></button></section><Setup feed={feed} save={save} busy={busy}/></>}
 </>}<small>最近采集 {clock(latest?.time)} · 北京时间 · 净值按各基金披露日期展示，不是盘中报价。站内提醒不自动下单。</small></>
}
