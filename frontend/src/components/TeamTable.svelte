<script lang="ts">
  import { XVM_COLUMNS, type ColumnVisibility, type XvmColumn } from '../lib/columns';
  import { fmt1, fmt2, fmtComposition, fmtInt, fmtPct1, prColorStyle, wrColorStyle } from '../lib/format';
  import type { CombatPowerSettings, Num, XvmRow } from '../lib/types';
  import { combatPower, combatPowerStyle, teamAvgCombatPower } from '../lib/combatPower';
  import ShipTypeIcon from './ShipTypeIcon.svelte';

  interface Props {
    team: 'ally' | 'enemy';
    rows: XvmRow[];
    avgWr: Num;
    otherAvgWr: Num;
    composition: unknown;
    visibility: ColumnVisibility;
    fontSize: number;
    combatPower: CombatPowerSettings;
    otherAvgPower: Num;
    onPlayerClick: (nickname: string) => void;
  }
  let { team, rows, avgWr, otherAvgWr, composition, visibility, fontSize, combatPower: powerCfg, otherAvgPower, onPlayerClick }: Props =
    $props();

  let visibleCols = $derived(XVM_COLUMNS.filter((c) => visibility[c.key]));
  let powerCols = $derived(visibleCols.filter((c) => c.group === 'power'));
  let shipCols = $derived(visibleCols.filter((c) => c.group === 'ship'));
  let overallCols = $derived(visibleCols.filter((c) => c.group === 'overall'));
  let compText = $derived(fmtComposition(composition));
  let diff = $derived(avgWr != null && otherAvgWr != null ? avgWr - otherAvgWr : null);
  let avgPower = $derived(teamAvgCombatPower(rows, powerCfg));
  let powerDiff = $derived(
    avgPower != null && otherAvgPower != null ? avgPower - otherAvgPower : null,
  );
  let diffColor = $derived(
    diff == null ? '#aebfcf' : diff > 0 ? '#7fc8a9' : diff < 0 ? '#e08a7a' : '#aebfcf',
  );
  // 文字を大きくしても横にはみ出しにくいよう横paddingを詰める（現行版と同じ考え方）
  let padX = $derived(Math.max(2, 4 - Math.max(0, fontSize - 13) * 0.5));
  let nameMaxW = $derived(Math.round((110 * fontSize) / 11.5));

  function cellText(col: XvmColumn, row: XvmRow): string {
    if (col.kind === 'power') return fmtInt(combatPower(row, powerCfg));
    const val = row[col.key] as Num;
    switch (col.kind) {
      case 'wr':
      case 'pct1':
        return fmtPct1(val);
      case 'dec1':
        return fmt1(val);
      case 'dec2':
        return fmt2(val);
      default:
        return fmtInt(val);
    }
  }

  function cellStyle(col: XvmColumn, row: XvmRow): string {
    if (col.kind === 'power') return combatPowerStyle(combatPower(row, powerCfg), powerCfg);
    const val = row[col.key] as Num;
    if (col.kind === 'wr') return wrColorStyle(val);
    if (col.kind === 'pr') return prColorStyle(val);
    return '';
  }

  /** 現行版 get_row_highlight_badge: 全体3000戦以上で突出した上手い/下手な行に枠 */
  function rowStyle(row: XvmRow): string {
    if (row.hidden_profile)
      return 'background-color:rgba(120,130,140,0.22);color:#9aa7b4;';
    if (row.overall_battles != null && row.overall_battles >= 3000) {
      const isPro =
        (row.overall_wr != null && row.overall_wr >= 58.0) ||
        (row.overall_pr != null && row.overall_pr >= 2100);
      const isLow =
        (row.overall_wr != null && row.overall_wr <= 45.0) ||
        (row.overall_pr != null && row.overall_pr < 750);
      if (isPro)
        return 'outline:2px solid #9a7bb8;outline-offset:-2px;background-color:rgba(125,95,150,0.14);';
      if (isLow)
        return 'outline:2px solid #b05048;outline-offset:-2px;background-color:rgba(143,59,52,0.14);';
    }
    return '';
  }

  function isGroupStart(col: XvmColumn): boolean {
    return (
      (col.group === 'power' && powerCols[0]?.key === col.key) ||
      (col.group === 'ship' && shipCols[0]?.key === col.key) ||
      (col.group === 'overall' && overallCols[0]?.key === col.key)
    );
  }
</script>

