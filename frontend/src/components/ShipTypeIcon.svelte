<script lang="ts">
  // 現行版 app.py get_ship_type_svg の形状を移植（味方=緑右向き / 敵=赤橙左向き）
  interface Props {
    shipType: string;
    team: 'ally' | 'enemy';
    fontSize?: number;
  }
  let { shipType, team, fontSize = 13 }: Props = $props();

  const titles: Record<string, string> = {
    DD: '駆逐艦 (DD)',
    CA: '巡洋艦 (CA/CL)',
    BB: '戦艦 (BB)',
    CV: '空母 (CV)',
    SS: '潜水艦 (SS)',
  };

  let type = $derived((shipType ?? '').trim().toUpperCase());
  let fill = $derived(team === 'ally' ? '#5da88f' : '#c05f3c');
  let scale = $derived(Math.sqrt(fontSize / 11.5));
  let width = $derived(Math.max(20, Math.round(26 * scale)));
  let height = $derived(Math.max(16, Math.round(20 * scale)));
</script>

{#if titles[type]}
  <svg
    {width}
    {height}
    viewBox="0 0 26 20"
    role="img"
    aria-label={titles[type]}
    style="vertical-align: middle;"
  >
    <title>{titles[type]}</title>
    <g transform={team === 'enemy' ? 'translate(26,0) scale(-1,1)' : undefined}>
      {#if type === 'DD'}
        <polygon points="3,5 23,10 3,15" {fill} stroke="#0b1219" stroke-width="1.3" stroke-linejoin="round" />
      {:else if type === 'CA'}
        <polygon points="3,5 11,5 7,15 3,15" {fill} stroke="#0b1219" stroke-width="1.2" stroke-linejoin="round" />
        <polygon points="13,5 17,5 23,10 17,15 9,15" {fill} stroke="#0b1219" stroke-width="1.2" stroke-linejoin="round" />
      {:else if type === 'BB'}
        <polygon points="2,5 8,5 5,15 2,15" {fill} stroke="#0b1219" stroke-width="1.1" stroke-linejoin="round" />
        <polygon points="10,5 14,5 11,15 7,15" {fill} stroke="#0b1219" stroke-width="1.1" stroke-linejoin="round" />
        <polygon points="16,5 19,5 24,10 19,15 13,15" {fill} stroke="#0b1219" stroke-width="1.1" stroke-linejoin="round" />
      {:else if type === 'CV'}
        <rect x="2" y="4.5" width="10" height="4.8" {fill} stroke="#0b1219" stroke-width="1.1" />
        <rect x="2" y="10.7" width="10" height="4.8" {fill} stroke="#0b1219" stroke-width="1.1" />
        <polygon points="13.5,4.5 18,4.5 24,10 18,15.5 13.5,15.5" {fill} stroke="#0b1219" stroke-width="1.1" stroke-linejoin="round" />
      {:else if type === 'SS'}
        <rect x="3" y="4.5" width="3" height="11" rx="0.5" {fill} stroke="#0b1219" stroke-width="1.1" />
        <polygon points="8.5,5.5 23,10 8.5,14.5" {fill} stroke="#0b1219" stroke-width="1.2" stroke-linejoin="round" />
      {/if}
    </g>
  </svg>
{:else}
  <span class="muted">{shipType}</span>
{/if}
