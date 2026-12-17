<script lang="ts">
  import type { CombatPowerSettings, LayoutMode, Settings } from '../lib/types';
  import { DEFAULT_COMBAT_POWER, normalizeCombatPower } from '../lib/combatPower';

  interface Props {
    layout: LayoutMode;
    ratio: number;
    settings: Settings;
    /** 画面隅の小さなバージョン表示（/api/health 由来） */
    versionLabel: string;
    onLayoutChange: (layout: LayoutMode) => void;
    onRatioChange: (ratio: number) => void;
    onSaveSettings: (partial: Partial<Settings>) => Promise<void>;
    onShutdown: () => Promise<void>;
  }
  let {
    layout,
    ratio,
    settings,
    versionLabel,
    onLayoutChange,
    onRatioChange,
    onSaveSettings,
    onShutdown,
  }: Props = $props();

  let openPopover = $state<'settings' | null>(null);
  let settingsRoot: HTMLDivElement | undefined = $state();

  // 設定フォーム（開いた時点の設定をコピーして編集）
  let formAppId = $state('');
  let formRegion = $state('ASIA');
  let formReplaysDir = $state('');
  let formToolkitPath = $state('');
  let formDemo = $state(false);
  let formAutoSave = $state(false);
  let formPower = $state<CombatPowerSettings>({ ...DEFAULT_COMBAT_POWER });
  let saving = $state(false);
  let saveError = $state('');
  let savedNote = $state('');
  let confirmShutdown = $state(false);
  let shuttingDown = $state(false);

  const layouts: { key: LayoutMode; label: string }[] = [
    { key: 'split', label: '上下分割' },
    { key: 'xvm', label: 'XVMのみ' },
    { key: 'player', label: '個人戦績のみ' },
  ];

  const presets: { label: string; ratio: number }[] = [
    { label: 'XVM優先 70%', ratio: 70 },
    { label: '均等 50%', ratio: 50 },
    { label: 'トラッキング優先 30%', ratio: 30 },
  ];

  function togglePopover(name: 'settings') {
    if (openPopover === name) {
      openPopover = null;
      return;
    }
    openPopover = name;
    confirmShutdown = false;
    savedNote = '';
    saveError = '';
    if (name === 'settings') {
      formAppId = settings.application_id ?? '';
      formRegion = settings.region || 'ASIA';
      formReplaysDir = settings.replays_dir ?? '';
      formToolkitPath = settings.wows_toolkit_path ?? '';
      formDemo = settings.demo_mode ?? false;
      formAutoSave = settings.auto_save_snapshot_on_fetch ?? false;
      formPower = normalizeCombatPower(settings.combat_power);
    }
  }

  function onWindowClick(e: MouseEvent) {
    if (!openPopover) return;
    const target = e.target as Node;
    if (settingsRoot?.contains(target)) return;
    openPopover = null;
  }

  function onWindowKeydown(e: KeyboardEvent) {
    if (e.key !== 'Escape') return;
    // 終了確認中はまず確認だけを取り消す（ポップオーバーごと消えて分からなくならないように）
    if (confirmShutdown && !shuttingDown) {
      confirmShutdown = false;
    } else if (!shuttingDown) {
      openPopover = null;
    }
  }

  async function saveSettings() {
    if (saving) return;
    saving = true;
    saveError = '';
    savedNote = '';
    try {
      await onSaveSettings({
        application_id: formAppId.trim(),
        region: formRegion,
        replays_dir: formReplaysDir.trim(),
        wows_toolkit_path: formToolkitPath.trim(),
        demo_mode: formDemo,
        auto_save_snapshot_on_fetch: formAutoSave,
        combat_power: normalizeCombatPower(formPower),
      });
      savedNote = '保存しました';
    } catch (err) {
      saveError = err instanceof Error ? err.message : '保存に失敗しました';
    } finally {
      saving = false;
    }
  }

  async function doShutdown() {
    if (shuttingDown) return;
    shuttingDown = true;
    try {
      await onShutdown();
    } finally {
      shuttingDown = false;
      confirmShutdown = false;
      openPopover = null;
    }
  }
</script>

<svelte:window onclick={onWindowClick} onkeydown={onWindowKeydown} />

