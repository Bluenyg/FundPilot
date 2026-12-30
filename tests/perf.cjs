const {chromium}=require('playwright')
;(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try{
 const page=await browser.newPage()
 const start=performance.now()
 const requests=[]
 page.on('request',r=>requests.push(r.method()+' '+new URL(r.url()).pathname))
 page.on('pageerror',e=>console.log('error',e.message))
 page.on('response',r=>{if(r.status()>=400)console.log(r.status(),new URL(r.url()).pathname)})
 page.on('console',e=>{if(e.type()==='error')console.log(e.text().slice(0,250))})
 for(let i=0;i<3;i++){
 try{
 await page.goto(process.argv[2]||'http://127.0.0.1:18670/',{timeout:40000})
 await page.waitForTimeout(450)
 if(await page.getByText('Continue to site',{exact:true}).count())await page.getByText('Continue to site',{exact:true}).click()
 await page.locator('.login').waitFor({timeout:5000});break
 }catch(e){console.log(await page.title(),(await page.innerText('body')).slice(0,90));if(i===2)throw e}
 }
 const btn=n=>page.getByRole('button',{name:n,exact:true}).first().click()
 await page.locator('.login').waitFor()
 console.log('landing',Math.round(performance.now()-start))
 await btn('注册')
 await page.fill('[name=username]','speed'+Date.now())
 await page.fill('[name=password]',require('crypto').randomBytes(16).toString('hex'))
 let t=performance.now()
 await btn('注册并进入')
 await page.locator('.liveHero').waitFor()
 console.log('register and dashboard',Math.round(performance.now()-t),requests)
 t=performance.now()
 await btn('保存并开启监控')
 await page.locator('.today').waitFor()
 console.log('save',Math.round(performance.now()-t),requests.at(-1))
 requests.length=0
 for (const [name,sel] of [['基金雷达','.scan'],['消息中心','.news'],['每日监控','.today'],['模型实验','.box details'],['每日监控','.today']]){
 t=performance.now();await btn(name);await page.locator(sel).first().waitFor()
 console.log(name,Math.round(performance.now()-t))
 }
 if(requests.length)throw Error(requests.join(','))
 console.log('tab requests',requests.length)
 await page.reload();await page.locator('.today').waitFor()
 await btn('退出登录');await page.locator('.login').waitFor();console.log('PASS')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)})
