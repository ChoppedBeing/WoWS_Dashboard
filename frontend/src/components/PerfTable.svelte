<script lang="ts">
  import {
    fmt2,
    fmtInt,
    fmtPct1,
    fmtShare,
    getColorThresholdContext,
    prColorStyle,
    wrBandColor,
    wrColorStyle,
  } from '../lib/format';
  import type { Num, PerfTableRow } from '../lib/types';

  interface Props {
    title: string;
    rows: PerfTableRow[];
    showShare?: boolean;
    showExtra?: boolean;
    actionLabel?: string;
    onAction?: () => void;
  }
  let {
    title,
    rows,
    showShare = false,
    showExtra = true,
    actionLabel,
    onAction,
  }: Props = $props();
  const colorSettings = getColorThresholdContext();

  // 勝率バーは 30〜70% スケール（50%基準線）。0〜100だと差が見えないため
  const BAR_MIN = 30;
  const BAR_MAX = 70;

  function barLeft(wr: Num): number {
    if (wr == null) return 50;
    const clamped = Math.min(BAR_MAX, Math.max(BAR_MIN, wr));
    return ((clamped - BAR_MIN) / (BAR_MAX - BAR_MIN)) * 100;
  }

  function barColor(wr: Num): string {
    return wrBandColor(wr, colorSettings.current);
  }
</script>

<div class="perf">
  <div class="perf-heading">
    <h3>{title}</h3>
    {#if actionLabel && onAction}
      <button class="btn tier-settings" type="button" onclick={onAction}>{actionLabel}</button>
    {/if}
  </div>
  {#if rows.length === 0}
    <p class="muted empty">データがありません。</p>
  {:else}
    <div class="table-scroll">
      <table>
        <thead>
          <tr>
            <th class="left">区分</th>
            <th>戦闘数</th>
            {#if showShare}<th>割合</th>{/if}
            <th class="wr-head">勝率</th>
            <th class="pr-cell">PR</th>
            {#if showExtra}
              <th>平均ダメ</th>
              <th>K/D</th>
              <th>生存率</th>
            {/if}
          </tr>
        </thead>
        <tbody>
          {#each rows as row, index (`${row.label}-${index}`)}
            <tr>
              <td class="left label">{row.label}</td>
              <td>{fmtInt(row.battles)}</td>
              {#if showShare}<td>{fmtShare(row.share)}</td>{/if}
              <td class="wr-cell">
                <span class="wr-value" style={wrColorStyle(row.win_rate, colorSettings.current)}>{fmtPct1(row.win_rate)}</span>
                <span class="bar-track" aria-hidden="true">
                  <span class="bar-baseline"></span>
                  {#if row.win_rate != null}
                    <span
                      class="bar-fill"
                      style="left:{Math.min(50, barLeft(row.win_rate))}%; width:{Math.abs(
                        barLeft(row.win_rate) - 50,
                      )}%; background:{barColor(row.win_rate)};"
                    ></span>
                  {/if}
                </span>
              </td>
              <td class="pr-cell" style={prColorStyle(row.pr, colorSettings.current)}>{fmtInt(row.pr)}</td>
              {#if showExtra}
                <td>{fmtInt(row.avg_dmg)}</td>
                <td>{fmt2(row.kd)}</td>
                <td>{fmtPct1(row.surv_rate)}</td>
              {/if}
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
    <p class="bar-note">勝率バー: 30〜70%スケール、中央の線が50%</p>
  {/if}
</div>

<style>
  .perf {
    border: 1px solid var(--steel-line);
    border-radius: 5px;
    background: var(--plate);
    padding: 10px 14px 8px;
    min-width: 0;
    /* カード幅を表の内容幅に寄せ、右側の余白を作らない */
    width: 100%;
    max-width: 100%;
  }

  h3 {
    margin: 0;
    font-size: 14px;
    letter-spacing: 0.04em;
    color: var(--ink);
    border-left: 3px solid var(--brass);
    padding-left: 7px;
  }

  .perf-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 8px;
  }

  .tier-settings {
    flex: none;
    min-height: 28px;
    padding: 3px 8px;
    font-size: 11.5px;
  }

  .empty {
    margin: 4px 0 8px;
  }

  .table-scroll {
    overflow-x: auto;
  }

  /* カード幅いっぱいに引き伸ばさず、列を内容幅に詰めて左寄せにする */
  table {
    width: 100%;
    max-width: 100%;
    font-size: 14.5px;
  }

  th,
  td {
    padding: 4px 11px;
  }

  th:first-child,
  td:first-child {
    padding-left: 2px;
  }

  th:last-child,
  td:last-child {
    padding-right: 2px;
  }

  .left {
    text-align: left;
  }

  .label {
    font-weight: 600;
  }

  .wr-head {
    text-align: left;
    padding-left: 12px;
  }

  .wr-cell {
    text-align: left;
    padding-left: 4px;
  }

  .wr-value {
    display: inline-block;
    width: 56px;
    text-align: right;
    margin-right: 7px;
  }

  .bar-track {
    position: relative;
    display: inline-block;
    vertical-align: middle;
    width: clamp(120px, 14vw, 230px);
    height: 10px;
    background: var(--hull);
    border: 1px solid var(--steel-line);
    border-radius: 2px;
    overflow: hidden;
  }

  .bar-baseline {
    position: absolute;
    left: 50%;
    top: 0;
    bottom: 0;
    width: 1px;
    background: var(--ink-dim);
  }

  .bar-fill {
    position: absolute;
    top: 0;
    bottom: 0;
  }

  .bar-note {
    margin: 6px 0 2px;
    color: var(--ink-dim);
    font-size: 11.5px;
  }
  .pr-cell { text-align: center; padding-left: 16px; padding-right: 16px; }
</style>