<header class="toolbar">
  <span class="app-title">WoWs ダッシュボード</span>

  <div class="seg" role="group" aria-label="レイアウト切替">
    {#each layouts as l (l.key)}
      <button class:active={layout === l.key} onclick={() => onLayoutChange(l.key)}>{l.label}</button>
    {/each}
  </div>

  {#if layout === 'split'}
    <div class="seg presets" role="group" aria-label="分割比率プリセット">
      {#each presets as p (p.ratio)}
        <button class:active={Math.round(ratio) === p.ratio} onclick={() => onRatioChange(p.ratio)}>
          {p.label}
        </button>
      {/each}
    </div>
  {/if}

  <div class="popover-root" bind:this={settingsRoot}>
    <button
      class="btn"
      class:btn-primary={openPopover === 'settings'}
      onclick={() => togglePopover('settings')}
    >
      設定
    </button>
    {#if openPopover === 'settings'}
      <div class="popover settings-popover">
        <div class="popover-title">設定</div>
        <label class="field">
          Application ID
          <input bind:value={formAppId} placeholder="Wargaming Application ID" autocomplete="off" />
        </label>
        <label class="field">
          リージョン
          <select bind:value={formRegion}>
            <option value="ASIA">ASIA</option>
            <option value="NA">NA</option>
            <option value="EU">EU</option>
          </select>
        </label>
        <label class="field">
          replaysフォルダ
          <input bind:value={formReplaysDir} placeholder="例: C:\Games\World_of_Warships\replays" autocomplete="off" />
        </label>
        <label class="field">
          wows_toolkit.exe のパス（空欄なら自動検出）
          <input
            bind:value={formToolkitPath}
            placeholder="例: C:\tools\wows-toolkit\wows_toolkit.exe"
            autocomplete="off"
          />
        </label>
        <label class="check-field">
          <input type="checkbox" bind:checked={formDemo} />
          デモモード（サンプルデータ表示）
        </label>
        <label class="check-field">
          <input type="checkbox" bind:checked={formAutoSave} />
          個人戦績の取得時にスナップショットを自動保存
        </label>
        <div class="popover-title power-title">戦闘力</div>
        <div class="power-reset-row">
          <button
            type="button"
            class="btn"
            onclick={() => (formPower = normalizeCombatPower({ ...DEFAULT_COMBAT_POWER }))}
          >
            戦闘力設定を初期値に戻す
          </button>
        </div>
        <label class="field">
          全体戦績の重み（残りは個艦）: {formPower.overall_weight}%
          <input type="range" min="0" max="100" step="5" bind:value={formPower.overall_weight} />
        </label>
        <label class="field">
          勝率の重み（残りはPR）: {formPower.wr_weight}%
          <input type="range" min="0" max="100" step="5" bind:value={formPower.wr_weight} />
        </label>
        <label class="field">
          全体の信頼度（何戦で一人前か）
          <input type="number" min="1" max="100000" step="50" bind:value={formPower.overall_reliability_battles} />
        </label>
        <label class="field">
          個艦の信頼度（何戦で一人前か）
          <input type="number" min="1" max="100000" step="5" bind:value={formPower.ship_reliability_battles} />
        </label>
        <label class="check-field">
          <input type="checkbox" bind:checked={formPower.gradient} />
          色をグラデーションにする（OFFで帯方式）
        </label>
        <div class="field">
          色の基準点（赤→橙→黄土→緑→青→紫→明るい紫）
          <div class="anchor-grid">
            {#each formPower.anchors as _anchor, i (i)}
              <input type="number" min="0" max="10000" step="100" bind:value={formPower.anchors[i]} />
            {/each}
          </div>
        </div>
        <label class="check-field">
          <input type="checkbox" bind:checked={formPower.show_team_avg_wr} />
          チーム平均勝率を表示する
        </label>
        <p class="field-note">
          統計（記録・統計タブ）の戦闘力は、ここでの設定にかかわらず初期値の重みで計算して記録します。
        </p>
        <label class="check-field">
          <input type="checkbox" bind:checked={formPower.show_team_avg_power} />
          チーム平均戦闘力を表示する
        </label>
        <p class="field-note">
          個人戦績を取得したタイミングで、プレイヤーごとに1日1回まで自動保存します。あわせてアプリ終了時にも保存を試みますが、ブラウザを閉じた瞬間は検知できないため保証はできません。
        </p>
        {#if saveError}
          <p class="error-text">{saveError}</p>
        {/if}
        {#if savedNote}
          <p class="saved-text">{savedNote}</p>
        {/if}
        <div class="settings-actions">
          <button type="button" class="btn btn-primary" onclick={saveSettings} disabled={saving}>
            {saving ? '保存中…' : '保存'}
          </button>
        </div>
      </div>
    {/if}
  </div>

  <span class="spacer"></span>
  {#if versionLabel}
    <span class="version-label" title="サーバーのバージョンとビルド日時">{versionLabel}</span>
  {/if}
  <span class="status-badge">
    {settings.region || 'ASIA'}{#if settings.demo_mode}<span class="demo-dot">｜デモモード</span>{/if}
  </span>
  <button type="button" class="btn btn-danger toolbar-shutdown" onclick={() => { openPopover = null; confirmShutdown = true; }}>
    終了
  </button>
</header>

{#if confirmShutdown}
  <div class="modal-overlay" role="presentation" onclick={(e) => { if (e.target === e.currentTarget && !shuttingDown) confirmShutdown = false; }}>
    <div class="modal" role="alertdialog" aria-modal="true" aria-label="サーバー終了の確認">
      <p class="confirm-text">サーバーを終了しますか？このウィンドウも閉じます。</p>
      <div class="confirm-buttons">
        <button type="button" class="btn btn-danger confirm-btn" onclick={doShutdown} disabled={shuttingDown}>
          {shuttingDown ? '終了中…' : '終了'}
        </button>
        <button type="button" class="btn confirm-btn" onclick={() => (confirmShutdown = false)} disabled={shuttingDown}>
          キャンセル
        </button>
      </div>
    </div>
  </div>
{/if}

<style>
  .toolbar {
    position: relative;
    display: flex;
    align-items: center;
    gap: 12px;
    height: 46px;
    padding: 0 14px;
    background: var(--plate);
    border-bottom: 1px solid var(--steel-line);
    flex-wrap: nowrap;
    /* ポップオーバーがはみ出せるよう overflow は付けない */
    z-index: 30;
  }

  .app-title {
    font-weight: 700;
    letter-spacing: 0.06em;
    color: var(--brass);
    white-space: nowrap;
  }

  .presets button {
    padding: 5px 9px;
    font-size: 12.5px;
  }

  .spacer {
    flex: 1;
    min-width: 8px;
  }

  .status-badge {
    color: var(--ink-dim);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    border: 1px solid var(--steel-line);
    border-radius: 3px;
    padding: 2px 9px;
    background: var(--plate-2);
  }

  .demo-dot {
    color: var(--brass);
    font-weight: 700;
  }

  .popover-root {
    position: relative;
    flex: none;
  }

  .popover {
    position: absolute;
    top: calc(100% + 8px);
    left: 0;
    width: 340px;
    max-width: calc(100vw - 24px);
    background: var(--plate-2);
    border: 1px solid var(--steel-line);
    border-top: 2px solid var(--brass);
    border-radius: 6px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55);
    padding: 12px 14px;
    z-index: 40;
    max-height: calc(100vh - 70px);
    overflow-y: auto;
  }

  .settings-popover {
    width: 400px;
  }

  .power-title {
    margin-top: 16px;
    padding-top: 14px;
    border-top: 1px solid var(--steel-line);
  }

  .power-reset-row {
    margin-bottom: 12px;
  }

  .anchor-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6px;
  }

  .popover-title {
    font-weight: 700;
    letter-spacing: 0.05em;
    margin-bottom: 10px;
  }

  .field {
    display: block;
    margin-bottom: 10px;
    color: var(--ink-dim);
    font-size: 12.5px;
  }

  .field input,
  .field select {
    display: block;
    width: 100%;
    margin-top: 4px;
    font-size: 14px;
  }

  .check-field {
    display: flex;
    align-items: center;
    gap: 7px;
    cursor: pointer;
    margin: 4px 0 12px;
  }

  .field-note {
    margin: -6px 0 12px;
    color: var(--ink-dim);
    font-size: 12px;
    line-height: 1.6;
  }

  .settings-actions {
    display: flex;
    align-items: center;
    gap: 8px;
    border-top: 1px solid var(--steel-line);
    padding-top: 12px;
  }



  .confirm-text {
    color: #e08a7a;
    margin: 0 0 10px;
    line-height: 1.6;
  }

  .confirm-buttons {
    display: flex;
    gap: 10px;
  }

  .confirm-btn {
    flex: 1;
    justify-content: center;
    padding: 7px 12px;
  }

  .version-label {
    color: var(--ink-dim);
    font-size: 11.5px;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }

  .error-text {
    color: #e08a7a;
    margin: 8px 0 0;
    line-height: 1.6;
  }

  .saved-text {
    color: var(--signal);
    margin: 8px 0 0;
  }

  .toolbar-shutdown { flex: none; padding: 5px 14px; font-weight: 600; }
  .modal-overlay { position: fixed; inset: 0; z-index: 200; background: rgba(4,8,12,.68); display: flex; align-items: center; justify-content: center; padding: 20px; }
  .modal { width: 380px; max-width: calc(100vw - 32px); background: var(--plate-2); border: 1px solid var(--steel-line); border-top: 2px solid #b05048; border-radius: 6px; box-shadow: 0 16px 40px rgba(0,0,0,.6); padding: 18px; }
</style>
