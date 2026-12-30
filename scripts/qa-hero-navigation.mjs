import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { openBrowser } from './browser-config.mjs';

const base = process.argv[2] || 'http://127.0.0.1:5191/';
const browser = await openBrowser();
let checks = 0;
const check = (value, message) => { assert(value, message); checks++; };
const measurements = [];
const projects = JSON.parse(readFileSync('src/content/projects.json','utf8'));
const featured = JSON.parse(readFileSync('src/content/featured.json','utf8'));
try {
 for (const [width, height] of [[320,740],[390,844],[1366,768]]) {
  for (const theme of ['light','dark']) {
   for (const lang of ['ru','kk','en']) {
    const locale = JSON.parse(readFileSync('src/locales/'+lang+'.json','utf8'));
    const context = await browser.newContext({viewport:{width,height},colorScheme:theme,reducedMotion:'reduce',hasTouch:width<500});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base+'?lang='+lang);
    await page.waitForFunction(() => document.body.dataset.siteReady==='true');
    await page.evaluate(() => document.fonts.ready);
    const hero = page.locator('.keyform-intro-frame');
    const room = page.locator('.room-preview-link');
    const roomBox = await room.boundingBox();
    const heroBox = await hero.boundingBox();
    check(await hero.getAttribute('href') === await page.locator('.keyform-demo').getAttribute('href'), 'Preview and CTA must share Keyform URL');
    check(await hero.getAttribute('aria-label') === locale['keyformHero.cta'], 'Preview accessible name localized');
    check(await room.innerText() === locale['room.open'], 'Room caption localized');
    check(new URL(await room.getAttribute('href')).searchParams.get('lang')===lang, 'Room language preserved');
    check(roomBox.height>=44 && roomBox.y+roomBox.height<=height, 'Room link above fold and touch-size');
    if(width<500)check(roomBox.y+roomBox.height<=heroBox.y,'Room before preview on mobile');
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth), 'No horizontal document overflow');
    check(await hero.locator('img').evaluate(i=>i.complete&&i.naturalWidth>0),'Actual image decoded');
    await room.focus();
    check(await page.evaluate(()=>document.activeElement.classList.contains('room-preview-link') && getComputedStyle(document.activeElement).outlineStyle!=='none'),'Room keyboard focus visible');
    await page.keyboard.press('Tab'); await page.keyboard.press('Tab'); await page.keyboard.press('Tab'); await page.keyboard.press('Tab');
    check(await page.evaluate(()=>document.activeElement.classList.contains('keyform-intro-frame')),'Tab order follows links before screenshot');
    check(await page.evaluate(()=>getComputedStyle(document.activeElement).outlineStyle!=='none'),'Preview keyboard focus visible');
    const roomFont = await room.evaluate(e=>getComputedStyle(e).fontSize);
    check(await page.locator('[data-showcase-panel]:visible').count()===1,'Only active preview visible');
    await page.locator('#choose-'+featured[0]).focus();
    await page.keyboard.press('End');
    check(await page.locator('#choose-'+featured.at(-1)).getAttribute('aria-selected')==='true','Showcase keyboard End selects last project');
    await page.locator('.keyform-intro-actions a.site-internal').click();
    check(await page.locator('.visual-card:visible').count()===projects.length,'All twelve catalog cases visible');
    await page.locator('[data-filter="spatial"]').click();
    check(await page.locator('.visual-card:visible').count()===projects.filter(p=>p.category==='spatial').length,'Spatial filter accurate');
    await page.locator('[data-filter="all"]').click();
    check(await page.locator('.visual-card:visible').count()===projects.length,'Filter reset accurate');
    check(new URL(page.url()).searchParams.get('lang')===lang,'Catalog language preserved');
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Catalog no horizontal overflow');
    check(errors.length===0,'No page errors: '+errors.join('; '));
    measurements.push({width,height,theme,lang,roomBottom:Math.round(roomBox.y+roomBox.height),roomFont,previewTop:Math.round(heroBox.y)});
    await context.close();
   }
  }
 }
 // A link is a navigation, not a JS-only click handler. Test click with an isolated response at the existing external URL.
 const c = await browser.newContext({javaScriptEnabled:false,reducedMotion:'reduce',viewport:{width:390,height:844}});
 const p = await c.newPage();
 await p.goto(base);
 const preview = p.locator('.keyform-intro-frame');
 const keyform = await preview.getAttribute('href');
 await p.route(keyform, route=>route.fulfill({status:200,body:'Keyform navigation target'}));
 await preview.click();
 check(p.url()===keyform, 'No-JS preview link navigates to the same Keyform target');
 await p.goto(base);
 await p.locator('.room-preview-link').focus();
 await p.keyboard.press('Enter');
 await p.waitForURL('**/room/');
 check(p.url().includes('/room/'), 'No-JS room link uses native navigation');
 await c.close();
 console.log(JSON.stringify({checks,measurements},null,2));
} finally { await browser.close(); }