<div class="team" style="--pad-x:{padX}px; --name-max:{nameMaxW}px; font-size:{fontSize}px;">
  <div class="team-head {team}">
    <span class="team-name">{team === 'ally' ? '味方チーム' : '敵チーム'}</span>
    <span class="team-avg">
      {#if powerCfg.show_team_avg_wr}
        {#if avgWr == null}
          チーム平均勝率 -
        {:else}
          チーム平均勝率 {avgWr.toFixed(1)}%
          {#if diff != null}
            <span style="color:{diffColor};">({diff >= 0 ? '+' : ''}{diff.toFixed(1)}%)</span>
          {/if}
        {/if}
      {/if}
      {#if powerCfg.show_team_avg_power}
        <span class="team-avg-power">
          平均戦闘力 {avgPower == null ? '-' : fmtInt(avgPower)}
          {#if powerDiff != null}
            <span style="color:{powerDiff > 0 ? '#7fc8a9' : powerDiff < 0 ? '#e08a7a' : '#aebfcf'};">
              ({powerDiff >= 0 ? '+' : ''}{fmtInt(powerDiff)})
            </span>
          {/if}
        </span>
      {/if}
    </span>
  </div>
  {#if compText}
    <div class="composition">{compText}</div>
  {/if}

  {#if rows.length === 0}
    <div class="notice">プレイヤーデータがありません。</div>
  {:else}
    <div class="table-scroll">
      <table>
        <thead>
          <tr class="group-row">
            <th colspan="4"></th>
            {#if powerCols.length > 0}
              <th colspan={powerCols.length} class="group-head divider">戦闘力</th>
            {/if}
            {#if shipCols.length > 0}
              <th colspan={shipCols.length} class="group-head divider">個艦</th>
            {/if}
            {#if overallCols.length > 0}
              <th colspan={overallCols.length} class="group-head divider">全体</th>
            {/if}
          </tr>
          <tr>
            <th class="left">Tier</th>
            <th class="left">艦種</th>
            <th class="left">艦名</th>
            <th class="left">プレイヤー名</th>
            {#each visibleCols as col (col.key)}
              <th class:divider={isGroupStart(col)} title={col.label}>{col.shortLabel}</th>
            {/each}
          </tr>
        </thead>
        <tbody>
          {#each rows as row, i (row.player_name + '-' + i)}
            <tr style={rowStyle(row)}>
              <td class="left tier">{row.tier ?? '-'}</td>
              <td class="left icon-cell">
                <ShipTypeIcon shipType={row.ship_type} {team} {fontSize} />
              </td>
              <td class="left ship-name" title={row.ship_name}>{row.ship_name}</td>
              <td class="left player-cell">
                {#if row.is_self}<span class="self-star" title="自分">★</span>{/if}
                <button
                  class="player-link"
                  title="{row.player_name} の個人戦績を表示"
                  onclick={() => onPlayerClick(row.player_name)}
                >
                  {row.player_name}
                </button>
                {#if row.hidden_profile}<span class="hidden-badge" title="戦績非公開プロフィール">非公開</span>{/if}
              </td>
              {#each visibleCols as col (col.key)}
                <td class:divider={isGroupStart(col)} style={cellStyle(col, row)}>
                  {cellText(col, row)}
                </td>
              {/each}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
</div>

<style>
  .team {
    min-width: 0;
  }

  .team-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    padding: 4px 2px;
    border-bottom: 2px solid var(--steel-line);
  }

  .team-head.ally {
    border-bottom-color: var(--signal);
  }

  .team-head.enemy {
    border-bottom-color: var(--rust);
  }

  .team-avg-power {
    margin-left: 12px;
  }

  .team-name {
    font-weight: 700;
    font-size: 1.08em;
    letter-spacing: 0.05em;
  }

  .ally .team-name {
    color: #7fc8a9;
  }

  .enemy .team-name {
    color: #e08a7a;
  }

  .team-avg {
    font-size: 1.1em;
    color: #d7e2ec;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .composition {
    color: var(--ink-dim);
    padding: 3px 2px 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .table-scroll {
    overflow-x: auto;
  }

  table {
    width: 100%;
  }

  th,
  td {
    padding-left: var(--pad-x);
    padding-right: var(--pad-x);
  }

  .left {
    text-align: left;
  }

  .group-row th {
    border-bottom: none;
    padding-bottom: 0;
    padding-top: 5px;
  }

  .group-head {
    text-align: center;
    color: var(--brass);
    font-size: 0.85em;
    letter-spacing: 0.3em;
  }

  .divider {
    border-left: 1px solid var(--steel-line);
  }

  .tier {
    color: var(--ink-dim);
  }

  .icon-cell {
    padding-top: 1px;
    padding-bottom: 1px;
  }

  .ship-name {
    max-width: calc(var(--name-max) * 1.15);
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .player-cell {
    max-width: var(--name-max);
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .self-star {
    color: var(--brass);
    margin-right: 2px;
  }

  .player-link {
    padding: 0;
    color: var(--ink);
    text-align: left;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    vertical-align: bottom;
  }

  .hidden-badge {
    margin-left: 5px;
    padding: 0 5px;
    border: 1px solid rgba(154, 167, 180, 0.55);
    border-radius: 3px;
    color: #9aa7b4;
    font-size: 0.78em;
    white-space: nowrap;
    vertical-align: middle;
  }

  .player-link:hover {
    color: var(--brass);
    text-decoration: underline;
  }
</style>
