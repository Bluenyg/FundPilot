import React,{useState,useRef,useEffect} from 'react'
import {BookOpen,Search,X,ArrowRight,ArrowLeft,HelpCircle,Coins,ClipboardCheck,CalendarCheck,Radar,ShieldCheck,ChartNoAxesCombined,Check} from 'lucide-react'
const terms={
'重点关注':'选择一只希望每天检查的基金，可以随时修改。选择后不会自动买入，也不会把它记作已有持仓。',
'基金雷达':'按主题浏览基金，搜索代码或名称。勾选两到三只可并排看涨跌幅、净值日和定投门槛。',
'历史窗口':'从过去某一天开始，按你的用款期限走完一段行情。不同起点的窗口可能重叠，不能当成独立试验。',
'申购确认':'基金公司确认买入成功。用实际确认的份额、成本和日期记账。如果之前登记过冻结，系统会用冻结金额结算。',
'赎回确认':'基金公司已确认卖出，但不一定已经收到钱。确认后登记净回款，等钱实际收到再登记到账。',
'赎回到账':'银行或资金账户实际收到赎回款。此时在途款转入可用现金，不再重复计算收益。',
'复核日':'检查定投计划的日子，和实际扣款、申请受理、份额确认的日期可能不同。',

'初始本金':'建账时的现金加上已持有基金的买入成本。若有 700 元现金、300 元买入成本，填 1,000 元，再登记已有份额。不要再把当前市值加一次。',
'用款日':'你希望钱已经回到银行卡、可以实际使用的日期。赎回申请和到账之间可能隔着几个工作日。',
'目标净利润':'扣除相关费用后希望多赚的金额。投入 1,000 元、目标净利润 20 元，且没有追加或提款时，目标总额是 1,020 元。',
'可承受亏损':'你为整个账户设定的亏损提醒线。填 30 元表示亏到 30 元时提醒你复核，不能保证只亏 30 元。',
'保留现金':'为生活或近期用途留出的金额，不参与新增预算。只是在计算时扣除，不会代你锁定资金。',
'每期计划金额':'你打算每次定投多少。系统按现金和风险预算检查这笔金额，不会自动扣款。',
'首次复核日':'第一次检查定投条件的日期。遇到休市或限制申购，请以销售平台为准。',
'复核周期':'隔多少个自然日检查一次计划。确认买入或跳过当期后才会推进下一期。',
'压力跌幅':'假设持仓再跌多少，用来估算风险。假设下跌 10%，300 元持仓对应 30 元压力损失。实际跌幅可能更大。',
'费用与延迟预留':'从可承受亏损中提前留出的缓冲金额，用于应对费用和回款延迟的风险。',
'刚性用款':'这笔钱必须按时使用，不能接受风险。勾选后不再给出新增额度，已有持仓仍需自己处理。',
'账户估值':'现金、已确认的基金市值、冻结金额和赎回在途款合计。估值里有一部分还不能花。',
'经济损益':'账户估值减累计净入金。追加本金、取走现金都不算投资盈亏。只有登记回执后才会更新现金流水。',
'净入金':'初始本金加后来追加的本金，再减去已取走的钱。基金卖出回到账户里的钱不属于追加。',
'可用现金':'在每日监控顶部点「调整现金」，输入调整后的余额，系统会按差额登记追加本金或外部提款。买卖与分红请用「登记回执」。',
'低位回升观察':'最近 60 个净值日处在较低区间，且预测出现回升迹象。只能说明值得观察，不能确认底部。',
'基金比较':'比较不同基金的多周期预测，点一行切换到个人决策。研究排名与可投入金额分开计算。',
'新增定投':'开启监控后，点「我的定投」右侧的「新增定投」。每只基金可设置不同的金额和日期，共用可用现金、止盈与风险预算。保存后开始监控，等到复核日且条件符合才提示，不代扣。',
'移除定投':'移除单只定投不会删除已有份额和交易流水。只想暂时停止提示，可用「终止定投」。',
'终止定投':'停止本站新增定投提示，保留计划、持仓与每日监控。在「我的定投」下方展开「已终止的定投」，点「恢复定投」可另选复核日。外部平台的扣款需单独管理。',
'删除监控计划':'在每日监控顶部点「删除监控计划」，输入“删除”后确认。当前计划、持仓、流水与每日记录会清除，无法撤销。保留账号与回测。',
'持仓市值':'已确认份额乘以最新披露的单位净值。例如 100 份 × 1.2 元 = 120 元。',
'距目标':'目标净利润减去预计扣费后损益，最低为零。显示零也要核实赎回费与到账时间。',
'预算余量':'同时考虑保留现金、亏损线、压力跌幅和已有持仓后，理论上还能承担风险的金额。',
'可复核金额':'本期计划与预算余量中较小的金额，还要通过申赎、日期和风险检查。显示 0 表示本次暂缓，不代表要卖光。',
'清算损益':'经济损益扣除预计赎回费。费用档位复杂或净值过期时显示横线，需要核对平台。',
'预计退出费':'根据已识别的持有期与公开费率估算的赎回费用。横线代表暂时无法估算，不等于免费。',
'单位净值':'一份基金对应的资产净值。净值低不代表便宜。不同基金请比较相同时间的涨跌幅。',
'份额':'你持有多少份基金。看销售平台的确认单，填写确认份额。例如买入 100 元不一定得到 100 份。',
'回执':'销售平台给出的交易确认记录。登记只是记账，不会替你买卖。金额和份额看实际确认结果。',
'定投':'按计划分期投入。分批能分散买入时点，不能消除亏损风险。本站只提醒，不代扣。',
'申购冻结':'已经申请买入但尚未确认的金额。确认后只登记一次申购确认，不再重复扣除整笔冻结金额。',
'赎回在途':'基金已经确认卖出，钱还没到账。收到款项后登记赎回到账，不能把这笔钱当成新收入。',
'申购与赎回':'申购是买入基金，赎回是卖出持有的份额。通常申请时还不知道最终成交净值。',
'净值日':'产品净值对应的日期。不同基金披露时间可能不同，比较前先看日期。',
'宽基与行业':'宽基覆盖多个行业，如沪深 300。行业基金集中在某个方向，如芯片，受单一行业影响通常更大。',
'ETF 联接':'主要投资于目标 ETF 的基金。请核对基金代码和 A、C 等份额类别，不要只看简称。',
'QDII':'投资海外市场的基金常见标识，还要关注汇率、海外休市和申购限额。',
'分位数':'P10、P50、P90 是模型分布中从低到高的三个位置。中位数 P50 不等于必然收益，P10 也不是最坏情况。',
'触线':'账户亏损达到你设的提醒线。之后即使回升，历史记录仍保留。',
'历史回测':'把一套规则放到过去的行情中计算。只用于了解过去会发生什么，不会写入你的真实持仓。',
'限期净达标':'在用款日前全部结算、扣费后达到利润目标，并且期间没有触及亏损线。未交易账户也计入分母。',
'最差 5% 均值':'把历史账户按损益排序，取表现最差的 5% 求平均。实际损失可能比这个数字更大。',
'最大回撤':'账户从过去高点跌到后来低点的最大跌幅。它衡量的是从高点回落了多少，和相对本金的亏损不同。',
'Brier 分数':'检验概率预测与真实结果的偏差，越小越好。只有比简单基准更可靠，才有理由进一步考虑模型。'
}
const lessons=[
 ['先认路，不用急着填表','没有买过基金？可以先逛「基金雷达」。已有基金或想设定目标，进入「每日监控」。想拿过去的行情练习，选择「历史回测」。','三个入口互相独立，浏览和回测不会改变持仓。',Radar,'去看基金',5],
 ['算清楚一共投了多少钱','假设你还有 700 元现金，另有一只基金，当初花了 300 元买入。初始本金填 1,000 元，即使基金现在涨到 320 元也一样。','如果你从未买过基金，直接填准备管理的现金。',Coins,'去每日监控',4],
 ['告诉我你的用钱计划','填用款日、想赚多少、最多能亏多少，再填写要留的现金和每期预算。选一只想跟踪的基金，核对后点「保存并开启监控」。','表单预填的是示例。重点关注只用于提醒，不会自动买入。',CalendarCheck,'去设定目标',4],
 ['有持仓，再登记回执','在「每日监控」点「登记回执」。以前买的选「建账时已有持仓」，按确认单填写成本、份额和日期。同一笔不要重复登记。','例如成本 300 元、确认 250 份，就分别填 300 和 250。没有持仓可跳过。',ClipboardCheck,'去查看账户',4],
 ['每天先看一句话','打开「每日监控」先看「今日决策」。定投看本期金额，减仓或止盈看每只基金的份额和费用。暂缓时看原因和复核窗口。「个人决策」可以查建仓条件和保本净值，「板块方向」不会替你换基金。','临近用款日先确认能否按时到账。本站不代你下单。',ShieldCheck,'去看今日决策',4],
 ['卖出后，记得核对到账','在销售平台卖出后，先用确认单登记「赎回确认」。钱到银行卡后再登记「赎回到账」。如果把钱取走不再跟踪，另记「外部提款」。','想知道策略过去表现如何，可单独做历史回测。',ChartNoAxesCombined,'去练习回测',0]
]
export function guide(index=0){window.dispatchEvent(new CustomEvent('fpguide',{detail:index}))}
export const Term=({name,children})=>terms[name]?<button type="button" className="term" onClick={e=>{e.preventDefault();e.stopPropagation();guide(name)}} aria-label={'解释'+name}>{children||name}<HelpCircle size={13}/></button>:children||name
export function Coach({active,nav}){
 const modal=useRef(null),[idx,step]=useState(0),[query,search]=useState(''),[dict,mode]=useState(false)
 useEffect(()=>{function open(e){const word=typeof e.detail==='string';mode(word);search(word?e.detail:'');step(word?0:e.detail);modal.current.showModal();modal.current.scrollTop=0}
 window.addEventListener('fpguide',open);return()=>window.removeEventListener('fpguide',open)},[])
 const [heading,body,tip,Icon,action,to]=lessons[idx]
 const results=Object.entries(terms).filter(([k,v])=>(k+v).toLowerCase().includes(query.toLowerCase().trim())).sort(([a],[b])=>Number(b===query)-Number(a===query))
 function close(){modal.current.close()}
 return <dialog ref={modal} className="handbook" aria-label="新手指南" onClick={e=>{if(e.target===modal.current)close()}}>
 <div><div className="heading"><div className="booktabs"><button className={dict?'':'sel'} onClick={()=>mode(false)}>小飞带你上手</button><button className={dict?'sel':''} onClick={()=>{mode(true);search('')}}>术语词典</button></div><button onClick={close} aria-label="关闭指南"><X/></button></div>
 {dict?<><div className="field"><Search size={18}/><input placeholder="搜一搜，比如净值、定投、P10" value={query} onChange={e=>search(e.target.value)}/>{query&&<button onClick={()=>search('')}>清空</button>}</div>
 <div className="definitions" key={query}>{results.map(([term,meaning],i)=><details key={term} open={i===0}><summary>{term}</summary><p>{meaning}</p></details>)}{!results.length&&<p>没找到这个词，试试缩短关键词。</p>}</div></>:<>
 <div className={'lesson scene'+idx}><img src="/static/pilot.svg" alt="小飞和纸飞机"/><span><Icon size={35}/></span><b>第 {idx+1} / 6 课</b></div>
 <h2>{heading}</h2><p>{body}</p><div className="note">{tip}</div>
 <div className="dots">{lessons.map(([t],i)=><button key={t} aria-label={t} className={idx===i?'current':''} onClick={()=>step(i)}/>)}</div>
 <div className="heading"><button disabled={!idx} onClick={()=>step(idx-1)}><ArrowLeft size={15}/>上一步</button>{active&&<button className="jump" onClick={()=>{close();nav(to)}}>{action}</button>}
 <button className="primary" onClick={()=>idx===5?close():step(idx+1)}>{idx===5?'我知道了':'下一步'}{idx===5?<Check size={16}/>:<ArrowRight size={16}/>}</button></div></>}
 </div></dialog>
}
export function GuideButton(){return <button className="guideBtn" onClick={()=>guide()}><BookOpen size={16}/>新手指南</button>}
