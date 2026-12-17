// Mirror of backend/app/mentions.py, so the preview marks the medicines the
// server will drop: change both together. No imports: the mock server uses it.

export function fold(value: string): string {
  return value.normalize("NFKD").toLowerCase().replace(/\p{M}/gu, "").trim()
}

function words(value: string): string {
  return ` ${(fold(value).match(/\p{L}+|\p{Nd}+/gu) ?? []).join(" ")} `
}

/** True if `value` contains any of `terms` as whole words. */
export function mentions(
  value: string | null | undefined,
  terms: readonly string[],
): boolean {
  if (!value) return false
  const haystack = words(value)
  return terms.some((term) => {
    const needle = words(term)
    if (needle.trim()) return haystack.includes(needle)
    // A name without letters or digits has no words: only itself matches.
    return fold(term) !== "" && fold(term) === fold(value)
  })
}
