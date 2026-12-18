<script lang="ts">
  import { getCorrelation } from '../../lib/api';
  import { linearScale, niceTicks, paddedDomain, tickLabel } from '../../lib/charts';
  import { fmt2, fmtInt, fmtPct1, getColorThresholdContext, prColorStyle } from '../../lib/format';
  import { PageLoader } from '../../lib/pageLoader.svelte';
  import type { CorrelationData, CorrelationPoint, QuadrantKey } from '../../lib/types';
  import ChipFilter from '../ChipFilter.svelte';
  import KpiStrip from '../KpiStrip.svelte';

  interface Props {
    nickname: string;
    mode: string;
    modeLabel: string;
    refreshNonce: number;
  }
  let { nickname, mode, modeLabel, refreshNonce }: Props = $props();
  const colorSettings = getColorThresholdContext();

  // 初期nonceの保持が目的（再取得判定用）
  // svelte-ignore state_referenced_locally
  const loader = new PageLoader<CorrelationData>(refreshNonce);
  let minBattles = $state(10);
  let showLabels = $state(false);
  let colorBy = $state<'quadrant' | 'type'>('quadrant');
  let selectedTypes = $state<string[]>([]);
  let selectedTiers = $state<number[]>([]);
  let selectedNations = $state<string[]>([]);
  let quadrantTab = $state<QuadrantKey>('ace');
  let hovered = $state<CorrelationPoint | null>(null);
  let chartExpanded = $state(false);

  $effect(() => {
    if (!nickname) return;
    const key = `${nickname}|${mode}|${refreshNonce}|${minBattles}`;
    const timer = setTimeout(() => {
      loader.load(key, refreshNonce, () => getCorrelation(nickname, mode, minBattles));
    }, 250);
    return () => clearTimeout(timer);
  });

  let data = $derived(loader.data);

  // 象限の色は現行版の注記色通り
  const QUADRANT_COLORS: Record<QuadrantKey, string> = {
    ace: '#5da88f',
    unlucky: '#c2a15c',
    upswing: '#7fb6c9',
    weak: '#c05f3c',
  };
  const QUADRANT_ORDER: { key: QuadrantKey; label: string }[] = [
    { key: 'ace', label: 'エース艦' },
    { key: 'unlucky', label: '不運 / ダメ稼ぎ偏重' },
    { key: 'upswing', label: '上振れ' },
    { key: 'weak', label: '鬼門 / 要練習' },
  ];
  const TYPE_COLORS: Record<string, string> = {
    Destroyer: '#7fb98e',
    Cruiser: '#7fb6c9',
    Battleship: '#c2a15c',
    AirCarrier: '#b79acb',
    Submarine: '#cf8a52',
  };

  let points = $derived<CorrelationPoint[]>(
    (data?.points ?? []).filter(
      (p) =>
        (selectedTypes.length === 0 || selectedTypes.includes(p.ship_type_code)) &&
        (selectedTiers.length === 0 || selectedTiers.includes(p.tier)) &&
        (selectedNations.length === 0 || selectedNations.includes(p.nation_code)),
    ),
  );

  // フィルタ後の集計をフロントで再計算（契約書の指示通り）
  let stats = $derived.by(() => {
    const pts = points.filter((p) => p.pr != null && p.win_rate != null);
    let r: number | null = null;
    let rWeighted: number | null = null;
    let trend: { x1: number; y1: number; x2: number; y2: number } | null = null;
    if (pts.length >= 2) {
      const xs = pts.map((p) => p.pr as number);
      const ys = pts.map((p) => p.win_rate as number);
      const mx = xs.reduce((a, b) => a + b, 0) / xs.length;
      const my = ys.reduce((a, b) => a + b, 0) / ys.length;
      const sxx = xs.reduce((a, x) => a + (x - mx) ** 2, 0);
      const syy = ys.reduce((a, y) => a + (y - my) ** 2, 0);
      const sxy = xs.reduce((a, x, i) => a + (x - mx) * (ys[i] - my), 0);
      if (sxx > 0 && syy > 0) r = sxy / Math.sqrt(sxx * syy);
      // 戦闘数加重のPearson相関（少戦闘数艦のブレの影響を抑える）
      const ws = pts.map((p) => Math.max(0, p.battles));
      const wSum = ws.reduce((a, b) => a + b, 0);
      if (wSum > 0) {
        const wmx = xs.reduce((a, x, i) => a + ws[i] * x, 0) / wSum;
        const wmy = ys.reduce((a, y, i) => a + ws[i] * y, 0) / wSum;
        const wsxx = xs.reduce((a, x, i) => a + ws[i] * (x - wmx) ** 2, 0);
        const wsyy = ys.reduce((a, y, i) => a + ws[i] * (y - wmy) ** 2, 0);
        const wsxy = xs.reduce((a, x, i) => a + ws[i] * (x - wmx) * (ys[i] - wmy), 0);
        if (wsxx > 0 && wsyy > 0) rWeighted = wsxy / Math.sqrt(wsxx * wsyy);
      }
      if (sxx > 0) {
        const slope = sxy / sxx;
        const intercept = my - slope * mx;
        const xMin = Math.min(...xs);
        const xMax = Math.max(...xs);
        trend = { x1: xMin, y1: slope * xMin + intercept, x2: xMax, y2: slope * xMax + intercept };
      }
    }
    const quadrants = QUADRANT_ORDER.map(({ key, label }) => {
      const ships = points
        .filter((p) => p.quadrant_key === key)
        .sort((a, b) => b.battles - a.battles);
      const battles = ships.reduce((a, s) => a + s.battles, 0);
      const wr =
        battles > 0
          ? ships.reduce((a, s) => a + (s.win_rate ?? 0) * s.battles, 0) / battles
          : null;
      const pr =
        battles > 0 ? ships.reduce((a, s) => a + (s.pr ?? 0) * s.battles, 0) / battles : null;
      return { key, label, count: ships.length, battles, win_rate: wr, pr, ships };
    });
    return { r, rWeighted, count: pts.length, trend, quadrants };
  });

  // ---- 散布図（SVG自前描画） ----
  const CH = { w: 880, h: 520, left: 58, right: 24, top: 34, bottom: 46 };
  let xDomain = $derived.by((): [number, number] => {
    const xs = points.map((p) => p.pr ?? 0).filter((v) => v > 0);
    const [lo, hi] = paddedDomain([...xs, 1350], 0.06, [500, 2500]);
    return [Math.max(0, lo), hi];
  });
  let yDomain = $derived.by((): [number, number] => {
    const ys = points.map((p) => p.win_rate ?? 0).filter((v) => v > 0);
    const [lo, hi] = paddedDomain([...ys, 50], 0.1, [35, 65]);
    return [Math.max(0, lo), Math.min(100, hi)];
  });
  let xScale = $derived(linearScale(xDomain, [CH.left, CH.w - CH.right]));
  let yScale = $derived(linearScale(yDomain, [CH.h - CH.bottom, CH.top]));
  let xTicks = $derived(niceTicks(xDomain[0], xDomain[1], 8));
  let yTicks = $derived(niceTicks(yDomain[0], yDomain[1], 7));
  let maxBattles = $derived(Math.max(1, ...points.map((p) => p.battles)));

  function fmtR(v: number | null): string {
    return v == null || !Number.isFinite(v) ? '—' : v.toFixed(3);
  }

  function pointRadius(battles: number): number {
    return 3.5 + 5.5 * Math.sqrt(battles / maxBattles);
  }
  function pointColor(p: CorrelationPoint): string {
    if (colorBy === 'type') return TYPE_COLORS[p.ship_type_code] ?? '#8fa3b5';
    return QUADRANT_COLORS[p.quadrant_key] ?? '#8fa3b5';
  }

  const PR_LINES: { value: number; label: string }[] = [
    { value: 1100, label: 'Avg' },
    { value: 1350, label: 'Good' },
    { value: 1550, label: 'V.Good' },
    { value: 1750, label: 'Great' },
    { value: 2100, label: 'Unicum' },
  ];

  let legendItems = $derived.by(() => {
    if (colorBy === 'quadrant') {
      return QUADRANT_ORDER.map((q) => ({ label: q.label, color: QUADRANT_COLORS[q.key] }));
    }
    const seen = new Map<string, string>();
    for (const p of points) {
      if (!seen.has(p.ship_type_code)) seen.set(p.ship_type_code, p.ship_type);
    }
    return [...seen.entries()].map(([code, label]) => ({
      label,
      color: TYPE_COLORS[code] ?? '#8fa3b5',
    }));
  });
