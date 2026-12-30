import {Coach,Term,guide,GuideButton} from './Guide'
import React,{useState} from 'react'
import {Download,History} from 'lucide-react'
import {labels,yuan} from './common'
function download(x){
 const a=document.createElement('a')
 const {plan,id,...safe}=x
 a.href=URL.createObjectURL(new Blob([JSON.stringify(safe,null,2)],{type:'application/json'}))
 a.download='FundPilot-'+x.start+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function Curve({x}){
 const [index,select]=useState(null)
 const arr=x.curve
 const vals=arr.map(r=>r[1]),low=Math.min(0,...vals,-x.params.loss),hi=Math.max(x.params.goal,...vals)
 const y=v=>15+150*(hi-v)/(hi-low)
 const step=840/Math.max(1,arr.length-1)
 const i=index??arr.length-1
 return <div className="chart"><p><b>{arr[i][0]}</b>　经济损益 {yuan(arr[i][1])}　预计清算损益 {yuan(arr[i][2])}　持仓 {yuan(arr[i][3])}</p>
 <svg viewBox="0 0 840 180" onPointerMove={e=>{let r=e.currentTarget.getBoundingClientRect();select(Math.min(arr.length-1,Math.max(0,Math.round((e.clientX-r.left)/r.width*(arr.length-1)))))}} onPointerLeave={()=>select(null)}>
 {[x.params.goal,0,-x.params.loss].map((v,j)=><line key={j} x2="840" y1={y(v)} y2={y(v)} stroke={['#00aa86','#a9b7cf','#ff7562'][j]} strokeDasharray="6 4"/>)}
 <polyline fill="none" strokeWidth="3" stroke="#356ff5" points={vals.map((v,i)=>[step*i,y(v)].join(',')).join(' ')}/>
 <circle cx={step*i} cy={y(vals[i])} r="5" fill="#193eaf"/></svg>
 <small>蓝线为经济损益，绿线为净利润目标，红线为亏损线。移动指针查看当日数据。</small></div>
}
export function Ledger({x,records,open}){
 return <><div className="heading"><h1>复盘账本</h1>{x&&<button className="primary" onClick={()=>download(x)}><Download size={17}/>导出账本</button>}</div>
 {x&&<><section className="box"><h2>{labels[x.strategy]} · {x.success?'按时净达标':x.labels.join(' / ')}</h2><p>{x.params.code}　{ x.start } 至 {x.end}　<Term name="最大回撤"/> {x.drawdown}%</p>
 <div className="numbers">{[['到期可用现金',x.cash],['兑现利润',x.profit],['累计费用',x.fees],['到期短缺',x.gap],['已实现损益',x.realized],['未实现损益',x.unrealized],['在途款',x.transit],['期间最低损益',x.worst]].map(([k,v])=><div key={k}><small>{k}</small><b>{yuan(v)}</b></div>)}</div><Curve x={x}/></section>
 <section className="box"><h2>资金流水</h2><div className="scroll"><table><thead><tr>{['日期','事项','变动涉及金额','可用现金','份额 / 净值','手续费','说明'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{x.events.map((e,i)=><tr key={i}><td>{e.day}</td><td>{e.kind}</td><td>{yuan(e.amount)}</td><td>{yuan(e.cash)}</td><td>{e.quantity||'—'} / {e.nav||'—'}</td><td>{yuan(e.fee)}</td><td>{e.note}</td></tr>)}</tbody></table></div>
 <details><summary>订单、剩余批次与确认结果</summary>{x.orders.map(o=><p key={o.id}>#{o.id} {o.side} · {o.state}　受理 {o.accepted}　确认 {o.confirmed||'待确认'}　到账 {o.actual||'—'}</p>)}<p>剩余 {x.lots.length} 批，市值 {yuan(x.value)}</p></details></section></>}
 <section className="box"><h2><History/>历史记录</h2>{!records.length&&<p>保存目标并模拟后，记录会出现在这里。</p>}{records.map(([id,k,t,s,start,c,g])=><button key={id} className="row" onClick={()=>open(k,id)}><b>{k==='plan'?'目标快照':labels[s]+' · '+start}</b>本金 {yuan(c)}　目标 {yuan(g)}<small>{t.slice(0,16).replace('T',' ')}</small></button>)}</section></>
}
export function Research({report}){
 return <><h1>模型实验室</h1><section className="box"><h2>历史基线 · 离线验证</h2><p>固定本金 1,000 元、期限 90 天、目标 20 元、容亏 30 元。36 个月训练、6 个月校准、6 个月验证，随后分段测试。训练、校准和验证阶段排除跨界样本。</p>
 {Object.entries(report).map(([name,r])=><details key={name} open><summary>{name} · {r.folds.length} 折历史回放</summary><p>候选净达标 {r.model.wins}/{r.model.n}　对照 {r.control.wins}/{r.control.n}　触线 {r.model.breach}/{r.model.n}　尾部均值 {yuan(r.model.tail)}</p><p><Term name="Brier 分数"/> {r.brier.toFixed(4)}，历史频率基准 {r.frequency.toFixed(4)}。按 3 个月 / 6 个月分块抽样，配对差值 95% 区间分别为 { [r.ci3,r.ci6].map(q=>q.map(v=>(100*v).toFixed(1)).join(' 至 ')+' 个百分点').join('、')}。</p></details>)}
 <div className="note">样本重叠、历史交易规则与预训练污染风险仍需核实。实时研究结果请在基金雷达的 AI 风险观察中查看。没有模型可直接生成交易指令。</div></section></>
}
