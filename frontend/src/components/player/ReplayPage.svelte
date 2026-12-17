<script lang="ts">
  import { getReplays, launchToolkit, shareReplay } from '../../lib/api';
  import { fmtInt } from '../../lib/format';
  import type { ReplaysData } from '../../lib/types';

  interface Props {
    refreshNonce: number;
  }
  let { refreshNonce }: Props = $props();

  let data = $state<ReplaysData | null>(null);
  let loading = $state(false);
  let error = $state('');
  let launching = $state(false);
  let toolkitMessage = $state('');
  let toolkitOk = $state<boolean | null>(null);
  let sharingPath = $state('');
  let toast = $state<{ kind: 'copied' | 'explorer' | 'path'; message: string; filePath: string } | null>(
    null,
  );
  let toastTimer: ReturnType<typeof setTimeout> | null = null;

  function showToast(kind: 'copied' | 'explorer' | 'path', message: string, filePath: string) {
    toast = { kind, message, filePath };
    if (toastTimer) clearTimeout(toastTimer);
    // 成功は6秒、失敗系は読み切れるよう10秒残す。クリックでも消える
    toastTimer = setTimeout(() => (toast = null), kind === 'copied' ? 6000 : 10000);
  }

  function dismissToast() {
    toast = null;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = null;
  }

  let seq = 0;
  async function load() {
    const mySeq = ++seq;
    loading = true;
    error = '';
    try {
      const result = await getReplays();
      if (mySeq !== seq) return;
      data = result;
    } catch (err) {
      if (mySeq !== seq) return;
      error = err instanceof Error ? err.message : 'リプレイ一覧の取得に失敗しました';
    } finally {
      if (mySeq === seq) loading = false;
    }
  }

  $effect(() => {
    void refreshNonce;
    void load();
  });

  async function doLaunch() {
    if (launching) return;
    if (data && !data.toolkit.exists) {
      toolkitOk = false;
      toolkitMessage =
        'wows_toolkit.exe が見つかりません。上部の「設定」で wows_toolkit.exe のパスを設定してください（空欄なら自動検出を試みます）。';
      return;
    }
    launching = true;
    toolkitMessage = '';
    toolkitOk = null;
    try {
      const result = await launchToolkit();
      toolkitOk = result.ok;
      toolkitMessage = result.message;
    } catch (err) {
      toolkitOk = false;
      toolkitMessage = err instanceof Error ? err.message : '起動に失敗しました';
    } finally {
      launching = false;
    }
  }


  async function doShare(filePath: string) {
    if (sharingPath) return;
    sharingPath = filePath;
    try {
      const result = await shareReplay(filePath);
      showToast(result.kind, result.message, result.file_path);
    } catch (err) {
      showToast('path', err instanceof Error ? err.message : '共有に失敗しました', filePath);
    } finally {
      sharingPath = '';
    }
  }
</script>

<h3 class="section-title">リプレイ一覧</h3>

