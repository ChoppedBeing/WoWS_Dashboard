<script lang="ts">
  import {
    diffColorStyle,
    fmt1,
    fmtInt,
    fmtPct1,
    fmtSigned1,
    fmtSignedInt,
    getColorThresholdContext,
    prColorStyle,
    wrColorStyle,
  } from '../lib/format';
  import { searchPlayers } from '../lib/api';
  import type {
    PerfTableRow,
    PlayerData,
    PlayerPage,
    SearchResult,
    TierGroup,
  } from '../lib/types';
  import { buildTierPerformanceRows } from '../lib/tierGroups';
  import PerfTable from './PerfTable.svelte';
  import CorrelationPage from './player/CorrelationPage.svelte';
  import HistoryPage from './player/HistoryPage.svelte';
  import PlaystylePage from './player/PlaystylePage.svelte';
  import ReplayPage from './player/ReplayPage.svelte';
  import ShipsPage from './player/ShipsPage.svelte';

  interface Props {
    data: PlayerData | null;
    loading: boolean;
    error: string;
    nickname: string;
    /** 各ページAPIに渡す名前（デモ時はデモ用名前を含む） */
    fetchNickname: string;
    region: string;
    mode: string;
    page: PlayerPage;
    demoMode: boolean;
    /** 「再取得」押下で増える。各ページはこれを見て refresh=1 で取り直す */
    refreshNonce: number;
    onModeChange: (mode: string) => void;
    onPageChange: (page: PlayerPage) => void;
    onReload: () => void;
    onPlayerSelect: (nickname: string) => void;
    favorites: string[];
    onFavoritesChange: (favorites: string[]) => void;
    tierGroups: TierGroup[];
    onCustomizeTierGroups: () => void;
  }
  let {
    data,
    loading,
    error,
    nickname,
    fetchNickname,
    region,
    mode,
    page,
    demoMode,
    refreshNonce,
    onModeChange,
    onPageChange,
    onReload,
    onPlayerSelect,
    favorites,
    onFavoritesChange,
    tierGroups,
    onCustomizeTierGroups,
  }: Props = $props();
  const colorSettings = getColorThresholdContext();

  const modes: { key: string; label: string }[] = [
    { key: 'pvp', label: '総合 (ランダム戦)' },
    { key: 'pvp_solo', label: 'ソロ' },
    { key: 'pvp_div', label: '分艦隊 (2〜3人合計)' },
    { key: 'pvp_div2', label: '2人分艦隊' },
    { key: 'pvp_div3', label: '3人分艦隊' },
  ];

  const pages: { key: PlayerPage; label: string }[] = [
    { key: 'overview', label: '総合' },
    { key: 'style', label: 'プレイスタイル' },
    { key: 'correlation', label: '相関図' },
    { key: 'ships', label: '艦艇別' },
    { key: 'history', label: '履歴' },
    { key: 'replay', label: 'リプレイ' },
  ];

  let headingName = $derived(data?.nickname || nickname || 'プレイヤー');
  let headingRegion = $derived(data?.region || region);
  let modeLabel = $derived(modes.find((m) => m.key === mode)?.label ?? mode);


  // プレイヤー検索（個人戦績の見出し行に常時表示）
  let query = $state('');
  let searching = $state(false);
  let searchError = $state('');
  let results = $state<SearchResult[] | null>(null);
  let searchOpen = $state(false);
  let searchRoot: HTMLDivElement | undefined = $state();

  async function doSearch() {
    const q = query.trim();
    if (!q || searching) return;
    searching = true;
    searchError = '';
    results = null;
    searchOpen = true;
    try {
      results = await searchPlayers(q);
    } catch (err) {
      searchError = err instanceof Error ? err.message : '検索に失敗しました';
    } finally {
      searching = false;
    }
  }

  // お気に入り（見出し横の☆で登録/解除、検索ドロップダウンに一覧）
  let currentName = $derived(data?.nickname || nickname || '');
  let isFavorite = $derived(
    currentName !== '' &&
      favorites.some((f) => f.toLowerCase() === currentName.toLowerCase()),
  );

  function toggleFavorite() {
    if (!currentName) return;
    if (isFavorite) {
      onFavoritesChange(
        favorites.filter((f) => f.toLowerCase() !== currentName.toLowerCase()),
      );
    } else {
      onFavoritesChange([...favorites, currentName]);
    }
  }

  function removeFavorite(name: string) {
    onFavoritesChange(favorites.filter((f) => f !== name));
  }

  function selectPlayer(nickname: string) {
    searchOpen = false;
    results = null;
    onPlayerSelect(nickname);
  }

  function onWindowClick(e: MouseEvent) {
    if (searchOpen && searchRoot && !searchRoot.contains(e.target as Node)) {
      searchOpen = false;
    }
  }

  let tierRows = $derived<PerfTableRow[]>(
    buildTierPerformanceRows(data?.tiers ?? [], tierGroups),
  );
