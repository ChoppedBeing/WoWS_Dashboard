<script lang="ts">
  import { onMount } from 'svelte';
  import PlayerPanel from './components/PlayerPanel.svelte';
  import Toolbar from './components/Toolbar.svelte';
  import XvmPanel from './components/XvmPanel.svelte';
  import {
    getHealth,
    getPlayer,
    getSettings,
    getXvm,
    putSettings,
    shutdownServer,
  } from './lib/api';
  import { defaultColumnVisibility, type ColumnVisibility } from './lib/columns';
  import { DEFAULT_COMBAT_POWER, normalizeCombatPower } from './lib/combatPower';
  import type { LayoutMode, PlayerData, PlayerPage, Settings, XvmData } from './lib/types';

  const STORAGE_KEY = 'wows-dashboard-v2-ui';

  interface PersistedUi {
    layout?: LayoutMode;
    ratio?: number;
    autoRefresh?: boolean;
    xvmTab?: 'match' | 'records';
    playerPage?: PlayerPage;
    playerMode?: string;
    visibility?: ColumnVisibility;
  }

  function loadPersisted(): PersistedUi {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? (JSON.parse(raw) as PersistedUi) : {};
    } catch {
      return {};
    }
  }

  const persisted = loadPersisted();

  const defaultSettings: Settings = {
    application_id: '',
    region: 'ASIA',
    replays_dir: '',
    demo_mode: false,
    xvm_font_size: 13,
    xvm_height_ratio: 0.55,
    last_nickname: '',
    auto_save_snapshot_on_fetch: false,
    wows_toolkit_path: '',
    xvm_exclude_unknown: false,
    favorite_players: [],
    combat_power: { ...DEFAULT_COMBAT_POWER },
  };

  let settings = $state<Settings>({ ...defaultSettings });
  let layout = $state<LayoutMode>(persisted.layout ?? 'split');
  // XVM部の高さ比率(%)。localStorage優先、なければ settings.xvm_height_ratio を初期値に使う
  let ratio = $state<number>(persisted.ratio ?? 55);
  let ratioFromLocal = persisted.ratio != null;
  let autoRefresh = $state(persisted.autoRefresh ?? true);
  let xvmTab = $state<'match' | 'records'>(persisted.xvmTab ?? 'match');
  let playerPage = $state<PlayerPage>(persisted.playerPage ?? 'overview');
  let playerMode = $state(persisted.playerMode ?? 'pvp');
  let visibility = $state<ColumnVisibility>({
    ...defaultColumnVisibility(),
    ...(persisted.visibility ?? {}),
  });
  let fontSize = $state(13);

  let xvmData = $state<XvmData | null>(null);
  let xvmLoading = $state(false);
  let xvmError = $state('');

  let playerData = $state<PlayerData | null>(null);
  let playerLoading = $state(false);
  let playerError = $state('');
  let currentNickname = $state('');

  let shutdownDone = $state(false);
  let splitContainer: HTMLElement | undefined = $state();
  // 画面隅のバージョン表示（/api/health）
  let versionLabel = $state('');
  // 「再取得」押下の通知。各ページはこれを見て refresh=1 で取り直す
  let playerRefreshNonce = $state(0);

  // UI状態をlocalStorageへ保存（再起動後も維持）
  $effect(() => {
    const ui: PersistedUi = {
      layout,
      ratio,
      autoRefresh,
      xvmTab,
      playerPage,
      playerMode,
      visibility,
    };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(ui));
    } catch {
      /* 保存できなくても動作は継続 */
    }
  });

  // 自動更新: ONの間 3秒ポーリング（個人戦績のみ表示中は止める）
  $effect(() => {
    if (!autoRefresh || layout === 'player' || shutdownDone) return;
    const timer = setInterval(() => {
      void fetchXvm(false, true);
    }, 3000);
    return () => clearInterval(timer);
  });

  let xvmFetching = false;
  async function fetchXvm(refresh: boolean, silent = false) {
    if (xvmFetching) return;
    xvmFetching = true;
    // 自動更新（silent）では読込中表示を出さない。ボタンがちらつくのを防ぐ
    const showLoading = !silent || !xvmData;
    if (showLoading) xvmLoading = true;
    try {
      xvmData = await getXvm(refresh);
      xvmError = '';
    } catch (err) {
      // ポーリング中の一時的な失敗で表示中のマッチを消さない
      if (!xvmData) {
        xvmError = err instanceof Error ? err.message : 'XVMデータの取得に失敗しました';
      }
    } finally {
      xvmFetching = false;
      if (showLoading) xvmLoading = false;
    }
  }

  /** デモモードで名前未指定のときはデモ用プレイヤー名を使う（空だとAPIが400を返す） */
  function effectiveNickname(): string {
    return currentNickname || (settings.demo_mode ? 'Admiral_Demo' : '');
  }

  let playerRequestSeq = 0;
  async function fetchPlayer(nickname: string, refresh: boolean) {
    const seq = ++playerRequestSeq;
    playerLoading = true;
    playerError = '';
    try {
      const data = await getPlayer(nickname, playerMode, refresh);
      if (seq !== playerRequestSeq) return;
      playerData = data;
      if (data.nickname) currentNickname = data.nickname;
    } catch (err) {
      if (seq !== playerRequestSeq) return;
      playerError = err instanceof Error ? err.message : '個人戦績の取得に失敗しました';
    } finally {
      if (seq === playerRequestSeq) playerLoading = false;
    }
  }

  function selectPlayer(nickname: string) {
    currentNickname = nickname;
    playerPage = 'overview';
    if (layout === 'xvm') layout = 'split';
    void fetchPlayer(nickname, false);
  }

  function changePlayerMode(mode: string) {
    playerMode = mode;
    if (currentNickname || settings.demo_mode) {
      void fetchPlayer(effectiveNickname(), false);
    }
  }

  /** お気に入りの保存。再取得は走らせず、設定だけ更新する */
  async function saveFavorites(favorites: string[]) {
    settings = { ...settings, favorite_players: favorites };
    try {
      const updated = await putSettings({ favorite_players: favorites });
      settings = { ...defaultSettings, ...updated, combat_power: normalizeCombatPower(updated.combat_power) };
    } catch {
      /* 保存できなくても画面上の表示は維持する */
    }
  }

  async function saveSettings(partial: Partial<Settings>) {
    const prev = settings;
    const updated = await putSettings(partial);
    settings = { ...defaultSettings, ...updated, combat_power: normalizeCombatPower(updated.combat_power) };
    // デモ切替・リージョン変更時は表示を追随させる
    void fetchXvm(true);
    if (
      prev.demo_mode !== settings.demo_mode ||
      prev.region !== settings.region ||
      prev.application_id !== settings.application_id
    ) {
      if (settings.demo_mode || currentNickname) {
        void fetchPlayer(effectiveNickname(), true);
      } else {
        playerData = null;
      }
    }
  }

  let fontSaveTimer: ReturnType<typeof setTimeout> | undefined;
  function changeFontSize(size: number) {
    fontSize = size;
    clearTimeout(fontSaveTimer);
    fontSaveTimer = setTimeout(() => {
      putSettings({ xvm_font_size: size })
        .then((updated) => {
          settings = { ...settings, xvm_font_size: updated.xvm_font_size ?? size };
        })
        .catch(() => {
          /* 保存失敗時も表示は維持 */
        });
    }, 400);
  }

  async function shutdown() {
    try {
      // 応答が返ってから約1秒後にサーバー側で専用ウィンドウを閉じて終了する（契約通り）
      await shutdownServer();
    } catch {
      /* 応答が取れなくても終了扱いにする */
    }
    shutdownDone = true;
    // 専用ウィンドウが自動で閉じなかった場合の保険（閉じられなければ案内表示が残る）
    setTimeout(() => {
      try {
        window.close();
      } catch {
        /* 閉じられなくても案内表示で対応 */
      }
    }, 1500);
  }

  function reloadPlayer() {
    playerRefreshNonce += 1;
    if (effectiveNickname()) {
      void fetchPlayer(effectiveNickname(), true);
    }
  }

  function formatVersionLabel(version: string, builtAt?: string): string {
    if (!builtAt) return version;
    const m = builtAt.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
    if (!m) return `${version} ・ ${builtAt}`;
    return `${version} ・ ビルド ${m[1]}/${m[2]}/${m[3]} ${m[4]}:${m[5]}`;
  }

  function clampRatio(value: number): number {
    return Math.min(85, Math.max(15, value));
  }

  /** settings の比率は 0〜1 でも % でも受けられるようにする */
  function normalizeRatio(value: number | undefined): number | null {
    if (value == null || Number.isNaN(value) || value <= 0) return null;
    return clampRatio(value <= 1 ? value * 100 : value);
  }

  // スプリッタードラッグ
  let dragging = $state(false);
  function onSplitterPointerDown(e: PointerEvent) {
    dragging = true;
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    e.preventDefault();
  }
  function onSplitterPointerMove(e: PointerEvent) {
    if (!dragging || !splitContainer) return;
    const rect = splitContainer.getBoundingClientRect();
    if (rect.height <= 0) return;
    ratio = clampRatio(((e.clientY - rect.top) / rect.height) * 100);
  }
  function onSplitterPointerUp() {
    dragging = false;
  }

  onMount(async () => {
    // バージョン表示（失敗しても本体には影響させない）
    getHealth()
      .then((health) => {
        versionLabel = formatVersionLabel(
          health.build?.version ?? health.version,
          health.built_at ?? health.build?.built_at,
        );
      })
      .catch(() => {
        /* 表示なし */
      });
    try {
      const loaded = await getSettings();
      settings = { ...defaultSettings, ...loaded, combat_power: normalizeCombatPower(loaded.combat_power) };
      if (settings.xvm_font_size) {
        fontSize = Math.min(16, Math.max(11, settings.xvm_font_size));
      }
      if (!ratioFromLocal) {
        const fromSettings = normalizeRatio(settings.xvm_height_ratio);
        if (fromSettings != null) ratio = fromSettings;
      }
      currentNickname = settings.last_nickname ?? '';
    } catch {
      xvmError = '設定を取得できませんでした。サーバーが起動しているか確認してください。';
    }
    void fetchXvm(false);
    if (settings.demo_mode || currentNickname) {
      void fetchPlayer(effectiveNickname(), false);
    }
  });
