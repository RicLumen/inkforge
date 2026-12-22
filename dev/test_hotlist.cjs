'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { launch } = require('../short-story-skill/scripts/browser/toutiao.cjs');
const { readBoard, story, BOARD, FEED } = require('../short-story-skill/scripts/browser/hotlist.cjs');

function entry(index) {
  return {
    book_name: '故事' + index, author: '笔名', module: index % 2 + 1, content: '开头',
    book_id: '1000' + index, video_url: 'https://fanqienovel.com/reader/771999999999999999' + index,
    word_number: 12340 + index, category: [{ name: '婚姻家庭' }],
  };
}

test('chapter links must belong to Fanqie and keep all digits', () => {
  assert.equal(story(entry(1)).id, '7719999999999999991');
  assert.equal(story({ ...entry(1), video_url: 'https://other.example/reader/1' }).id, '');
  assert.equal(story(entry(1)).channel, '番茄高热');
  assert.equal(story(entry(2)).channel, '渠道高热');
});

test('read the entire board in order, including entries past the first screen', async t => {
  const browser = await launch();
  t.after(() => browser.close());
  const page = await browser.newPage();
  const url = FEED + '?page=2';
  await page.route('**/*', route => {
    const address = route.request().url();
    if (address === BOARD) {
      return route.fulfill({ contentType: 'text/html; charset=utf-8', body:
        `<main class="hot-story"><div class="hot-story__list"></div>
        <button onclick="more('${url}')">下一页</button></main>
        <script>
          async function more(url){
            const {data} = await (await fetch(url)).json();
            for (const row of data.item_list) {
              const card=document.createElement('div');
              card.className='hot-story-card';
              card.textContent=row.book_name;
              document.querySelector('.hot-story__list').append(card);
            }
          }
          more('${FEED}');
        </script>` });
    }
    if (address !== FEED && address !== url) return route.abort();
    const ids = address === FEED ? [1,2,3,4] : [4,5,6,7];
    return route.fulfill({ json: { data: { total_count: 7, item_list: ids.map(entry) } } });
  });
  const board = await readBoard(page, 8000);
  assert.equal(board.total, 7);
  assert.deepEqual(board.entries.map(row => row.title), [1,2,3,4,5,6,7].map(n => '故事'+n));
});
