import React,{useState} from 'react'
import {yuan} from './common'
export function Scenario({f,a,initial=100}){
 const [value,set]=useState(String(initial||100))
 const amount=Number(value),valid=amount>0&&amount<=1e7
 const period=f.ai?.asof===f.day?f.ai?.quantiles?.['20']:null
 if(!a.fresh||!period||a.mid==null)return null
 const known=f.terms.zeroEntry&&a.normal!=null
 const delta=v=>amount*((1+v/100)*(known?1-a.normal:1)-1)
 return <details className="scenario"><summary>试算一笔钱在三种行情下的损益</summary>
 <label>假设投入金额（元）<input name="hypothetical" type="number" step=".01" min=".01" max="10000000" value={value} onChange={e=>set(e.target.value)}/></label>
 {valid?<div className="evalCards">{['偏弱 P10','中位 P50','偏强 P90'].map((label,i)=><div key={label}><small>{label}</small><strong>{yuan(delta(period[i]))}</strong></div>)}</div>:<p>请填写大于零且不超过一千万元的金额。</p>}
 <small>使用 20 个净值日的预测区间。{known?'按持有 20 个自然日费率估算赎回费，实际确认日期会改变费用。':'申购或赎回费用不完整，显示未扣费损益。'}实际损失可能更大。本次试算不会写入账户。</small>
 </details>
}
