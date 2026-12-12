export interface HeatmapPoint {
  time: unknown;
  value: unknown;
}

export interface HeatmapDay {
  date: string;
  cells: Array<number | null>;
}

function localParts(value: Date, timeZone: string): Record<string, string> {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(value);
  return Object.fromEntries(parts.filter((part) => part.type !== 'literal').map((part) => [part.type, part.value]));
}

function dayKey(value: Date, timeZone: string): string {
  const parts = localParts(value, timeZone);
  return `${parts.year}-${parts.month}-${parts.day}`;
}

function hourNumber(value: Date, timeZone: string): number {
  return Number(localParts(value, timeZone).hour);
}

function parseDate(value: unknown): Date | null {
  const parsed = value instanceof Date ? value : new Date(typeof value === 'number' ? value : String(value ?? ''));
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function dateKeys(start: Date, endExclusive: Date, timeZone: string): string[] {
  const first = dayKey(start, timeZone);
  const last = dayKey(new Date(endExclusive.getTime() - 1), timeZone);
  const keys: string[] = [];
  const cursor = new Date(`${first}T00:00:00.000Z`);
  const lastDate = new Date(`${last}T00:00:00.000Z`);
  while (cursor <= lastDate) {
    keys.push(cursor.toISOString().slice(0, 10));
    cursor.setUTCDate(cursor.getUTCDate() + 1);
  }
  return keys;
}

export function buildHeatmap(
  points: HeatmapPoint[],
  from: Date,
  to: Date,
  timeZone = 'Europe/Istanbul',
): { days: HeatmapDay[]; hours: number[] } {
  if (Number.isNaN(from.getTime()) || Number.isNaN(to.getTime()) || from >= to) {
    return { days: [], hours: Array.from({ length: 24 }, (_, hour) => hour) };
  }
  const keys = dateKeys(from, to, timeZone);
  const values = new Map<string, { total: number; unknown: boolean }>();
  for (const point of points) {
    const time = parseDate(point.time);
    if (!time || time < from || time >= to) {
      continue;
    }
    const key = `${dayKey(time, timeZone)}:${hourNumber(time, timeZone)}`;
    const current = values.get(key) ?? { total: 0, unknown: false };
    if (typeof point.value === 'number' && Number.isFinite(point.value)) {
      current.total += point.value;
    } else {
      current.unknown = true;
    }
    values.set(key, current);
  }
  return {
    days: keys.map((date) => ({
      date,
      cells: Array.from({ length: 24 }, (_, hour) => {
        const value = values.get(`${date}:${hour}`);
        return value && !value.unknown ? value.total : null;
      }),
    })),
    hours: Array.from({ length: 24 }, (_, hour) => hour),
  };
}
