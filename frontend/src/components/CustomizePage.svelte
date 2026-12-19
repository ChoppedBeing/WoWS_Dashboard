<script lang="ts">
  import {
    COLUMN_GROUPS,
    XVM_COLUMNS,
    type ColumnGroups,
    type ColumnGroupKey,
    type ColumnVisibility,
    type XvmColumnKey,
  } from '../lib/columns';
  import type { LayoutMode, PanelOrientation } from '../lib/types';

  interface Props {
    layout: LayoutMode;
    orientation: PanelOrientation;
    ratio: number;
    visibility: ColumnVisibility;
    columnOrder: XvmColumnKey[];
    columnGroups: ColumnGroups;
    onLayoutChange: (layout: LayoutMode) => void;
    onOrientationChange: (orientation: PanelOrientation) => void;
    onRatioChange: (ratio: number) => void;
    onVisibilityChange: (visibility: ColumnVisibility) => void;
    onColumnOrderChange: (order: XvmColumnKey[]) => void;
    onColumnGroupChange: (key: XvmColumnKey, group: ColumnGroupKey) => void;
    onReset: () => void;
  }

  let {
    layout,
    orientation,
    ratio,
    visibility,
    columnOrder,
    columnGroups,
    onLayoutChange,
    onOrientationChange,
    onRatioChange,
    onVisibilityChange,
    onColumnOrderChange,
    onColumnGroupChange,
    onReset,
  }: Props = $props();

  const layouts: { key: LayoutMode; label: string }[] = [
    { key: 'split', label: 'XVMの下に個人戦績' },
    { key: 'xvm', label: 'XVMのみ' },
    { key: 'player', label: '個人戦績のみ' },
  ];

  let orderedColumns = $derived(
    columnOrder
      .map((key) => XVM_COLUMNS.find((column) => column.key === key))
      .filter((column): column is (typeof XVM_COLUMNS)[number] => column != null),
  );
  let visibleCount = $derived(XVM_COLUMNS.filter((column) => visibility[column.key]).length);
  let draggedColumn = $state<XvmColumnKey | null>(null);

  function toggleColumn(key: XvmColumnKey, checked: boolean) {
    if (!checked && visibleCount <= 1) return;
    onVisibilityChange({ ...visibility, [key]: checked });
  }

  function moveColumn(key: XvmColumnKey, offset: -1 | 1) {
    const index = columnOrder.indexOf(key);
    const target = index + offset;
    if (index < 0 || target < 0 || target >= columnOrder.length) return;
    const next = [...columnOrder];
    [next[index], next[target]] = [next[target], next[index]];
    onColumnOrderChange(next);
  }

  function moveColumnTo(source: XvmColumnKey, target: XvmColumnKey) {
    if (source === target) return;
    const next = [...columnOrder];
    const sourceIndex = next.indexOf(source);
    const targetIndex = next.indexOf(target);
    if (sourceIndex < 0 || targetIndex < 0) return;
    next.splice(sourceIndex, 1);
    next.splice(next.indexOf(target), 0, source);
    onColumnOrderChange(next);
  }

  function startColumnDrag(event: DragEvent, key: XvmColumnKey) {
    draggedColumn = key;
    event.dataTransfer?.setData('text/plain', key);
    if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move';
  }

  function dropColumn(event: DragEvent, target: XvmColumnKey) {
    event.preventDefault();
    const source = event.dataTransfer?.getData('text/plain') as XvmColumnKey | undefined;
    const validSource = source && columnOrder.includes(source) ? source : draggedColumn;
    if (validSource) moveColumnTo(validSource, target);
    draggedColumn = null;
  }
</script>

