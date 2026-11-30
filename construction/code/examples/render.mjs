// HTML → pixels and evidence regions, using a browser managed by Puppeteer.
import puppeteer from 'puppeteer';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const [source, image, layoutFile, w, h='0', s='2'] = process.argv.slice(2);
const width=Number(w), height=Number(h), scale=Number(s);
if(!source || !image || !layoutFile || width<=0 || scale<=0) throw new Error('Expected HTML, image, layout, width, optional height and scale');
const browser=await puppeteer.launch({headless:true});
try {
  const page=await browser.newPage();
  const failures=[];
  page.on('requestfailed',r=>failures.push(r.url()));
  await page.setViewport({width,height:height||200,deviceScaleFactor:scale});
  await page.goto(pathToFileURL(path.resolve(source)).href,{waitUntil:'load'});
  await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(im=>im.decode()))});
  if(failures.length) throw new Error('Failed resources: '+failures.join(', '));
  const finalHeight=height||await page.evaluate(()=>Math.ceil(document.documentElement.scrollHeight));
  await page.setViewport({width,height:finalHeight,deviceScaleFactor:scale});
  const regions=await page.evaluate(scale=>[...document.querySelectorAll('[data-r]')].map(el=>{
    const b=el.getBoundingClientRect();
    return {region_id:el.dataset.r,type:el.dataset.t||'region',bbox_xyxy:[b.left,b.top,b.right,b.bottom].map(x=>Math.round(x*scale*10)/10)};
  }),scale);
  await page.screenshot({path:image,clip:{x:0,y:0,width,height:finalHeight}});
  fs.writeFileSync(layoutFile,JSON.stringify({image:path.basename(image),image_size:[width*scale,finalHeight*scale],coordinate_system:'final-image pixels, top-left origin, xyxy',regions},null,2));
} finally {await browser.close()}
