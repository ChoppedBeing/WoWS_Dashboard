/** SVG自前描画グラフ用の小さなヘルパー（ライブラリ不使用） */

/** [min, max] を含む「きりのいい」目盛りを返す */
export function niceTicks(min: number, max: number, count = 5): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [];
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const span = max - min;
  const rawStep = span / Math.max(1, count - 1);
  const mag = 10 ** Math.floor(Math.log10(rawStep));
  const norm = rawStep / mag;
  const step = (norm >= 5 ? 5 : norm >= 2 ? 2 : 1) * mag;
  const start = Math.ceil(min / step) * step;
  const ticks: number[] = [];
  for (let v = start; v <= max + step * 1e-9; v += step) {
    ticks.push(Math.round(v / step) * step);
  }
  return ticks;
}

/** 値域に余白を付けた [min, max] を返す */
export function paddedDomain(
  values: number[],
  padRatio = 0.08,
  fallback: [number, number] = [0, 1],
): [number, number] {
  const nums = values.filter((v) => Number.isFinite(v));
  if (nums.length === 0) return fallback;
  let min = Math.min(...nums);
  let max = Math.max(...nums);
  if (min === max) {
    const pad = Math.abs(min) * 0.1 || 1;
    min -= pad;
    max += pad;
    return [min, max];
  }
  const pad = (max - min) * padRatio;
  return [min - pad, max + pad];
}

export function linearScale(
  domain: [number, number],
  range: [number, number],
): (v: number) => number {
  const [d0, d1] = domain;
  const [r0, r1] = range;
  const span = d1 - d0 || 1;
  return (v: number) => r0 + ((v - d0) / span) * (r1 - r0);
}

/** 目盛りラベル（整数はカンマ区切り、小数は最大1桁） */
export function tickLabel(v: number): string {
  if (Number.isInteger(v)) return v.toLocaleString('ja-JP');
  return v.toFixed(1);
}
