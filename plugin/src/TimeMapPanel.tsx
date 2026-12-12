import React from 'react';
import type { Field, PanelProps } from '@grafana/data';
import { findTimeField } from './findTimeField';
import { buildHeatmap } from './heatmap';

export interface TimeMapOptions {
  title?: string;
  developerName?: string;
  showWeather?: boolean;
  rowsToShow?: number;
  viewMode?: 'table' | 'heatmap';
  defaultMetric?: string;
}

type Props = PanelProps<TimeMapOptions>;

function readValue(field: Field | undefined, row: number): unknown {
  return field?.values[row];
}

function numericValue(field: Field | undefined, row: number, divisor = 1): number | null {
  const value = readValue(field, row);
  return typeof value === 'number' && Number.isFinite(value) ? value / divisor : null;
}

function formatMetric(value: number | null, fractionDigits = 0): string {
  if (value === null) {
    return '—';
  }
  return new Intl.NumberFormat('tr-TR', { maximumFractionDigits: fractionDigits }).format(value);
}

function formatTime(value: unknown): string {
  if (value === null || value === undefined) {
    return '—';
  }
  const parsed = value instanceof Date ? value : new Date(typeof value === 'number' ? value : String(value));
  if (Number.isNaN(parsed.getTime())) {
    return '—';
  }
  return new Intl.DateTimeFormat('tr-TR', {
    timeZone: 'Europe/Istanbul',
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(parsed);
}

const HEATMAP_METRICS: Record<string, { label: string; unit: string; divisor: number }> = {
  github_events: { label: 'GitHub etkinliği', unit: 'olay', divisor: 1 },
  ai_tokens: { label: 'AI token', unit: 'token', divisor: 1 },
  screen_seconds: { label: 'Ekran süresi', unit: 'dk', divisor: 60 },
  class_seconds: { label: 'Ders süresi', unit: 'dk', divisor: 60 },
  spotify_play_count: { label: 'Spotify dinleme', unit: 'parça', divisor: 1 },
  spotify_listened_seconds: { label: 'Spotify dinlenen süre', unit: 'dk', divisor: 60 },
  mac_sleep_seconds: { label: 'Mac uykuda', unit: 'dk', divisor: 60 },
};

function formatCell(value: number | null, divisor: number): string {
  if (value === null) return '';
  return new Intl.NumberFormat('tr-TR', {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(value / divisor);
}

function formatDay(date: string): string {
  return new Intl.DateTimeFormat('tr-TR', {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    timeZone: 'UTC',
  }).format(new Date(`${date}T12:00:00Z`));
}

const HeatmapView: React.FC<{
  fields: Field[];
  timeField: Field | undefined;
  options: TimeMapOptions;
  width: number;
  height: number;
  from: Date;
  to: Date;
}> = ({ fields, timeField, options, width, height, from, to }) => {
  const [metric, setMetric] = React.useState(options.defaultMetric ?? 'github_events');
  const selected = HEATMAP_METRICS[metric] ?? HEATMAP_METRICS.github_events;
  const selectedField = fields.find((field) => field.name === metric);
  const points = Array.from({ length: timeField?.values.length ?? 0 }, (_, row) => ({
    time: timeField?.values[row],
    value: selectedField?.values[row],
  }));
  const grid = buildHeatmap(points, from, to);
  const numericValues = grid.days.flatMap((day) => day.cells).filter((value): value is number => value !== null);
  const maximum = Math.max(0, ...numericValues);
  const developer = options.developerName || 'Student';

  return (
    <div style={{ width, height, overflow: 'auto', padding: 12, boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
        <h3 style={{ margin: '0 0 10px', fontSize: 16 }}>{options.title || 'Haftalık zaman ısı haritası'}</h3>
        <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12 }}>
          <span>Ölçüt</span>
          <select
            aria-label="Isı haritası ölçütü"
            value={metric}
            onChange={(event) => setMetric(event.currentTarget.value)}
            style={{ color: 'inherit', background: '#1f2937', border: '1px solid #475569', borderRadius: 4, padding: '4px 8px' }}
          >
            {Object.entries(HEATMAP_METRICS).map(([key, definition]) => (
              <option key={key} value={key}>{definition.label}</option>
            ))}
          </select>
        </label>
        <span style={{ fontSize: 11, opacity: 0.7 }}>Developed by {developer}</span>
      </div>
      <div style={{ fontSize: 11, opacity: 0.7, marginBottom: 8 }}>{selected.label} · {selected.unit} · Europe/Istanbul</div>
      <div style={{ overflowX: 'auto' }}>
        <div
          role="grid"
          aria-label={`${selected.label} — haftalık saat dağılımı`}
          style={{
            display: 'grid',
            gridTemplateColumns: '86px repeat(24, minmax(25px, 1fr))',
            gap: 3,
            minWidth: 820,
            fontSize: 10,
          }}
        >
          <div role="columnheader" style={{ padding: '5px 2px', opacity: 0.7 }}>Gün / saat</div>
          {grid.hours.map((hour) => (
            <div key={`hour-${hour}`} role="columnheader" style={{ textAlign: 'center', padding: '5px 0', opacity: 0.7 }}>
              {String(hour).padStart(2, '0')}
            </div>
          ))}
          {grid.days.flatMap((day) => [
            <div key={`${day.date}-label`} role="rowheader" style={{ alignSelf: 'center', padding: '4px 2px', whiteSpace: 'nowrap' }}>
              {formatDay(day.date)}
            </div>,
            ...day.cells.map((value, hour) => {
              const display = formatCell(value, selected.divisor);
              const intensity = value === null || value <= 0 || maximum <= 0
                ? 0
                : 0.12 + 0.78 * Math.sqrt(value / maximum);
              const label = value === null
                ? `${day.date} ${String(hour).padStart(2, '0')}:00 — Veri yok`
                : `${day.date} ${String(hour).padStart(2, '0')}:00 — ${display} ${selected.unit}`;
              return (
                <div
                  key={`${day.date}-${hour}`}
                  role="gridcell"
                  aria-label={label}
                  title={label}
                  style={{
                    minHeight: 28,
                    display: 'grid',
                    placeItems: 'center',
                    borderRadius: 3,
                    background: value === null ? 'transparent' : value === 0 ? 'rgba(148, 163, 184, 0.12)' : `hsla(166, 72%, 38%, ${intensity})`,
                    outline: value === null ? '1px solid rgba(148, 163, 184, 0.12)' : undefined,
                    color: 'white',
                  }}
                >
                  {display}
                </div>
              );
            }),
          ])}
        </div>
      </div>
      <small style={{ display: 'block', marginTop: 9, opacity: 0.68 }}>
        Boş hücre bu saat için veri olmadığını gösterir; 0, kaynak kapsamı içinde etkinlik olmadığını gösterir. Mac’in uyanık olması çalıştığın anlamına gelmez.
      </small>
    </div>
  );
};

export const TimeMapPanel: React.FC<Props> = ({ options, data, width, height, timeRange }) => {
  const frame = data.series[0];
  const fields = frame?.fields ?? [];
  const field = (name: string) => fields.find((item) => item.name === name);
  const timeField = findTimeField(fields);
  if (options.viewMode === 'heatmap') {
    return (
      <HeatmapView
        fields={fields}
        timeField={timeField}
        options={options}
        width={width}
        height={height}
        from={timeRange.from.toDate()}
        to={timeRange.to.toDate()}
      />
    );
  }
  const rowCount = timeField?.values.length ?? 0;
  const limit = Math.max(5, Math.min(options.rowsToShow ?? 24, 168));
  const startIndex = Math.max(0, rowCount - limit);
  const rows = Array.from({ length: rowCount - startIndex }, (_, offset) => startIndex + offset).reverse();
  const showWeather = options.showWeather ?? true;

  return (
    <div style={{ width, height, overflow: 'auto', padding: 12, boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 12 }}>
        <h3 style={{ margin: '0 0 10px', fontSize: 16 }}>{options.title || 'Saatlik zaman dağılımı'}</h3>
        <span style={{ fontSize: 11, opacity: 0.7 }}>Developed by {options.developerName || 'Student'}</span>
      </div>
      {rows.length === 0 ? (
        <div style={{ padding: '24px 8px', opacity: 0.8 }}>
          <div>Seçilen aralıkta veri yok.</div>
          <small>Eksik veri sıfır etkinlik olarak yorumlanmaz.</small>
        </div>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '1px solid #555' }}>
              <th style={{ padding: '7px 5px' }}>Tarih / saat (İstanbul)</th>
              <th style={{ padding: '7px 5px' }}>GitHub etkinliği</th>
              <th style={{ padding: '7px 5px' }}>Commit</th>
              <th style={{ padding: '7px 5px' }}>AI token</th>
              <th style={{ padding: '7px 5px' }}>Ekran süresi (dk)</th>
              <th style={{ padding: '7px 5px' }}>Ders (dk)</th>
              {showWeather && <th style={{ padding: '7px 5px' }}>Sıcaklık (°C)</th>}
              {showWeather && <th style={{ padding: '7px 5px' }}>Yağış (mm)</th>}
            </tr>
          </thead>
          <tbody>
            {rows.map((index) => (
              <tr key={`${String(readValue(timeField, index))}-${index}`} style={{ borderBottom: '1px solid #333' }}>
                <td style={{ padding: '6px 5px', whiteSpace: 'nowrap' }}>{formatTime(readValue(timeField, index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('github_events'), index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('github_commits'), index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('ai_tokens'), index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('screen_seconds'), index, 60), 1)}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('class_seconds'), index, 60), 1)}</td>
                {showWeather && <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('temperature_c'), index), 1)}</td>}
                {showWeather && <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('precipitation_mm'), index), 1)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <small style={{ display: 'block', marginTop: 8, opacity: 0.65 }}>
        Kaynak kapsamı dışında kalan saatler “boş zaman” değildir.
      </small>
    </div>
  );
};
