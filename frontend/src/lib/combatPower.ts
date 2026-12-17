import type { CombatPowerSettings, XvmRow } from './types';

export const DEFAULT_COMBAT_POWER: CombatPowerSettings = {
  overall_weight: 60,
  wr_weight: 50,
  overall_reliability_battles: 1000,
  ship_reliability_battles: 50,
  gradient: true,
  anchors: [3000, 4000, 5000, 6000, 7000, 8000, 9000],
  show_team_avg_wr: true,
  show_team_avg_power: true,
};

export function normalizeCombatPower(
  value: Partial<CombatPowerSettings> | null | undefined,
): CombatPowerSettings {
  const merged = { ...DEFAULT_COMBAT_POWER, ...(value ?? {}) };
  const anchors = Array.isArray(merged.anchors) ? [...merged.anchors] : [];
  while (anchors.length < 7) anchors.push(DEFAULT_COMBAT_POWER.anchors[anchors.length]);
  merged.anchors = anchors.slice(0, 7).map((v, i) =>
    Number.isFinite(v) ? Math.min(10000, Math.max(0, v)) : DEFAULT_COMBAT_POWER.anchors[i],
  );
  // 基準点は昇順に整える（補間が壊れないように）
  merged.anchors.sort((a, b) => a - b);
  return merged;
}

function reliability(battles: number | null | undefined, fullAt: number): number {
  const b = Math.max(0, battles ?? 0);
  const k = Math.max(1, fullAt);
  // 戦闘数が fullAt のとき約0.63、3倍で約0.95になる曲線
  return 1 - Math.exp(-b / k);
}

function componentScore(
  wr: number | null | undefined,
  pr: number | null | undefined,
  battles: number | null | undefined,
  fullAt: number,
  wrWeight: number,
): number | null {
  if (wr == null && pr == null) return null;
  const wrScore = wr == null ? null : (wr - 49) * 250;
  const prScore = pr == null ? null : (pr - 1100) * 2.5;
  let score: number;
  if (wrScore != null && prScore != null) {
    const w = Math.min(100, Math.max(0, wrWeight)) / 100;
    score = wrScore * w + prScore * (1 - w);
  } else {
    score = (wrScore ?? prScore) as number;
  }
  return score * reliability(battles, fullAt);
}

/**
 * 戦闘力 0〜10000。5000が平均的プレイヤー。
 * 非公開・データなしは平均値5000を返す（チーム平均の計算用）。
 */
export function combatPower(row: XvmRow, cfg: CombatPowerSettings): number {
  if (row.hidden_profile) return 5000;
  const overall = componentScore(
    row.overall_wr,
    row.overall_pr,
    row.overall_battles,
    cfg.overall_reliability_battles,
    cfg.wr_weight,
  );
  const ship = componentScore(
    row.ship_wr,
    row.ship_pr,
    row.ship_battles,
    cfg.ship_reliability_battles,
    cfg.wr_weight,
  );
  if (overall == null && ship == null) return 5000;
  const ow = Math.min(100, Math.max(0, cfg.overall_weight)) / 100;
  let deviation: number;
  if (overall != null && ship != null) {
    deviation = overall * ow + ship * (1 - ow);
  } else {
    deviation = (overall ?? ship) as number;
  }
  return Math.round(Math.min(10000, Math.max(0, 5000 + deviation)));
}

export function teamAvgCombatPower(rows: XvmRow[], cfg: CombatPowerSettings): number | null {
  if (rows.length === 0) return null;
  const total = rows.reduce((sum, row) => sum + combatPower(row, cfg), 0);
  return Math.round(total / rows.length);
}

// 基準点ごとの色（赤→橙→黄土→緑→青→紫→明るい紫）
const ANCHOR_COLORS: [number, number, number][] = [
  [143, 59, 52],
  [156, 90, 46],
  [138, 109, 42],
  [61, 112, 80],
  [51, 97, 127],
  [95, 71, 128],
  [125, 95, 150],
];

function rgbCss([r, g, b]: [number, number, number]): string {
  return `rgb(${Math.round(r)},${Math.round(g)},${Math.round(b)})`;
}

/** 戦闘力の背景色。gradient=false のときは最寄り基準点の色（帯方式） */
export function combatPowerColor(power: number, cfg: CombatPowerSettings): string {
  const anchors = cfg.anchors;
  if (!cfg.gradient) {
    let best = 0;
    for (let i = 1; i < anchors.length; i++) {
      if (Math.abs(power - anchors[i]) < Math.abs(power - anchors[best])) best = i;
    }
    return rgbCss(ANCHOR_COLORS[best]);
  }
  if (power <= anchors[0]) return rgbCss(ANCHOR_COLORS[0]);
  if (power >= anchors[anchors.length - 1]) {
    return rgbCss(ANCHOR_COLORS[ANCHOR_COLORS.length - 1]);
  }
  for (let i = 0; i < anchors.length - 1; i++) {
    if (power >= anchors[i] && power <= anchors[i + 1]) {
      const span = anchors[i + 1] - anchors[i];
      const t = span > 0 ? (power - anchors[i]) / span : 0;
      const c1 = ANCHOR_COLORS[i];
      const c2 = ANCHOR_COLORS[i + 1];
      return rgbCss([
        c1[0] + (c2[0] - c1[0]) * t,
        c1[1] + (c2[1] - c1[1]) * t,
        c1[2] + (c2[2] - c1[2]) * t,
      ]);
    }
  }
  return rgbCss(ANCHOR_COLORS[3]);
}

export function combatPowerStyle(power: number, cfg: CombatPowerSettings): string {
  return `background-color:${combatPowerColor(power, cfg)};color:#ffffff;font-weight:700;`;
}
