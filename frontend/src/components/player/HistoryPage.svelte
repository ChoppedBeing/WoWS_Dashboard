<script lang="ts">
  import { getHistory, saveSnapshot } from '../../lib/api';
  import { linearScale, niceTicks, paddedDomain, tickLabel } from '../../lib/charts';
  import {
    diffColorStyle,
    fmt1,
    fmt2,
    fmtInt,
    fmtPct1,
    fmtSignedInt,
    getColorThresholdContext,
    prColorStyle,
    wrColorStyle,
  } from '../../lib/format';
  import { PageLoader } from '../../lib/pageLoader.svelte';
  import type { HistoryData } from '../../lib/types';
  import KpiStrip from '../KpiStrip.svelte';

  interface Props {
    nickname: string;
    mode: string;
    modeLabel: string;
    refreshNonce: number;
  }
  let { nickname, mode, refreshNonce }: Props = $props();
  const colorSettings = getColorThresholdContext();

  // 初期nonceの保持が目的（再取得判定用）
  // svelte-ignore state_referenced_locally
  const loader = new PageLoader<HistoryData>(refreshNonce);
  let reloadNonce = $state(0);
  let saving = $state(false);
  let saveMessage = $state('');
  let saveOk = $state<boolean | null>(null);

  $effect(() => {
    if (!nickname) return;
    loader.load(`${nickname}|${mode}|${refreshNonce}|${reloadNonce}`, refreshNonce, (refresh) =>
      getHistory(nickname, mode, refresh),
    );
  });

  let data = $derived(loader.data);

  async function doSaveSnapshot() {
    if (saving || !nickname) return;
    saving = true;
    saveMessage = '';
    saveOk = null;
    try {
      const result = await saveSnapshot(nickname);
      saveOk = result.ok;
      saveMessage = result.message;
      if (result.ok) reloadNonce += 1;
    } catch (err) {
      saveOk = false;
      saveMessage = err instanceof Error ? err.message : '保存に失敗しました';
    } finally {
      saving = false;
    }
  }

  // ---- 直近の調子グラフ（区間戦闘数バー＋勝率/PR/平均ダメ推移） ----
  const CH = { w: 880, h: 340, left: 52, right: 24, top: 30, bottom: 52 };
  let intervals = $derived(data?.intervals ?? []);
  let wrDomain = $derived.by((): [number, number] => {
    const vals = intervals.map((i) => i.win_rate ?? 0).filter((v) => v > 0);
    const [lo, hi] = paddedDomain([...vals, 50], 0.2, [35, 65]);
    return [Math.max(0, lo), Math.min(100, hi)];
  });
  let wrY = $derived(linearScale(wrDomain, [CH.h - CH.bottom, CH.top]));
  let wrTicks = $derived(niceTicks(wrDomain[0], wrDomain[1], 6));
  let maxBattles = $derived(Math.max(1, ...intervals.map((i) => i.battles)));
  let slotW = $derived((CH.w - CH.left - CH.right) / Math.max(1, intervals.length));
  function slotCenter(i: number): number {
    return CH.left + slotW * i + slotW / 2;
  }
  /** PR / 平均ダメは各自の値域でプロット高さに正規化して重ねる */
  function normalizedY(values: (number | null | undefined)[], v: number): number {
    const nums = values.filter((x): x is number => x != null && Number.isFinite(x));
    const [lo, hi] = paddedDomain(nums, 0.25, [0, 1]);
    return linearScale([lo, hi], [CH.h - CH.bottom, CH.top])(v);
  }
  function linePoints(
    values: (number | null | undefined)[],
    yOf: (v: number) => number,
  ): string {
    return values
      .map((v, i) => (v == null ? null : `${slotCenter(i)},${yOf(v)}`))
      .filter((p): p is string => p != null)
      .join(' ');
  }
  let wrLine = $derived(linePoints(intervals.map((i) => i.win_rate), (v) => wrY(v)));
  let prValues = $derived(intervals.map((i) => i.pr));
  let prLine = $derived(linePoints(prValues, (v) => normalizedY(prValues, v)));
  let dmgValues = $derived(intervals.map((i) => i.avg_dmg));
  let dmgLine = $derived(linePoints(dmgValues, (v) => normalizedY(dmgValues, v)));

  function shortDate(s: string): string {
    // "2026-12-15 21:00:00" -> "12/15 21:00"
    const m = s.match(/^\d{4}-(\d{2})-(\d{2})[ T](\d{2}:\d{2})/);
    return m ? `${Number(m[1])}/${Number(m[2])} ${m[3]}` : s;
  }

  // ---- スナップショット成長曲線（累積勝率） ----
  const GCH = { w: 560, h: 240, left: 52, right: 18, top: 26, bottom: 40 };
  let snapshots = $derived(data?.snapshots ?? []);
  let cumDomain = $derived.by((): [number, number] => {
    const vals = snapshots.map((s) => s.win_rate ?? 0).filter((v) => v > 0);
    const [lo, hi] = paddedDomain(vals, 0.3, [45, 60]);
    return [Math.max(0, lo), Math.min(100, hi)];
  });
  let cumY = $derived(linearScale(cumDomain, [GCH.h - GCH.bottom, GCH.top]));
  let cumTicks = $derived(niceTicks(cumDomain[0], cumDomain[1], 5));
  function cumX(i: number): number {
    const n = Math.max(1, snapshots.length - 1);
    return GCH.left + ((GCH.w - GCH.left - GCH.right) * i) / n;
  }
  let cumLine = $derived(
    snapshots
      .map((s, i) => (s.win_rate == null ? null : `${cumX(i)},${cumY(s.win_rate)}`))
      .filter((p): p is string => p != null)
      .join(' '),
  );

  let intervalShips = $derived(data?.interval_ships);
