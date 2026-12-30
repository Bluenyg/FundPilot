import {Coach,Term,guide,GuideButton} from './Guide'
import React,{useState} from 'react'
import {Send,ArrowRight,Eye,EyeOff,UserRound,LockKeyhole,ShieldCheck} from 'lucide-react'
export const labels={cash:'保留现金',once:'一次投入',split:'等额分批',trend:'趋势过滤'}
export const yuan=n=>n==null?'—':'¥'+Number(n).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2})
export const add=(d,n)=>new Date(Date.parse(d)+86400000*n).toISOString().slice(0,10)
export async function api(path,body){
 let r
 for(let i=0;i<3;i++){
 try{r=await fetch('/'+path,body?{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':crypto.randomUUID()},body:JSON.stringify(body)}:{})
 if(body||r.status<500||i===2)break
 }catch(e){if(body||i===2)throw Error('网络连接中断，请刷新后核对记录')}
 await new Promise(resolve=>setTimeout(resolve,800*(i+1)))
 }
 if(!r.ok){if(r.status===401&&!path.startsWith('login'))window.dispatchEvent(new Event('expired'))
 throw Error((await r.json().catch(()=>({}))).detail||'服务暂不可用，请稍后重试')}
 return r.json()
}
export const Logo=()=> <div className="brand"><span><Send size={23} strokeWidth={2.6}/></span>Fund<b>Pilot</b></div>
export const Hero=({small=false})=><img className={small?'mini':'art'} src="/static/pilot.svg" alt="戴着飞行护目镜的小狗乘纸飞机飞向金币"/>
export function Auth({reload}){
 const [signup,tab]=useState(false),[visible,toggle]=useState(false),[error,set]=useState(''),[busy,wait]=useState(false)
 async function submit(e){
 e.preventDefault();const body=Object.fromEntries(new FormData(e.target))
 wait(true);set('')
 try{await reload(await api((signup?'register':'login')+'?start=1',body))}catch(err){set(err.message)}finally{wait(false)}
 }
 return <div className="welcome"><div className="authbar"><Logo/><GuideButton/></div>
 <main className="landing"><section><div className="eyebrow">GOAL-BASED INVESTING</div>
 <h1>每一笔小钱，<br/>都有自己的<span>航线</span>。</h1>
 <p>跟踪真实净值，用 AI 复核每日风险和资金安排。</p><Hero/></section>
 <form className="login box" onSubmit={submit}><h2>{signup?'创建个人账户':'欢迎回来'}</h2><p>{signup?'从第一个小目标开始。':'查看持仓、每日风险与市场消息。'}</p>
 <div className="switch">{['登录','注册'].map((x,i)=><button type="button" key={x} onClick={()=>{tab(!!i);set('')}} className={signup===!!i?'active':''}>{x}</button>)}</div>
 <label>用户名<div className="field"><UserRound/><input name="username" autoComplete="username" minLength={3} maxLength={24} required placeholder="3–24 位中文、字母、数字或 _ -"/></div></label>
 <label>密码<div className="field"><LockKeyhole/><input name="password" autoComplete={signup?'new-password':'current-password'} type={visible?'text':'password'} minLength={8} maxLength={96} required placeholder="至少 8 个字符"/><button type="button" aria-label="显示或隐藏密码" onClick={()=>toggle(!visible)}>{visible?<EyeOff/>:<Eye/>}</button></div></label>
 {error&&<div className="error">{error}</div>}<button className="primary wide" disabled={busy}>{busy?'正在连接…':signup?'注册并进入':'进入驾驶舱'} <ArrowRight size={19}/></button>
 <small>请使用独立密码，不要填写基金交易账号或密码。</small></form></main>
 <footer>FundPilot · 个人研究工具　｜　不接入真实交易，模拟结果不代表未来收益</footer></div>
}
