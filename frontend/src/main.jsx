import {Coach,Term,guide,GuideButton} from './Guide'
import {Cockpit} from './Cockpit'
import {Radio,Newspaper,House} from 'lucide-react'
import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import {Compass,ChartPie,BookOpen,FlaskConical,LogOut,X} from 'lucide-react'
import {api,Logo,Auth} from './common'
import {Planner} from './Planner'
import {Compare} from './Compare'
import {Ledger,Research} from './Ledger'
const links=[['每日监控',House,4],['基金雷达',Radio,5],['消息中心',Newspaper,6],['历史回测',Compass,0],['方案比较',ChartPie,1],['复盘账本',BookOpen,2],['模型实验',FlaskConical,3]]
function App(){
 const [me,set]=useState(),[plan,show]=useState(null),[ledger,read]=useState(null),[report,load]=useState({}),[page,go]=useState(4),[error,alert]=useState(''),[busy,wait]=useState(false)
 const [feed,setFeed]=useState(null)
 function reset(){set(null);setFeed(null);show(null);read(null);load({});go(4);alert('')}
 async function reload(payload){
 const data=payload||await api('start')
 show(data.plan);read(data.ledger);load(data.report);setFeed({...data.feed,received:Date.now()});set(data.me)
 }
 useEffect(()=>{
 window.addEventListener('expired',reset)
 if(document.documentElement.dataset.guest)reset()
 else reload().catch(()=>{reset();alert('连接失败，请重新登录')})
 return()=>window.removeEventListener('expired',reset)
 },[])
 useEffect(()=>{
 if(!me||!feed||busy)return
 let active=true,working=false
 const pull=async()=>{
 if(working||document.hidden||Date.now()-feed.received<(feed.mark?.decision?.action==="sip"?60000:300000))return
 working=true
 try{const r=await api('live?compact=true&known='+feed.version)
 if(active)setFeed(old=>old?{...old,...r,received:Date.now()}:old)
 }catch{if(active)alert('刷新失败，显示上次读取的数据，请稍后刷新')}finally{working=false}
 }
 const timer=setInterval(pull,30000)
 document.addEventListener('visibilitychange',pull)
 return()=>{active=false;clearInterval(timer);document.removeEventListener('visibilitychange',pull)}
 },[me,feed,busy])
 const [visit,revisit]=useState(0)
 function jump(i){revisit(v=>v+1);nav(i)}
 function nav(i){if(i===1&&!plan){alert('请先确认并保存一个目标');go(0);return}go(i);alert('');window.scrollTo(0,0)}
 async function task(fn){if(busy)return;wait(true);alert('');try{await fn()}catch(e){alert(e.message)}finally{wait(false)}}
 function remember(k,row){
 set(m=>({...m,records:[[row.id,k,row.time,row.strategy,row.start,row.params.capital,row.params.goal],...m.records.filter(r=>r[0]!==row.id)]}))
 }
 function save(p){task(async()=>{const row=await api('plans',p);show(row);remember('plan',row);go(1);window.scrollTo(0,0)})}
 function run(p){task(async()=>{const row=await api('simulate',p);read(row);remember('run',row);nav(2)})}
 function open(k,id){task(async()=>{if(k==='plan'){show(await api('decisions/'+id));go(1)}else{read(await api('ledger/'+id));nav(2)}window.scrollTo(0,0)})}
 if(me===undefined)return <div className="loading"><Logo/></div>
 if(!me)return <><Auth reload={reload}/><Coach/></>
 return <><Coach active nav={jump}/><header><div><Logo/><nav>{links.map(([k,I,i])=><button key={k} className={page===i?'active':''} onClick={()=>jump(i)}><I size={18}/>{k}</button>)}</nav>
 <div className="toolbar"><GuideButton/><button aria-label="退出登录" title="退出登录" onClick={()=>task(async()=>{await api('logout',{});reset()})}><b className="avatar">{me.user[0].toUpperCase()}</b><LogOut size={17}/></button></div></div></header>
 <main className="home">{error&&<button className="toast" onClick={()=>alert('')}>{error}<X size={16}/></button>}
 {page!==4&&['sip','profit','exit','trim','settle'].includes(feed?.mark?.decision?.action)&&<div><button className="decisionJump" onClick={()=>jump(4)}>今日决策 · {feed.mark.title}　去复核 ›</button></div>}
 {page>=4?<Cockpit feed={feed} setFeed={setFeed} key={visit} page={page} nav={nav} task={task} busy={busy}/>:page===0?<Planner me={me} plan={plan} save={save} busy={busy}/>:page===1?<Compare key={plan.id} plan={plan} run={run} busy={busy} edit={()=>nav(0)}/>:page===2?<Ledger x={ledger} records={me.records} open={open}/>:<Research report={report}/>}</main>
 <footer>FundPilot · 账户跟踪与历史研究　｜　不接入真实下单，不保证本金或收益</footer></>
}
createRoot(document.getElementById('root')).render(<App/>)
