/**
 * 個人戦績各ページ共通の取得状態管理。
 * - nickname / mode / その他パラメータが変わったら再取得（サーバーキャッシュ利用）
 * - 「再取得」ボタン（refreshNonce の変化）のときだけ refresh=1 で取り直す
 * - 古いリクエストの応答は捨てる
 */
export class PageLoader<T> {
  data = $state<T | null>(null);
  loading = $state(false);
  error = $state('');

  #seq = 0;
  #lastKey = '';
  #seenNonce: number;

  constructor(initialNonce: number) {
    this.#seenNonce = initialNonce;
  }

  load(key: string, refreshNonce: number, fetcher: (refresh: boolean) => Promise<T>): void {
    if (key === this.#lastKey) return;
    this.#lastKey = key;
    const refresh = refreshNonce !== this.#seenNonce;
    this.#seenNonce = refreshNonce;
    const seq = ++this.#seq;
    this.loading = true;
    this.error = '';
    fetcher(refresh)
      .then((result) => {
        if (seq !== this.#seq) return;
        this.data = result;
      })
      .catch((err: unknown) => {
        if (seq !== this.#seq) return;
        this.error = err instanceof Error ? err.message : 'データの取得に失敗しました';
      })
      .finally(() => {
        if (seq === this.#seq) this.loading = false;
      });
  }

  /** 同じ条件でもう一度取得させる（保存後の再読込など） */
  invalidate(): void {
    this.#lastKey = '';
  }
}