<section class="customize-page" aria-labelledby="customize-title">
  <div class="page-heading">
    <div>
      <h1 id="customize-title">UI設定</h1>
      <p class="muted">画面の表示方法とXVM表を調整します。変更はこのアプリ環境に保存されます。</p>
    </div>
    <button class="btn" type="button" onclick={onReset}>UI設定を初期状態に戻す</button>
  </div>

  <section class="card settings-section" aria-labelledby="layout-title">
    <h2 id="layout-title" class="section-title">画面レイアウト</h2>
    <div class="seg layout-options" role="group" aria-label="表示するパネル">
      {#each layouts as option (option.key)}
        <button
          type="button"
          class:active={layout === option.key}
          aria-pressed={layout === option.key}
          onclick={() => onLayoutChange(option.key)}
        >
          {option.label}
        </button>
      {/each}
    </div>

    {#if layout === 'split'}
      <div class="layout-options">
        <div class="choice-block">
          <span class="choice-label">表示方向</span>
          <div class="seg" role="group" aria-label="パネルの表示方向">
            <button
              type="button"
              class:active={orientation === 'vertical'}
              aria-pressed={orientation === 'vertical'}
              onclick={() => onOrientationChange('vertical')}
            >上下（XVMの下に個人戦績）</button>
            <button
              type="button"
              class:active={orientation === 'horizontal'}
              aria-pressed={orientation === 'horizontal'}
              onclick={() => onOrientationChange('horizontal')}
            >左右</button>
          </div>
        </div>
        {#if orientation === 'horizontal'}
          <label class="slider-field ratio-control">
            XVMの幅
            <input
              type="range"
              min="15"
              max="85"
              step="1"
              value={ratio}
              oninput={(event) => onRatioChange(Number(event.currentTarget.value))}
            />
            <span class="slider-value">{Math.round(ratio)}%</span>
          </label>
        {/if}
      </div>
      <p class="caption-note layout-note">
        {#if orientation === 'vertical'}
          XVMを画面幅いっぱいに表示し、その直下に個人戦績を続けて表示します。スクロールは画面全体で行い、個人戦績の中には縦スクロール領域を作りません。
        {:else}
          XVMと個人戦績を左右に配置します。幅比率は上のスライダーで調整できます。画面全体をスクロールします。
        {/if}
      </p>
    {/if}
  </section>

  <section class="card settings-section" aria-labelledby="columns-title">
    <h2 id="columns-title" class="section-title">XVM表の列</h2>
    <p class="caption-note">
      チェックを外すと列を非表示にできます。ドラッグ、または上下ボタンで列順を変更し、グループも選べます。少なくとも1列は表示されます。
    </p>
    <ol class="column-list">
      {#each orderedColumns as column, index (column.key)}
        <li class="column-item" class:dragging={draggedColumn === column.key}>
          <label class="column-label">
            <input
              type="checkbox"
              checked={visibility[column.key]}
              disabled={visibility[column.key] && visibleCount <= 1}
              onchange={(event) => toggleColumn(column.key, event.currentTarget.checked)}
            />
            <span class="column-index">{index + 1}</span>
            <span>{column.label}</span>
          </label>
          <select
            class="group-select"
            aria-label={`${column.label}のグループ`}
            value={columnGroups[column.key]}
            onchange={(event) =>
              onColumnGroupChange(
                column.key,
                event.currentTarget.value as ColumnGroupKey,
              )}
          >
            {#each COLUMN_GROUPS as group (group.key)}
              <option value={group.key}>{group.label}</option>
            {/each}
          </select>
          <div class="move-actions">
            <button
              class="btn drag-handle"
              type="button"
              draggable="true"
              aria-label={`${column.label}をドラッグして並べ替え`}
              title="ドラッグして並べ替え"
              ondragstart={(event) => startColumnDrag(event, column.key)}
              ondragover={(event) => event.preventDefault()}
              ondrop={(event) => dropColumn(event, column.key)}
              ondragend={() => (draggedColumn = null)}
            >⠿</button>
            <button
              class="btn move-btn"
              type="button"
              aria-label={`${column.label}を上へ移動`}
              title="上へ移動"
              disabled={index === 0}
              onclick={() => moveColumn(column.key, -1)}
            >↑</button>
            <button
              class="btn move-btn"
              type="button"
              aria-label={`${column.label}を下へ移動`}
              title="下へ移動"
              disabled={index === orderedColumns.length - 1}
              onclick={() => moveColumn(column.key, 1)}
            >↓</button>
          </div>
        </li>
      {/each}
    </ol>
  </section>
</section>

<style>
  .customize-page {
    width: min(100%, 980px);
    margin: 0 auto;
    padding: 20px 24px 32px;
  }

  .page-heading {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 16px;
  }

  h1 {
    margin: 0;
    color: var(--brass);
    font-size: 22px;
  }

  .page-heading p {
    margin: 6px 0 0;
  }

  .settings-section + .settings-section {
    margin-top: 16px;
  }

  .layout-options {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin: 10px 0;
  }

  .choice-block {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .choice-label {
    color: var(--ink-dim);
    font-size: 12.5px;
  }

  .ratio-control {
    max-width: 460px;
  }

  .ratio-control input {
    flex: 1;
    width: auto;
  }

  .layout-note {
    max-width: 720px;
    margin-top: 12px;
  }

  .column-list {
    list-style: none;
    margin: 12px 0 0;
    padding: 0;
    border: 1px solid var(--steel-line);
    border-radius: 4px;
    overflow: hidden;
  }

  .column-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-height: 42px;
    padding: 4px 8px;
    border-bottom: 1px solid var(--steel-line);
    background: var(--hull);
  }

  .column-item:last-child {
    border-bottom: 0;
  }

  .column-label {
    display: flex;
    align-items: center;
    gap: 9px;
    flex: 1;
    cursor: pointer;
  }

  .group-select {
    width: 150px;
    flex: none;
  }

  .column-index {
    width: 24px;
    color: var(--ink-dim);
    text-align: right;
    font-variant-numeric: tabular-nums;
  }

  .move-actions {
    display: flex;
    gap: 5px;
  }

  .drag-handle {
    width: 32px;
    height: 30px;
    padding: 0;
    justify-content: center;
    cursor: grab;
    color: var(--ink-dim);
    font-size: 18px;
  }

  .drag-handle:active {
    cursor: grabbing;
  }

  .column-item.dragging {
    opacity: 0.5;
  }

  .move-btn {
    width: 32px;
    height: 30px;
    padding: 0;
    justify-content: center;
  }

  @media (max-width: 640px) {
    .customize-page {
      padding: 16px 12px 24px;
    }

    .page-heading {
      flex-direction: column;
    }
  }
</style>
