def _romanize_korean(text: str) -> str:
  text = text.strip()
  if not text:
    return text
  if Transliter is None or _hangul_rule is None:
    return unidecode(text)
  try:
    tr = Transliter(_hangul_rule)
    out = tr.translit(text)
    return out or unidecode(text)
  except Exception:
    return unidecode(text)