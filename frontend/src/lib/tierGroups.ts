import type { PerfTableRow, TierGroup, TierRow } from './types';

export const SUPPORTED_TIER_NUMBERS = Array.from({ length: 11 }, (_, index) => index + 1);
const MAX_TIER_GROUPS = 11;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function finiteNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export function tierNumberFromLabel(label: string): number | null {
  const match = /^T(\d+)$/i.exec(label.trim());
  if (!match) return null;
  const tier = Number(match[1]);
  return Number.isInteger(tier) && tier > 0 ? tier : null;
}

export function normalizeTierGroups(value: unknown): TierGroup[] {
  if (!Array.isArray(value)) return [];

  const groups: TierGroup[] = [];
  const usedIds = new Set<string>();
  const assignedTiers = new Set<number>();

  for (const [index, entry] of value.slice(0, MAX_TIER_GROUPS).entries()) {
    if (!isRecord(entry)) continue;

    const baseId =
      typeof entry.id === 'string' && entry.id.trim()
        ? entry.id.trim()
        : `tier-group-${index + 1}`;
    let id = baseId;
    let suffix = 2;
    while (usedIds.has(id)) {
      id = `${baseId}-${suffix}`;
      suffix += 1;
    }
    usedIds.add(id);

    const baseName =
      typeof entry.name === 'string' && entry.name.trim()
        ? entry.name.trim().slice(0, 32)
        : `グループ ${index + 1}`;
    const tiers = Array.isArray(entry.tiers)
      ? [...new Set(
          entry.tiers.filter(
            (tier): tier is number =>
              typeof tier === 'number' &&
              Number.isInteger(tier) &&
              tier > 0 &&
              tier <= 99 &&
              !assignedTiers.has(tier),
          ),
        )].sort((a, b) => a - b)
      : [];
    tiers.forEach((tier) => assignedTiers.add(tier));
    groups.push({ id, name: baseName, tiers });
  }

  return groups;
}

function weightedAverage(
  rows: TierRow[],
  field: 'win_rate' | 'pr',
): number | null {
  let weightedTotal = 0;
  let weightTotal = 0;
  for (const row of rows) {
    const value = finiteNumber(row[field]);
    const battles = finiteNumber(row.battles);
    if (value === null || battles === null || battles <= 0) continue;
    weightedTotal += value * battles;
    weightTotal += battles;
  }
  return weightTotal > 0 ? weightedTotal / weightTotal : null;
}

function toPerformanceRow(row: TierRow): PerfTableRow {
  return {
    label: row.tier_label,
    battles: row.battles,
    share: row.share,
    win_rate: row.win_rate,
    pr: row.pr,
  };
}

export function buildTierPerformanceRows(
  tierRows: TierRow[],
  configuredGroups: TierGroup[],
): PerfTableRow[] {
  const groups = normalizeTierGroups(configuredGroups);
  const assignedTiers = new Set(groups.flatMap((group) => group.tiers));
  const performanceRows: PerfTableRow[] = [];

  for (const group of groups) {
    const groupTiers = new Set(group.tiers);
    const rows = tierRows.filter((row) => {
      const tier = tierNumberFromLabel(row.tier_label);
      return tier !== null && groupTiers.has(tier);
    });
    if (rows.length === 0) continue;

    const battles = rows.reduce(
      (total, row) => total + (finiteNumber(row.battles) ?? 0),
      0,
    );
    const shares = rows
      .map((row) => finiteNumber(row.share))
      .filter((share): share is number => share !== null);
    performanceRows.push({
      label: group.name,
      battles,
      share: shares.length > 0 ? shares.reduce((sum, share) => sum + share, 0) : null,
      win_rate: weightedAverage(rows, 'win_rate'),
      pr: weightedAverage(rows, 'pr'),
    });
  }

  for (const row of tierRows) {
    const tier = tierNumberFromLabel(row.tier_label);
    if (tier === null || !assignedTiers.has(tier)) {
      performanceRows.push(toPerformanceRow(row));
    }
  }

  return performanceRows;
}
