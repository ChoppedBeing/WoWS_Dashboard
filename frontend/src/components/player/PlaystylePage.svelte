<script lang="ts">
  import { getPlaystyle } from '../../lib/api';
  import { linearScale, niceTicks, paddedDomain, tickLabel } from '../../lib/charts';
  import { diffColorStyle, fmtInt, fmtPct1, fmtSigned1, fmtSignedInt } from '../../lib/format';
  import { PageLoader } from '../../lib/pageLoader.svelte';
  import type { DivDeltaRow, PlaystyleData } from '../../lib/types';
  import ChipFilter from '../ChipFilter.svelte';
  import KpiStrip from '../KpiStrip.svelte';

  interface Props {
    nickname: string;
    mode: string;
    modeLabel: string;
    refreshNonce: number;
  }
  let { nickname, mode, modeLabel, refreshNonce }: Props = $props();

  // 初期nonceの保持が目的（再取得判定用）
  // svelte-ignore state_referenced_locally
  const loader = new PageLoader<PlaystyleData>(refreshNonce);
  let divMinBattles = $state(10);
  let selectedTiers = $state<number[]>([]);

  $effect(() => {
    if (!nickname) return;
    const key = `${nickname}|${mode}|${refreshNonce}|${divMinBattles}`;
    // スライダー操作中の連続取得を避ける
    const timer = setTimeout(() => {
      loader.load(key, refreshNonce, (refresh) =>
        getPlaystyle(nickname, mode, refresh, divMinBattles),
      );
    }, 250);
    return () => clearTimeout(timer);
  });

  let data = $derived(loader.data);

  // ---- レーダーチャート（SVG自前描画） ----
  const RADAR = { w: 460, h: 360, cx: 230, cy: 180, r: 118 };
  function radarPoint(index: number, total: number, score: number): [number, number] {
    const angle = -Math.PI / 2 + (index * 2 * Math.PI) / total;
    const dist = (Math.min(100, Math.max(0, score)) / 100) * RADAR.r;
    return [RADAR.cx + dist * Math.cos(angle), RADAR.cy + dist * Math.sin(angle)];
  }
  function radarPolygon(scores: number[]): string {
    return scores
      .map((s, i) => radarPoint(i, scores.length, s).join(','))
      .join(' ');
  }
  function radarLabelPos(index: number, total: number): { x: number; y: number; anchor: string } {
    const angle = -Math.PI / 2 + (index * 2 * Math.PI) / total;
    const dist = RADAR.r + 14;
    const x = RADAR.cx + dist * Math.cos(angle);
    const y = RADAR.cy + dist * Math.sin(angle);
    const anchor = Math.abs(Math.cos(angle)) < 0.3 ? 'middle' : Math.cos(angle) > 0 ? 'start' : 'end';
    return { x, y, anchor };
  }

  // ---- 分艦隊/ソロ差分 ----
  let filteredRows = $derived<DivDeltaRow[]>(
    (data?.div_delta.rows ?? []).filter(
      (r) => selectedTiers.length === 0 || selectedTiers.includes(r.tier),
    ),
  );
  let topDiv = $derived(filteredRows.slice(0, 5));
  let topSolo = $derived(filteredRows.slice(-5).reverse());

  // 発散棒グラフ（上位/下位を合わせ、勝率差の昇順）
  let chartRows = $derived.by(() => {
    const seen = new Set<string>();
    const merged: DivDeltaRow[] = [];
    for (const r of [...topDiv, ...topSolo]) {
      if (seen.has(r.ship_id)) continue;
      seen.add(r.ship_id);
      merged.push(r);
    }
    return merged.sort((a, b) => (a.win_rate_diff ?? 0) - (b.win_rate_diff ?? 0));
  });
  const BAR = { labelW: 150, w: 760, rowH: 27, top: 8, right: 70 };
  let barDomain = $derived.by((): [number, number] => {
    const vals = chartRows.map((r) => r.win_rate_diff ?? 0);
    const [lo, hi] = paddedDomain([...vals, 0], 0.15, [-10, 10]);
    return [Math.min(lo, -1), Math.max(hi, 1)];
  });
  let barX = $derived(linearScale(barDomain, [BAR.labelW, BAR.w - BAR.right]));
  let barTicks = $derived(niceTicks(barDomain[0], barDomain[1], 7));
  let barHeight = $derived(BAR.top + chartRows.length * BAR.rowH + 26);

  function metricText(key: string, value: number | null | undefined, unit: string): string {
    if (value == null) return '-';
    // 分艦隊ブーストだけ符号付き2桁（現行版通り）
    if (key === 'div_boost') return `${value >= 0 ? '+' : ''}${value.toFixed(2)}${unit}`;
    return `${value.toFixed(1)}${unit}`;
  }
