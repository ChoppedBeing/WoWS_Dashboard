<script lang="ts">
  import { downloadShipsCsv, getShips } from '../../lib/api';
  import { linearScale, niceTicks, paddedDomain, tickLabel } from '../../lib/charts';
  import {
    diffColorStyle,
    fmt1,
    fmt2,
    fmtInt,
    fmtPct1,
    fmtSigned1,
    getColorThresholdContext,
    prColorStyle,
    wrBandColor,
    wrColorStyle,
  } from '../../lib/format';
  import { PageLoader } from '../../lib/pageLoader.svelte';
  import type { ShipRow, ShipsData } from '../../lib/types';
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
  const loader = new PageLoader<ShipsData>(refreshNonce);
  let rankMinBattles = $state(30);
  let shrinkK = $state(30);
  let tableMinBattles = $state(10);
  let selectedTypes = $state<string[]>([]);
  let selectedTiers = $state<number[]>([]);
  let selectedNations = $state<string[]>([]);
  let selectedShipId = $state('');
  let sortKey = $state<string>('battles');
  let sortDir = $state<1 | -1>(-1);

  $effect(() => {
    if (!nickname) return;
    const key = `${nickname}|${mode}|${refreshNonce}|${rankMinBattles}|${shrinkK}`;
    const timer = setTimeout(() => {
      loader.load(key, refreshNonce, () => getShips(nickname, mode, rankMinBattles, shrinkK));
    }, 300);
    return () => clearTimeout(timer);
  });

  let data = $derived(loader.data);
  let overallPr = $derived(data?.overall_pr ?? null);

  function adjustedPr(row: ShipRow, k: number): number | null {
    if (row.pr == null || overallPr == null) return null;
    return Math.round((row.battles * row.pr + k * overallPr) / (row.battles + k));
  }

  // 共有フィルタ（艦種/Tier/国家、無選択＝全部）。4リストと艦艇表の両方に効く
  let groupBase = $derived<ShipRow[]>(
    (data?.rows ?? []).filter(
      (r) =>
        (selectedTypes.length === 0 || selectedTypes.includes(r.ship_type_code)) &&
        (selectedTiers.length === 0 || selectedTiers.includes(r.tier)) &&
        (selectedNations.length === 0 || selectedNations.includes(r.nation_code)),
    ),
  );

  // ランキングは契約書の基準でフロント再計算（フィルタ・k変更に即追随）
  let rankings = $derived.by(() => {
    const eligible = groupBase.filter((r) => r.battles >= rankMinBattles && r.pr != null);
    const withAdj = eligible.map((r) => ({ row: r, adj: adjustedPr(r, shrinkK) ?? 0 }));
    const best = [...withAdj]
      .sort(
        (a, b) =>
          b.adj - a.adj ||
          (b.row.pr ?? 0) - (a.row.pr ?? 0) ||
          (b.row.win_rate ?? 0) - (a.row.win_rate ?? 0) ||
          b.row.battles - a.row.battles,
      )
      .slice(0, 5)
      .map((x) => x.row);
    const worst = [...withAdj]
      .sort(
        (a, b) =>
          a.adj - b.adj ||
          (a.row.pr ?? 0) - (b.row.pr ?? 0) ||
          (a.row.win_rate ?? 0) - (b.row.win_rate ?? 0) ||
          b.row.battles - a.row.battles,
      )
      .slice(0, 5)
      .map((x) => x.row);
    const growth =
      overallPr == null
        ? []
        : groupBase
            .filter((r) => r.battles >= 50 && r.pr != null && r.pr < (overallPr as number))
            .sort(
              (a, b) =>
                b.battles * ((overallPr as number) - (b.pr ?? 0)) -
                  a.battles * ((overallPr as number) - (a.pr ?? 0)) || b.battles - a.battles,
            )
            .slice(0, 5);
    const promising =
      overallPr == null
        ? []
        : groupBase
            .filter(
              (r) =>
                r.battles >= 20 &&
                r.battles <= 100 &&
                r.pr != null &&
                r.pr > (overallPr as number),
            )
            .sort(
              (a, b) =>
                (adjustedPr(b, 30) ?? 0) - (adjustedPr(a, 30) ?? 0) ||
                (b.pr ?? 0) - (a.pr ?? 0) ||
                b.battles - a.battles,
            )
            .slice(0, 5);
    return { eligibleCount: eligible.length, best, worst, growth, promising };
  });

  // 艦艇表（共有チップ＋表用最低戦闘数）
  let tableRows = $derived.by(() => {
    const filtered = groupBase.filter((r) => r.battles >= tableMinBattles);
    const dir = sortDir;
    const key = sortKey as keyof ShipRow;
    return [...filtered].sort((a, b) => {
      const av = a[key];
      const bv = b[key];
      if (typeof av === 'string' && typeof bv === 'string') {
        return av.localeCompare(bv, 'ja') * dir;
      }
      const an = typeof av === 'number' ? av : null;
      const bn = typeof bv === 'number' ? bv : null;
      if (an == null && bn == null) return 0;
      if (an == null) return 1;
      if (bn == null) return -1;
      return (an - bn) * dir;
    });
  });
  const MAX_TABLE_ROWS = 300;
  let shownRows = $derived(tableRows.slice(0, MAX_TABLE_ROWS));

  // 絞り込みが変わって選択艦が表から消えたら未選択に戻す（現行版通り）
  let prevFilterSig = '';
  $effect(() => {
    const sig = [
      selectedTypes.join(','),
      selectedTiers.join(','),
      selectedNations.join(','),
      tableMinBattles,
    ].join('|');
    if (prevFilterSig && prevFilterSig !== sig && selectedShipId) {
      if (!tableRows.some((r) => r.ship_id === selectedShipId)) {
        selectedShipId = '';
      }
    }
    prevFilterSig = sig;
  });

  let selectedRow = $derived(
    (data?.rows ?? []).find((r) => r.ship_id === selectedShipId) ?? null,
  );

  function toggleSort(key: string) {
    if (sortKey === key) {
      sortDir = sortDir === 1 ? -1 : 1;
    } else {
      sortKey = key;
      sortDir = key === 'ship_name' || key === 'ship_type' || key === 'nation' ? 1 : -1;
    }
  }
  function sortIndicator(key: string): string {
    if (sortKey !== key) return '';
    return sortDir === 1 ? ' ▲' : ' ▼';
  }

  const TABLE_COLUMNS: { key: string; label: string; align: 'left' | 'center' | 'right' }[] = [
    { key: 'ship_name', label: '艦名', align: 'left' },
    { key: 'tier', label: 'Tier', align: 'center' },
    { key: 'ship_type', label: '艦種', align: 'left' },
    { key: 'nation', label: '国家', align: 'left' },
    { key: 'battles', label: '戦闘数', align: 'right' },
    { key: 'win_rate', label: '勝率 (%)', align: 'right' },
    { key: 'pr', label: 'PR', align: 'right' },
    { key: 'avg_dmg', label: '平均与ダメ', align: 'right' },
    { key: 'kd', label: 'K/D比', align: 'right' },
    { key: 'avg_frags', label: '平均撃沈', align: 'right' },
    { key: 'surv_rate', label: '生存率 (%)', align: 'right' },
    { key: 'max_dmg', label: '最大与ダメ', align: 'right' },
    { key: 'main_battery_accuracy', label: '主砲命中率 (%)', align: 'right' },
    { key: 'torpedo_accuracy', label: '魚雷命中率 (%)', align: 'right' },
  ];

  function cellText(row: ShipRow, key: string): string {
    switch (key) {
      case 'ship_name':
        return row.ship_name;
      case 'tier':
        return `T${row.tier}`;
      case 'ship_type':
        return row.ship_type;
      case 'nation':
        return row.nation;
      case 'battles':
        return fmtInt(row.battles);
      case 'win_rate':
        return row.win_rate == null ? '-' : row.win_rate.toFixed(2);
      case 'pr':
        return fmtInt(row.pr);
      case 'avg_dmg':
        return fmtInt(row.avg_dmg);
      case 'kd':
        return fmt2(row.kd);
      case 'avg_frags':
        return fmt2(row.avg_frags);
      case 'surv_rate':
        return row.surv_rate == null ? '-' : row.surv_rate.toFixed(2);
      case 'max_dmg':
        return fmtInt(row.max_dmg);
      case 'main_battery_accuracy':
        return fmt1(row.main_battery_accuracy);
      case 'torpedo_accuracy':
        return fmt1(row.torpedo_accuracy);
      default:
        return '-';
    }
  }

  // ---- ドリルダウン: サーバー平均比較バー ----
  interface RatioBar {
    label: string;
    ratio: number | null;
    actual: string;
    serverAvg: string;
  }
  let ratioBars = $derived.by((): RatioBar[] => {
    const r = selectedRow;
    if (!r) return [];
    return [
      {
        label: '与ダメージ',
        ratio: r.dmg_ratio_pct ?? null,
        actual: fmtInt(r.avg_dmg),
        serverAvg: fmtInt(r.exp_dmg),
      },
      {
        label: '撃沈数',
        ratio: r.frag_ratio_pct ?? null,
        actual: fmt2(r.avg_frags),
        serverAvg: fmt2(r.exp_frags),
      },
      {
        label: '勝率',
        ratio: r.wr_ratio_pct ?? null,
        actual: r.win_rate == null ? '-' : `${r.win_rate.toFixed(2)}%`,
        serverAvg: r.exp_wr == null ? '-' : `${r.exp_wr.toFixed(1)}%`,
      },
    ];
  });
  const RATIO_CH = { w: 560, labelW: 84, right: 150, rowH: 34, top: 26 };
  let ratioDomain = $derived.by((): [number, number] => {
    const vals = ratioBars.map((b) => b.ratio ?? 0);
    const [, hi] = paddedDomain([...vals, 100], 0.12, [0, 150]);
    return [0, Math.max(120, hi)];
  });
  let ratioX = $derived(linearScale(ratioDomain, [RATIO_CH.labelW, RATIO_CH.w - RATIO_CH.right]));
  let ratioTicks = $derived(niceTicks(ratioDomain[0], ratioDomain[1], 6));

  const MODE_ORDER = ['pvp', 'pvp_solo', 'pvp_div', 'pvp_div2', 'pvp_div3'];
  let modeRows = $derived.by(() => {
    const r = selectedRow;
    if (!r) return [];
    return MODE_ORDER.map((key) => ({ key, stats: r.modes?.[key] ?? null })).filter(
      (m) => m.stats != null && m.stats.battles > 0,
    );
  });
  let modeBarRows = $derived(
    modeRows.filter((m) => ['pvp_solo', 'pvp_div2', 'pvp_div3'].includes(m.key)),
  );
  const MODE_CH = { w: 480, h: 220, left: 44, right: 16, top: 26, bottom: 34 };
  let modeYDomain = $derived.by((): [number, number] => {
    const vals = modeBarRows.map((m) => m.stats?.win_rate ?? 0);
    const [lo, hi] = paddedDomain([...vals, 50], 0.25, [30, 70]);
    return [Math.max(0, lo), Math.min(100, hi)];
  });
  let modeY = $derived(linearScale(modeYDomain, [MODE_CH.h - MODE_CH.bottom, MODE_CH.top]));
  let modeYTicks = $derived(niceTicks(modeYDomain[0], modeYDomain[1], 5));
