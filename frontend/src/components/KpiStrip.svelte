<script lang="ts">
  import {
    fmt1,
    fmt2,
    fmtInt,
    fmtPct1,
    getColorThresholdContext,
    prColorStyle,
    wrColorStyle,
  } from '../lib/format';
  import type { PlayerKpi } from '../lib/types';

  interface Props {
    kpi: PlayerKpi;
  }
  let { kpi }: Props = $props();
  const colorSettings = getColorThresholdContext();
</script>

<!-- 総合以外のページ上部のKPI（現行版と同じ8項目） -->
<div class="metric-grid kpi-strip">
  <div class="metric">
    <div class="metric-label">戦闘数</div>
    <div class="metric-value">{fmtInt(kpi.battles)}</div>
  </div>
  <div class="metric">
    <div class="metric-label">勝率</div>
    <div class="metric-value" style={wrColorStyle(kpi.win_rate, colorSettings.current)}>{fmtPct1(kpi.win_rate)}</div>
  </div>
  <div class="metric">
    <div class="metric-label">総合 PR</div>
    <div class="metric-value pr-value" style={prColorStyle(kpi.pr, colorSettings.current)}>{fmtInt(kpi.pr)}</div>
    {#if kpi.pr_rank}<div class="metric-sub">{kpi.pr_rank}</div>{/if}
  </div>
  <div class="metric">
    <div class="metric-label">平均与ダメ</div>
    <div class="metric-value">{fmtInt(kpi.avg_dmg)}</div>
  </div>
  <div class="metric">
    <div class="metric-label">K/D 比</div>
    <div class="metric-value">{fmt2(kpi.kd)}</div>
  </div>
  <div class="metric">
    <div class="metric-label">生存率</div>
    <div class="metric-value">{fmtPct1(kpi.surv_rate)}</div>
  </div>
  <div class="metric">
    <div class="metric-label">平均経験値</div>
    <div class="metric-value">{fmtInt(kpi.avg_xp)}</div>
  </div>
  <div class="metric">
    <div class="metric-label">平均Tier</div>
    <div class="metric-value">{fmt1(kpi.avg_tier)}</div>
  </div>
</div>

<style>
  .kpi-strip {
    grid-template-columns: repeat(8, 1fr);
  }

  @media (max-width: 1400px) {
    .kpi-strip {
      grid-template-columns: repeat(4, 1fr);
    }
  }

  @media (max-width: 720px) {
    .kpi-strip {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  .pr-value {
    display: inline-block;
    border-radius: 4px;
    padding: 0 10px;
    margin-top: 2px;
  }
</style>
