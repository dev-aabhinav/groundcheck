// Records docs/demo.gif's source video (see DEPLOYMENT.md, "The demo GIF").
// Needs the website on :3000 built with NEXT_PUBLIC_API_URL pointing at a
// running API on :8000. Usage: node docs/demo-recording.js <video-dir>
const { chromium } = require('playwright');
const dir = process.argv[2];
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1100, height: 720 }, recordVideo: { dir, size: { width: 1100, height: 720 } } });
  const p = await ctx.newPage();
  const pause = (ms) => p.waitForTimeout(ms);
  await p.goto('http://localhost:3000/', { waitUntil: 'networkidle' });
  await pause(1200);
  await p.selectOption('#example', 'wrong-citations');
  await pause(1500);
  await p.getByRole('button', { name: 'Check answer' }).click();
  await p.locator('[aria-label^="Claim 1"]').first().waitFor({ timeout: 60000 });
  await pause(800);
  await p.locator('[aria-label^="Claim 1"]').first().scrollIntoViewIfNeeded();
  await p.mouse.wheel(0, 250); await pause(1500);
  for (const n of [2, 3]) {
    const c = p.locator(`[aria-label^="Claim ${n}"]`).first();
    if (await c.count()) { await c.click(); await pause(1800); }
  }
  await p.mouse.wheel(0, 500); await pause(1800);
  await p.mouse.wheel(0, 500); await pause(1800);
  await p.goto('http://localhost:3000/examples', { waitUntil: 'networkidle' }); await pause(1800);
  await p.goto('http://localhost:3000/evaluation', { waitUntil: 'networkidle' }); await pause(1500);
  await p.mouse.wheel(0, 450); await pause(2200);
  await ctx.close(); await b.close();
})();