{#if toast}
  <button
    type="button"
    class="share-toast"
    class:toast-ok={toast.kind === 'copied'}
    class:toast-warn={toast.kind === 'explorer'}
    class:toast-error={toast.kind === 'path'}
    role={toast.kind === 'copied' ? 'status' : 'alert'}
    title="クリックで閉じる"
    onclick={dismissToast}
  >
    <span class="toast-message">{toast.message}</span>
    {#if toast.kind === 'path' && toast.filePath}
      <code class="toast-path">{toast.filePath}</code>
    {/if}
    <span class="toast-hint">クリックで閉じる</span>
  </button>
{/if}

{#if error && !data}
  <div class="notice notice-error">{error}</div>
{:else if !data}
  <div class="notice">リプレイファイルをスキャン中…</div>
{:else}
  {#if data.demo}
    <p class="caption-note">デモ表示中です（サンプルデータ）。共有・起動は実行されません。</p>
  {/if}

  <div class="list-head">
    <h4 class="group-title">直近のリプレイ一覧</h4>
    <div class="list-actions">
      <button type="button" class="btn btn-primary" onclick={doLaunch} disabled={launching}>
        {launching ? '起動中…' : 'wows-toolkitを起動'}
      </button>
      <button type="button" class="btn" onclick={() => void load()} disabled={loading}>
        {loading ? 'スキャン中…' : '再スキャン'}
      </button>
    </div>
  </div>
  {#if toolkitMessage}
    <p class={toolkitOk ? 'msg-ok' : 'msg-error'}>{toolkitMessage}</p>
  {/if}

  {#if !data.dir_exists}
    <div class="empty-note">
      replays フォルダが見つかりません: <code>{data.replays_dir}</code>（上部の「設定」でパスを確認してください）
    </div>
  {:else if data.rows.length === 0}
    <div class="empty-note">
      <code>{data.replays_dir}</code> 内に解析可能な <code>.wowsreplay</code> ファイルが見つかりませんでした。
    </div>
  {:else}
    <p class="caption-note">
      リプレイ {fmtInt(data.total_scanned)} 件（最新順、最新{fmtInt(data.shown_count)}件を表示）。各行の「共有」でファイルをクリップボードにコピーできます。
    </p>
    <div class="table-wrap replay-table-wrap">
      <table class="data-table replay-table">
        <thead>
          <tr>
            <th class="center">共有</th>
            <th class="left">戦闘日時</th>
            <th class="left">マップ</th>
            <th class="left">モード</th>
            <th class="center">Tier</th>
            <th class="left">艦種</th>
            <th class="left">艦名</th>
            <th class="left">プレイヤー</th>
            <th class="left">ファイル名</th>
          </tr>
        </thead>
        <tbody>
          {#each data.rows as row, i (row.file_path + '|' + row.file_name + '|' + i)}
            <tr>
              <td class="center">
                <button
                  type="button"
                  class="share-btn"
                  title="このリプレイをクリップボードにコピー"
                  disabled={sharingPath !== ''}
                  onclick={() => void doShare(row.file_path)}
                >
                  {sharingPath === row.file_path ? '共有中…' : '共有'}
                </button>
              </td>
              <td class="left">{row.date_time}</td>
              <td class="left">{row.map_name}</td>
              <td class="left">{row.match_group}</td>
              <td class="center">{row.tier > 0 ? `T${row.tier}` : '-'}</td>
              <td class="left">{row.ship_type}</td>
              <td class="left">{row.ship_name}</td>
              <td class="left">{row.player_name}</td>
              <td class="left file-name" title={row.file_name}>{row.file_name}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {/if}
  {#if data.message && data.dir_exists && data.rows.length > 0}
    <p class="caption-note">{data.message}</p>
  {/if}
{/if}

<style>
  .group-title {
    margin: 10px 0 8px;
    font-size: 14px;
  }

  .list-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }

  .list-actions {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }

  .share-toast {
    position: fixed;
    top: 64px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 300;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    max-width: min(92vw, 720px);
    padding: 14px 28px;
    border-radius: 6px;
    border: 1px solid var(--steel-line);
    background: var(--plate-2);
    color: var(--ink);
    font-size: 15px;
    font-weight: 600;
    text-align: center;
    cursor: pointer;
    box-shadow: 0 14px 38px rgba(0, 0, 0, 0.65);
  }

  .share-toast.toast-ok {
    border-top: 3px solid #5da88f;
  }

  .share-toast.toast-warn {
    border-top: 3px solid #c2a15c;
  }

  .share-toast.toast-error {
    border-top: 3px solid #c05f3c;
  }

  .toast-path {
    font-weight: 400;
  }

  .toast-hint {
    font-size: 11px;
    font-weight: 400;
    color: var(--ink-dim);
  }

  code {
    font-family: Consolas, 'Courier New', monospace;
    font-size: 12.5px;
    color: #e6cf96;
    word-break: break-all;
  }

  .replay-table-wrap {
    max-height: 600px;
    overflow: auto;
  }

  .replay-table {
    font-size: 12.5px;
  }

  .replay-table thead th {
    position: sticky;
    top: 0;
    z-index: 1;
    text-align: center;
  }

  .replay-table thead th.left {
    text-align: left;
  }

  .share-btn {
    color: #e6cf96;
    border: 1px solid rgba(194, 161, 92, 0.55);
    border-radius: 3px;
    padding: 1px 10px;
    white-space: nowrap;
  }

  .share-btn:hover:not(:disabled) {
    background: rgba(194, 161, 92, 0.18);
  }

  .share-btn:disabled {
    opacity: 0.5;
    cursor: default;
  }

  .file-name {
    max-width: 320px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
</style>
