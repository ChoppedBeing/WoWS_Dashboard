import type { XvmRow } from './types';

export type ColumnKind = 'wr' | 'pr' | 'pct1' | 'int' | 'dec1' | 'dec2' | 'power';

export interface XvmColumn {
  key: keyof XvmRow;
  label: string;
  /** 表ヘッダー用の短いラベル（グループ見出しと併用） */
  shortLabel: string;
  group: 'power' | 'ship' | 'overall';
  kind: ColumnKind;
  defaultOn: boolean;
}

// 現行版の列順・既定ON/OFFを踏襲
export const XVM_COLUMNS: XvmColumn[] = [
  { key: 'combat_power', label: '戦闘力', shortLabel: '戦闘力', group: 'power', kind: 'power', defaultOn: true },
  { key: 'ship_wr', label: '個艦勝率', shortLabel: '勝率', group: 'ship', kind: 'wr', defaultOn: true },
  { key: 'ship_pr', label: '個艦PR', shortLabel: 'PR', group: 'ship', kind: 'pr', defaultOn: true },
  { key: 'ship_dmg', label: '個艦平均ダメ', shortLabel: '平均ダメ', group: 'ship', kind: 'int', defaultOn: true },
  { key: 'ship_surv', label: '個艦生存率', shortLabel: '生存率', group: 'ship', kind: 'pct1', defaultOn: true },
  { key: 'ship_battles', label: '個艦戦闘数', shortLabel: '戦闘数', group: 'ship', kind: 'int', defaultOn: false },
  { key: 'ship_kd', label: '個艦K/D', shortLabel: 'K/D', group: 'ship', kind: 'dec2', defaultOn: false },
  { key: 'ship_frags', label: '個艦平均撃沈', shortLabel: '平均撃沈', group: 'ship', kind: 'dec2', defaultOn: false },
  { key: 'overall_wr', label: '全体勝率', shortLabel: '勝率', group: 'overall', kind: 'wr', defaultOn: true },
  { key: 'overall_pr', label: '全体PR', shortLabel: 'PR', group: 'overall', kind: 'pr', defaultOn: true },
  { key: 'avg_tier', label: '平均Tier', shortLabel: '平均Tier', group: 'overall', kind: 'dec1', defaultOn: true },
  { key: 'overall_battles', label: '全体戦闘数', shortLabel: '戦闘数', group: 'overall', kind: 'int', defaultOn: false },
  { key: 'overall_dmg', label: '全体平均ダメ', shortLabel: '平均ダメ', group: 'overall', kind: 'int', defaultOn: false },
  { key: 'overall_kd', label: '全体K/D', shortLabel: 'K/D', group: 'overall', kind: 'dec2', defaultOn: false },
];

export type ColumnVisibility = Record<string, boolean>;

export function defaultColumnVisibility(): ColumnVisibility {
  const vis: ColumnVisibility = {};
  for (const col of XVM_COLUMNS) vis[col.key] = col.defaultOn;
  return vis;
}
