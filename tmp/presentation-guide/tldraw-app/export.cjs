const { chromium } = require('playwright')
const fs = require('node:fs')
const path = require('node:path')
const { createServer } = require('vite')
;(async()=> {
 const server = await createServer({root:__dirname,server:{host:'127.0.0.1',port:43172,strictPort:true}})
 await server.listen()
 let browser
 try {
  browser = await chromium.launch({channel:'msedge',headless:true})
  const page = await browser.newPage({viewport:{width:1200,height:650}})
  page.on('pageerror', error => console.error(error))
  await page.goto('http://127.0.0.1:43172/')
  await page.waitForFunction(() => typeof window.exportGuide === 'function')
  const {png,snapshot} = await page.evaluate(()=>window.exportGuide())
  fs.writeFileSync(path.join(__dirname,'../tldraw.png'),Buffer.from(png,'base64'))
  fs.writeFileSync(path.resolve(__dirname,'../../../report-output/Invaria_Flow.tldr'),snapshot)
  console.log('Exported native tldraw shapes and PNG')
 } finally {
  if (browser) await browser.close()
  await server.close()
 }
})().catch(error=>{console.error(error);process.exitCode=1})
