<script lang="ts">
  import { getXvmHistory, putSettings, updateXvmPlayMode, updateXvmResult } from '../lib/api';
  import { linearScale, niceTicks, paddedDomain, tickLabel } from '../lib/charts';
  import {
    diffColorStyle,
    fmt1,
    fmtInt,
    fmtPct1,
    getColorThresholdContext,
    wrBandColor,
    wrColorStyle,
  } from '../lib/format';
  import type { XvmHistoryData, XvmPlayModeFilter, XvmPlayModeValue } from '../lib/types';
  import {
    PLAY_MODE_EDIT_OPTIONS,
    PLAY_MODE_OPTIONS,
    RESULT_COLORS,
    editLabel,
    fmtR,
    heatStyle,
  } from '../lib/xvmRecords';

  interface Props {
    /** 自動記録状態が変わったら再取得する（記録完了を反映） */
    autoResultState?: string;
  }
  let { autoResultState = '' }: Props = $props();
  const colorSettings = getColorThresholdContext();

  let data = $state<XvmHistoryData | null>(null);
  let playMode = $state<XvmPlayModeFilter>('all');
  // 不明除外トグル。初回はサーバー保存済み設定に従い、応答で同期する
  let excludeUnknown = $state(false);
  let excludeUnknownKnown = $state(false);
  let loading = $state(false);
  let error = $state('');
  let minMapBattles = $state(3);
  let editMatchId = $state<number | null>(null);
  let unknownOnly = $state(true);
  let updating = $state(false);
  let updateMessage = $state('');
  let updateOk = $state<boolean | null>(null);

  let seq = 0;
  async function load() {
    const mySeq = ++seq;
    loading = true;
    error = '';
    try {
      const result = await getXvmHistory(
        500,
        playMode,
        excludeUnknownKnown ? excludeUnknown : undefined,
      );
      if (mySeq !== seq) return;
      data = result;
      if (!excludeUnknownKnown) {
        excludeUnknown = result.summary.exclude_unknown;
        excludeUnknownKnown = true;
      }
      ensureSelection();
    } catch (err) {
      if (mySeq !== seq) return;
      error = err instanceof Error ? err.message : 'XVM履歴を読み込めませんでした';
    } finally {
      if (mySeq === seq) loading = false;
    }
  }

  $effect(() => {
    void autoResultState;
    void load();
  });

  function setPlayMode(mode: XvmPlayModeFilter) {
    if (playMode === mode) return;
    playMode = mode;
    void load();
  }

  function toggleExcludeUnknown() {
    excludeUnknown = !excludeUnknown;
    excludeUnknownKnown = true;
    // 設定ファイルへ永続化（失敗しても今回の表示には反映する）
    void putSettings({ xvm_exclude_unknown: excludeUnknown }).catch(() => {});
    void load();
  }


  /** 切替ボタンの件数。総合は不明除外ONのとき除外後の件数 */
  function countFor(key: XvmPlayModeFilter): number {
    if (!data) return 0;
    const counts = data.summary.play_mode_counts;
    if (key === 'all' && excludeUnknown) return counts.all - counts.unknown;
    return counts[key];
  }

  let editOptions = $derived(
    (data?.edit_candidates ?? []).filter((m) => !unknownOnly || m.play_mode === ''),
  );
  let selectedEdit = $derived(editOptions.find((m) => m.id === editMatchId) ?? null);

  function ensureSelection() {
    if (editMatchId == null || !editOptions.some((m) => m.id === editMatchId)) {
      editMatchId = editOptions[0]?.id ?? null;
    }
  }

  function setUnknownOnly(checked: boolean) {
    unknownOnly = checked;
    ensureSelection();
  }

  async function doUpdateResult(result: string) {
    if (editMatchId == null || updating) return;
    updating = true;
    updateMessage = '';
    updateOk = null;
    try {
      const res = await updateXvmResult(editMatchId, result);
      updateOk = res.ok;
      updateMessage = res.message;
      if (res.ok) await load();
    } catch (err) {
      updateOk = false;
      updateMessage = err instanceof Error ? err.message : '勝敗の記録に失敗しました';
    } finally {
      updating = false;
    }
  }

  async function doUpdatePlayMode(mode: XvmPlayModeValue) {
    if (editMatchId == null || updating) return;
    updating = true;
    updateMessage = '';
    updateOk = null;
    try {
      const res = await updateXvmPlayMode(editMatchId, mode);
      updateOk = res.ok;
      updateMessage = res.message;
      // 再読込で件数・統計へ反映。不明のみ表示中は次の不明へ選択が進む
      if (res.ok) await load();
    } catch (err) {
      updateOk = false;
      updateMessage = err instanceof Error ? err.message : '区分の記録に失敗しました';
    } finally {
      updating = false;
    }
  }


  // ---- 推移グラフ ----
  const CH = { w: 880, h: 340, left: 52, right: 24, top: 28, bottom: 42 };
  let matches = $derived(data?.matches ?? []);
  let diffDomain = $derived.by((): [number, number] => {
    const vals = matches.map((m) => m.diff_wr ?? 0);
    const [lo, hi] = paddedDomain([...vals, 0], 0.15, [-5, 5]);
    return [lo, hi];
  });
  let diffY = $derived(linearScale(diffDomain, [CH.h - CH.bottom, CH.top]));
  let diffTicks = $derived(niceTicks(diffDomain[0], diffDomain[1], 7));
  function matchX(i: number): number {
    const n = Math.max(1, matches.length - 1);
    return CH.left + ((CH.w - CH.left - CH.right) * i) / n;
  }
  let diffLine = $derived(
    matches
      .map((m, i) => (m.diff_wr == null ? null : `${matchX(i)},${diffY(m.diff_wr)}`))
      .filter((p): p is string => p != null)
      .join(' '),
  );
  let rollingLine = $derived(
    matches
      .map((m, i) =>
        m.rolling_avg_diff == null ? null : `${matchX(i)},${diffY(m.rolling_avg_diff)}`,
      )
      .filter((p): p is string => p != null)
      .join(' '),
  );
  // ---- 戦闘力差の推移グラフ ----
  let powerDomain = $derived.by((): [number, number] => {
    const vals = matches.map((m) => m.diff_power).filter((v): v is number => v != null);
    const [lo, hi] = paddedDomain([...vals, 0], 0.15, [-500, 500]);
    return [lo, hi];
  });
  let powerY = $derived(linearScale(powerDomain, [CH.h - CH.bottom, CH.top]));
  let powerTicks = $derived(niceTicks(powerDomain[0], powerDomain[1], 7));
  let powerLine = $derived(
    matches
      .map((m, i) => (m.diff_power == null ? null : `${matchX(i)},${powerY(m.diff_power)}`))
      .filter((pt): pt is string => pt != null)
      .join(' '),
  );
  let powerRollingLine = $derived.by(() => {
    const pts: string[] = [];
    const vals: number[] = [];
    matches.forEach((m, i) => {
      if (m.diff_power == null) return;
      vals.push(m.diff_power);
      if (vals.length >= 5) {
        const seg = vals.slice(-10);
        pts.push(`${matchX(i)},${powerY(seg.reduce((a, b) => a + b, 0) / seg.length)}`);
      }
    });
    return pts.join(' ');
  });


  // ---- マップ別 ----
  let mapChartRows = $derived(
    (data?.map_stats ?? [])
      .filter((m) => m.battles >= minMapBattles && m.win_rate != null)
      .sort((a, b) => (b.win_rate ?? 0) - (a.win_rate ?? 0) || b.battles - a.battles),
  );
  const MAP_CH = { w: 560, labelW: 150, right: 64, rowH: 26, top: 8 };
  let mapX = $derived(linearScale([0, 100], [MAP_CH.labelW, MAP_CH.w - MAP_CH.right]));


  // ---- プレイヤーr収集（折りたたみ表示） ----
  let playerRHistMax = $derived(
    Math.max(1, ...(data?.player_r.histogram.map((h) => h.count) ?? [1])),
  );
