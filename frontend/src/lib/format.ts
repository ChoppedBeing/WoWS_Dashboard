import type { Num } from './types';

// 勝率の色は WoWS Numbers の評価帯に合わせる（暗背景向けに少し明るく調整）
// 65+ Super Unicum / 60+ Unicum / 56+ Great / 54+ Very Good /
// 52+ Good / 49+ Average / 47+ Below Average / 47未満 Bad
export function wrBandColor(val: Num): string {
  if (val == null || Number.isNaN(val)) return '#7d8fa1';
  if (val >= 65.0) return '#c39bd3';
  if (val >= 60.0) return '#9b7ec8';
  if (val >= 56.0) return '#6fa8c9';
  if (val >= 54.0) return '#4fae8f';
  if (val >= 52.0) return '#7fb98e';
  if (val >= 49.0) return '#d3b06a';
  if (val >= 47.0) return '#cf8a52';
  return '#cf6b5e';
}

export function wrColorStyle(val: Num): string {
  if (val == null || Number.isNaN(val)) return 'color:#7d8fa1;';
  const weight = val >= 56.0 || val < 47.0 ? 700 : val >= 52.0 ? 600 : 400;
  return `color:${wrBandColor(val)};font-weight:${weight};`;
}

export function prColorStyle(val: Num): string {
  if (val == null || Number.isNaN(val)) return 'color:#7d8fa1;';
  if (val >= 2450) return 'background-color:#7d5f96;color:#ffffff;font-weight:700;';
  if (val >= 2100) return 'background-color:#5f4780;color:#ffffff;font-weight:700;';
  if (val >= 1750) return 'background-color:#33617f;color:#ffffff;font-weight:700;';
  if (val >= 1550) return 'background-color:#2f6e5c;color:#ffffff;font-weight:700;';
  if (val >= 1350) return 'background-color:#3d7050;color:#ffffff;font-weight:600;';
  if (val >= 1100) return 'background-color:#8a6d2a;color:#ffffff;font-weight:600;';
  if (val >= 750) return 'background-color:#9c5a2e;color:#ffffff;font-weight:600;';
  return 'background-color:#8f3b34;color:#ffffff;font-weight:600;';
}

/** 符号付き差分の文字色（現行版 pr_diff_color_style 相当） */
export function diffColorStyle(val: Num): string {
  if (val == null || Number.isNaN(val) || val === 0) return '';
  return val > 0 ? 'color:#5da88f;font-weight:600;' : 'color:#c05f3c;font-weight:600;';
}

export function fmtInt(val: Num): string {
  if (val == null || Number.isNaN(val)) return '-';
  return Math.round(val).toLocaleString('ja-JP');
}

export function fmtPct1(val: Num): string {
  if (val == null || Number.isNaN(val)) return '-';
  return `${val.toFixed(1)}%`;
}

export function fmt1(val: Num): string {
  if (val == null || Number.isNaN(val)) return '-';
  return val.toFixed(1);
}

export function fmt2(val: Num): string {
  if (val == null || Number.isNaN(val)) return '-';
  return val.toFixed(2);
}

export function fmtSigned1(val: Num, suffix = ''): string {
  if (val == null || Number.isNaN(val)) return '-';
  return `${val >= 0 ? '+' : ''}${val.toFixed(1)}${suffix}`;
}

export function fmtSignedInt(val: Num): string {
  if (val == null || Number.isNaN(val)) return '-';
  const rounded = Math.round(val);
  return `${rounded >= 0 ? '+' : ''}${rounded.toLocaleString('ja-JP')}`;
}

/** Tier別 share は %表記(12.3)でも比率(0.123)でも受けられるようにする */
export function fmtShare(val: Num): string {
  if (val == null || Number.isNaN(val)) return '-';
  const pct = val <= 1 ? val * 100 : val;
  return `${pct.toFixed(1)}%`;
}

/** 艦種内訳: 文字列ならそのまま、オブジェクト/配列なら読みやすく整形 */
export function fmtComposition(comp: unknown): string {
  if (comp == null) return '';
  if (typeof comp === 'string') return comp;
  if (Array.isArray(comp)) return comp.map((c) => String(c)).join(' / ');
  if (typeof comp === 'object') {
    return Object.entries(comp as Record<string, unknown>)
      .map(([k, v]) => `${k}${v}`)
      .join(' / ');
  }
  return String(comp);
}