</script>

<svelte:window
  onkeydown={(e) => {
    if (e.key === 'Escape' && chartExpanded) chartExpanded = false;
  }}
/>

{#if loader.error && !data}
  <div class="notice notice-error">{loader.error}</div>
{:else if !data}
  <div class="notice">相関図データを取得しています…</div>
{:else}
  <KpiStrip kpi={data.kpi} />

  <h3 class="section-title">勝率 × PR 相関図 ({data.mode_label ?? modeLabel})</h3>

  {#if (data.points ?? []).length === 0 && minBattles <= 10}
    <div class="empty-note">表示できる艦艇データがありません。</div>
  {:else}
    <div class="filter-controls">
      <label class="slider-field">
        相関図に含める最低戦闘数
        <input type="range" min="1" max="100" step="5" bind:value={minBattles} />
        <span class="slider-value">{minBattles} 戦</span>
        {#if loader.loading}<span class="muted">取得中…</span>{/if}
      </label>
      <label class="check-inline">
        <input type="checkbox" bind:checked={showLabels} />
        艦名を表示
      </label>
    </div>
    <ChipFilter
      label="艦種絞り込み"
      options={(data.filter_options.ship_types ?? []).map((o) => ({
        value: o.code,
        label: o.label,
      }))}
      selected={selectedTypes}
      onChange={(sel) => (selectedTypes = sel)}
    />
    <ChipFilter
      label="Tier絞り込み"
      options={(data.filter_options.tiers ?? []).map((t) => ({ value: t, label: `T${t}` }))}
      selected={selectedTiers}
      onChange={(sel) => (selectedTiers = sel)}
    />
    <ChipFilter
      label="国家絞り込み"
      options={(data.filter_options.nations ?? []).map((o) => ({
        value: o.code,
        label: o.label,
      }))}
      selected={selectedNations}
      onChange={(sel) => (selectedNations = sel)}
    />

    {#if points.length < 2}
      <div class="empty-note">
        相関図を描画するには、条件に一致する艦艇が2隻以上必要です（現在 {points.length} 隻）。相関係数
        r = —
      </div>
    {:else}
      <p class="caption-note">
        勝率とPRの相関係数 <strong>r = {fmtR(stats.r)}</strong>（戦闘数加重 {fmtR(
          stats.rWeighted,
        )}、対象 {stats.count}隻）
        {#each stats.quadrants as q (q.key)}
          ｜ {q.label}: <strong>{q.count}</strong>
        {/each}
      </p>
      <p class="caption-note r-note">
        ※PRの計算式自体に勝率が含まれるため、rは元々正の値に寄ります。0に近いほど「PRの割に勝率が伴わない／その逆」の艦が多い、という読み方になります。
      </p>

      <div class="color-by">
        <span class="muted">色分け基準</span>
        <div class="seg" role="group" aria-label="色分け基準">
          <button
            type="button"
            class:active={colorBy === 'quadrant'}
            onclick={() => (colorBy = 'quadrant')}
          >
            4象限マトリクス
          </button>
          <button type="button" class:active={colorBy === 'type'} onclick={() => (colorBy = 'type')}>
            艦種
          </button>
        </div>
        <span class="legend">
          {#each legendItems as item (item.label)}
            <span class="legend-item">
              <span class="legend-dot" style="background:{item.color};"></span>{item.label}
            </span>
          {/each}
        </span>
      </div>

      {#snippet scatterChart(expanded: boolean)}
      <div class="chart-box scatter-box" class:expanded>
        <div class="chart-head">
          <div class="chart-title">
            艦艇別 勝率 × PR 4象限マトリクス（基準: PR 1,350 / 勝率 50%）
            {#if expanded}
              <span class="chart-r">
                r = {fmtR(stats.r)}（戦闘数加重 {fmtR(stats.rWeighted)}、対象 {stats.count}隻）
              </span>
            {/if}
          </div>
          {#if expanded}
            <button type="button" class="expand-btn" onclick={() => (chartExpanded = false)}>閉じる</button>
          {:else}
            <button type="button" class="expand-btn" onclick={() => (chartExpanded = true)}>拡大</button>
          {/if}
        </div>
        <svg
          viewBox="0 0 {CH.w} {CH.h}"
          width="100%"
          role="img"
          aria-label="艦艇別 勝率×PR 散布図"
          onmouseleave={() => (hovered = null)}
        >
          <!-- 象限の背景 -->
          <rect
            x={xScale(1350)}
            y={CH.top}
            width={Math.max(0, CH.w - CH.right - xScale(1350))}
            height={Math.max(0, yScale(50) - CH.top)}
            fill="rgba(93,168,143,0.07)"
          />
          <rect
            x={CH.left}
            y={CH.top}
            width={Math.max(0, xScale(1350) - CH.left)}
            height={Math.max(0, yScale(50) - CH.top)}
            fill="rgba(127,182,201,0.07)"
          />
          <rect
            x={xScale(1350)}
            y={yScale(50)}
            width={Math.max(0, CH.w - CH.right - xScale(1350))}
            height={Math.max(0, CH.h - CH.bottom - yScale(50))}
            fill="rgba(194,161,92,0.07)"
          />
          <rect
            x={CH.left}
            y={yScale(50)}
            width={Math.max(0, xScale(1350) - CH.left)}
            height={Math.max(0, CH.h - CH.bottom - yScale(50))}
            fill="rgba(192,95,60,0.07)"
          />

          {#each yTicks as tick (tick)}
            <line
              x1={CH.left}
              y1={yScale(tick)}
              x2={CH.w - CH.right}
              y2={yScale(tick)}
              stroke="rgba(120,150,175,0.15)"
            />
            <text x={CH.left - 7} y={yScale(tick) + 4} text-anchor="end" class="axis-label">
              {tickLabel(tick)}
            </text>
          {/each}
          {#each xTicks as tick (tick)}
            <line
              x1={xScale(tick)}
              y1={CH.top}
              x2={xScale(tick)}
              y2={CH.h - CH.bottom}
              stroke="rgba(120,150,175,0.10)"
            />
            <text x={xScale(tick)} y={CH.h - CH.bottom + 18} text-anchor="middle" class="axis-label">
              {tickLabel(tick)}
            </text>
          {/each}

          <!-- PRランク境界線 -->
          {#each PR_LINES as line (line.value)}
            {#if line.value > xDomain[0] && line.value < xDomain[1]}
              <line
                x1={xScale(line.value)}
                y1={CH.top}
                x2={xScale(line.value)}
                y2={CH.h - CH.bottom}
                stroke="rgba(120,150,175,0.4)"
                stroke-dasharray="2 4"
              />
              <text x={xScale(line.value)} y={CH.top - 6} text-anchor="middle" class="rank-label">
                {line.label}
              </text>
            {/if}
          {/each}

          <!-- 基準線 -->
          <line
            x1={CH.left}
            y1={yScale(50)}
            x2={CH.w - CH.right}
            y2={yScale(50)}
            stroke="#8a97a5"
            stroke-dasharray="5 4"
          />
          <text x={CH.w - CH.right - 4} y={yScale(50) - 5} text-anchor="end" class="axis-label">
            勝率 50%
          </text>
          <line
            x1={xScale(1350)}
            y1={CH.top}
            x2={xScale(1350)}
            y2={CH.h - CH.bottom}
            stroke="#8a97a5"
            stroke-dasharray="5 4"
          />

          <!-- 傾向線 -->
          {#if stats.trend}
            <line
              x1={xScale(stats.trend.x1)}
              y1={yScale(stats.trend.y1)}
              x2={xScale(stats.trend.x2)}
              y2={yScale(stats.trend.y2)}
              stroke="rgba(194,161,92,0.85)"
              stroke-width="2"
              stroke-dasharray="2 4"
            />
          {/if}

          <!-- 象限注記（四隅） -->
          <text x={CH.w - CH.right - 8} y={CH.top + 16} text-anchor="end" fill={QUADRANT_COLORS.ace} class="quadrant-label">エース艦</text>
          <text x={CH.w - CH.right - 8} y={CH.h - CH.bottom - 8} text-anchor="end" fill={QUADRANT_COLORS.unlucky} class="quadrant-label">不運 / ダメ稼ぎ偏重</text>
          <text x={CH.left + 8} y={CH.top + 16} fill={QUADRANT_COLORS.upswing} class="quadrant-label">上振れ</text>
          <text x={CH.left + 8} y={CH.h - CH.bottom - 8} fill={QUADRANT_COLORS.weak} class="quadrant-label">鬼門 / 要練習</text>

          {#each points as p (p.ship_id)}
            {#if p.pr != null && p.win_rate != null}
              <circle
                cx={xScale(p.pr)}
                cy={yScale(p.win_rate)}
                r={pointRadius(p.battles)}
                fill={pointColor(p)}
                fill-opacity={hovered && hovered.ship_id !== p.ship_id ? 0.35 : 0.82}
                stroke="#0b1219"
                stroke-width="1"
                class="scatter-point"
                role="img"
                aria-label="{p.ship_name} PR {fmtInt(p.pr)} 勝率 {fmtPct1(p.win_rate)}"
                onmouseenter={() => (hovered = p)}
              >
                <title>
                  {p.ship_name}（T{p.tier} / {p.nation} / {p.ship_type}）: PR {fmtInt(p.pr)}（{p.pr_rank ??
                    '-'}）、勝率 {fmtPct1(p.win_rate)}、{fmtInt(p.battles)}戦、平均与ダメ {fmtInt(
                    p.avg_dmg,
                  )}、K/D {fmt2(p.kd)}、{p.quadrant_full_label}
                </title>
              </circle>
              {#if showLabels}
                <text
                  x={xScale(p.pr)}
                  y={yScale(p.win_rate) - pointRadius(p.battles) - 3}
                  text-anchor="middle"
                  class="point-label"
                >
                  {p.ship_name}
                </text>
              {/if}
            {/if}
          {/each}

          <text x={(CH.left + CH.w - CH.right) / 2} y={CH.h - 6} text-anchor="middle" class="axis-title">
            PR
          </text>
          <text
            x={14}
            y={(CH.top + CH.h - CH.bottom) / 2}
            text-anchor="middle"
            transform="rotate(-90 14 {(CH.top + CH.h - CH.bottom) / 2})"
            class="axis-title"
          >
            勝率 (%)
          </text>
        </svg>
        {#if hovered && hovered.pr != null && hovered.win_rate != null}
          <div
            class="scatter-tooltip"
            style="left:{(xScale(hovered.pr) / CH.w) * 100}%; top:{(yScale(hovered.win_rate) / CH.h) * 100}%;"
          >
            <strong>{hovered.ship_name}</strong>
            <span class="muted">T{hovered.tier} / {hovered.nation} / {hovered.ship_type}</span>
            <span>
              PR {fmtInt(hovered.pr)}（{hovered.pr_rank ?? '-'}）｜ 勝率 {fmtPct1(hovered.win_rate)} ｜
              {fmtInt(hovered.battles)}戦
            </span>
            <span>
              平均与ダメ {fmtInt(hovered.avg_dmg)} ｜ K/D {fmt2(hovered.kd)} ｜ {hovered.quadrant_full_label}
            </span>
          </div>
        {/if}
      </div>
      {/snippet}
      {@render scatterChart(false)}
      {#if chartExpanded}
        <div
          class="modal-overlay"
          role="presentation"
          onclick={(e) => { if (e.target === e.currentTarget) chartExpanded = false; }}
        >
          <div class="modal-chart" role="dialog" aria-modal="true" aria-label="4象限マトリクス拡大表示">
            {@render scatterChart(true)}
          </div>
        </div>
      {/if}
      <p class="caption-note">点の大きさは戦闘数、点線（真鍮色）は傾向線です。点にカーソルを合わせると艦名などが表示されます。「拡大」ボタンで大きく表示できます。</p>

      <h4 class="group-title">4象限ごとの集計</h4>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th class="left">象限</th>
              <th>艦艇数</th>
              <th>戦闘数</th>
              <th>勝率 (%)（戦闘数加重）</th>
              <th>PR（戦闘数加重）</th>
            </tr>
          </thead>
          <tbody>
            {#each stats.quadrants as q (q.key)}
              <tr>
                <td class="left">
                  <span class="legend-dot" style="background:{QUADRANT_COLORS[q.key]};"></span>
                  {q.label}
                </td>
                <td>{fmtInt(q.count)}</td>
                <td>{fmtInt(q.battles)}</td>
                <td>{fmtPct1(q.win_rate)}</td>
                <td style={q.pr != null ? prColorStyle(q.pr, colorSettings.current) : ''}>{fmtInt(q.pr)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>

      <h4 class="group-title">4象限ごとの艦艇リスト</h4>
      <div class="seg" role="tablist" aria-label="象限別艦艇リスト">
        {#each QUADRANT_ORDER as q (q.key)}
          <button
            type="button"
            class:active={quadrantTab === q.key}
            onclick={() => (quadrantTab = q.key)}
          >
            {q.label}
          </button>
        {/each}
      </div>
      {@const activeQuadrant = stats.quadrants.find((q) => q.key === quadrantTab)}
      {#if !activeQuadrant || activeQuadrant.ships.length === 0}
        <div class="empty-note">該当する艦艇はありません。</div>
      {:else}
        <div class="table-wrap quadrant-table">
          <table class="data-table">
            <thead>
              <tr>
                <th class="left">艦名</th>
                <th class="center">Tier</th>
                <th class="left">艦種</th>
                <th>戦闘数</th>
                <th>勝率 (%)</th>
                <th>PR</th>
                <th>平均与ダメ</th>
              </tr>
            </thead>
            <tbody>
              {#each activeQuadrant.ships as ship (ship.ship_id)}
                <tr>
                  <td class="left">{ship.ship_name}</td>
                  <td class="center">T{ship.tier}</td>
                  <td class="left">{ship.ship_type}</td>
                  <td>{fmtInt(ship.battles)}</td>
                  <td>{fmtPct1(ship.win_rate)}</td>
                  <td style={prColorStyle(ship.pr, colorSettings.current)}>{fmtInt(ship.pr)}</td>
                  <td>{fmtInt(ship.avg_dmg)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    {/if}
  {/if}
{/if}

<style>
  .filter-controls {
    display: flex;
    align-items: center;
    gap: 22px;
    flex-wrap: wrap;
  }

  .check-inline {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
  }

  .color-by {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin: 8px 0;
  }

  .legend {
    display: inline-flex;
    gap: 14px;
    flex-wrap: wrap;
    color: var(--ink-dim);
    font-size: 12.5px;
  }

  .legend-item {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }

  .legend-dot {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-right: 5px;
    vertical-align: -1px;
  }

  .scatter-box {
    position: relative;
  }

  .chart-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }

  .r-note {
    font-size: 11.5px;
    margin-top: -4px;
  }

  .chart-r {
    margin-left: 12px;
    color: var(--ink-dim);
    font-size: 12.5px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .expand-btn {
    color: #e6cf96;
    border: 1px solid rgba(194, 161, 92, 0.55);
    border-radius: 3px;
    padding: 1px 12px;
    white-space: nowrap;
    font-size: 12.5px;
  }

  .expand-btn:hover {
    background: rgba(194, 161, 92, 0.18);
  }

  .modal-overlay {
    position: fixed;
    inset: 0;
    z-index: 200;
    background: rgba(4, 8, 12, 0.72);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }

  .modal-chart {
    width: min(96vw, calc((100vh - 150px) * 880 / 520 + 16px));
  }

  .scatter-box.expanded {
    max-width: none;
    width: 100%;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6);
  }

  .scatter-box.expanded svg {
    max-height: calc(100vh - 150px);
  }

  .scatter-point {
    cursor: pointer;
  }

  .scatter-tooltip {
    position: absolute;
    transform: translate(-50%, calc(-100% - 14px));
    display: flex;
    flex-direction: column;
    gap: 1px;
    background: var(--plate-2);
    border: 1px solid var(--steel-line);
    border-top: 2px solid var(--brass);
    border-radius: 5px;
    padding: 7px 11px;
    font-size: 12.5px;
    white-space: nowrap;
    pointer-events: none;
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.55);
    z-index: 5;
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

  .rank-label {
    fill: rgba(143, 163, 181, 0.85);
    font-size: 10.5px;
  }

  .quadrant-label {
    font-size: 11.5px;
    font-weight: 600;
  }

  .point-label {
    fill: var(--ink);
    font-size: 11px;
    pointer-events: none;
  }

  .group-title {
    margin: 14px 0 6px;
    font-size: 13.5px;
  }

  .quadrant-table {
    margin-top: 8px;
  }
</style>
