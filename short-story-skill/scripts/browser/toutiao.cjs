'use strict';

// Only read the public article for this ID, in a temporary browser profile.
const { chromium } = require('playwright-core');

async function launch() {
  for (const channel of ['chrome', 'msedge', 'chromium']) {
    try {
      return await chromium.launch({ channel, headless: true, timeout: 10000 });
    } catch (err) {
      if (!/not found|doesn't exist/.test(err.message)) throw err;
    }
  }
  throw new Error('找不到可用的 Chrome、Edge 或 Playwright Chromium。');
}

async function readArticle(page, id) {
  if (!/^[0-9]{1,20}$/.test(id)) throw new Error('章节 ID 无效。');
  const url = 'https://www.toutiao.com/article/' + id + '/';
  await page.goto(url, { waitUntil: 'commit', timeout: 15000 });
  const result = await page.waitForFunction(expected => {
    // Large server-rendered articles can already have paragraphs while the
    // browser is still parsing the rest of the document.
    if (document.readyState === 'loading' || location.origin + location.pathname !== expected) return null;
    const visible = el => el?.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
    const heading = document.querySelector('h1');
    const lines = [...document.querySelectorAll('article :is(p, h1, h2, h3, h4, h5, h6)')]
      .filter(visible).map(el => el.innerText.trim()).filter(Boolean);
    if (lines.length && visible(heading) && heading.innerText.trim()) {
      return { url: expected, title: heading.innerText.trim(), lines };
    }
  }, url, { timeout: 25000, polling: 250 });
  return result.jsonValue();
}

async function main() {
  const browser = await launch();
  try {
    const page = await browser.newPage({ locale: 'zh-CN' });
    const article = await readArticle(page, process.argv[2]);
    process.stdout.write(JSON.stringify(article));
  } finally {
    await browser.close();
  }
}

module.exports = { launch, readArticle };
if (require.main === module) {
  main().catch(error => {
    console.error(error.message.startsWith('找不到可用') ? error.message :
      '今日头条未显示可读的公开文章，可能未收录或需要验证。');
    process.exitCode = 1;
  });
}
