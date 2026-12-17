import { wrBandColor } from './format';
import type { XvmMatchRecord, XvmPlayModeFilter, XvmPlayModeValue } from './types';

/** XVM記録・統計タブの定数と純関数（表示ロジックから分離）。 */

export const PLAY_MODE_OPTIONS: { key: XvmPlayModeFilter; label: string }[] = [
  { key: 'all', label: '総合' },
  { key: 'solo', label: 'ソロ' },
  { key: 'div2', label: '二人プラ' },
  { key: 'div3', label: '三人プラ' },
];

export const PLAY_MODE_EDIT_OPTIONS: { key: XvmPlayModeValue; label: string }[] = [
  { key: 'solo', label: 'ソロ' },
  { key: 'div2', label: '二人プラ' },
  { key: 'div3', label: '三人プラ' },
  { key: '', label: '不明に戻す' },
];

export const RESULT_COLORS: Record<string, string> = {
  win: '#5da88f',
  loss: '#c05f3c',
  draw: '#c2a15c',
  '': '#7d8fa1',
};

export function editLabel(m: XvmMatchRecord): string {
  return `#${m.id} | ${m.match_datetime || m.captured_at} | ${m.map_name || '-'} | ${m.play_mode_label} (${m.result_label})`;
}

/**
 * 曜日×時間帯ヒートマップのセル色。WoWS Numbers の評価帯の色を使い、
 * 戦闘数が少ないマスは薄くして誤読を防ぐ。
 */
export function heatStyle(winRate: number | null | undefined, battles: number): string {
  if (winRate == null || battles === 0) return '';
  const hex = wrBandColor(winRate);
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  const confidence = Math.min(1, battles / 10);
  const alpha = 0.1 + 0.45 * confidence;
  return `background: rgba(${r},${g},${b}, ${alpha.toFixed(3)});`;
}

export function fmtR(v: number | null | undefined): string {
  return v == null ? '-' : v.toFixed(3);
}
