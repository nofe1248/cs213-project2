def _romanize_japanese(text: str) -> str:
  text = text.strip()
  if not text:
    return text
  if _kakasi is None:
    return unidecode(text)
  try:
    k = _kakasi()
    k.setMode("J", "a")
    k.setMode("H", "a")
    k.setMode("K", "a")
    k.setMode("r", "Hepburn")
    items = k.convert(text)
    parts: List[str] = []
    for it in items:
      val = (it.get("hepburn") or "").strip()
      if val:
        parts.append(val)
    out = " ".join(parts).strip()
    return out or unidecode(text)
  except Exception:
    return unidecode(text)