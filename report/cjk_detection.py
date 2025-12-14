_CJK_RE = re.compile(
  r"[\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF\u3040-\u30FF\uAC00-\uD7AF]"
)
def _has_cjk(text: str) -> bool:
  return bool(_CJK_RE.search(text))

_KANA_RE = re.compile(r"[\u3040-\u30FF]")
def _has_kana(text: str) -> bool:
  return bool(_KANA_RE.search(text))

_HANGUL_RE = re.compile(r"[\uAC00-\uD7AF]")
def _has_hangul(text: str) -> bool:
  return bool(_HANGUL_RE.search(text))