</script>

<div class="app">
  <Toolbar
    {layout}
    {ratio}
    {settings}
    {versionLabel}
    onLayoutChange={(l) => (layout = l)}
    onRatioChange={(r) => (ratio = clampRatio(r))}
    onSaveSettings={saveSettings}
    onShutdown={shutdown}
  />

  {#if shutdownDone}
    <div class="shutdown-overlay">
      <div class="notice shutdown-notice">
        <p class="shutdown-title">サーバーを終了しました。</p>
        <p>
          専用ウィンドウは自動で閉じます。閉じなかった場合は、この窓を閉じてください。再開するにはアプリをもう一度起動してください。
        </p>
      </div>
    </div>
  {:else}
    <main class="split-container" bind:this={splitContainer}>
      {#if layout !== 'player'}
        <div
          class="pane"
          style={layout === 'split' ? `height: calc(${ratio}% - 5px);` : 'flex: 1;'}
        >
          <XvmPanel
            data={xvmData}
            loading={xvmLoading}
            error={xvmError}
            {autoRefresh}
            tab={xvmTab}
            {visibility}
            {fontSize}
            combatPower={settings.combat_power}
            onAutoRefreshChange={(on) => (autoRefresh = on)}
            onTabChange={(t) => (xvmTab = t)}
            onReload={() => void fetchXvm(true)}
            onVisibilityChange={(vis) => (visibility = vis)}
            onFontSizeChange={changeFontSize}
            onPlayerClick={selectPlayer}
          />
        </div>
      {/if}

      {#if layout === 'split'}
        <div
          class="splitter"
          class:dragging
          role="separator"
          aria-orientation="horizontal"
          aria-label="上下分割比率の調整"
          title="ドラッグで上下の比率を調整"
          onpointerdown={onSplitterPointerDown}
          onpointermove={onSplitterPointerMove}
          onpointerup={onSplitterPointerUp}
          onpointercancel={onSplitterPointerUp}
        >
          <span class="splitter-grip"></span>
        </div>
      {/if}

      {#if layout !== 'xvm'}
        <div class="pane player-pane" style="flex: 1;">
          {#if playerLoading}
            <div class="player-loading-overlay" role="status" aria-label="個人戦績を取得中">
              <div class="loading-spinner"></div>
              <div>個人戦績を取得中…</div>
            </div>
          {/if}
          <PlayerPanel
            data={playerData}
            loading={playerLoading}
            error={playerError}
            nickname={currentNickname}
            fetchNickname={effectiveNickname()}
            region={settings.region}
            mode={playerMode}
            page={playerPage}
            demoMode={settings.demo_mode}
            refreshNonce={playerRefreshNonce}
            onModeChange={changePlayerMode}
            onPageChange={(p) => (playerPage = p)}
            onReload={reloadPlayer}
            onPlayerSelect={selectPlayer}
            favorites={settings.favorite_players}
            onFavoritesChange={saveFavorites}
          />
        </div>
      {/if}
    </main>
  {/if}
</div>

<style>
  .app {
    display: flex;
    flex-direction: column;
    height: 100%;
  }

  .split-container {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .pane {
    min-height: 0;
    overflow: hidden;
  }

  .player-pane {
    position: relative;
  }

  /* プレイヤー切替時の取得中表示。下画面だけ暗くして操作を受け付けない */
  .player-loading-overlay {
    position: absolute;
    inset: 0;
    z-index: 60;
    background: rgba(5, 9, 13, 0.78);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 16px;
    color: var(--ink);
    font-size: 15px;
    letter-spacing: 0.06em;
  }

  .loading-spinner {
    width: 42px;
    height: 42px;
    border-radius: 50%;
    border: 4px solid var(--steel-line);
    border-top-color: var(--brass);
    animation: loading-spin 0.8s linear infinite;
  }

  @keyframes loading-spin {
    to {
      transform: rotate(360deg);
    }
  }

  .splitter {
    flex: none;
    height: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: row-resize;
    background: var(--plate);
    border-top: 1px solid var(--steel-line);
    border-bottom: 1px solid var(--steel-line);
    touch-action: none;
    user-select: none;
  }

  .splitter:hover,
  .splitter.dragging {
    background: var(--plate-2);
  }

  .splitter-grip {
    width: 64px;
    height: 3px;
    border-radius: 2px;
    background: var(--steel-line);
  }

  .splitter:hover .splitter-grip,
  .splitter.dragging .splitter-grip {
    background: var(--brass);
  }

  .shutdown-overlay {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
  }

  .shutdown-notice {
    max-width: 520px;
    text-align: center;
  }

  .shutdown-notice p {
    margin: 4px 0;
  }

  .shutdown-title {
    font-size: 17px;
    font-weight: 700;
  }
</style>
