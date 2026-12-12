import { PanelPlugin } from '@grafana/data';
import { TimeMapPanel, type TimeMapOptions } from './TimeMapPanel';

export const plugin = new PanelPlugin<TimeMapOptions>(TimeMapPanel).setPanelOptions((builder) =>
  builder
    .addTextInput({
      path: 'title',
      name: 'Panel title',
      defaultValue: 'Saatlik zaman dağılımı',
    })
    .addTextInput({
      path: 'developerName',
      name: 'Developer name',
      defaultValue: 'Student',
    })
    .addSelect({
      path: 'viewMode',
      name: 'Display mode',
      defaultValue: 'table',
      settings: {
        options: [
          { label: 'Hourly table', value: 'table' },
          { label: 'Weekly heatmap', value: 'heatmap' },
        ],
      },
    })
    .addSelect({
      path: 'defaultMetric',
      name: 'Default heatmap metric',
      defaultValue: 'github_events',
      settings: {
        options: [
          { label: 'GitHub events', value: 'github_events' },
          { label: 'AI tokens', value: 'ai_tokens' },
          { label: 'Screen time', value: 'screen_seconds' },
          { label: 'Class duration', value: 'class_seconds' },
          { label: 'Spotify plays', value: 'spotify_play_count' },
          { label: 'Spotify listened minutes', value: 'spotify_listened_seconds' },
          { label: 'Mac sleep minutes', value: 'mac_sleep_seconds' },
        ],
      },
    })
    .addBooleanSwitch({
      path: 'showWeather',
      name: 'Show weather context',
      defaultValue: true,
    })
    .addNumberInput({
      path: 'rowsToShow',
      name: 'Rows to show',
      defaultValue: 24,
      settings: { min: 5, max: 168, step: 1 },
    })
);
