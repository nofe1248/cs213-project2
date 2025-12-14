def transliterate(
  text: str,
  *,
  prefer_jyutping: bool,
  prefer_japanese: bool = False,
) -> str:
  text = text.strip()
  if not text:
    return text

  if prefer_japanese or _has_kana(text):
    romaji = _romanize_japanese(text)
    return _smart_titlecase_words(romaji)

  if _has_hangul(text):
    rom = _romanize_korean(text)
    return _smart_titlecase_words(rom)

  if not _has_cjk(text):
    if any(ord(ch) > 127 for ch in text):
      text = unidecode(text)
    return _smart_titlecase_words(text)

  simplified = _to_simplified(text)

  if prefer_jyutping and pycantonese is not None:
    try:
      jyut = pycantonese.jyutping(simplified)
      tokens = [_apply_tone_superscripts(t) for t in jyut.split() if t]
      return _smart_titlecase_words(" ".join(tokens))
    except Exception:
      pass

  tokens = [
    syl[0]
    for syl in pinyin(
      simplified,
      style=Style.TONE,
      strict=False,
      errors=lambda x: x,
    )
  ]
  tokens = [t[:1].upper() + t[1:] if t else t for t in tokens]
  return " ".join(tokens)