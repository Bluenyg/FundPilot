const {chromium}=require('playwright')
;(async()=>{
const browser=await chromium.launch({channel:'msedge'})
const p=await browser.newPage({viewport:{width:1360,height:900}})
const shot=k=>p.screenshot({path:'logs/'+k+'.png'})
try{
p.setDefaultTimeout(35000)
p.on('response',r=>{if(r.status()>=400)console.log(r.status(),r.url().split('?')[0])})
const errors=[]
p.on('pageerror',e=>errors.push(e.message))
for(let attempt=0;attempt<3;attempt++){
try{
await p.goto(process.argv[2]||'http://127.0.0.1:18670',{waitUntil:'domcontentloaded',timeout:65000})
await p.waitForTimeout(1300)
if(await p.getByText('Continue to site',{exact:true}).count())await p.getByText('Continue to site',{exact:true}).click()
await p.locator('.guideBtn').waitFor({timeout:30000})
break
}catch(err){if(attempt===2)throw err}
}
const btn=t=>p.getByRole('button',{name:t,exact:true}).first().click()
await btn('新手指南');await btn('下一步');await shot('guide')
for(let i=0;i<4;i++)await btn('下一步')
await btn('我知道了');await btn('注册')
await p.fill('[name=username]','flight'+Date.now());await p.fill('[name=password]',require('crypto').randomBytes(16).toString('hex'));await btn('注册并进入')
await p.locator('.firstSteps').waitFor();await shot('steps')
await btn('解释初始本金')
await p.locator('.definitions').getByText(/建账时的现金/).waitFor()
await p.keyboard.press('Escape')
await btn('基金雷达')
console.log(await p.locator('.groupGrid').innerText())
await p.locator('.fundLine input').first().check()
await p.locator('.fundLine input').nth(1).check()
await p.locator('.versus').waitFor()
await p.locator('.groupGrid button').filter({hasText:'科技与通信'}).click()
await p.locator('.fundLine input:not(:checked)').first().check()
await p.getByPlaceholder('试试芯片、黄金或基金代码').fill('芯片')
await p.locator('.productRow').filter({hasText:'008888'}).waitFor()
await btn('清空筛选')
for(let i=0;i<3;i++)await p.locator('.fundLine input:checked').first().uncheck()
await p.locator('.scan').scrollIntoViewIfNeeded()
await p.locator('.scan').evaluate(el=>el.scrollIntoView())
await shot('radar')
for(const w of [390,360,768,990]){
 await p.setViewportSize({width:w,height:845})
 console.log(w,await p.evaluate(()=>document.documentElement.scrollWidth))
 if(w===390){await shot('mobileRadar');await btn('新手指南');await btn('术语词典');await p.getByPlaceholder(/搜一搜/).fill('P10');await shot('dict');await btn('关闭指南')}
}
await btn('每日监控');await btn('保存并开启监控');await p.locator('.today').waitFor()
console.log('PASS',errors)
} catch(e){await shot('failure');console.log((await p.innerText('body')).slice(0,190));throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})
