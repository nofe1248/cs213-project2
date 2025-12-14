def split_person_name(
  raw_name: str,
  *,
  prefer_jyutping: bool,
  prefer_japanese: bool = False,
) -> Tuple[Optional[str], Optional[str]]:
  name = raw_name.strip()
  if not name:
    return None, None
  if prefer_japanese or _has_kana(name):
    if " " in name:
      parts = [p for p in re.split(r"\s+", name) if p]
      if len(parts) >= 2:
        surname_raw = parts[-1]
        first_raw = " ".join(parts[:-1])
        return (
          _smart_titlecase_words(transliterate(first_raw, prefer_jyutping=False, prefer_japanese=True))
          or None,
          _smart_titlecase_words(transliterate(surname_raw, prefer_jyutping=False, prefer_japanese=True))
          or None,
        )
    romaji = transliterate(name, prefer_jyutping=False, prefer_japanese=True)
    return None, romaji or None
  if _has_hangul(name) and " " not in name:
    rom = transliterate(name, prefer_jyutping=False)
    return None, rom or None
  if _has_cjk(name) and " " not in name:
    surname_raw = name[:1]
    given_raw = name[1:] or ""
    surname = transliterate(surname_raw, prefer_jyutping=prefer_jyutping) or None
    first = (
      transliterate(given_raw, prefer_jyutping=prefer_jyutping)
      if given_raw
      else None
    )
    return first, surname
  if " " in name:
    parts = [p for p in re.split(r"\s+", name) if p]
    if len(parts) == 1:
      pass
    else:
      surname_raw = parts[-1]
      first_raw = " ".join(parts[:-1])
      return (
        _smart_titlecase_words(transliterate(first_raw, prefer_jyutping=prefer_jyutping))
        or None,
        _smart_titlecase_words(transliterate(surname_raw, prefer_jyutping=prefer_jyutping))
        or None,
      )
  token = transliterate(name, prefer_jyutping=prefer_jyutping)
  return None, token or None