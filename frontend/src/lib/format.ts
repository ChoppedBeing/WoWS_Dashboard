import { getContext } from 'svelte';
import type { Num } from './types';

export interface ColorThresholds {
  wr: number[];
  pr: number[];
}

export interface ColorThresholdContext {
  current: ColorThresholds;
}

export const COLOR_THRESHOLD_CONTEXT = 'wows-dashboard-color-thresholds';

export const DEFAULT_COLOR_THRESHOLDS: ColorThresholds = {
  wr: [47, 49, 52, 54, 56, 60, 65],
  pr: [750, 1100, 1350, 1550, 1750, 2100, 2450],
};

export const WR_THRESHOLD_LABELS = [
  '低い → やや低い',
  'やや低い → 平均',
  '平均 → 良好',
  '良好 → とても良好',
  'とても良好 → 優秀',
  '優秀 → ユニカム',
  'ユニカム → スーパーユニカム',
];

export const PR_THRESHOLD_LABELS = [
  '悪い → やや低い',
  'やや低い → 平均',
  '平均 → 良好',
  '良好 → とても良好',
  'とても良好 → 優秀',
  '優秀 → ユニカム',
  'ユニカム → スーパーユニカム',
];

export function normalizeColorThresholds(value: unknown): ColorThresholds {
  const saved =
    typeof value === 'object' && value !== null && !Array.isArray(value)
      ? (value as Record<string, unknown>)
      : {};
  const normalize = (field: 'wr' | 'pr', min: number, max: number): number[] => {
    const values = Array.isArray(saved[field]) ? saved[field] : [];
    return DEFAULT_COLOR_THRESHOLDS[field]
      .map((fallback, index) => {
        const candidate = values[index];
        if (typeof candidate !== 'number' || !Number.isFinite(candidate)) return fallback;
        return Math.min(max, Math.max(min, candidate));
      })
      .sort((a, b) => a - b);
  };
  return {
    wr: normalize('wr', 0, 100),
    pr: normalize('pr', 0, 10000),
  };
}

export function getColorThresholdContext(): ColorThresholdContext {
  return (
    getContext<ColorThresholdContext>(COLOR_THRESHOLD_CONTEXT) ?? {
      current: DEFAULT_COLOR_THRESHOLDS,
    }
  );
}

// 評価色の境界値はユーザー設定可能。暗背景でも見やすい色調を使う。
export function wrBandColor(val: Num, thresholds = DEFAULT_COLOR_THRESHOLDS): string {
  if (val == null || Number.isNaN(val)) return '#7d8fa1';
  if (val >= thresholds.wr[6]) return '#c39bd3';
  if (val >= thresholds.wr[5]) return '#9b7ec8';
  if (val >= thresholds.wr[4]) return '#6fa8c9';
  if (val >= thresholds.wr[3]) return '#4fae8f';
  if (val >= thresholds.wr[2]) return '#7fb98e';
  if (val >= thresholds.wr[1]) return '#d3b06a';
  if (val >= thresholds.wr[0]) return '#cf8a52';
  return '#cf6b5e';
}

export function wrColorStyle(val: Num, thresholds = DEFAULT_COLOR_THRESHOLDS): string {
  if (val == null || Number.isNaN(val)) return 'color:#7d8fa1;';
  const weight = val >= thresholds.wr[4] || val < thresholds.wr[0] ? 700 : val >= thresholds.wr[2] ? 600 : 400;
  return `color:${wrBandColor(val, thresholds)};font-weight:${weight};`;
}

export function prColorStyle(val: Num, thresholds = DEFAULT_COLOR_THRESHOLDS): string {
  if (val == null || Number.isNaN(val)) return 'color:#7d8fa1;';
  if (val >= thresholds.pr[6]) return 'background-color:#7d5f96;color:#ffffff;font-weight:700;';
  if (val >= thresholds.pr[5]) return 'background-color:#5f4780;color:#ffffff;font-weight:700;';
  if (val >= thresholds.pr[4]) return 'background-color:#33617f;color:#ffffff;font-weight:700;';
  if (val >= thresholds.pr[3]) return 'background-color:#2f6e5c;color:#ffffff;font-weight:700;';
  if (val >= thresholds.pr[2]) return 'background-color:#3d7050;color:#ffffff;font-weight:600;';
  if (val >= thresholds.pr[1]) return 'background-color:#8a6d2a;color:#ffffff;font-weight:600;';
  if (val >= thresholds.pr[0]) return 'background-color:#9c5a2e;color:#ffffff;font-weight:600;';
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
