// Run with node review-tests/kirsty-shipyard.cjs. No browser or packages needed.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname, '../milling-table/index.html'), 'utf8');
const story = JSON.parse(html.match(/^const STORY = (.+);$/m)[1]);
const logic = html.match(/\/\/ BEGIN SHIPYARD LOGIC([\s\S]*?)\/\/ END SHIPYARD LOGIC/);
assert.ok(logic, 'Could not find the full Shipyard logic');
// Repeatable shuffles, scoped to this copy of the logic.
let seed = 1773;
const math = Object.create(Math);
math.random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
const {bank, plan, questions, begin, answer, advance, retry, score, validRound} =
  new Function('Math', logic[1] + '\nreturn {bank, plan, questions, begin, answer, advance, retry, score, validRound}')(math);

// Check the special transitions outside STORY without running the page.
assert.match(html, /16:\s*\{\s*to:\s*56,/);
assert.match(html, /32:\s*\{\s*to:\s*54,/);
assert.match(html, /35:\s*\[\[['"]snowshoes['"],\s*33\]\]/);

function targetsOf(passage) {
  return passage.c ? passage.c.map(([, to]) => to) : [passage.next];
}

// Check every prefix, so a stop must first appear on departure and stay
// unchanged thereafter. At 40, returning to 32 must not earn a fourth visit.
const variants = {4: [3, 5, 6], 12: [9, 10, 11], 32: [29, 31, 33, 35]};
const stops = new Map();
const reached = new Set();
const pages = new Set();
const routes = new Set();
const endings = {};
function walk(route, expected) {
  const id = route.at(-1);
  const passage = story[id];
  pages.add(id);
  assert.deepEqual(plan(route), expected, route.join(' → '));
  if (passage.end) {
    assert.equal(expected.length, 3);
    routes.add(route.join('/'));
    endings[id] = (endings[id] || 0) + 1;
    return;
  }
  // Keep both choices from 16 to 17. Hidden doors can open on earlier
  // playthroughs. At 30, carrying snowshoes redirects 35 to 33.
  const targets = targetsOf(passage);
  if (id === '16') targets.push(56);
  if (id === '32') targets.push(54);
  if (id === '30') targets.push(33);

  for (const to of targets) {
    const page = Number(id);
    const next = [...route, String(to)];
    const stop = [4, 12, 40].includes(page) || (page === 16 && to === 56) ||
                 (page === 32 && !route.includes('40'));
    if (!stop) {
      walk(next, expected);
      continue;
    }
    const variant = variants[page]?.find(v => route.includes(String(v))) ?? null;
    const item = {page, variant};
    const prompts = questions(item);
    const wanted = bank[page].slice(0, 2).concat(variant ? bank[variant] : bank[page].slice(2));
    assert.deepEqual(prompts, wanted, route.join(' → '));
    assert.equal(prompts.length, 3);
    for (const q of prompts) {
      assert.ok(route.includes(String(q.source)), 'Unread passage for ' + q.ask);
      reached.add(q.ask);
    }
    stops.set(JSON.stringify(item), item);
    walk(next, [...expected, item]);
  }
}
walk(['1'], []);
assert.deepEqual(pages, new Set(Object.keys(story).filter(id => Number(id) < 200)));
assert.deepEqual(endings, {51: 2880, 52: 2880, 53: 192, 54: 2880, 55: 2880, 56: 48, 58: 2880});
assert.equal(routes.size, 7344);
assert.equal(stops.size, 13);
for (const [id, passage] of Object.entries(story)) {
  if (Number(id) < 200 || passage.end) continue;
  for (const to of targetsOf(passage)) assert.deepEqual(plan([id, String(to)]), []);
}

const all = Object.values(bank).flat();
for (const q of all) {
  assert.ok(story[q.source]?.p.length, 'Missing reading for ' + q.ask);
  for (const text of [q.ask, q.why, ...q.answers]) assert.ok(typeof text === 'string' && text.trim());
  assert.equal(q.answers.length, 3);
  assert.equal(new Set(q.answers.map(s => s.trim().toLowerCase())).size, 3);
}
assert.equal(new Set(all.map(q => q.ask)).size, all.length);
// Every real approach to 12 and 32 reads a branch-specific third question.
const fallback = [bank[12][2], bank[32][2]].filter(Boolean);
assert.deepEqual(all.filter(q => !reached.has(q.ask)), fallback);

// Test the round once per distinct stop and variant. Restore from JSON
// between actions, including during feedback, retries and before fitting.
let restores = 0;
function exercise(item, choices) {
  let round = begin(item);
  const marks = [null, null, null];
  function resume(mode) {
    round = JSON.parse(JSON.stringify(round));
    assert.equal(validRound(round, item), true, JSON.stringify(round));
    assert.equal(round.mode, mode);
    assert.deepEqual(round.marks, marks);
    assert.equal(score(round), marks.filter(m => m === 0).length);
    restores++;
  }
  function play(queue, picks, first) {
    assert.deepEqual(round.queue, queue);
    const positions = new Set();
    for (const [step, index] of queue.entries()) {
      resume('ask');
      assert.equal(round.step, step);
      assert.deepEqual([...round.order].sort(), [0, 1, 2]);
      positions.add(round.order.indexOf(0));
      assert.equal(positions.size, step + 1);
      marks[index] = picks[step];
      answer(round, picks[step]);
      answer(round, (picks[step] + 1) % 3); // Double-click cannot replace an answer.
      resume('feedback');
      advance(round);
      if (!first && score(round) >= 2) break;
    }
    resume(score(round) >= 2 ? 'earned' : 'retry');
  }
  play([0, 1, 2], choices, true);
  function tryAgain(picks) {
    const misses = [0, 1, 2].filter(i => marks[i] !== 0);
    retry(round);
    play(misses, picks, false);
  }
  if (round.mode === 'retry') {
    tryAgain([1, 2, 1]);
    // Retain one newly correct response, then retry only the two left.
    if (score(round) === 0 && choices[0] === 1) tryAgain([0, 2, 1]);
    tryAgain([0, 0, 0]);
  }
  assert.equal(round.mode, 'earned');
}
for (const item of stops.values()) {
  for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) for (let c = 0; c < 3; c++) {
    exercise(item, [a, b, c]);
  }
  const r = begin(item);
  for (const patch of [{mode:'earned'}, {mode:'feedback'}, {step:3}, {order:[0, 0, 2]},
                       {queue:[0, 1, 3]}, {marks:[null, null, 3]}, {page:999}, {variant:999}]) {
    assert.equal(validRound({...r, ...patch}, item), false, JSON.stringify(patch));
  }
}
const paths = Object.values(endings).reduce((a, b) => a + b);
console.log(`${paths} choice paths, ${routes.size} distinct routes, ${pages.size} passages, ${Object.keys(endings).length} endings,`,
            `${stops.size} stop variants, ${reached.size} questions and ${restores} round restorations passed.`);
