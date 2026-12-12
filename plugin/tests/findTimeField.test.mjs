import assert from 'node:assert/strict';
import test from 'node:test';

import { findTimeField } from '../src/findTimeField.ts';

test('recognizes Grafana time fields without case sensitivity', () => {
  const grafanaField = { name: 'Time', values: [new Date('2026-12-01T06:00:00Z')] };

  assert.equal(findTimeField([grafanaField]), grafanaField);
});

test('falls back to the canonical bucket field', () => {
  const bucketField = { name: 'bucket_utc', values: [new Date('2026-12-01T06:00:00Z')] };

  assert.equal(findTimeField([bucketField]), bucketField);
});
