import type { XvmRow } from './types';

export type ColumnKind = 'wr' | 'pr' | 'pct1' | 'int' | 'dec1' | 'dec2' | 'power';
export type ColumnGroupKey = 'identity' | 'power' | 'ship' | 'overall';

export interface XvmColumn {
  key: keyof XvmRow;
  label: string;
  shortLabel: string;
  kind: ColumnKind | 'tier' | 'ship_type' | 'ship_name' | 'player_name';
  defaultGroup: ColumnGroupKey;
  defaultOn: boolean;
}

export const COLUMN_GROUPS: { key: ColumnGroupKey; label: string }[] = [
  { key: 'identity', label: '艦艇・プレイヤー' },
  { key: 'power', label: '戦闘力' },
  { key: 'ship', label: '個艦戦績' },
  { key: 'overall', label: '全体戦績' },
];

// Default order preserves the current table layout before removing its group headings.
export const XVM_COLUMNS = [
  { key: 'tier', label: 'Tier', shortLabel: 'Tier', kind: 'tier', defaultGroup: 'identity', defaultOn: true },
  { key: 'ship_type', label: '艦種', shortLabel: '艦種', kind: 'ship_type', defaultGroup: 'identity', defaultOn: true },
  { key: 'ship_name', label: '艦名', shortLabel: '艦名', kind: 'ship_name', defaultGroup: 'identity', defaultOn: true },
  { key: 'player_name', label: 'プレイヤー名', shortLabel: 'プレイヤー名', kind: 'player_name', defaultGroup: 'identity', defaultOn: true },
  { key: 'combat_power', label: '戦闘力', shortLabel: '戦闘力', kind: 'power', defaultGroup: 'power', defaultOn: true },
  { key: 'ship_wr', label: '個艦勝率', shortLabel: '勝率', kind: 'wr', defaultGroup: 'ship', defaultOn: true },
  { key: 'ship_pr', label: '個艦PR', shortLabel: 'PR', kind: 'pr', defaultGroup: 'ship', defaultOn: true },
  { key: 'ship_dmg', label: '個艦平均ダメ', shortLabel: '平均ダメ', kind: 'int', defaultGroup: 'ship', defaultOn: true },
  { key: 'ship_surv', label: '個艦生存率', shortLabel: '生存率', kind: 'pct1', defaultGroup: 'ship', defaultOn: true },
  { key: 'ship_battles', label: '個艦戦闘数', shortLabel: '戦闘数', kind: 'int', defaultGroup: 'ship', defaultOn: false },
  { key: 'ship_kd', label: '個艦K/D', shortLabel: 'K/D', kind: 'dec2', defaultGroup: 'ship', defaultOn: false },
  { key: 'ship_frags', label: '個艦平均撃沈', shortLabel: '平均撃沈', kind: 'dec2', defaultGroup: 'ship', defaultOn: false },
  { key: 'overall_wr', label: '全体勝率', shortLabel: '勝率', kind: 'wr', defaultGroup: 'overall', defaultOn: true },
  { key: 'overall_pr', label: '全体PR', shortLabel: 'PR', kind: 'pr', defaultGroup: 'overall', defaultOn: true },
  { key: 'avg_tier', label: '平均Tier', shortLabel: '平均Tier', kind: 'dec1', defaultGroup: 'overall', defaultOn: true },
  { key: 'overall_battles', label: '全体戦闘数', shortLabel: '戦闘数', kind: 'int', defaultGroup: 'overall', defaultOn: false },
  { key: 'overall_dmg', label: '全体平均ダメ', shortLabel: '平均ダメ', kind: 'int', defaultGroup: 'overall', defaultOn: false },
  { key: 'overall_kd', label: '全体K/D', shortLabel: 'K/D', kind: 'dec2', defaultGroup: 'overall', defaultOn: false },
] satisfies XvmColumn[];

export type ColumnVisibility = Record<string, boolean>;

export type XvmColumnKey = (typeof XVM_COLUMNS)[number]['key'];
export type ColumnGroups = Record<XvmColumnKey, ColumnGroupKey>;

const columnGroupKeys = new Set<string>(COLUMN_GROUPS.map((group) => group.key));

export function defaultColumnVisibility(): ColumnVisibility {
  const vis: ColumnVisibility = {};
  for (const col of XVM_COLUMNS) vis[col.key] = col.defaultOn;
  return vis;
}

export function defaultColumnGroups(): ColumnGroups {
  const groups = {} as ColumnGroups;
  for (const column of XVM_COLUMNS) groups[column.key] = column.defaultGroup;
  return groups;
}

export function normalizeColumnGroups(value: unknown): ColumnGroups {
  const groups = defaultColumnGroups();
  if (typeof value !== 'object' || value === null || Array.isArray(value)) return groups;
  const saved = value as Record<string, unknown>;
  for (const column of XVM_COLUMNS) {
    const group = saved[column.key];
    if (typeof group === 'string' && columnGroupKeys.has(group)) {
      groups[column.key] = group as ColumnGroupKey;
    }
  }
  return groups;
}

export function normalizeColumnVisibility(value: unknown): ColumnVisibility {
  const visibility = defaultColumnVisibility();
  if (typeof value === 'object' && value !== null && !Array.isArray(value)) {
    const saved = value as Record<string, unknown>;
    for (const col of XVM_COLUMNS) {
      if (typeof saved[col.key] === 'boolean') visibility[col.key] = saved[col.key] as boolean;
    }
  }
  if (!XVM_COLUMNS.some((col) => visibility[col.key])) {
    visibility[XVM_COLUMNS[0].key] = true;
  }
  return visibility;
}

export function normalizeColumnOrder(value: unknown): XvmColumnKey[] {
  const valid = new Set<string>(XVM_COLUMNS.map((col) => col.key));
  const saved = Array.isArray(value)
    ? value.filter((key): key is XvmColumnKey => typeof key === 'string' && valid.has(key))
    : [];
  const result = [...new Set(saved)];
  for (const col of XVM_COLUMNS) {
    if (!result.includes(col.key)) result.push(col.key);
  }
  return result;
}
