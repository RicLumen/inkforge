'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { launch, readArticle } = require('../short-story-skill/scripts/browser/toutiao.cjs');

test('wait for the article and preserve visible section headings in order', async t => {
  const browser = await launch();
  t.after(() => browser.close());
  const page = await browser.newPage();
  const id = '7644837723752104510';
  const url = 'https://www.toutiao.com/article/' + id + '/';
  await page.route('**/*', route => {
    if (route.request().url() !== url) return route.abort();
    return route.fulfill({
      contentType: 'text/html; charset=utf-8',
      body: `<h1> 雨巷 </h1><p>导航</p>
        <article><p hidden>隐藏</p><p style="opacity:0">占位</p></article>
        <script>
          setTimeout(() => document.querySelector('article').insertAdjacentHTML(
            'beforeend', '<p> 雨停了。 </p><h1>第一节</h1><h2 hidden>隐藏</h2><h2>巷口</h2><p>他走进了巷子。</p>'), 50);
        </script><aside>评论</aside>`,
    });
  });
  assert.deepEqual(await readArticle(page, id), {
    title: '雨巷', url, lines: ['雨停了。', '第一节', '巷口', '他走进了巷子。'],
  });
});

test('do not return the first paragraphs while a document is still loading', async t => {
  const browser = await launch();
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.route('**/*', async route => {
    if (route.request().resourceType() === 'script') {
      await new Promise(resolve => setTimeout(resolve, 500));
      return route.fulfill({ contentType: 'application/javascript', body: '' });
    }
    return route.fulfill({
      contentType: 'text/html; charset=utf-8',
      body: '<h1>雨巷</h1><article><p>开头</p><script src="/pause.js"></script><p>结尾</p></article>',
    });
  });
  const article = await readArticle(page, '123');
  assert.deepEqual(article.lines, ['开头', '结尾']);
});

test('reject arbitrary destinations before navigation', async () => {
  await assert.rejects(readArticle(null, '123/other'), /ID/);
});