</script>

{#if loader.error && !data}
  <div class="notice notice-error">{loader.error}</div>
{:else if !data}
  <div class="notice">プレイスタイルを取得しています…</div>
{:else}
  <KpiStrip kpi={data.kpi} />

  <h3 class="section-title">プレイスタイル診断 ({data.mode_label ?? modeLabel})</h3>
  <div class="two-col playstyle-grid">
    <div class="chart-box">
      <div class="chart-title">6軸プレイスタイル・レーダー（50＝平均基準）</div>
      <svg
        viewBox="0 0 {RADAR.w} {RADAR.h}"
        width="100%"
        role="img"
        aria-label="6軸プレイスタイル・レーダーチャート"
      >
        {#each [25, 50, 75, 100] as ring (ring)}
          <polygon
            points={radarPolygon(data.profile.scores.map(() => ring))}
            fill="none"
            stroke={ring === 50 ? 'rgba(194,161,92,0.55)' : 'rgba(120,150,175,0.22)'}
            stroke-dasharray={ring === 50 ? '3 3' : undefined}
          />
        {/each}
        {#each data.profile.scores as s, i (s.key)}
          {@const [x, y] = radarPoint(i, data.profile.scores.length, 100)}
          <line x1={RADAR.cx} y1={RADAR.cy} x2={x} y2={y} stroke="rgba(120,150,175,0.22)" />
        {/each}
        <polygon
          points={radarPolygon(data.profile.scores.map((s) => s.score))}
          fill="rgba(194,161,92,0.25)"
          stroke="#c2a15c"
          stroke-width="2.5"
          stroke-linejoin="round"
        />
        {#each data.profile.scores as s, i (s.key)}
          {@const [x, y] = radarPoint(i, data.profile.scores.length, s.score)}
          {@const label = radarLabelPos(i, data.profile.scores.length)}
          <circle cx={x} cy={y} r="3.5" fill="#c2a15c" stroke="#0b1219" />
          <text x={label.x} y={label.y} text-anchor={label.anchor} class="radar-label">
            {s.label}
          </text>
          <text x={label.x} y={label.y + 15} text-anchor={label.anchor} class="radar-score">
            {s.score.toFixed(1)}
          </text>
        {/each}
      </svg>
      <p class="caption-note">破線が平均基準（50）です。</p>
    </div>

    <div>
      <!-- 診断説明文のみ（タイプ行は表示しない） -->
      <p class="summary-text">{data.profile.summary}</p>
      <div class="metric-grid metrics-2col">
        {#each data.profile.metrics as m (m.key)}
          <div class="metric">
            <div class="metric-label">{m.label}</div>
            <div class="metric-value">{metricText(m.key, m.value, m.unit)}</div>
          </div>
        {/each}
      </div>
    </div>
  </div>

  <hr class="divider" />
  <h3 class="section-title">「分艦隊で化ける艦」＆「ソロで強い艦」</h3>
  <label class="slider-field">
    ソロ・分艦隊それぞれの最低戦闘数
    <input type="range" min="3" max="50" step="1" bind:value={divMinBattles} />
    <span class="slider-value">{divMinBattles} 戦</span>
    {#if loader.loading}<span class="muted">取得中…</span>{/if}
  </label>

  {#if (data.div_delta.rows ?? []).length === 0}
    <div class="empty-note">
      ソロ・分艦隊の両方で {divMinBattles} 戦以上プレイした艦艇がありません。スライダーを下げてみてください。
    </div>
  {:else}
    <ChipFilter
      label="Tier絞り込み"
      options={(data.div_delta.filter_options.tiers ?? []).map((t) => ({
        value: t,
        label: `T${t}`,
      }))}
      selected={selectedTiers}
      onChange={(sel) => (selectedTiers = sel)}
    />
    <p class="caption-note">対象艦艇: {filteredRows.length} 隻</p>

    {#if filteredRows.length === 0}
      <div class="empty-note">条件に一致する艦艇がありません。絞り込みを見直してみてください。</div>
    {:else}
      <div class="chart-box">
        <div class="chart-title">
          分艦隊 vs ソロ 勝率差（プラス＝分艦隊で強い / マイナス＝ソロで強い）
        </div>
        <svg
          viewBox="0 0 {BAR.w} {barHeight}"
          width="100%"
          role="img"
          aria-label="分艦隊 vs ソロ 勝率差の棒グラフ"
        >
          {#each barTicks as tick (tick)}
            <line
              x1={barX(tick)}
              y1={BAR.top}
              x2={barX(tick)}
              y2={barHeight - 22}
              stroke="rgba(120,150,175,0.15)"
            />
            <text x={barX(tick)} y={barHeight - 6} text-anchor="middle" class="axis-label">
              {tickLabel(tick)}
            </text>
          {/each}
          <line
            x1={barX(0)}
            y1={BAR.top}
            x2={barX(0)}
            y2={barHeight - 22}
            stroke="#8a97a5"
            stroke-dasharray="4 3"
          />
          {#each chartRows as row, i (row.ship_id)}
            {@const diff = row.win_rate_diff ?? 0}
            {@const y = BAR.top + i * BAR.rowH}
            <text x={BAR.labelW - 8} y={y + BAR.rowH / 2 + 4} text-anchor="end" class="bar-name">
              {row.ship_name}
            </text>
            <rect
              x={Math.min(barX(0), barX(diff))}
              y={y + 4}
              width={Math.max(1, Math.abs(barX(diff) - barX(0)))}
              height={BAR.rowH - 9}
              fill={diff >= 0 ? '#5da88f' : '#c05f3c'}
              rx="2"
            >
              <title>
                {row.ship_name}（T{row.tier}）: ソロ {fmtPct1(row.solo_win_rate)}（{fmtInt(
                  row.solo_battles,
                )}戦）→ 分艦隊 {fmtPct1(row.div_win_rate)}（{fmtInt(row.div_battles)}戦）、勝率差 {fmtSigned1(
                  row.win_rate_diff,
                  '%',
                )}
              </title>
            </rect>
            <text
              x={diff >= 0 ? barX(diff) + 5 : barX(diff) - 5}
              y={y + BAR.rowH / 2 + 4}
              text-anchor={diff >= 0 ? 'start' : 'end'}
              class="bar-value"
            >
              {fmtSigned1(diff)}
            </text>
          {/each}
        </svg>
      </div>

      <div class="two-col delta-tables">
        {#each [{ title: '分艦隊で化ける艦', rows: topDiv }, { title: 'ソロで強い艦', rows: topSolo }] as group (group.title)}
          <div>
            <h4 class="group-title">{group.title}</h4>
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th class="left">艦名</th>
                    <th class="center">Tier</th>
                    <th>ソロ戦</th>
                    <th>分艦隊戦</th>
                    <th>ソロ勝率 (%)</th>
                    <th>分艦隊勝率 (%)</th>
                    <th>勝率差 (分艦隊-ソロ)</th>
                    <th>PR差 (分艦隊-ソロ)</th>
                  </tr>
                </thead>
                <tbody>
                  {#each group.rows as row (row.ship_id)}
                    <tr>
                      <td class="left">{row.ship_name}</td>
                      <td class="center">T{row.tier}</td>
                      <td>{fmtInt(row.solo_battles)}</td>
                      <td>{fmtInt(row.div_battles)}</td>
                      <td>{fmtPct1(row.solo_win_rate)}</td>
                      <td>{fmtPct1(row.div_win_rate)}</td>
                      <td style={diffColorStyle(row.win_rate_diff)}>
                        {fmtSigned1(row.win_rate_diff)}
                      </td>
                      <td style={diffColorStyle(row.pr_diff)}>{fmtSignedInt(row.pr_diff)}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          </div>
        {/each}
      </div>
      {#if filteredRows.length < 10}
        <p class="caption-note">
          対象艦艇が10隻未満のため、左右の表に同じ艦が含まれる場合があります。
        </p>
      {/if}
    {/if}
  {/if}
{/if}

<style>
  .playstyle-grid {
    grid-template-columns: 1.2fr 1fr;
  }

  @media (max-width: 1100px) {
    .playstyle-grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }

  .summary-text {
    margin: 0 0 12px;
    line-height: 1.8;
  }

  .metrics-2col {
    grid-template-columns: 1fr 1fr;
  }

  .divider {
    border: none;
    border-top: 1px solid var(--steel-line);
    margin: 16px 0 12px;
  }

  .delta-tables {
    margin-top: 12px;
  }

  .group-title {
    margin: 0 0 6px;
    font-size: 13.5px;
  }

  .radar-label {
    fill: var(--ink);
    font-size: 12.5px;
  }

  .radar-score {
    fill: var(--brass);
    font-size: 12px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }

  .axis-label {
    fill: var(--ink-dim);
    font-size: 11px;
    font-variant-numeric: tabular-nums;
  }

  .bar-name {
    fill: var(--ink);
    font-size: 12.5px;
  }

  .bar-value {
    fill: var(--ink-dim);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }
</style>
