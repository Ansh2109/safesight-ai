import {test,expect} from '@playwright/test'
test('real webcam changes in React and releases on stop', async({page})=>{
 test.skip(process.env.SS_CAMERA!=='1','Requires explicit local webcam opt-in')
 await page.goto('/')
 await page.getByLabel('Username').fill('browser-test')
 await page.getByLabel('Password').fill('local-browser-test')
 await page.getByRole('button',{name:/Create account|Sign in/}).click()
 await page.getByRole('button',{name:'Start monitoring'}).click()
 try{
 const img=page.getByAltText('Live webcam')
 await expect(img).toBeVisible({timeout:20000})
 const stats=await img.evaluate(async(node:HTMLImageElement)=>{
 const canvas=document.createElement('canvas');canvas.width=80;canvas.height=45
 const ctx=canvas.getContext('2d',{willReadFrequently:true})!,samples=new Set<number>()
 for(let i=0;i<20;i++){
 await new Promise(r=>setTimeout(r,150))
 if(!node.naturalWidth)continue
 ctx.drawImage(node,0,0,80,45)
 samples.add(ctx.getImageData(0,0,80,45).data.reduce((h,v)=>Math.imul(h^v,16777619),2166136261))
 }
 return {width:node.naturalWidth,height:node.naturalHeight,distinct:samples.size}
 })
 console.log('Browser decoded frames',stats)
 expect(stats.distinct).toBeGreaterThan(2)
 expect(stats.width).toBeGreaterThan(200)
 console.log(await (await page.request.get('/api/v1/cameras/local')).json())
 }finally{
 await page.getByText('Stop monitoring').click({timeout:7000})
 await expect(page.getByText('Monitoring stopped')).toBeVisible()
 }
})