</script>

{#snippet editSection()}
  <h3 class="section-title sub-section">勝敗・区分の手動記録 / 修正</h3>
  {#if !data || data.edit_candidates.length === 0}
    <div class="empty-note">修正できる記録がありません。</div>
  {:else}
    <div class="edit-row">
      <label class="edit-select">
        勝敗を手動記録 / 修正するマッチ
        <select bind:value={editMatchId}>
          {#each editOptions as m (m.id)}
            <option value={m.id}>{editLabel(m)}</option>
          {/each}
        </select>
      </label>
      <label class="unknown-only">
        <input
          type="checkbox"
          checked={unknownOnly}
          onchange={(e) => setUnknownOnly(e.currentTarget.checked)}
        />
        不明の記録だけ表示（{fmtInt(data.summary.play_mode_counts.unknown)}件）
      </label>
    </div>
    {#if editOptions.length === 0}
      <div class="empty-note">不明の記録はありません。すべて分類済みです。</div>
    {:else}
      <div class="edit-buttons">
        <span class="edit-kind">勝敗</span>
        <button type="button" class="btn" disabled={updating} onclick={() => void doUpdateResult('win')}>
          勝利
        </button>
        <button type="button" class="btn" disabled={updating} onclick={() => void doUpdateResult('loss')}>
          敗北
        </button>
        <button type="button" class="btn" disabled={updating} onclick={() => void doUpdateResult('draw')}>
          引分
        </button>
        <button type="button" class="btn" disabled={updating} onclick={() => void doUpdateResult('')}>
          未確定に戻す
        </button>
      </div>
      <div class="edit-buttons">
        <span class="edit-kind">区分</span>
        {#each PLAY_MODE_EDIT_OPTIONS as opt (opt.key)}
          <button
            type="button"
            class="btn"
            class:btn-primary={selectedEdit?.play_mode === opt.key}
            disabled={updating || selectedEdit?.play_mode === opt.key}
            onclick={() => void doUpdatePlayMode(opt.key)}
          >
            {opt.label}
          </button>
        {/each}
        <span class="caption-note edit-hint">
          覚えている不明記録はここで分類できます。分類済みの修正も可能です。
        </span>
      </div>
    {/if}
    {#if updateMessage}
      <p class={updateOk ? 'msg-ok' : 'msg-warn'}>{updateMessage}</p>
    {/if}
  {/if}
{/snippet}

{#snippet playerRSection()}
  {#if data}
    {@const pr = data.player_r}
    <details class="player-r-details">
      <summary>
        プレイヤーr収集（勝率×PR相関係数）— r記録 {fmtInt(pr.total_records)}人分（ユニーク{fmtInt(
          pr.unique_accounts,
        )}人）
      </summary>
      <p class="caption-note">
        マッチングした全ユーザーのr（ランダム戦10戦以上の艦艇で計算した勝率とPRの相関係数）を裏で記録しています。分布・平均・帯別はユニークaccountごとの最新記録が母集団です。PRの計算式自体に勝率が含まれるため、rは元々正の値に寄ります。
      </p>
      {#if pr.total_records === 0}
        <div class="empty-note">
          まだr記録がありません。ランダム戦を読み込むと、そのマッチの全ユーザーのrが自動で記録されていきます。
        </div>
      {:else}
        <div class="metric-grid player-r-metrics">
          <div class="metric">
            <div class="metric-label">収集人数（ユニーク / 延べ）</div>
            <div class="metric-value">
              {fmtInt(pr.unique_accounts)} / {fmtInt(pr.total_records)}
            </div>
          </div>
          <div class="metric">
            <div class="metric-label">r平均 / 中央値</div>
            <div class="metric-value">{fmtR(pr.mean_r)} / {fmtR(pr.median_r)}</div>
          </div>
          <div class="metric">
            <div class="metric-label">加重r平均</div>
            <div class="metric-value">{fmtR(pr.mean_r_weighted)}</div>
          </div>
          <div class="metric">
            <div class="metric-label">自分のr（加重）</div>
            <div class="metric-value">
              {fmtR(pr.self_r)}（{fmtR(pr.self_r_weighted)}）
            </div>
          </div>
          <div class="metric">
            <div class="metric-label">自分の位置</div>
            <div class="metric-value">
              {pr.self_percentile == null
                ? '-'
                : `下から${pr.self_percentile.toFixed(1)}%`}
            </div>
          </div>
        </div>

        <div class="chart-title player-r-diff-title">
          回帰直線（勝率 = 傾き×PR + y切片）の集計（対象{fmtInt(pr.regression_count)}人）
        </div>
        {#if pr.regression_count === 0}
          <div class="empty-note">
            傾き・切片の記録はこれから集まります（過去のr記録には含まれていません）。
          </div>
        {:else}
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th class="left">項目</th>
                  <th>平均</th>
                  <th>中央値</th>
                  <th>自分</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td class="left">傾き（PR+100あたりの勝率変化）</td>
                  <td>{pr.mean_slope == null ? '-' : `+${(pr.mean_slope * 100).toFixed(2)}%`}</td>
                  <td>{pr.median_slope == null ? '-' : `+${(pr.median_slope * 100).toFixed(2)}%`}</td>
                  <td>{pr.self_slope == null ? '-' : `+${(pr.self_slope * 100).toFixed(2)}%`}</td>
                </tr>
                <tr>
                  <td class="left">PR=1225のときの予測勝率</td>
                  <td>{pr.mean_wr_at_1225 == null ? '-' : `${fmt1(pr.mean_wr_at_1225)}%`}</td>
                  <td>{pr.median_wr_at_1225 == null ? '-' : `${fmt1(pr.median_wr_at_1225)}%`}</td>
                  <td>{pr.self_wr_at_1225 == null ? '-' : `${fmt1(pr.self_wr_at_1225)}%`}</td>
                </tr>
                <tr>
                  <td class="left">勝率=50%のときの予測PR</td>
                  <td>{pr.mean_pr_at_50 == null ? '-' : fmtInt(pr.mean_pr_at_50)}</td>
                  <td>{pr.median_pr_at_50 == null ? '-' : fmtInt(pr.median_pr_at_50)}</td>
                  <td>{pr.self_pr_at_50 == null ? '-' : fmtInt(pr.self_pr_at_50)}</td>
                </tr>
                <tr>
                  <td class="left">y切片（PR=0のときの勝率・外挿）</td>
                  <td>{pr.mean_intercept == null ? '-' : `${fmt1(pr.mean_intercept)}%`}</td>
                  <td>{pr.median_intercept == null ? '-' : `${fmt1(pr.median_intercept)}%`}</td>
                  <td>{pr.self_intercept == null ? '-' : `${fmt1(pr.self_intercept)}%`}</td>
                </tr>
                <tr>
                  <td class="left">x切片（勝率=0のときのPR・外挿）</td>
                  <td>{pr.mean_x_intercept == null ? '-' : fmtInt(pr.mean_x_intercept)}</td>
                  <td>{pr.median_x_intercept == null ? '-' : fmtInt(pr.median_x_intercept)}</td>
                  <td>{pr.self_x_intercept == null ? '-' : fmtInt(pr.self_x_intercept)}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="caption-note">
            傾きと切片があれば回帰直線そのものを再現できます。PR=1225・勝率50%の予測値はその直線上の基準点で、切片（0のとき）はデータ範囲の外への外挿値です。
          </p>
        {/if}

        <div class="two-col player-r-grid">
          <div>
            <div class="chart-title">rの分布（ユニーク{fmtInt(pr.computed_accounts)}人）</div>
            <div class="r-histogram" role="img" aria-label="rの分布ヒストグラム">
              {#each pr.histogram as h (h.label)}
                <div class="r-hist-col" title="r {h.lo.toFixed(1)}〜{h.hi.toFixed(1)}: {h.count}人">
                  <div class="r-hist-count">{h.count > 0 ? h.count : ''}</div>
                  <div
                    class="r-hist-bar"
                    style="height:{Math.max(h.count > 0 ? 4 : 0, (h.count / playerRHistMax) * 110)}px"
                  ></div>
                  <div class="r-hist-label">{h.label}</div>
                </div>
              {/each}
            </div>
          </div>
          <div>
            <div class="chart-title">r帯ごとの全体勝率・PR平均</div>
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th class="left">r帯</th>
                    <th>人数</th>
                    <th>平均勝率 (%)</th>
                    <th>平均PR</th>
                  </tr>
                </thead>
                <tbody>
                  {#each pr.r_bands as b (b.label)}
                    <tr>
                      <td class="left">{b.label}</td>
                      <td>{fmtInt(b.count)}</td>
                      <td>{fmt1(b.avg_overall_wr)}</td>
                      <td>{b.avg_overall_pr == null ? '-' : fmtInt(b.avg_overall_pr)}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div class="chart-title player-r-diff-title">
          味方平均r−敵平均rの差と実勝率（勝敗確定{fmtInt(pr.diff_decided)}戦）
        </div>
        {#if pr.diff_decided === 0}
          <div class="empty-note">
            r記録のあるマッチで勝敗が確定すると、ここに集計されます。
          </div>
        {:else}
          <div class="two-col player-r-grid">
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th class="left">差の符号</th>
                    <th>戦闘数</th>
                    <th>勝敗</th>
                    <th>実勝率 (%)</th>
                  </tr>
                </thead>
                <tbody>
                  {#each pr.diff_sign as b (b.label)}
                    <tr>
                      <td class="left">{b.label}</td>
                      <td>{fmtInt(b.battles)}</td>
                      <td>{b.wins}勝{b.losses}敗</td>
                      <td>{fmt1(b.win_rate)}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
            <div class="table-wrap">
              <table class="data-table">
                <thead>
                  <tr>
                    <th class="left">差の帯</th>
                    <th>戦闘数</th>
                    <th>勝敗</th>
                    <th>実勝率 (%)</th>
                  </tr>
                </thead>
                <tbody>
                  {#each pr.diff_bands as b (b.label)}
                    <tr>
                      <td class="left">{b.label}</td>
                      <td>{fmtInt(b.battles)}</td>
                      <td>{b.wins}勝{b.losses}敗</td>
                      <td>{fmt1(b.win_rate)}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          </div>
          <p class="caption-note">
            件数が少ないうちはブレが大きいので、勝率より件数と合わせて見てください。差の集計は上のソロ/プラ絞り込みに連動します。
          </p>
        {/if}
      {/if}
    </details>
  {/if}
{/snippet}

<div class="records-head">
  <h3 class="section-title">チーム平均勝率・勝敗の推移（XVM記録）</h3>
  <div class="records-tools">
    <div class="seg" role="tablist" aria-label="ソロ/プラ絞り込み">
      {#each PLAY_MODE_OPTIONS as opt (opt.key)}
        <button
          type="button"
          class:active={playMode === opt.key}
          onclick={() => setPlayMode(opt.key)}
        >
          {opt.label}{data ? ` (${fmtInt(countFor(opt.key))})` : ''}
        </button>
      {/each}
    </div>
    <button
      type="button"
      class="btn"
      class:btn-primary={excludeUnknown}
      aria-pressed={excludeUnknown}
      title="ONのとき「総合」からソロ/プラ不明の記録を除外します（ソロ/二人プラ/三人プラ表示には元々含まれません）"
      onclick={toggleExcludeUnknown}
    >
      不明を除外{excludeUnknown ? ' ON' : ' OFF'}
    </button>
    <button type="button" class="btn" onclick={() => void load()} disabled={loading}>
      {loading ? '読込中…' : '再読込'}
    </button>
  </div>
</div>
{#if data && data.summary.play_mode_counts.unknown > 0}
  <p class="caption-note">
    ソロ/プラ不明の記録が {fmtInt(data.summary.play_mode_counts.unknown)}
    件あります（分類開始前の記録や判定できなかった分）。
    {#if excludeUnknown}
      「不明を除外」ONのため「総合」からも除外しています（総合の件数は除外後）。
    {:else}
      「総合」には含まれ、「ソロ」「二人プラ」「三人プラ」には含まれません。
    {/if}
    分類は戦闘終了時の戦績差分から自動判定します。覚えている分は下の「勝敗・区分の手動記録 / 修正」から手動分類できます。
  </p>
{/if}

{#if error && !data}
  <div class="notice notice-error">XVM履歴を読み込めませんでした: {error}</div>
{:else if !data}
  <div class="notice">XVM記録を読み込んでいます…</div>
{:else if data.summary.recorded === 0}
  {#if data.demo}
    <p class="caption-note">デモ表示中です（サンプルデータ）。</p>
  {/if}
  {#if data.summary.play_mode_counts.all > 0}
    <div class="empty-note">
      {#if playMode === 'all' && excludeUnknown}
        分類済みの記録はまだありません（不明 {fmtInt(data.summary.play_mode_counts.unknown)}
        件を除外中）。「不明を除外」をOFFにするか、下から手動分類してください。
      {:else}
        {PLAY_MODE_OPTIONS.find((o) => o.key === playMode)?.label ?? ''}に分類された記録はまだありません。戦闘終了後に勝敗が自動記録されるタイミングでソロ/プラも判定されます。
      {/if}
    </div>
    {@render editSection()}
  {:else}
    <div class="empty-note">
      ランダム戦を読み込むと、味方・敵チームの平均勝率と勝敗がここに記録されていきます（デモマッチとランダム戦以外は記録されません）。勝敗が確定した記録からはマップ別勝率も集計されます。
    </div>
  {/if}
{:else}
  {@const s = data.summary}
  {#if data.demo}
    <p class="caption-note">デモ表示中です（サンプルデータ）。勝敗・区分の手動記録は保存されません。</p>
  {/if}
  {#if s.excluded_note}
    <p class="caption-note">{s.excluded_note}</p>
  {/if}
  {#if s.unresolvable_count > 0}
    <div class="empty-note warn-note">
      自動判定できなかったマッチが {s.unresolvable_count} 件あります（複数戦まとめて進んだため、どの戦闘の結果か特定できませんでした）。下の「勝敗を手動記録
      / 修正するマッチ」から手動で記録してください。
    </div>
  {/if}

  <div class="metric-grid summary-metrics">
    <div class="metric">
      <div class="metric-label">記録マッチ数</div>
      <div class="metric-value">{fmtInt(s.recorded)}</div>
    </div>
    <div class="metric">
      <div class="metric-label">味方平均が高い</div>
      <div class="metric-value">{fmtInt(s.ally_higher)} 戦</div>
      <div class="metric-sub">{fmtPct1(s.ally_higher_pct)}</div>
    </div>
    <div class="metric">
      <div class="metric-label">敵平均が高い</div>
      <div class="metric-value">{fmtInt(s.enemy_higher)} 戦</div>
      <div class="metric-sub">{fmtPct1(s.enemy_higher_pct)}</div>
    </div>
    <div class="metric">
      <div class="metric-label">平均差（味方-敵）</div>
      <div class="metric-value" style={diffColorStyle(s.avg_diff)}>
        {s.avg_diff == null ? '-' : `${s.avg_diff >= 0 ? '+' : ''}${s.avg_diff.toFixed(2)}%`}
      </div>
    </div>
    <div class="metric">
      {#if s.decided > 0}
        <div class="metric-label">勝敗記録済み実勝率</div>
        <div class="metric-value" style={wrColorStyle(s.decided_win_rate, colorSettings.current)}>
          {fmtPct1(s.decided_win_rate)}
        </div>
        <div class="metric-sub">{fmtInt(s.wins)}勝 {fmtInt(s.losses)}敗</div>
      {:else}
        <div class="metric-label">勝敗記録済み</div>
        <div class="metric-value">0 戦</div>
      {/if}
    </div>
  </div>

  {#if s.decided > 0}
    <p class="caption-note">
      有利マッチ時の実勝率: <strong>{s.advantage.label}</strong> ｜ 不利マッチ時の実勝率:
      <strong>{s.disadvantage.label}</strong>
    </p>
  {/if}

  <h3 class="section-title sub-section">戦闘力差と実勝率</h3>
  {#if !data.power_stats || data.power_stats.recorded === 0}
    <div class="empty-note">
      平均戦闘力の記録はこれから集まります（記録開始前のマッチには含まれていません）。
    </div>
  {:else}
    {@const ps = data.power_stats}
    <div class="metric-grid summary-metrics">
      <div class="metric">
        <div class="metric-label">戦闘力記録マッチ</div>
        <div class="metric-value">{fmtInt(ps.recorded)} 戦</div>
      </div>
      <div class="metric">
        <div class="metric-label">平均戦闘力差（味方-敵）</div>
        <div class="metric-value" style={diffColorStyle(ps.avg_diff)}>
          {ps.avg_diff == null ? '-' : `${ps.avg_diff >= 0 ? '+' : ''}${fmtInt(ps.avg_diff)}`}
        </div>
      </div>
      <div class="metric">
        <div class="metric-label">味方戦闘力が高い時の実勝率</div>
        <div class="metric-value" style={wrColorStyle(ps.advantage.win_rate, colorSettings.current)}>
          {fmtPct1(ps.advantage.win_rate)}
        </div>
        <div class="metric-sub">{fmtInt(ps.advantage.wins)}勝 {fmtInt(ps.advantage.losses)}敗</div>
      </div>
      <div class="metric">
        <div class="metric-label">敵戦闘力が高い時の実勝率</div>
        <div class="metric-value" style={wrColorStyle(ps.disadvantage.win_rate, colorSettings.current)}>
          {fmtPct1(ps.disadvantage.win_rate)}
        </div>
        <div class="metric-sub">{fmtInt(ps.disadvantage.wins)}勝 {fmtInt(ps.disadvantage.losses)}敗</div>
      </div>
    </div>
    <p class="caption-note">
      統計用の平均戦闘力は、表示設定によらず固定の初期重み（全体6:個艦4、勝率とPR半々）で計算して保存しています。
    </p>
  {/if}

  <div class="trend-grid">
    {#if data.power_stats && data.power_stats.recorded > 0}
    <div class="chart-box">
      <div class="chart-title">戦闘力差と勝敗の推移（●緑=勝 / ×赤=敗 / ○灰=未確定、金線=直近10戦平均）</div>
      <svg viewBox="0 0 {CH.w} {CH.h}" width="100%" role="img" aria-label="戦闘力差と勝敗の推移グラフ">
        {#each powerTicks as tick (tick)}
          <line
            x1={CH.left}
            y1={powerY(tick)}
            x2={CH.w - CH.right}
            y2={powerY(tick)}
            stroke="rgba(120,140,160,0.18)"
          />
          <text x={CH.left - 7} y={powerY(tick) + 4} text-anchor="end" class="axis-label">
            {tickLabel(tick)}
          </text>
        {/each}
        <line
          x1={CH.left}
          y1={powerY(0)}
          x2={CH.w - CH.right}
          y2={powerY(0)}
          stroke="#8a97a5"
          stroke-dasharray="4 3"
        />
        {#if powerLine}
          <polyline points={powerLine} fill="none" stroke="rgba(148,170,190,0.55)" stroke-width="1.5" />
        {/if}
        {#if powerRollingLine}
          <polyline points={powerRollingLine} fill="none" stroke="#c2a15c" stroke-width="2.5" />
        {/if}
        {#each matches as m, i (m.id)}
          {#if m.diff_power != null}
            {@const cx = matchX(i)}
            {@const cy = powerY(m.diff_power)}
            {#if m.result === 'loss'}
              <path
                d="M {cx - 4.5} {cy - 4.5} L {cx + 4.5} {cy + 4.5} M {cx + 4.5} {cy - 4.5} L {cx - 4.5} {cy + 4.5}"
                stroke={RESULT_COLORS.loss}
                stroke-width="2.2"
                fill="none"
              >
                <title>
                  {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均戦闘力 {fmtInt(m.ally_avg_power)} /
                  敵平均戦闘力 {fmtInt(m.enemy_avg_power)}、差 {m.diff_power >= 0 ? '+' : ''}{fmtInt(m.diff_power)}
                </title>
              </path>
            {:else if m.result === 'draw'}
              <path
                d="M {cx} {cy - 5.5} L {cx + 5.5} {cy} L {cx} {cy + 5.5} L {cx - 5.5} {cy} Z"
                fill={RESULT_COLORS.draw}
                stroke="#0b1219"
              >
                <title>
                  {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均戦闘力 {fmtInt(m.ally_avg_power)} /
                  敵平均戦闘力 {fmtInt(m.enemy_avg_power)}、差 {m.diff_power >= 0 ? '+' : ''}{fmtInt(m.diff_power)}
                </title>
              </path>
            {:else}
              <circle
                {cx}
                {cy}
                r="4.5"
                fill={m.result === 'win' ? RESULT_COLORS.win : 'none'}
                stroke={RESULT_COLORS[m.result] ?? RESULT_COLORS['']}
                stroke-width="1.6"
              >
                <title>
                  {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均戦闘力 {fmtInt(m.ally_avg_power)} /
                  敵平均戦闘力 {fmtInt(m.enemy_avg_power)}、差 {m.diff_power >= 0 ? '+' : ''}{fmtInt(m.diff_power)}
                </title>
              </circle>
            {/if}
            <circle {cx} {cy} r="15" fill="transparent">
              <title>
                {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均戦闘力 {fmtInt(m.ally_avg_power)} /
                敵平均戦闘力 {fmtInt(m.enemy_avg_power)}、差 {m.diff_power >= 0 ? '+' : ''}{fmtInt(m.diff_power)}
              </title>
            </circle>
          {/if}
        {/each}
        <text x={(CH.left + CH.w - CH.right) / 2} y={CH.h - 8} text-anchor="middle" class="axis-title">
          記録マッチ（古い順）
        </text>
        <text
          x="16"
          y={(CH.top + CH.h - CH.bottom) / 2}
          text-anchor="middle"
          class="axis-title"
          transform="rotate(-90 16 {(CH.top + CH.h - CH.bottom) / 2})"
        >
          戦闘力差（味方-敵）
        </text>
      </svg>
    </div>
    {/if}
  <div class="chart-box">
    <div class="chart-title">チーム平均勝率差と勝敗の推移（●緑=勝 / ×赤=敗 / ○灰=未確定）</div>
    <svg viewBox="0 0 {CH.w} {CH.h}" width="100%" role="img" aria-label="チーム平均勝率差と勝敗の推移グラフ">
      {#each diffTicks as tick (tick)}
        <line
          x1={CH.left}
          y1={diffY(tick)}
          x2={CH.w - CH.right}
          y2={diffY(tick)}
          stroke="rgba(120,150,175,0.15)"
        />
        <text x={CH.left - 7} y={diffY(tick) + 4} text-anchor="end" class="axis-label">
          {tickLabel(tick)}
        </text>
      {/each}
      <line
        x1={CH.left}
        y1={diffY(0)}
        x2={CH.w - CH.right}
        y2={diffY(0)}
        stroke="#8a97a5"
        stroke-dasharray="4 3"
      />
      {#if diffLine}
        <polyline points={diffLine} fill="none" stroke="rgba(148,170,190,0.55)" stroke-width="1.5" />
      {/if}
      {#if rollingLine}
        <polyline points={rollingLine} fill="none" stroke="#c2a15c" stroke-width="2.5" />
      {/if}
      {#each matches as m, i (m.id)}
        {#if m.diff_wr != null}
          {@const cx = matchX(i)}
          {@const cy = diffY(m.diff_wr)}
          {#if m.result === 'loss'}
            <path
              d="M {cx - 4.5} {cy - 4.5} L {cx + 4.5} {cy + 4.5} M {cx + 4.5} {cy - 4.5} L {cx - 4.5} {cy + 4.5}"
              stroke={RESULT_COLORS.loss}
              stroke-width="2.2"
              fill="none"
            >
              <title>
                {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均 {fmt1(m.ally_avg_wr)}% /
                敵平均 {fmt1(m.enemy_avg_wr)}%、差 {m.diff_wr >= 0 ? '+' : ''}{m.diff_wr.toFixed(2)}%
              </title>
            </path>
          {:else if m.result === 'draw'}
            <path
              d="M {cx} {cy - 5.5} L {cx + 5.5} {cy} L {cx} {cy + 5.5} L {cx - 5.5} {cy} Z"
              fill={RESULT_COLORS.draw}
              stroke="#0b1219"
            >
              <title>
                {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均 {fmt1(m.ally_avg_wr)}% /
                敵平均 {fmt1(m.enemy_avg_wr)}%、差 {m.diff_wr >= 0 ? '+' : ''}{m.diff_wr.toFixed(2)}%
              </title>
            </path>
          {:else}
            <circle
              {cx}
              {cy}
              r="4.5"
              fill={m.result === 'win' ? RESULT_COLORS.win : 'none'}
              stroke={RESULT_COLORS[m.result] ?? RESULT_COLORS['']}
              stroke-width="1.6"
            >
              <title>
                {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均 {fmt1(m.ally_avg_wr)}% /
                敵平均 {fmt1(m.enemy_avg_wr)}%、差 {m.diff_wr >= 0 ? '+' : ''}{m.diff_wr.toFixed(2)}%
              </title>
            </circle>
          {/if}
        {/if}
      {/each}
      {#each matches as m, i (m.id)}
        {#if m.diff_wr != null}
          <circle cx={matchX(i)} cy={diffY(m.diff_wr)} r="15" fill="transparent">
            <title>
              {m.match_datetime} / {m.map_name}（{m.result_label} / {m.play_mode_label}）: 味方平均 {fmt1(m.ally_avg_wr)}% /
              敵平均 {fmt1(m.enemy_avg_wr)}%、差 {m.diff_wr >= 0 ? '+' : ''}{m.diff_wr.toFixed(2)}%
            </title>
          </circle>
        {/if}
      {/each}
      <text x={(CH.left + CH.w - CH.right) / 2} y={CH.h - 8} text-anchor="middle" class="axis-title">
        記録マッチ（古い順）
      </text>
      <text
        x={14}
        y={(CH.top + CH.h - CH.bottom) / 2}
        text-anchor="middle"
        transform="rotate(-90 14 {(CH.top + CH.h - CH.bottom) / 2})"
        class="axis-title"
      >
        平均勝率差 (%)
      </text>
    </svg>
    {#if matches.length >= 5}
      <p class="caption-note">真鍮色の線は移動平均（直近{s.rolling_window}戦）です。</p>
    {/if}
  </div>

  </div>

  <h3 class="section-title sub-section">マップ別勝率（XVM記録・勝敗確定分）</h3>
  {#if s.decided === 0 || data.map_stats.length === 0}
    <div class="empty-note">
      勝敗が確定した記録がまだありません。戦闘後に個人戦績を再取得するか、下の手動記録で勝敗を付けると、マップごとの勝率がここに集計されます。（リプレイのヘッダーには勝敗が含まれないため、対象はXVM記録のみです）
    </div>
  {:else}
    <label class="slider-field">
      グラフに表示する最低戦闘数（マップ別）
      <input type="range" min="1" max="20" step="1" bind:value={minMapBattles} />
      <span class="slider-value">{minMapBattles} 戦</span>
    </label>
    <div class="two-col map-grid">
      <div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th class="left">マップ</th>
                <th>戦闘数</th>
                <th>勝利</th>
                <th>敗北</th>
                <th>引分</th>
                <th>勝率 (%)</th>
              </tr>
            </thead>
            <tbody>
              {#each data.map_stats as m (m.map_name)}
                <tr>
                  <td class="left">{m.map_name}</td>
                  <td>{fmtInt(m.battles)}</td>
                  <td>{fmtInt(m.wins)}</td>
                  <td>{fmtInt(m.losses)}</td>
                  <td>{fmtInt(m.draws)}</td>
                  <td style={wrColorStyle(m.win_rate, colorSettings.current)}>{fmt1(m.win_rate)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <p class="caption-note">勝率は引分を除いて計算しています。戦闘数が少ないマップは参考程度に見てください。</p>
      </div>
      <div>
        {#if mapChartRows.length === 0}
          <div class="empty-note">
            {minMapBattles} 戦以上記録されたマップがまだありません。スライダーを下げてみてください。
          </div>
        {:else}
          <div class="chart-box">
            <div class="chart-title">マップ別勝率（{minMapBattles}戦以上）</div>
            <svg
              viewBox="0 0 {MAP_CH.w} {MAP_CH.top + mapChartRows.length * MAP_CH.rowH + 26}"
              width="100%"
              role="img"
              aria-label="マップ別勝率グラフ"
            >
              {#each [0, 25, 50, 75, 100] as tick (tick)}
                <line
                  x1={mapX(tick)}
                  y1={MAP_CH.top}
                  x2={mapX(tick)}
                  y2={MAP_CH.top + mapChartRows.length * MAP_CH.rowH}
                  stroke={tick === 50 ? '#8a97a5' : 'rgba(120,150,175,0.15)'}
                  stroke-dasharray={tick === 50 ? '4 3' : undefined}
                />
                <text
                  x={mapX(tick)}
                  y={MAP_CH.top + mapChartRows.length * MAP_CH.rowH + 18}
                  text-anchor="middle"
                  class="axis-label"
                >
                  {tick}
                </text>
              {/each}
              {#each mapChartRows as m, i (m.map_name)}
                {@const y = MAP_CH.top + i * MAP_CH.rowH}
                <text x={MAP_CH.labelW - 8} y={y + MAP_CH.rowH / 2 + 4} text-anchor="end" class="bar-name">
                  {m.map_name}
                </text>
                <rect
                  x={mapX(0)}
                  y={y + 4}
                  width={Math.max(1, mapX(m.win_rate ?? 0) - mapX(0))}
                  height={MAP_CH.rowH - 9}
                  fill={wrBandColor(m.win_rate, colorSettings.current)}
                  rx="2"
                >
                  <title>{m.map_name}: 勝率 {fmtPct1(m.win_rate)}（{fmtInt(m.wins)}勝{fmtInt(m.losses)}敗{fmtInt(m.draws)}分 / {fmtInt(m.battles)}戦）</title>
                </rect>
                <text x={mapX(m.win_rate ?? 0) + 5} y={y + MAP_CH.rowH / 2 + 4} class="bar-value">
                  {fmt1(m.win_rate)}%
                </text>
              {/each}
            </svg>
          </div>
        {/if}
      </div>
    </div>
  {/if}

  <h3 class="section-title sub-section">連勝・連敗と時間帯・曜日別勝率（XVM記録）</h3>
  {#if data.streaks.decided === 0}
    <div class="empty-note">
      勝敗が確定した記録がまだありません。勝敗が付くと連勝・連敗と時間帯・曜日別勝率が集計されます。
    </div>
  {:else}
    <div class="metric-grid streak-metrics">
      <div class="metric">
        <div class="metric-label">現在</div>
        <div
          class="metric-value"
          style={data.streaks.current_type === 'win'
            ? 'color:#5da88f;'
            : data.streaks.current_type === 'loss'
              ? 'color:#c05f3c;'
              : ''}
        >
          {data.streaks.current_label || '-'}
        </div>
      </div>
      <div class="metric">
        <div class="metric-label">最長連勝</div>
        <div class="metric-value">{fmtInt(data.streaks.longest_win)} 連勝</div>
      </div>
      <div class="metric">
        <div class="metric-label">最長連敗</div>
        <div class="metric-value">{fmtInt(data.streaks.longest_loss)} 連敗</div>
      </div>
      <div class="metric">
        <div class="metric-label">勝敗確定マッチ</div>
        <div class="metric-value">{fmtInt(data.streaks.decided)} 戦</div>
      </div>
    </div>
    <p class="caption-note">未確定の記録は除外しています。引分で連勝・連敗は途切れます。</p>

    <div class="chart-box heatmap-box">
      <div class="chart-title">曜日×時間帯ヒートマップ（勝率 / 戦闘数）</div>
      <div class="table-wrap">
        <table class="data-table heatmap-table">
          <thead>
            <tr>
              <th class="left">曜日＼時間帯</th>
              {#each data.weekday_hour?.[0]?.cells ?? [] as c (c.label)}
                <th class="center">{c.hour_from}時〜</th>
              {/each}
              <th class="center margin-head">曜日別勝率</th>
            </tr>
          </thead>
          <tbody>
            {#each data.weekday_hour ?? [] as row, ri (row.label)}
              {@const wd = data.weekday?.[ri]}
              <tr>
                <td class="left">{row.label}</td>
                {#each row.cells as c (c.label)}
                  <td
                    class="center heat-cell"
                    style={heatStyle(c.win_rate, c.battles)}
                    title={c.battles > 0
                      ? `${row.label} ${c.label}: 勝率 ${fmtPct1(c.win_rate)}（${fmtInt(c.wins)}勝${fmtInt(c.losses)}敗${fmtInt(c.draws)}分 / ${fmtInt(c.battles)}戦）`
                      : `${row.label} ${c.label}: 記録なし`}
                  >
                    {#if c.battles > 0}
                      <div class="heat-wr">{fmt1(c.win_rate)}%</div>
                      <div class="heat-battles">{fmtInt(c.battles)}戦</div>
                    {:else}
                      <div class="heat-empty">-</div>
                    {/if}
                  </td>
                {/each}
                <td class="center heat-cell margin-cell" title={wd ? `${row.label}全体: ${fmtInt(wd.wins)}勝${fmtInt(wd.losses)}敗${fmtInt(wd.draws)}分 / ${fmtInt(wd.battles)}戦` : ''}>
                  {#if wd && wd.battles > 0}
                    <div class="heat-wr" style={wrColorStyle(wd.win_rate, colorSettings.current)}>{fmt1(wd.win_rate)}%</div>
                    <div class="heat-battles">{fmtInt(wd.battles)}戦</div>
                  {:else}
                    <div class="heat-empty">-</div>
                  {/if}
                </td>
              </tr>
            {/each}
            <tr class="margin-row">
              <td class="left">時間帯別勝率</td>
              {#each data.hourly as h (h.label)}
                <td class="center heat-cell margin-cell" title={`${h.label}全体: ${fmtInt(h.wins)}勝${fmtInt(h.losses)}敗${fmtInt(h.draws)}分 / ${fmtInt(h.battles)}戦`}>
                  {#if h.battles > 0}
                    <div class="heat-wr" style={wrColorStyle(h.win_rate, colorSettings.current)}>{fmt1(h.win_rate)}%</div>
                    <div class="heat-battles">{fmtInt(h.battles)}戦</div>
                  {:else}
                    <div class="heat-empty">-</div>
                  {/if}
                </td>
              {/each}
              <td class="center margin-cell"></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="caption-note">
        色は WoWS Numbers の勝率評価帯（47%未満が赤、49〜52%が黄、52%以上が緑系、56%以上が青、60%以上が紫）。戦闘数が少ないマスは薄く表示します。曜日・時刻は記録時のPCローカル時刻基準です。
      </p>
    </div>
  {/if}

  <h3 class="section-title sub-section">直近の記録（最新20件）</h3>
  <div class="table-wrap">
    <table class="data-table">
      <thead>
        <tr>
          <th class="left">戦闘日時</th>
          <th class="left">記録日時</th>
          <th class="left">マップ</th>
          <th class="center">区分</th>
          <th class="center">勝敗</th>
          <th>味方平均勝率 (%)</th>
          <th>敵平均勝率 (%)</th>
          <th>差 (%)</th>
          <th>戦闘力差</th>
        </tr>
      </thead>
      <tbody>
        {#each data.recent as m (m.id)}
          <tr>
            <td class="left">{m.match_datetime}</td>
            <td class="left">{m.captured_at}</td>
            <td class="left">{m.map_name}</td>
            <td
              class="center"
              style={m.play_mode ? '' : 'color:var(--ink-dim);'}
            >
              {m.play_mode_label}
            </td>
            <td
              class="center"
              style={m.result ? `color:${RESULT_COLORS[m.result]};font-weight:600;` : 'color:var(--ink-dim);'}
            >
              {m.result_label}
            </td>
            <td>{fmt1(m.ally_avg_wr)}</td>
            <td>{fmt1(m.enemy_avg_wr)}</td>
            <td style={diffColorStyle(m.diff_wr)}>
              {m.diff_wr == null ? '-' : m.diff_wr.toFixed(2)}
            </td>
            <td style={diffColorStyle(m.diff_power)}>
              {m.diff_power == null ? '-' : `${m.diff_power >= 0 ? '+' : ''}${fmtInt(m.diff_power)}`}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>

  {@render editSection()}
{/if}

{@render playerRSection()}

<style>
  .records-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
  }

  .records-tools {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .sub-section {
    margin-top: 18px;
  }

  .warn-note {
    border-left-color: #c2a15c;
  }

  .summary-metrics {
    grid-template-columns: repeat(5, 1fr);
  }

  .streak-metrics {
    grid-template-columns: repeat(4, 1fr);
  }

  @media (max-width: 1200px) {
    .summary-metrics {
      grid-template-columns: repeat(3, 1fr);
    }
    .streak-metrics {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  .map-grid {
    grid-template-columns: 1.15fr 1fr;
  }

  .heatmap-box {
    margin-top: 18px;
    max-width: none;
  }

  .heatmap-table .margin-head,
  .heatmap-table .margin-cell {
    border-left: 2px solid var(--steel-line);
    background: rgba(120, 150, 175, 0.07);
  }

  .heatmap-table .margin-row td {
    border-top: 2px solid var(--steel-line);
    background: rgba(120, 150, 175, 0.07);
  }


  .heatmap-table .heat-cell {
    min-width: 64px;
    padding: 6px 4px;
  }

  .heat-wr {
    font-weight: 600;
    font-size: 13px;
  }

  .heat-battles {
    font-size: 11px;
    color: var(--ink-dim);
  }

  .heat-empty {
    color: var(--ink-dim);
  }

  @media (max-width: 1100px) {
    .map-grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }

  .edit-row {
    display: flex;
    align-items: flex-end;
    gap: 10px;
    flex-wrap: wrap;
  }

  .edit-select {
    flex: 1;
    min-width: 320px;
    color: var(--ink-dim);
    font-size: 12.5px;
  }

  .edit-select select {
    display: block;
    width: 100%;
    margin-top: 4px;
    font-size: 14px;
    color: var(--ink);
  }

  .unknown-only {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding-bottom: 6px;
    color: var(--ink-dim);
    font-size: 12.5px;
    white-space: nowrap;
    cursor: pointer;
  }

  .edit-buttons {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    margin-top: 10px;
  }

  .edit-kind {
    color: var(--ink-dim);
    font-size: 12.5px;
    min-width: 2.5em;
  }

  .edit-hint {
    margin: 0;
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

  .bar-name {
    fill: var(--ink);
    font-size: 12px;
  }

  .bar-value {
    fill: var(--ink-dim);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }

  .player-r-details {
    margin-top: 22px;
    border: 1px solid var(--steel-line);
    border-radius: 8px;
    padding: 12px 16px;
  }

  .player-r-details summary {
    cursor: pointer;
    font-weight: 600;
    color: var(--ink);
  }

  .player-r-metrics {
    grid-template-columns: repeat(5, 1fr);
    margin: 12px 0;
  }

  .player-r-grid {
    align-items: start;
  }

  .player-r-diff-title {
    margin-top: 16px;
  }

  .r-histogram {
    display: flex;
    align-items: flex-end;
    gap: 2px;
    min-height: 150px;
    padding-top: 6px;
  }

  .r-hist-col {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-end;
    min-width: 0;
  }

  .r-hist-count {
    font-size: 10.5px;
    color: var(--ink-dim);
    font-variant-numeric: tabular-nums;
    min-height: 14px;
  }

  .r-hist-bar {
    width: 100%;
    max-width: 26px;
    background: linear-gradient(180deg, #c2a15c, #8a6d35);
    border-radius: 2px 2px 0 0;
  }

  .r-hist-label {
    font-size: 9.5px;
    color: var(--ink-dim);
    font-variant-numeric: tabular-nums;
    margin-top: 3px;
    writing-mode: vertical-rl;
  }

  @media (max-width: 1200px) {
    .player-r-metrics {
      grid-template-columns: repeat(2, 1fr);
    }
  }
</style>
