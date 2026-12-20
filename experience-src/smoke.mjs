import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const executablePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const url = process.env.EXPERIENCE_URL || 'http://127.0.0.1:8765/experience/';
const browser = await chromium.launch({executablePath, headless:true, args:['--use-gl=angle','--use-angle=swiftshader']});
try {
  for (const viewport of [{width:1440,height:900},{width:390,height:844}]) {
    const page = await browser.newPage({viewport});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(url);
    await page.locator('#scene canvas').waitFor();
    assert.equal(await page.locator('#project-title').textContent(), 'Billing Action Gateway');
    await page.locator('#next').click();
    assert.equal(await page.locator('#project-title').textContent(), 'Multi-Agent Revenue Engine');
    assert.match(await page.locator('#case-link').getAttribute('href'), /revenue\.html$/);
    const geometry = await page.evaluate(() => ({
      viewport:document.documentElement.clientWidth,
      page:document.documentElement.scrollWidth,
      card:document.querySelector('.station-card').getBoundingClientRect().right,
    }));
    assert.ok(geometry.page <= geometry.viewport + 1, `horizontal overflow: ${JSON.stringify(geometry)}`);
    assert.ok(geometry.card <= geometry.viewport + 1, `card clipped: ${JSON.stringify(geometry)}`);
    assert.deepEqual(errors, []);
    console.log(`${viewport.width}px: WebGL, navigation, links and layout passed`);
    await page.close();
  }
  const home = await browser.newPage({viewport:{width:390,height:844}});
  await home.goto(url.replace(/experience\/?$/, ''));
  assert.ok(await home.locator('a[href="experience/"]').isVisible());
  const homeWidth = await home.evaluate(() => ({viewport:document.documentElement.clientWidth,page:document.documentElement.scrollWidth}));
  assert.ok(homeWidth.page <= homeWidth.viewport + 1, `home page overflow: ${JSON.stringify(homeWidth)}`);
  await home.close();
} finally { await browser.close(); }