</script>

{#snippet rankingTable(rows: ShipRow[], showAdj: boolean, adjK: number, showDmg: boolean)}
  <div class="table-wrap">
    <table class="data-table selectable">
      <thead>
        <tr>
          <th class="left">艦名</th>
          <th class="center">Tier</th>
          <th class="left">艦種</th>
          <th>戦闘数</th>
          <th>勝率 (%)</th>
          <th>PR</th>
          {#if showAdj}<th>調整PR</th>{/if}
          {#if showDmg}<th>平均与ダメ</th>{/if}
        </tr>
      </thead>
      <tbody>
        {#each rows as row (row.ship_id)}
          <tr
            class:selected-row={row.ship_id === selectedShipId}
            title="クリックでこの艦艇の詳細を表示"
            onclick={() => (selectedShipId = row.ship_id)}
          >
            <td class="left ship-name-cell">
              <input
                type="checkbox"
                class="ship-checkbox"
                checked={row.ship_id === selectedShipId}
                tabindex="-1"
                aria-label="この艦艇の詳細を表示"
              />
              {row.ship_name}
            </td>
            <td class="center">T{row.tier}</td>
            <td class="left">{row.ship_type}</td>
            <td>{fmtInt(row.battles)}</td>
            <td style={wrColorStyle(row.win_rate, colorSettings.current)}>
              {row.win_rate == null ? '-' : row.win_rate.toFixed(2)}
            </td>
            <td style={prColorStyle(row.pr, colorSettings.current)}>{fmtInt(row.pr)}</td>
            {#if showAdj}
              <td style={prColorStyle(adjustedPr(row, adjK), colorSettings.current)}>{fmtInt(adjustedPr(row, adjK))}</td>
            {/if}
            {#if showDmg}<td>{fmtInt(row.avg_dmg)}</td>{/if}
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{/snippet}

{#if loader.error && !data}
  <div class="notice notice-error">{loader.error}</div>
{:else if !data}
  <div class="notice">艦艇別データを取得しています…</div>
{:else}
  <KpiStrip kpi={data.kpi} />

  <h3 class="section-title">
    得意艦・苦手艦と練習候補（調整PR順） ({data.mode_label ?? modeLabel})
  </h3>
  <p class="caption-note">
    得意艦・苦手艦は、戦闘数が少ない艦のPRを総合PRへ寄せる縮小推定で順位付けします。調整PR
    =（戦闘数 × PR ＋ k × 総合PR）÷（戦闘数 ＋ k）。kが大きいほど少戦闘数の艦が総合PRに強く引き寄せられ、k=0では通常のPR順になります。
  </p>
  <p class="caption-note">
    伸びしろ艦: 50戦以上でPRが総合PRを下回る艦を、戦闘数×（総合PR−PR）の大きい順に表示します（よく乗っているのに総合を押し下げている艦ほど上位）。もっと乗る価値あり艦:
    20〜100戦でPRが総合PRを上回る艦を、少戦闘数の上振れを抑える調整PR（k=30）の高い順に表示します。下の絞り込みは4つのリストと艦艇表に共通です。行をクリックすると、メイン表の下のドリルダウンにその艦艇の詳細が表示されます。
  </p>

  <div class="slider-row">
    <label class="slider-field">
      集計に含める最低戦闘数
      <input type="range" min="1" max="200" step="5" bind:value={rankMinBattles} />
      <span class="slider-value">{rankMinBattles} 戦</span>
    </label>
    <label class="slider-field">
      縮小の強さ k（戦闘数換算）
      <input type="range" min="0" max="100" step="5" bind:value={shrinkK} />
      <span class="slider-value">k = {shrinkK}</span>
      {#if loader.loading}<span class="muted">取得中…</span>{/if}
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
    options={(data.filter_options.nations ?? []).map((o) => ({ value: o.code, label: o.label }))}
    selected={selectedNations}
    onChange={(sel) => (selectedNations = sel)}
  />

  <div class="two-col ranking-grid">
    <div>
      <h4 class="group-title">得意艦（調整PR上位）</h4>
      {#if rankings.best.length === 0}
        <div class="empty-note">
          条件に一致する艦艇がありません。最低戦闘数を下げるか、絞り込みを見直してみてください。
        </div>
      {:else}
        {@render rankingTable(rankings.best, true, shrinkK, true)}
      {/if}
    </div>
    <div>
      <h4 class="group-title">苦手艦（調整PR下位）</h4>
      {#if rankings.worst.length === 0}
        <div class="empty-note">
          条件に一致する艦艇がありません。最低戦闘数を下げるか、絞り込みを見直してみてください。
        </div>
      {:else}
        {@render rankingTable(rankings.worst, true, shrinkK, true)}
      {/if}
    </div>
  </div>
  {#if rankings.eligibleCount > 0 && rankings.eligibleCount < 10}
    <p class="caption-note">対象艦艇が10隻未満のため、得意艦と苦手艦に同じ艦が含まれる場合があります。</p>
  {/if}

  <div class="two-col ranking-grid">
    <div>
      <h4 class="group-title">伸びしろ艦</h4>
      {#if rankings.growth.length === 0}
        <div class="empty-note">条件に一致する艦がありません（50戦以上で総合PR未満）。</div>
      {:else}
        {@render rankingTable(rankings.growth, false, 30, false)}
      {/if}
    </div>
    <div>
      <h4 class="group-title">もっと乗る価値あり艦</h4>
      {#if rankings.promising.length === 0}
        <div class="empty-note">条件に一致する艦がありません（20〜100戦で総合PR超え）。</div>
      {:else}
        {@render rankingTable(rankings.promising, true, 30, false)}
      {/if}
    </div>
  </div>

  <hr class="divider" />

  {#if (data.rows ?? []).length === 0}
    <div class="empty-note">表示できる艦艇データがありません。</div>
  {:else}
    <div class="table-controls">
      <label class="number-field">
        艦艇表の最低戦闘数
        <input type="number" min="1" max="1000" step="5" bind:value={tableMinBattles} />
      </label>
      <span class="spacer"></span>
      <button
        class="btn"
        type="button"
        onclick={() => void downloadShipsCsv(nickname, mode)}
      >
        {data.mode_label ?? modeLabel} の艦艇別戦績をCSVダウンロード
      </button>
    </div>
    <p class="caption-note">
      行をクリックすると、下にその艦艇の詳細（ドリルダウン）が表示されます。列見出しのクリックで並び替えできます。
    </p>
    {#if tableRows.length > MAX_TABLE_ROWS}
      <p class="caption-note">
        対象 {fmtInt(tableRows.length)} 隻のうち先頭 {fmtInt(MAX_TABLE_ROWS)} 隻を表示しています。絞り込み（最低戦闘数など）で対象を減らすと残りも表示されます。
      </p>
    {/if}
    {#if shownRows.length === 0}
      <div class="empty-note">条件に一致する艦艇がありません。絞り込みを見直してみてください。</div>
    {:else}
      <div class="table-wrap">
        <table class="data-table selectable">
          <thead>
            <tr>
              {#each TABLE_COLUMNS as col (col.key)}
                <th
                  class={col.align === 'right' ? '' : col.align}
                  class:sortable={true}
                  title="クリックで並び替え"
                  onclick={() => toggleSort(col.key)}
                >
                  {col.label}<span class="sort-ind">{sortIndicator(col.key)}</span>
                </th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each shownRows as row (row.ship_id)}
              <tr
                class:selected-row={row.ship_id === selectedShipId}
                title="クリックでこの艦艇の詳細を表示"
                onclick={() => (selectedShipId = row.ship_id)}
              >
                {#each TABLE_COLUMNS as col (col.key)}
                  {#if col.key === 'ship_name'}
                    <td class="left ship-name-cell">
                      <input
                        type="checkbox"
                        class="ship-checkbox"
                        checked={row.ship_id === selectedShipId}
                        tabindex="-1"
                        aria-label="この艦艇の詳細を表示"
                      />
                      {row.ship_name}
                    </td>
                  {:else if col.key === 'pr'}
                    <td style={prColorStyle(row.pr, colorSettings.current)}>{cellText(row, col.key)}</td>
                  {:else if col.key === 'win_rate'}
                    <td style={wrColorStyle(row.win_rate, colorSettings.current)}>{cellText(row, col.key)}</td>
                  {:else}
                    <td class={col.align === 'right' ? '' : col.align}>
                      {cellText(row, col.key)}
                    </td>
                  {/if}
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}

    <!-- ドリルダウン -->
    <hr class="divider" />
    {#if !selectedRow}
      <h3 class="section-title">個別艦艇の詳細ドリルダウン</h3>
      <div class="empty-note">上の表の行をクリックすると、その艦艇の詳細がここに表示されます。</div>
    {:else}
      <h3 class="section-title">
        個別艦艇の詳細ドリルダウン: T{selectedRow.tier} {selectedRow.ship_name}
      </h3>
      <div class="metric-grid drill-metrics">
        <div class="metric">
          <div class="metric-label">戦闘数</div>
          <div class="metric-value">{fmtInt(selectedRow.battles)}</div>
          <div class="metric-sub">{selectedRow.nation} / T{selectedRow.tier}</div>
        </div>
        <div class="metric">
          <div class="metric-label">勝率</div>
          <div class="metric-value" style={wrColorStyle(selectedRow.win_rate, colorSettings.current)}>
            {selectedRow.win_rate == null ? '-' : `${selectedRow.win_rate.toFixed(2)}%`}
          </div>
          <div class="metric-sub" style={diffColorStyle(selectedRow.wr_diff_vs_server)}>
            サーバー平均比 {fmtSigned1(selectedRow.wr_diff_vs_server, '%')}
          </div>
        </div>
        <div class="metric">
          <div class="metric-label">PR</div>
          <div class="metric-value pr-value" style={prColorStyle(selectedRow.pr, colorSettings.current)}>
            {fmtInt(selectedRow.pr)}
          </div>
          {#if selectedRow.pr_rank}<div class="metric-sub">{selectedRow.pr_rank}</div>{/if}
        </div>
        <div class="metric">
          <div class="metric-label">平均与ダメ</div>
          <div class="metric-value">{fmtInt(selectedRow.avg_dmg)}</div>
          <div class="metric-sub">最大 {fmtInt(selectedRow.max_dmg)}</div>
        </div>
        <div class="metric">
          <div class="metric-label">K/D 比</div>
          <div class="metric-value">{fmt2(selectedRow.kd)}</div>
          <div class="metric-sub">平均撃沈 {fmt2(selectedRow.avg_frags)}</div>
        </div>
        <div class="metric">
          <div class="metric-label">生存率</div>
          <div class="metric-value">{fmtPct1(selectedRow.surv_rate)}</div>
          <div class="metric-sub">
            主砲 {fmt1(selectedRow.main_battery_accuracy)}% / 魚雷 {fmt1(
              selectedRow.torpedo_accuracy,
            )}%
          </div>
        </div>
      </div>

      <div class="two-col">
        <div class="chart-box">
          <div class="chart-title">
            {selectedRow.ship_name} — サーバー平均との比較（100% = サーバー平均）
          </div>
          <svg
            viewBox="0 0 {RATIO_CH.w} {RATIO_CH.top + ratioBars.length * RATIO_CH.rowH + 26}"
            width="100%"
            role="img"
            aria-label="サーバー平均との比較グラフ"
          >
            {#each ratioTicks as tick (tick)}
              <line
                x1={ratioX(tick)}
                y1={RATIO_CH.top}
                x2={ratioX(tick)}
                y2={RATIO_CH.top + ratioBars.length * RATIO_CH.rowH}
                stroke="rgba(120,150,175,0.15)"
              />
              <text
                x={ratioX(tick)}
                y={RATIO_CH.top + ratioBars.length * RATIO_CH.rowH + 18}
                text-anchor="middle"
                class="axis-label"
              >
                {tickLabel(tick)}
              </text>
            {/each}
            {#each ratioBars as bar, i (bar.label)}
              {@const y = RATIO_CH.top + i * RATIO_CH.rowH}
              <text x={RATIO_CH.labelW - 8} y={y + RATIO_CH.rowH / 2 + 4} text-anchor="end" class="bar-name">
                {bar.label}
              </text>
              {#if bar.ratio != null}
                <rect
                  x={ratioX(0)}
                  y={y + 5}
                  width={Math.max(1, ratioX(bar.ratio) - ratioX(0))}
                  height={RATIO_CH.rowH - 11}
                  fill={bar.ratio >= 100 ? '#5da88f' : '#c05f3c'}
                  rx="2"
                >
                  <title>
                    {bar.label}: 実績 {bar.actual} / サーバー平均 {bar.serverAvg}、達成率 {bar.ratio.toFixed(
                      1,
                    )}%
                  </title>
                </rect>
                <text x={ratioX(bar.ratio) + 6} y={y + RATIO_CH.rowH / 2 + 4} class="bar-value">
                  {bar.ratio.toFixed(1)}%
                </text>
              {/if}
            {/each}
            <line
              x1={ratioX(100)}
              y1={RATIO_CH.top}
              x2={ratioX(100)}
              y2={RATIO_CH.top + ratioBars.length * RATIO_CH.rowH}
              stroke="#c2a15c"
              stroke-dasharray="4 3"
            />
            <text
              x={ratioX(100)}
              y={RATIO_CH.top - 8}
              text-anchor="middle"
              class="server-avg-label"
            >
              サーバー平均 100%
            </text>
          </svg>
          <div class="table-wrap ratio-table">
            <table class="data-table">
              <thead>
                <tr>
                  <th class="left">指標</th>
                  <th>実績</th>
                  <th>サーバー平均</th>
                  <th>達成率 (%)</th>
                </tr>
              </thead>
              <tbody>
                {#each ratioBars as bar (bar.label)}
                  <tr>
                    <td class="left">{bar.label}</td>
                    <td>{bar.actual}</td>
                    <td>{bar.serverAvg}</td>
                    <td style={diffColorStyle(bar.ratio == null ? null : bar.ratio - 100)}>
                      {bar.ratio == null ? '-' : bar.ratio.toFixed(1)}
                    </td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        </div>

        <div>
          {#if modeRows.length > 0}
            <h4 class="group-title">{selectedRow.ship_name} のソロ / 分艦隊別成績</h4>
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th class="left">モード</th>
                    <th>戦闘数</th>
                    <th>勝率 (%)</th>
                    <th>PR</th>
                    <th>平均与ダメ</th>
                    <th>生存率 (%)</th>
                  </tr>
                </thead>
                <tbody>
                  {#each modeRows as m (m.key)}
                    {#if m.stats}
                      <tr>
                        <td class="left">{m.stats.label}</td>
                        <td>{fmtInt(m.stats.battles)}</td>
                        <td style={wrColorStyle(m.stats.win_rate, colorSettings.current)}>
                          {m.stats.win_rate == null ? '-' : m.stats.win_rate.toFixed(2)}
                        </td>
                        <td style={prColorStyle(m.stats.pr, colorSettings.current)}>{fmtInt(m.stats.pr)}</td>
                        <td>{fmtInt(m.stats.avg_dmg)}</td>
                        <td>{fmt1(m.stats.surv_rate)}</td>
                      </tr>
                    {/if}
                  {/each}
                </tbody>
              </table>
            </div>
            {#if modeBarRows.length > 0}
              <div class="chart-box mode-chart">
                <div class="chart-title">モード別 勝率</div>
                <svg
                  viewBox="0 0 {MODE_CH.w} {MODE_CH.h}"
                  width="100%"
                  role="img"
                  aria-label="モード別勝率グラフ"
                >
                  {#each modeYTicks as tick (tick)}
                    <line
                      x1={MODE_CH.left}
                      y1={modeY(tick)}
                      x2={MODE_CH.w - MODE_CH.right}
                      y2={modeY(tick)}
                      stroke="rgba(120,150,175,0.15)"
                    />
                    <text x={MODE_CH.left - 6} y={modeY(tick) + 4} text-anchor="end" class="axis-label">
                      {tickLabel(tick)}
                    </text>
                  {/each}
                  <line
                    x1={MODE_CH.left}
                    y1={modeY(50)}
                    x2={MODE_CH.w - MODE_CH.right}
                    y2={modeY(50)}
                    stroke="#8a97a5"
                    stroke-dasharray="4 3"
                  />
                  {#each modeBarRows as m, i (m.key)}
                    {#if m.stats && m.stats.win_rate != null}
                      {@const slotW = (MODE_CH.w - MODE_CH.left - MODE_CH.right) / modeBarRows.length}
                      {@const barW = Math.min(90, slotW * 0.55)}
                      {@const cx = MODE_CH.left + slotW * i + slotW / 2}
                      <rect
                        x={cx - barW / 2}
                        y={modeY(Math.max(m.stats.win_rate, modeYDomain[0]))}
                        width={barW}
                        height={Math.max(
                          1,
                          modeY(modeYDomain[0]) - modeY(Math.max(m.stats.win_rate, modeYDomain[0])),
                        )}
                        fill={wrBandColor(m.stats.win_rate, colorSettings.current)}
                        rx="2"
                      >
                        <title>{m.stats.label}: 勝率 {fmtPct1(m.stats.win_rate)}（{fmtInt(m.stats.battles)}戦）</title>
                      </rect>
                      <text x={cx} y={modeY(m.stats.win_rate) - 5} text-anchor="middle" class="bar-value">
                        {m.stats.win_rate.toFixed(1)}%
                      </text>
                      <text x={cx} y={MODE_CH.h - 12} text-anchor="middle" class="bar-name">
                        {m.stats.label}
                      </text>
                    {/if}
                  {/each}
                </svg>
              </div>
            {/if}
          {:else}
            <div class="empty-note">ソロ / 分艦隊別成績のデータがありません。</div>
          {/if}
        </div>
      </div>
    {/if}
  {/if}
{/if}

<style>
  .slider-row {
    display: flex;
    gap: 28px;
    flex-wrap: wrap;
  }

  .ranking-grid {
    margin-top: 10px;
  }

  .group-title {
    margin: 0 0 6px;
    font-size: 14px;
  }

  .divider {
    border: none;
    border-top: 1px solid var(--steel-line);
    margin: 16px 0 12px;
  }

  .table-controls {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }

  .number-field {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: var(--ink-dim);
    font-size: 12.5px;
  }

  .number-field input {
    width: 90px;
  }

  .spacer {
    flex: 1;
  }

  button.btn {
    font: inherit;
    cursor: pointer;
  }

  table.selectable tbody tr {
    cursor: pointer;
  }

  table.selectable tbody tr.selected-row {
    background: rgba(194, 161, 92, 0.18);
    box-shadow: inset 3px 0 0 var(--brass);
  }

  .ship-name-cell {
    white-space: nowrap;
  }

  .ship-checkbox {
    accent-color: var(--brass);
    margin: 0 6px 0 0;
    vertical-align: middle;
    pointer-events: none;
  }

  th.sortable {
    cursor: pointer;
    user-select: none;
  }

  th.sortable:hover {
    color: #e6cf96;
  }

  .sort-ind {
    color: var(--brass);
    font-size: 10px;
  }

  .drill-metrics {
    grid-template-columns: repeat(6, 1fr);
  }

  @media (max-width: 1300px) {
    .drill-metrics {
      grid-template-columns: repeat(3, 1fr);
    }
  }

  .pr-value {
    display: inline-block;
    border-radius: 4px;
    padding: 0 10px;
    margin-top: 2px;
  }

  .ratio-table {
    margin-top: 8px;
  }

  .mode-chart {
    margin-top: 12px;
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

  .server-avg-label {
    fill: var(--brass);
    font-size: 11px;
  }
</style>
