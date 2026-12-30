import {FundLens} from './Outlook'
import {Term} from './Guide'
import React,{useState} from 'react'
import {ExternalLink,Newspaper,Search,ChevronRight,ChartNoAxesCombined,Bot,Radio,ShieldAlert} from 'lucide-react'
const pct=x=>x==null?'—':(x>0?'+':'')+Number(x).toFixed(2)+'%'
const change=v=><b className={v>0?'rise':v<0?'fall':''}>{pct(v)}</b>
export const clock=t=>t?.slice(0,16).replace('T',' ')
function Line({x,large}){
 const [point,at]=useState(null)
 const d=x.line,l=Math.min(...d),h=Math.max(...d)
 const step=300/(d.length-1),y=v=>6+(h-v)*62/(h-l||1)
 const pts=d.map((v,i)=>[step*i,y(v)].join(',')).join(' ')
 const col=x.r60>=0?'#e66456':'#12977a'
 return <div className={large?'chartbox':'spark'}>
 <svg viewBox="0 0 300 75" preserveAspectRatio="none" onPointerMove={large?e=>{let b=e.currentTarget.getBoundingClientRect();at(Math.max(0,Math.min(d.length-1,Math.round((e.clientX-b.left)/b.width*(d.length-1)))))}:undefined} onPointerLeave={()=>at(null)}>
 <polygon points={'0,74 '+pts+' 300,74'} fill={col} opacity=".09"/><polyline points={pts} stroke={col} fill="none" strokeWidth={large?2:2.5} vectorEffect="non-scaling-stroke" strokeLinejoin="round"/>
 {point!==null&&<line stroke={col} strokeDasharray="3 2" x1={point*step} x2={point*step} y2={75}/>}</svg>
 {large&&<small>{point===null?'近 60 个净值日 · 起点为 100':(d.length-1-point)+' 个净值日前　'+d[point].toFixed(2)}　累计 {change(x.r60)}</small>}</div>
}
export function Strip({feed,open}){
 return <div className="tiles">{['005658','001593','008888','000216'].map(k=>feed.funds[k]).filter(Boolean).map(x=><button key={x.code} className="tile" onClick={()=>open(x.code)}><div>{x.sector}<strong>{change(x.change)}</strong></div><Line x={x}/><small>{x.day.slice(5)} · {x.code}</small></button>)}</div>
}
export function News({feed,code='',limit=10}){
 const [text,search]=useState(''),[type,filter]=useState(code?'公告':'要闻'),[n,more]=useState(limit)
 const list=feed.news.filter(a=>type==='公告'?a.code&&(!code||a.code===code):!a.code).filter(a=>(a.headline+a.code+a.source+(feed.funds[a.code]?.name||'')).includes(text))
 return <section className="box news"><div className="heading"><h2><Newspaper/>{code?'关联公告':'财经动态'}</h2><div className="pills">{['要闻','公告'].map(t=><button key={t} className={type===t?'pill on':'pill'} onClick={()=>{filter(t);more(limit);search('')}}>{t}</button>)}</div></div>
 {!code&&<div className="field"><Search size={16}/><input value={text} onChange={e=>search(e.target.value)} placeholder="搜索关键词、来源或基金代码"/></div>}
 {list.slice(0,n).map(a=><a className="story" key={a.url} href={a.url} target="_blank" rel="noopener noreferrer"><div><b>{a.code?feed.funds[a.code]?.sector+' · '+a.code+' 公告　'+a.headline+(a.source==='基金公告'?'…':''):a.headline}</b><small>{clock(a.published)}　{a.source} · {clock(a.seen)} 采集</small></div><ExternalLink size={16}/></a>)}
 {!list.length&&<p>暂无匹配信息</p>}{n<list.length&&<button className="more" onClick={()=>more(n+10)}>继续阅读</button>}<small>公告优先展示原文标题，缺失时按文档编号日期和列表摘要展示。打开原文核实生效时间，新闻不自动触发交易。</small></section>
}
export function Model({x}){
 const [n,set]=useState(20),a=x.ai
 if(!a)return <section className="box"><h2><Bot/>AI 观察</h2>最新净值尚未完成推理，暂停新增提醒。</section>
 const qs=a.quantiles[n]
 return <section className="box model"><div className="heading"><h2><Bot/>AI 风险观察</h2><span className="tag">探索阶段</span></div>
 <p>Chronos-3 Base · 累计回报<Term name="分位数"/></p><div className="switch">{[5,20,60].map(t=><button key={t} className={n===t?'active':''} onClick={()=>set(t)}>{t} 个净值日</button>)}</div>
 <div className="quant">{['下沿 P10','中位 P50','上沿 P90'].map((v,i)=><div key={i}><small>{v}</small>{change(qs[i])}</div>)}</div>
 <p>上面的百分比是模型推算的涨跌幅，不是上涨概率。模型以 {a.asof} 为起点。{qs[0]<0?'下行情景中，每 1,000 元持仓对应约 '+Math.abs(qs[0]*10).toFixed(2)+' 元损失。':''}分位数未经实盘校准，实际波动可能越过上下沿。</p>
 <div className="note"><ShieldAlert size={18}/><div><b>{a.signal}</b><br/>TabICLv2 与 LightGBM 对固定 90 天样本的比较，个人达标胜率暂不展示。</div></div>
 <details><summary>模型验证与局限</summary><small>{clock(a.generated)} 生成 · {a.version} · {a.n} 条训练样本 · {a.validation} 条时间外样本</small>
 <p>本金 1,000 元，投入 300 元，目标 20 元，容亏 30 元。下表为 <Term name="Brier 分数"/>，越低越好。样本窗口重叠，预训练资料可能覆盖历史行情。</p>
 {Object.entries(a.stats).map(([key,v])=><p key={key}>{key.replace('risk',' 触线').replace('goal',' 达标')}　{v.brier.toFixed(4)} / 频率基准 {v.base.toFixed(4)}</p>)}
 <small>收益序列用于研究，未还原每个渠道的历史费率或暂停记录。模型不更改账户风控参数。</small></details></section>
}
export function Product({x,feed,select}){
 const t=x.terms
 return <><div className="columns"><div className="stack"><section className="box"><div className="heading"><h2>{x.name}</h2><span className="tag">{x.code}</span></div><p>{x.kind} · {x.sector}　净值日 {x.day}</p>
 <Term name="单位净值"/><div className="bigprice">{x.price.toFixed(4)}　{change(x.change)}</div><Line x={x} large/>
 <div className="quant">{[[5,x.r5],[20,x.r20],[60,x.r60]].map(([n,v])=><div key={n}><small>{n} 日回报</small>{change(v)}</div>)}</div>
 <dl>{[['申购 / 赎回',(t.buy||'未知')+' / '+(t.sell||'未知')],['申购起点',t.minimum],['定投 / 起点',(t.sip||'未知')+' / '+(t.sipMin||'未知')],['日累计申购上限',t.ceiling],...(t.fees?.length?t.fees:[['赎回费率','需查阅原文']])].map(([k,v],i)=><React.Fragment key={i}><dt>{k}</dt><dd>{v||'待核验'}</dd></React.Fragment>)}</dl>
 <small>天天基金 · {clock(x.updated)} 采集 · <a href={'https://fund.eastmoney.com/'+x.code+'.html'} target="_blank" rel="noreferrer">产品资料 ↗</a>　{t.url&&<a href={t.url} target="_blank" rel="noreferrer">费用原文 ↗</a>}</small>
 <button className="primary wide" onClick={()=>select(x.code)}>{feed.mark?.schedules?.find(r=>r.code===x.code)?.stopped?'恢复定投':'用于定投监控'}<ChevronRight size={16}/></button></section>
 <FundLens feed={feed} code={x.code}/><section className="box"><h2><Term name="申购与赎回"/>核对清单</h2><ol><li>在自己的持牌销售平台搜索 {x.code}，逐字核对「{x.name}」的名称、币种与份额类别。</li><li>确认开放日、平台起点、限额、折扣、截止时间和最新公告。定投需单独查看扣款周期和扣款失败规则。</li><li>申购后先记录冻结金额，等确认单到达再录入真实份额，不能按今日净值预填。</li><li>退出前核对每批持有日数、手续费和预计到账日。确认后记录净赎回款，银行卡收到后再登记到账。</li></ol></section></div>
 <aside className="stack"><Model x={x}/><News feed={feed} code={x.code} limit={3}/></aside></div></>
}
export function Markets({feed,open}){
 const [kind,set]=useState('全部'),[q,find]=useState(''),[metric,sort]=useState('sector')
 const [group,pick]=useState('全部'),[count,limit]=useState(12),[compare,mark]=useState([])
 const all=Object.values(feed.funds)
 const groups=[...new Set(all.map(x=>x.group||'其他'))]
 const selected=compare.map(k=>feed.funds[k]).filter(Boolean)
 const sortNames={sector:'板块名称',change:'当日涨幅',r5:'近 5 日回报',r20:'近 20 日回报',r60:'近 60 日回报',draw:'距 60 日高点最近'}
 const groupFunds=all.filter(x=>group==='全部'||(x.group||'其他')===group)
 const list=groupFunds.filter(x=>(kind==='全部'||x.kind===kind)&&(x.name+x.code+x.sector+x.group+x.kind).toLowerCase().includes(q.trim().toLowerCase())).sort((a,b)=>metric==='sector'?a.sector.localeCompare(b.sector,'zh-CN'):b[metric]-a[metric])
 function clear(){pick('全部');set('全部');find('');limit(12)}
 const column=metric==='sector'?'change':metric
 return <><div className="heading"><h1>基金雷达</h1><span className="tag"><Radio size={15}/> {all.length} 只 · {groups.length} 个主题</span></div>
 <Strip feed={feed} open={open}/>
 <section className="box scan"><div className="heading"><h2>按主题找基金</h2><button className="reset" onClick={clear}>清空筛选</button></div>
 <div className="groupGrid">{['全部',...groups].map(g=><button key={g} aria-pressed={group===g} onClick={()=>{pick(g);set('全部');limit(12);find('')}}>{g}<span>{g==='全部'?all.length:all.filter(x=>(x.group||'其他')===g).length}</span></button>)}</div>
 <div className="bar"><div className="field"><Search size={18}/><input value={q} onChange={e=>{find(e.target.value);limit(12)}} placeholder="试试芯片、黄金或基金代码"/></div>
 <select aria-label="排序" value={metric} onChange={e=>sort(e.target.value)}>{Object.entries(sortNames).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></div>
 <div className="filters">{['全部',...new Set(groupFunds.map(a=>a.kind))].map(k=><button key={k} className={'pill '+(kind===k?'on':'')} onClick={()=>{set(k);limit(12)}}>{k==='全部'?'全部类型':k}</button>)}</div>
 <small>找到 {list.length} 只 · 点击基金看详情，勾选最多 3 只对比。按主题各选部分代表产品，不是全市场排名。</small>
 {!!selected.length&&<section className="versus"><div className="heading"><b>已选 {selected.length} / 3 只</b><button onClick={()=>mark([])}>清除对比</button></div>
 <div className="scroll"><table><thead><tr><th>对比项</th>{selected.map(x=><th key={x.code}><button onClick={()=>open(x.code)}>{x.sector} · {x.code}</button></th>)}</tr></thead><tbody>{[['净值日','day'],['近 5 日','r5'],['近 20 日','r20'],['近 60 日','r60'],['距 60 日高点','draw'],['申购状态','buy'],['定投起点','sipMin']].map(([k,v])=><tr key={v}><td>{k}</td>{selected.map(x=><td key={x.code}>{v==='day'?x.day:typeof x[v]==='number'?change(x[v]):x.terms[v]||'待核对'}</td>)}</tr>)}</tbody></table></div><small>先看净值日是否一致，再比同一时段的涨跌。历史表现不能预测未来。</small></section>}
 <div className="radarHead"><span>对比</span><span>板块</span><span>基金 · 代码与披露日</span><span>近 60 日走势</span><span>单位净值</span><span>{column==='change'?'当日涨跌':column==='draw'?'距高点':column.slice(1)+' 日涨跌'}</span></div>
 {list.slice(0,count).map(x=><div className="fundLine" key={x.code}><input type="checkbox" aria-label={'对比'+x.sector} checked={compare.includes(x.code)} disabled={compare.length===3&&!compare.includes(x.code)} onChange={e=>mark(e.target.checked?[...compare,x.code]:compare.filter(v=>v!==x.code))}/><button className="productRow" onClick={()=>open(x.code)}><span className="tag">{x.sector}</span><div><b>{x.name}</b><small>{x.code} · {x.day} · {x.terms.buy||'状态待核'}</small></div><Line x={x}/><div>{x.price.toFixed(4)}</div><div>{change(x[column])}</div><ChevronRight size={16}/></button></div>)}
 {count<list.length&&<button className="more" onClick={()=>limit(count+12)}>再看 {Math.min(12,list.length-count)} 只 · 剩余 {list.length-count} 只</button>}
 {!list.length&&<p>当前筛选下没有匹配项。<button onClick={clear}>查看全部基金</button></p>}</section></>
}