</script>

<svelte:window onclick={onWindowClick} onkeydown={(e) => e.key === 'Escape' && (searchOpen = false)} />

<section class="panel">
  <div class="panel-head">
    <h2>{headingName} の個人戦績 ({headingRegion})</h2>
    {#if currentName && !demoMode}
      <button
        class="fav-star"
        class:active={isFavorite}
        onclick={toggleFavorite}
        title={isFavorite ? 'お気に入りから外す' : 'お気に入りに登録'}
        aria-label={isFavorite ? 'お気に入りから外す' : 'お気に入りに登録'}
      >
        {isFavorite ? '★' : '☆'}
      </button>
    {/if}
    {#if data?.demo}
      <span class="demo-badge">デモ表示</span>
    {/if}
    <span class="head-spacer"></span>
    <div class="player-search" bind:this={searchRoot}>
      <label class="search-label" for="player-search-input">プレイヤー検索</label>
      <input
        id="player-search-input"
        bind:value={query}
        placeholder="プレイヤー名"
        autocomplete="off"
        onfocus={() => {
          if (results != null || searchError || favorites.length > 0) searchOpen = true;
        }}
        onkeydown={(e) => {
          if (e.key === 'Enter') doSearch();
        }}
      />
      <button class="btn btn-primary" onclick={doSearch} disabled={searching || !query.trim()}>
        {searching ? '検索中…' : '検索'}
      </button>
      {#if searchOpen && (searchError || results != null || query.trim() || favorites.length > 0)}
        <div class="search-dropdown">
          {#if !query.trim() && results == null && !searchError && favorites.length > 0}
            <p class="fav-heading">お気に入り</p>
            <ul class="result-list">
              {#each favorites as fav (fav)}
                <li class="fav-item">
                  <button class="result-item fav-name" onclick={() => selectPlayer(fav)}>
                    <span><span class="fav-mark">★</span> {fav}</span>
                  </button>
                  <button
                    class="fav-remove"
                    onclick={() => removeFavorite(fav)}
                    title="お気に入りから外す"
                    aria-label="{fav} をお気に入りから外す"
                  >
                    ×
                  </button>
                </li>
              {/each}
            </ul>
          {:else if searchError}
            <p class="error-text">{searchError}</p>
          {:else if results != null}
            {#if results.length === 0}
              <p class="muted">該当するプレイヤーが見つかりませんでした。</p>
            {:else}
              <ul class="result-list">
                {#each results as r (r.account_id)}
                  <li>
                    <button class="result-item" onclick={() => selectPlayer(r.nickname)}>
                      <span>{r.nickname}</span>
                      <span class="muted">ID {r.account_id}</span>
                    </button>
                  </li>
                {/each}
              </ul>
            {/if}
          {/if}
          {#if query.trim()}
            <button class="direct-link" onclick={() => selectPlayer(query.trim())}>
              「{query.trim()}」で直接取得
            </button>
          {/if}
        </div>
      {/if}
    </div>
    <label class="mode-select">
      表示モード
      <select value={mode} onchange={(e) => onModeChange(e.currentTarget.value)}>
        {#each modes as m (m.key)}
          <option value={m.key}>{m.label}</option>
        {/each}
      </select>
    </label>
    <button class="btn" onclick={onReload} disabled={loading || (!nickname && !demoMode)}>
      {loading ? '取得中…' : '再取得'}
    </button>
  </div>

  <div class="page-menu">
    <div class="seg" role="tablist" aria-label="個人戦績ページ">
      {#each pages as p (p.key)}
        <button class:active={page === p.key} onclick={() => onPageChange(p.key)}>{p.label}</button>
      {/each}
    </div>
  </div>

  <div class="panel-body">
    <!-- デモ切替・リージョン変更時は各ページを作り直して再取得させる -->
    {#key `${demoMode}|${region}`}
    {#if page === 'replay'}
      <ReplayPage {refreshNonce} />
    {:else if page !== 'overview' && !fetchNickname}
      <div class="notice">
        まだ個人戦績を取得していません。右上の「プレイヤー検索」からプレイヤー名を検索して選択するか、XVM表のプレイヤー名をクリックしてください。
      </div>
    {:else if page === 'style'}
      <PlaystylePage nickname={fetchNickname} {mode} {modeLabel} {refreshNonce} />
    {:else if page === 'correlation'}
      <CorrelationPage nickname={fetchNickname} {mode} {modeLabel} {refreshNonce} />
    {:else if page === 'ships'}
      <ShipsPage nickname={fetchNickname} {mode} {modeLabel} {refreshNonce} />
    {:else if page === 'history'}
      <HistoryPage nickname={fetchNickname} {mode} {modeLabel} {refreshNonce} />
    {:else if error}
      <div class="notice notice-error">{error}</div>
    {:else if loading && !data}
      <div class="notice">個人戦績を取得しています…</div>
    {:else if !data}
      <div class="notice">
        まだ個人戦績を取得していません。右上の「プレイヤー検索」からプレイヤー名を検索して選択するか、XVM表のプレイヤー名をクリックしてください。
      </div>
    {:else}
      {#if data.demo}
        <p class="demo-note">デモ個人戦績を表示しています（サンプルデータ）。</p>
      {/if}

      <div class="kpi-grid">
        <div class="kpi">
          <div class="kpi-label">戦闘数</div>
          <div class="kpi-value">{fmtInt(data.kpi.battles)}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">勝率</div>
          <div class="kpi-value" style={wrColorStyle(data.kpi.win_rate, colorSettings.current)}>
            {fmtPct1(data.kpi.win_rate)}
          </div>
        </div>
        <div class="kpi">
          <div class="kpi-label">総合PR</div>
          <div class="kpi-value pr-value" style={prColorStyle(data.kpi.pr, colorSettings.current)}>
            {fmtInt(data.kpi.pr)}
          </div>
          {#if data.kpi.pr_rank}
            <div class="kpi-sub">{data.kpi.pr_rank}</div>
          {/if}
        </div>
        <div class="kpi">
          <div class="kpi-label">平均Tier</div>
          <div class="kpi-value">{fmt1(data.kpi.avg_tier)}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">勝率乖離 (プラ−ソロ)</div>
          <div class="kpi-value" style={diffColorStyle(data.kpi.wr_divergence)}>
            {fmtSigned1(data.kpi.wr_divergence, '%')}
          </div>
          <div class="kpi-sub">
            ソロ {fmtPct1(data.kpi.wr_solo)} → プラ {fmtPct1(data.kpi.wr_div)}
          </div>
        </div>
        <div class="kpi">
          <div class="kpi-label">PR乖離 (プラ−ソロ)</div>
          <div class="kpi-value" style={diffColorStyle(data.kpi.pr_divergence)}>
            {fmtSignedInt(data.kpi.pr_divergence)}
          </div>
          <div class="kpi-sub">
            ソロ {fmtInt(data.kpi.pr_solo)} → プラ {fmtInt(data.kpi.pr_div)}
          </div>
        </div>
      </div>

      <div class="perf-grid">
        <div class="perf-col">
          <PerfTable title="艦種別パフォーマンス" rows={data.ship_types ?? []} />
          <PerfTable title="ソロ vs 分艦隊" rows={data.solo_div ?? []} />
        </div>
        <div class="perf-col">
          <PerfTable
            title="Tier別パフォーマンス"
            rows={tierRows}
            showShare
            showExtra={false}
            actionLabel="グループ設定"
            onAction={onCustomizeTierGroups}
          />
        </div>
      </div>
    {/if}
    {/key}
  </div>
</section>

<style>
  .panel {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  .fav-star {
    font-size: 17px;
    line-height: 1;
    padding: 2px 4px;
    color: var(--ink-dim);
  }

  .fav-star:hover {
    color: var(--brass);
  }

  .fav-star.active {
    color: var(--brass);
  }

  .fav-heading {
    margin: 0 0 4px;
    color: var(--ink-dim);
    font-size: 12px;
    letter-spacing: 0.08em;
  }

  .fav-item {
    display: flex;
    align-items: center;
  }

  .fav-name {
    flex: 1;
  }

  .fav-mark {
    color: var(--brass);
  }

  .fav-remove {
    padding: 4px 8px;
    color: var(--ink-dim);
    font-size: 15px;
    line-height: 1;
  }

  .fav-remove:hover {
    color: #e08a7a;
  }

  .demo-badge {
    border: 1px solid var(--brass);
    color: var(--brass);
    border-radius: 3px;
    padding: 1px 8px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.1em;
  }

  .head-spacer {
    flex: 1;
    min-width: 8px;
  }

  .player-search {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    flex: none;
  }

  .search-label {
    color: var(--ink-dim);
    white-space: nowrap;
  }

  .player-search input {
    width: 180px;
  }

  .search-dropdown {
    position: absolute;
    top: calc(100% + 6px);
    right: 0;
    width: 320px;
    max-width: calc(100vw - 24px);
    background: var(--plate-2);
    border: 1px solid var(--steel-line);
    border-top: 2px solid var(--brass);
    border-radius: 6px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55);
    padding: 10px 12px;
    z-index: 40;
  }

  .result-list {
    list-style: none;
    margin: 0;
    padding: 0;
    max-height: 280px;
    overflow-y: auto;
  }

  .result-item {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    width: 100%;
    text-align: left;
    padding: 7px 9px;
    border-radius: 4px;
  }

  .result-item:hover {
    background: var(--plate);
    color: var(--brass);
  }

  .direct-link {
    margin-top: 8px;
    padding: 0;
    color: var(--ink-dim);
    text-decoration: underline;
  }

  .direct-link:hover {
    color: var(--brass);
  }

  .error-text {
    color: #e08a7a;
    margin: 0;
    line-height: 1.6;
  }

  .mode-select {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    color: var(--ink-dim);
    white-space: nowrap;
  }

  .page-menu {
    padding: 2px 14px 0;
  }

  .panel-body {
    flex: none;
    overflow: visible;
    padding: 10px 14px 14px;
  }

  .demo-note {
    margin: 0 0 8px;
    color: var(--brass);
    font-size: 12.5px;
  }

  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 10px;
    margin-bottom: 12px;
  }

  @media (max-width: 1200px) {
    .kpi-grid {
      grid-template-columns: repeat(3, 1fr);
    }
  }

  @media (max-width: 640px) {
    .kpi-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  .kpi {
    border: 1px solid var(--steel-line);
    border-top: 2px solid var(--brass);
    border-radius: 5px;
    background: var(--plate);
    padding: 9px 12px;
    min-width: 0;
  }

  .kpi-label {
    color: var(--ink-dim);
    font-size: 12px;
    letter-spacing: 0.05em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .kpi-value {
    font-size: 24px;
    font-weight: 700;
    line-height: 1.35;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .pr-value {
    display: inline-block;
    border-radius: 4px;
    padding: 0 10px;
    margin-top: 2px;
  }

  .kpi-sub {
    color: var(--ink-dim);
    font-size: 12.5px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  /* 左: 艦種別→ソロvs分艦隊の縦積み / 右: Tier別。カードは内容幅に寄せ、全体を中央に置く */
  .perf-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
    justify-content: stretch;
    gap: 12px;
    align-items: start;
  }

  .perf-col {
    display: flex;
    flex-direction: column;
    gap: 12px;
    min-width: 0;
  }

  @media (max-width: 1180px) {
    .perf-grid {
      grid-template-columns: minmax(0, 1fr);
      justify-content: stretch;
    }

    .perf-col {
      align-items: center;
    }
  }

  @container dashboard-pane (max-width: 1200px) {
    .kpi-grid {
      grid-template-columns: repeat(3, 1fr);
    }

    .perf-grid {
      grid-template-columns: minmax(0, 1fr);
    }

    .perf-col {
      align-items: center;
    }
  }

  @container dashboard-pane (max-width: 640px) {
    .kpi-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }
</style>
