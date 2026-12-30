const {chromium}=require('playwright')
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
 const page=await browser.newPage({viewport:{width:1360,height:850}})
 page.on('pageerror',e=>console.log(e.message))
 page.on('response',r=>{if(!r.ok())console.log(r.status(),r.url())})
 page.setDefaultTimeout(30000)
 await page.goto(process.argv[2]||'http://127.0.0.1:18670')
 const snap=name=>page.screenshot({path:'logs/'+name+'.png'})
 const click=t=>page.getByRole('button',{name:t}).first().click()
 await page.waitForTimeout(1800)
 console.log(await page.title(),(await page.innerText('body')).slice(-310))
 if(await page.getByText('Before you continue').count()){
 const visit=page.getByText('Continue to site',{exact:true})
 console.log(await visit.innerText())
 await visit.click()
 }
 await page.locator('.login').waitFor()
 await snap('auth')
 const username='demo'+Date.now(),password=require('crypto').randomBytes(16).toString('hex')
 async function fill(){await page.fill('[name=username]',username);await page.fill('[name=password]',password)}
 await click('注册');await fill();await click('注册并进入')
 await click('历史回测');await page.locator('.hero').waitFor();await snap('home')
 await click('确认保存');await page.locator('.verdict').waitFor();await snap('compare')
 await click('模拟并记账');await page.locator('.chart').waitFor();await snap('ledger')
 const download=page.waitForEvent('download')
 await click('导出账本');console.log((await download).suggestedFilename())
 await click('退出登录');await fill();await click('进入驾驶舱');await click('复盘账本')
 await page.locator('.chart').waitFor()
 await page.setViewportSize({width:390,height:844})
 for(const item of ['历史回测','方案比较','模型实验','复盘账本']){
 await click(item);console.log(item,await page.evaluate(()=>document.documentElement.scrollWidth))
 if(item==='历史回测')await snap('mobile')
 }
 await click('退出登录');await page.locator('.login').waitFor();await snap('small')
 console.log('passed',username)
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})
