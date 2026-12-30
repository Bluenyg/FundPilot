import React,{useState} from 'react'
import {Wallet,Target,CalendarDays,ShieldCheck,ArrowRight,Settings2,Info} from 'lucide-react'
import {yuan,add,Hero} from './common'
export function Planner({me,plan,save,busy}){
 const [form,set]=useState(()=>{let base=plan?.params
 return base?{...base,due:base.due<add(me.today,7)?add(me.today,90):base.due}:{capital:1000,goal:20,loss:30,due:add(me.today,90),budget:300,reserve:700,extra:0,extraDay:30,stress:10,buffer:0,code:'005658',delay:0,fee:1.5,trail:false,rigid:false}})
 const {capital,goal,loss,reserve,stress,buffer,budget,due,rigid}=form
 const days=Math.round((Date.parse(due)-Date.parse(me.today))/86400000)||0
 const cap=rigid||days<=6?0:Math.max(0,Math.min(capital-reserve,budget,Math.floor((loss-buffer)*10000/stress)/100))
 function change(k,v){set(old=>({...old,[k]:v}))}
 function field(k,label,unit='元',max=10000000,min=0){
 return <label>{label}<div className="field"><input type="number" required step={unit==='元'||k==='fee'?.01:1} min={min} value={form[k]} max={max} onChange={e=>change(k,e.target.value===''?'':+e.target.value)}/><span>{unit}</span></div></label>}
 function submit(e){e.preventDefault();const {created,snapshot,...p}=form;save(p)}
 return <><section className="hero"><div><div className="eyebrow">MY FLIGHT PLAN</div><h1>{me.user}，准备起飞！</h1><p>先算清目标需要多少收益，再看看不同方案的历史表现。</p></div><Hero small/></section>
 <div className="stats">{[[CalendarDays,'距用款日',days+' 天'],[Wallet,'当前可用现金',yuan(capital)],[Target,'距目标净利润',yuan(goal)]].map(([I,k,v])=><div className="box stat" key={k}><i><I/></i><div><small>{k}</small><strong>{v}</strong></div></div>)}</div>
 <div className="columns"><form className="box" id="planner" onSubmit={submit}><h2><Settings2/>设定模拟目标</h2>
 <div className="grid">{field('capital','账户本金','元',10000000,1)}<label>用款日期<div className="field"><input type="date" required min={add(me.today,7)} max={add(me.today,365)} value={due} onChange={e=>change('due',e.target.value)}/></div></label>
 {field('goal','目标净利润','元',10000000,.01)}{field('loss','可承受亏损','元',capital)}{field('reserve','必须保留现金','元',capital)}{field('budget','计划投入上限','元',capital)}</div>
 <label>复盘标的<select value={form.code} onChange={e=>change('code',e.target.value)}>{Object.values(me.funds).map(x=><option key={x.code} value={x.code}>{x.name} · {x.code}</option>)}</select></label>
 <label className="check"><input type="checkbox" checked={rigid} onChange={e=>change('rigid',e.target.checked)}/>刚性用款，只保留现金</label>
 <details><summary>追加计划与压力参数</summary><div className="grid">{field('extra','计划追加（未到账）')}{field('extraDay','第几天追加','天',365,1)}{field('stress','压力跌幅','%',50,5)}{field('buffer','退出预留')}{field('delay','额外到账延迟','交易日',10)}{field('fee','持有未满 7 日费率','%',5)}</div>
 <label className="check"><input type="checkbox" checked={form.trail} onChange={e=>change('trail',e.target.checked)}/>达标后回吐目标的 25% 再退出</label></details></form>
 <aside><div className="box"><h2><ShieldCheck/>目标测算</h2><small>风险资金所需净收益率</small><div className="number">{cap>0?(100*goal/cap).toFixed(2)+'%':'无法投入'}</div>
 <p>{cap>0?'最多用 '+yuan(cap)+' 承担风险，需赚取 '+yuan(goal)+'。分批投入会缩短部分资金的持有期。':'当前约束下只能保留现金，现金零收益无法完成正利润目标。'}</p>
 <dl><dt>不计追加的目标总额</dt><dd>{yuan(+capital + +goal)}</dd><dt>压力情景损失</dt><dd>{yuan(cap*stress/100)}</dd><dt>投入后剩余现金</dt><dd>{yuan(capital-cap)}</dd></dl>
 <div className="note"><Info size={17}/>压力测试按下跌 {stress}% 计算，实际亏损可能超过预算。可以尝试降低目标或延长持有期。</div>
 <button form="planner" className="primary wide" disabled={busy}>{busy?'正在回放历史账户…':'确认保存并生成意见'}<ArrowRight size={18}/></button></div>
 <small className="tip">每次确认都会保存独立的目标版本，不会扣款。计划追加只在模拟到账后计入。</small></aside></div></>
}
