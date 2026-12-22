'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { launch, readArticle } = require('../short-story-skill/scripts/browser/toutiao.cjs');

test('wait for the article and extract only visible body paragraphs', async t => {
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
            'beforeend', '<p> 雨停了。 </p><p>他走进了巷子。</p>'), 50);
        </script><aside>评论</aside>`,
    });
  });
  assert.deepEqual(await readArticle(page, id), {
    title: '雨巷', url, lines: ['雨停了。', '他走进了巷子。'],
  });
});

test('reject arbitrary destinations before navigation', async () => {
  await assert.rejects(readArticle(null, '123/other'), /ID/);
});
