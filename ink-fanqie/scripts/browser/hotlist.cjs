'use strict';

const { chromium } = require('playwright-core');
const path = require('node:path');
const os = require('node:os');

const ORIGIN = 'https://fanqienovel.com';
const BOARD = ORIGIN + '/main/writer/inspiration?type=3';
const FEED = ORIGIN + '/api/author/short_article/douyin_hot_list/v0/';
const CARD = '.hot-story__list .hot-story-card';
const channels = { 1: '渠道高热', 2: '番茄高热' };

function story(item) {
  const match = /^https:\/\/fanqienovel\.com\/reader\/([0-9]{1,20})\/?(?:[?#].*)?$/.exec(item.video_url);
  const title = String(item.book_name || '').trim();
  const author = String(item.author || '').trim();
  return {
    id: match?.[1] || '', title, author, channel: channels[item.module] || '其他',
    expected: Number(item.word_number), intro: String(item.content || '').trim(),
    tags: (item.category || []).map(category => category.name).filter(Boolean),
  };
}

// Observe only the response the signed-in page loads for its visible story list.
// Never copy request headers, session data or unrelated dashboard responses.
async function readBoard(page, timeout = 300000) {
  let total = null, failure;
  const items = new Map();
  async function receive(response) {
    if (response.url().split('?')[0] !== FEED || !response.ok()) return;
    try {
      const { data } = await response.json();
      const count = Number(data.total_count);
      if (!Array.isArray(data.item_list) || !Number.isSafeInteger(count) || count < 1)
        throw new Error('榜单为空或格式已变更。');
      total = count;
      for (const entry of data.item_list) {
        const row = story(entry);
        items.set(row.id || row.title + '\n' + row.author, row);
      }
    } catch {
      failure = new Error('无法确认榜单总数或作品信息，请检查作家专区的热门故事。');
    }
  }
  page.on('response', receive);
  try {
    await page.goto(BOARD, { waitUntil: 'commit', timeout: 25000 });
    let login = false, navigated = false, previousCount = 0;
    const deadline = Date.now() + timeout;
    let progress = Date.now();
    while (Date.now() < deadline && !page.isClosed()) {
      if (failure) throw failure;
      const url = new URL(page.url());
      if (url.origin === ORIGIN && url.pathname === '/main/writer/login') {
        login = true;
        progress = Date.now();
      } else if (login && !navigated && url.origin === ORIGIN &&
                 (url.pathname !== '/main/writer/inspiration' || url.searchParams.get('type') !== '3')) {
        navigated = true;
        await page.goto(BOARD, { waitUntil: 'commit', timeout: 25000 });
      } else if (total && items.size === total) {
        await page.locator(CARD).first().waitFor({ state: 'visible', timeout: 10000 });
        return { total, entries: [...items.values()] };
      } else if (total && items.size > previousCount) {
        previousCount = items.size;
        progress = Date.now();
        await page.locator(CARD).last().scrollIntoViewIfNeeded({ timeout: 10000 });
        const more = page.locator('.hot-story').getByRole('button', { name: /^(下一页|加载更多)$/ });
        if (await more.count() === 1 && await more.isVisible() && await more.isEnabled()) await more.click();
      } else if (Date.now() - progress > 30000) {
        throw new Error(`热榜加载不完整（${items.size}/${total ?? '未知'}），未替换当天榜单。`);
      }
      await page.waitForTimeout(300);
    }
    throw new Error('作家专区登录超时或窗口已关闭。');
  } finally {
    page.off('response', receive);
  }
}

async function main() {
  const remember = process.argv.includes('--remember');
  let context;
  for (const channel of ['chrome', 'msedge', 'chromium']) {
    const dir = remember ? path.join(os.homedir(), '.inkforge', 'writer-' + channel) : '';
    try {
      context = await chromium.launchPersistentContext(dir, { channel, headless: false, locale: 'zh-CN', viewport: null });
      break;
    } catch (error) {
      if (!/not found|doesn't exist/.test(error.message)) throw error;
    }
  }
  if (!context) throw new Error('找不到 Chrome 或 Edge。');
  try {
    const page = context.pages()[0] || await context.newPage();
    process.stdout.write(JSON.stringify(await readBoard(page)));
  } finally {
    await context.close();
  }
}

module.exports = { readBoard, story, BOARD, FEED };
if (require.main === module) {
  main().catch(error => {
    console.error(error.message.split('\n')[0]);
    process.exitCode = 1;
  });
}
