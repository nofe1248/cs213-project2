def canonical_key(text: str) -> str:
  text = text.strip()
  if _has_kana(text):
    text = _romanize_japanese(text)
  if _has_hangul(text):
    text = _romanize_korean(text)
  if _has_cjk(text):
    text = _to_simplified(text)
  folded = unidecode(text)
  folded = folded.lower()
  folded = re.sub(r"[^a-z0-9]+", "", folded)
  return folded