</script>

{#if loader.error && !data}
  <div class="notice notice-error">{loader.error}</div>
{:else if !data}
  <div class="notice">履歴データを取得しています…</div>
{:else}
  <KpiStrip kpi={data.kpi} />

  <div class="save-row">
    <button type="button" class="btn btn-primary" onclick={doSaveSnapshot} disabled={saving}>
      {saving ? '保存中…' : '履歴保存'}
    </button>
    <span class="muted">現在の戦績をスナップショットとして保存します（艦艇別データも保存）。</span>
    {#if loader.loading}<span class="muted">取得中…</span>{/if}
  </div>
  {#if saveMessage}
    <p class={saveOk ? 'msg-ok' : 'msg-warn'}>{saveMessage}</p>
  {/if}
  {#each data.notes ?? [] as note, i (i + '|' + note)}
    <div class="empty-note">{note}</div>
  {/each}

  <h3 class="section-title">直近の調子（スナップショット区間）</h3>
  {#if data.snapshot_count < 2}
    <div class="empty-note">
      スナップショットが2件以上貯まると、保存と保存の間の区間勝率・区間PRの推移がここに表示されます。「履歴保存」や取得時の自動保存で少しずつ貯めていってください。
    </div>
  {:else if intervals.length === 0}
    <div class="empty-note">
      スナップショット間に新規戦闘がまだありません。戦闘後に再取得・保存すると区間成績が表示されます。
    </div>
  {:else}
    {#if data.latest_interval}
      {@const latest = data.latest_interval}
      <div class="metric-grid form-metrics">
        <div class="metric">
          <div class="metric-label">直近区間の戦闘数</div>
          <div class="metric-value">{fmtInt(latest.battles)} 戦</div>
        </div>
        <div class="metric">
          <div class="metric-label">直近区間の勝率</div>
          <div class="metric-value" style={wrColorStyle(latest.win_rate, colorSettings.current)}>
            {latest.win_rate == null ? '-' : `${latest.win_rate.toFixed(2)}%`}
          </div>
          <div class="metric-sub">{fmtInt(latest.wins)}勝 / {fmtInt(latest.battles)}戦</div>
        </div>
        <div class="metric">
          <div class="metric-label">直近区間のPR</div>
          <div class="metric-value" style={latest.pr != null ? prColorStyle(latest.pr, colorSettings.current) : ''}>
            {fmtInt(latest.pr)}
          </div>
        </div>
        <div class="metric">
          <div class="metric-label">直近区間の平均与ダメ</div>
          <div class="metric-value">{fmtInt(latest.avg_dmg)}</div>
        </div>
      </div>
      <p class="caption-note">
        直近区間: {latest.from_at} 〜 {latest.to_at}。区間PRは艦艇別差分から艦ごとに計算した戦闘数加重平均です（艦艇別データが揃わない区間は「-」）。区間戦闘数が少ない区間は数値が大きく振れます。
      </p>
    {/if}

    <div class="chart-box">
      <div class="chart-title">区間ごとの勝率・PR・平均与ダメ・戦闘数の推移</div>
      <div class="legend">
        <span class="legend-item"><span class="legend-line" style="background:#5da88f;"></span>区間勝率 (%)</span>
        <span class="legend-item"><span class="legend-line" style="background:#c2a15c;"></span>区間PR</span>
        <span class="legend-item"><span class="legend-line" style="background:#7fb6c9;"></span>区間平均与ダメ</span>
        <span class="legend-item"><span class="legend-bar"></span>区間戦闘数</span>
      </div>
      <svg viewBox="0 0 {CH.w} {CH.h}" width="100%" role="img" aria-label="区間ごとの推移グラフ">
        {#each wrTicks as tick (tick)}
          <line
            x1={CH.left}
            y1={wrY(tick)}
            x2={CH.w - CH.right}
            y2={wrY(tick)}
            stroke="rgba(120,150,175,0.15)"
          />
          <text x={CH.left - 7} y={wrY(tick) + 4} text-anchor="end" class="axis-label">
            {tickLabel(tick)}
          </text>
        {/each}
        <line
          x1={CH.left}
          y1={wrY(50)}
          x2={CH.w - CH.right}
          y2={wrY(50)}
          stroke="#8a97a5"
          stroke-dasharray="4 3"
        />
        {#each intervals as interval, i (i + '|' + interval.from_at + interval.to_at)}
          {@const barW = Math.min(42, slotW * 0.55)}
          {@const barH = ((CH.h - CH.bottom - CH.top) * interval.battles) / maxBattles}
          <rect
            x={slotCenter(i) - barW / 2}
            y={CH.h - CH.bottom - barH}
            width={barW}
            height={barH}
            fill="rgba(120,150,175,0.35)"
            rx="2"
          >
            <title>
              {interval.from_at} 〜 {interval.to_at}: {fmtInt(interval.battles)}戦、勝率 {fmtPct1(
                interval.win_rate,
              )}、区間PR {fmtInt(interval.pr)}、平均与ダメ {fmtInt(interval.avg_dmg)}
            </title>
          </rect>
          {#if intervals.length <= 20 || i % Math.ceil(intervals.length / 20) === 0}
            <text
              x={slotCenter(i)}
              y={CH.h - CH.bottom + 16}
              text-anchor="end"
              transform="rotate(-38 {slotCenter(i)} {CH.h - CH.bottom + 16})"
              class="axis-label"
            >
              {shortDate(interval.to_at)}
            </text>
          {/if}
        {/each}
        {#if dmgLine}
          <polyline points={dmgLine} fill="none" stroke="#7fb6c9" stroke-width="2" stroke-dasharray="5 3" />
        {/if}
        {#if prLine}
          <polyline points={prLine} fill="none" stroke="#c2a15c" stroke-width="2.5" />
        {/if}
        {#if wrLine}
          <polyline points={wrLine} fill="none" stroke="#5da88f" stroke-width="2.5" />
        {/if}
        {#each intervals as interval, i (i + '|' + interval.from_at + interval.to_at + 'pt')}
          {#if interval.win_rate != null}
            <circle cx={slotCenter(i)} cy={wrY(interval.win_rate)} r="3.5" fill="#5da88f" stroke="#0b1219">
              <title>勝率 {interval.win_rate.toFixed(2)}%（{fmtInt(interval.wins)}勝 / {fmtInt(interval.battles)}戦）</title>
            </circle>
          {/if}
          {#if interval.pr != null}
            <circle cx={slotCenter(i)} cy={normalizedY(prValues, interval.pr)} r="3.5" fill="#c2a15c" stroke="#0b1219">
              <title>区間PR {fmtInt(interval.pr)}</title>
            </circle>
          {/if}
          {#if interval.avg_dmg != null}
            <circle cx={slotCenter(i)} cy={normalizedY(dmgValues, interval.avg_dmg)} r="3" fill="#7fb6c9" stroke="#0b1219">
              <title>区間平均与ダメ {fmtInt(interval.avg_dmg)}</title>
            </circle>
          {/if}
        {/each}
        <text x={(CH.left + CH.w - CH.right) / 2} y={CH.h - 4} text-anchor="middle" class="axis-title">
          区間終了（スナップショット保存日時）
        </text>
      </svg>
      <p class="caption-note">
        左軸は区間勝率 (%) です。区間PR・区間平均与ダメ・区間戦闘数はそれぞれの値域で高さを合わせて重ねています（正確な値は下の表と点のホバーで確認できます）。
      </p>
    </div>

    <div class="table-wrap recent-table">
      <table class="data-table">
        <thead>
          <tr>
            <th class="left">区間開始</th>
            <th class="left">区間終了</th>
            <th>区間戦闘数</th>
            <th>区間勝利数</th>
            <th>区間勝率 (%)</th>
            <th>区間PR</th>
            <th>区間平均与ダメ</th>
          </tr>
        </thead>
        <tbody>
          {#each data.intervals_recent20 as interval, i (i + '|' + interval.from_at + interval.to_at)}
            <tr>
              <td class="left">{interval.from_at}</td>
              <td class="left">{interval.to_at}</td>
              <td>{fmtInt(interval.battles)}</td>
              <td>{fmtInt(interval.wins)}</td>
              <td style={wrColorStyle(interval.win_rate, colorSettings.current)}>
                {interval.win_rate == null ? '-' : interval.win_rate.toFixed(2)}
              </td>
              <td style={interval.pr != null ? prColorStyle(interval.pr, colorSettings.current) : ''}>
                {fmtInt(interval.pr)}
              </td>
              <td>{fmtInt(interval.avg_dmg)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}

  <hr class="divider" />
  <h3 class="section-title">ローカル保存スナップショット履歴 (SQLite)</h3>
  {#if snapshots.length === 0}
    <div class="empty-note">「履歴保存」を押すと、ここに長期推移が蓄積されます。</div>
  {:else}
    {#if snapshots.length >= 2}
      <div class="chart-box growth-chart">
        <div class="chart-title">成長曲線 — 累積勝率の推移</div>
        <svg viewBox="0 0 {GCH.w} {GCH.h}" width="100%" role="img" aria-label="累積勝率の推移グラフ">
          {#each cumTicks as tick (tick)}
            <line
              x1={GCH.left}
              y1={cumY(tick)}
              x2={GCH.w - GCH.right}
              y2={cumY(tick)}
              stroke="rgba(120,150,175,0.15)"
            />
            <text x={GCH.left - 7} y={cumY(tick) + 4} text-anchor="end" class="axis-label">
              {tickLabel(tick)}
            </text>
          {/each}
          {#if cumLine}
            <polyline points={cumLine} fill="none" stroke="#5da88f" stroke-width="2.5" />
          {/if}
          {#each snapshots as snap, i (snap.id)}
            {#if snap.win_rate != null}
              <circle cx={cumX(i)} cy={cumY(snap.win_rate)} r="3.5" fill="#5da88f" stroke="#0b1219">
                <title>
                  {snap.captured_at}: 勝率 {snap.win_rate.toFixed(2)}%、{fmtInt(snap.battles)}戦、平均与ダメ {fmtInt(
                    snap.avg_dmg,
                  )}、生存率 {fmtPct1(snap.surv_rate)}
                </title>
              </circle>
            {/if}
            {#if snapshots.length <= 12 || i % Math.ceil(snapshots.length / 12) === 0}
              <text x={cumX(i)} y={GCH.h - 14} text-anchor="middle" class="axis-label">
                {shortDate(snap.captured_at)}
              </text>
            {/if}
          {/each}
        </svg>
      </div>
    {/if}
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th class="left">記録日時</th>
            <th>戦闘数</th>
            <th>勝率 (%)</th>
            <th>平均与ダメ</th>
            <th>生存率 (%)</th>
            <th>撃沈数</th>
            <th>生存戦闘数</th>
          </tr>
        </thead>
        <tbody>
          {#each snapshots as snap (snap.id)}
            <tr>
              <td class="left">{snap.captured_at}</td>
              <td>{fmtInt(snap.battles)}</td>
              <td style={wrColorStyle(snap.win_rate, colorSettings.current)}>
                {snap.win_rate == null ? '-' : snap.win_rate.toFixed(2)}
              </td>
              <td>{fmtInt(snap.avg_dmg)}</td>
              <td>{fmt1(snap.surv_rate)}</td>
              <td>{fmtInt(snap.frags)}</td>
              <td>{fmtInt(snap.survived_battles)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}

  <hr class="divider" />
  <h3 class="section-title">艦艇別区間成績（総合ランダム戦）</h3>
  {#if !intervalShips || intervalShips.baseline_captured_at == null}
    <div class="empty-note">
      艦艇別データを含む履歴がまだありません。まず「履歴保存」を押して基準を保存し、戦闘後にこの画面を開くと、基準保存以降の艦艇別区間成績が表示されます。
    </div>
  {:else}
    <p class="caption-note">
      基準スナップショット: {intervalShips.baseline_captured_at} 保存分（基準 {fmtInt(
        intervalShips.baseline_battles,
      )}戦 → 現在 {fmtInt(intervalShips.current_battles)}戦）。自動保存・手動保存で新しい基準が増えた場合は、現在より前の直近基準と比較します。
    </p>
    {#if intervalShips.rows.length === 0 || !intervalShips.summary}
      <div class="empty-note">
        基準保存以降の新規戦闘はまだありません。戦闘後に再度開くと区間成績が表示されます。
      </div>
    {:else}
      {@const summary = intervalShips.summary}
      <div class="metric-grid form-metrics">
        <div class="metric">
          <div class="metric-label">区間戦闘数</div>
          <div class="metric-value">{fmtInt(summary.battles)}</div>
        </div>
        <div class="metric">
          <div class="metric-label">区間勝率</div>
          <div class="metric-value" style={wrColorStyle(summary.win_rate, colorSettings.current)}>
            {summary.win_rate == null ? '-' : `${summary.win_rate.toFixed(2)}%`}
          </div>
          <div class="metric-sub">{fmtInt(summary.wins)}勝 / {fmtInt(summary.battles)}戦</div>
        </div>
        <div class="metric">
          <div class="metric-label">区間平均与ダメ</div>
          <div class="metric-value">{fmtInt(summary.avg_dmg)}</div>
        </div>
        <div class="metric">
          <div class="metric-label">区間PR（戦闘数加重）</div>
          <div class="metric-value" style={summary.pr != null ? prColorStyle(summary.pr, colorSettings.current) : ''}>
            {fmtInt(summary.pr)}
          </div>
        </div>
      </div>
      <p class="caption-note">
        区間PRは区間の平均与ダメ・平均撃沈・勝率から累計PRと同じ計算式で出した「最近の調子」です。PR差がプラスなら累計より好調、マイナスなら不調です。区間戦闘数が少ない艦は数値が大きく振れるので参考程度に見てください。
      </p>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th class="left">艦名</th>
              <th class="center">Tier</th>
              <th class="left">艦種</th>
              <th>区間戦闘数</th>
              <th>区間勝利数</th>
              <th>区間勝率 (%)</th>
              <th>区間平均与ダメ</th>
              <th>区間平均撃沈</th>
              <th>区間PR</th>
              <th>累計PR</th>
              <th>PR差 (区間-累計)</th>
            </tr>
          </thead>
          <tbody>
            {#each intervalShips.rows as row (row.ship_id)}
              <tr>
                <td class="left">{row.ship_name}</td>
                <td class="center">T{row.tier}</td>
                <td class="left">{row.ship_type}</td>
                <td>{fmtInt(row.battles)}</td>
                <td>{fmtInt(row.wins)}</td>
                <td style={wrColorStyle(row.win_rate, colorSettings.current)}>
                  {row.win_rate == null ? '-' : row.win_rate.toFixed(2)}
                </td>
                <td>{fmtInt(row.avg_dmg)}</td>
                <td>{fmt2(row.avg_frags)}</td>
                <td style={row.pr != null ? prColorStyle(row.pr, colorSettings.current) : ''}>{fmtInt(row.pr)}</td>
                <td>{fmtInt(row.cumulative_pr)}</td>
                <td style={diffColorStyle(row.pr_diff)}>{fmtSignedInt(row.pr_diff)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  {/if}
{/if}

<style>
  .save-row {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }

  .form-metrics {
    grid-template-columns: repeat(4, 1fr);
  }

  @media (max-width: 1100px) {
    .form-metrics {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  .divider {
    border: none;
    border-top: 1px solid var(--steel-line);
    margin: 16px 0 12px;
  }

  .legend {
    display: flex;
    gap: 16px;
    flex-wrap: wrap;
    color: var(--ink-dim);
    font-size: 12.5px;
    margin: 2px 2px 4px;
  }

  .legend-item {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }

  .legend-line {
    display: inline-block;
    width: 18px;
    height: 3px;
    border-radius: 2px;
  }

  .legend-bar {
    display: inline-block;
    width: 12px;
    height: 10px;
    background: rgba(120, 150, 175, 0.35);
    border-radius: 2px;
  }

  .axis-label {
    fill: var(--ink-dim);
    font-size: 11px;
    font-variant-numeric: tabular-nums;
  }

  .axis-title {
    fill: var(--ink-dim);
    font-size: 12px;
  }

  .recent-table {
    margin-top: 12px;
  }

  .growth-chart {
    margin-bottom: 12px;
    max-width: 720px;
  }
</style>
