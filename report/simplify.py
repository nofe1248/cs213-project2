def _to_simplified(text: str) -> str:
  if _opencc_t2s is None:
    return text
  try:
    return _opencc_t2s.convert(text)
  except Exception:
    return text