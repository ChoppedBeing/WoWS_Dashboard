<script lang="ts" generics="T extends string | number">
  interface Props {
    /** 「艦種絞り込み」など。表示は「艦種絞り込み（未選択＝すべて）」になる */
    label: string;
    options: { value: T; label: string }[];
    selected: T[];
    onChange: (selected: T[]) => void;
  }
  let { label, options, selected, onChange }: Props = $props();

  function toggle(value: T) {
    if (selected.includes(value)) {
      onChange(selected.filter((v) => v !== value));
    } else {
      onChange([...selected, value]);
    }
  }
</script>

{#if options.length > 0}
  <div class="chip-filter">
    <span class="chip-filter-label">{label}（未選択＝すべて）</span>
    <div class="chip-row" role="group" aria-label={label}>
      {#each options as opt (opt.value)}
        <button
          type="button"
          class="chip"
          class:selected={selected.includes(opt.value)}
          aria-pressed={selected.includes(opt.value)}
          onclick={() => toggle(opt.value)}
        >
          {opt.label}
        </button>
      {/each}
    </div>
  </div>
{/if}
