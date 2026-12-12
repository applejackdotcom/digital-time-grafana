import assert from 'node:assert/strict';
import test from 'node:test';

import { buildHeatmap } from '../src/heatmap.ts';

test('maps UTC buckets into Istanbul dates and leaves unknown hours blank', () => {
  const grid = buildHeatmap(
    [
      { time: '2026-12-08T21:00:00Z', value: 0 },
      { time: '2026-12-08T22:00:00Z', value: null },
    ],
    new Date('2026-12-08T21:00:00Z'),
    new Date('2026-12-09T21:00:00Z'),
  );

  assert.deepEqual(grid.days.map((day) => day.date), ['2026-12-09']);
  assert.equal(grid.days[0].cells[0], 0);
  assert.equal(grid.days[0].cells[1], null);
  assert.equal(grid.days[0].cells[2], null);
});

test('keeps Istanbul summer and winter hours aligned to UTC+3', () => {
  const grid = buildHeatmap(
    [
      { time: '2026-06-01T21:00:00Z', value: 3 },
      { time: '2026-12-01T21:00:00Z', value: 4 },
    ],
    new Date('2026-06-01T21:00:00Z'),
    new Date('2026-12-01T22:00:00Z'),
  );

  const summer = grid.days.find((day) => day.date === '2026-06-02');
  const winter = grid.days.find((day) => day.date === '2026-12-02');
  assert.equal(summer.cells[0], 3);
  assert.equal(winter.cells[0], 4);
});

test('skips the nonexistent local hour during a daylight-saving transition', () => {
  const grid = buildHeatmap(
    [
      { time: '2026-03-29T00:00:00Z', value: 1 },
      { time: '2026-03-29T01:00:00Z', value: 2 },
    ],
    new Date('2026-03-28T23:00:00Z'),
    new Date('2026-03-29T22:00:00Z'),
    'Europe/Berlin',
  );

  const day = grid.days.find((item) => item.date === '2026-03-29');
  assert.equal(day.cells[1], 1);
  assert.equal(day.cells[2], null);
  assert.equal(day.cells[3], 2);
});
