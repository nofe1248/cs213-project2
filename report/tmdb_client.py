class TMDBClient:
  def __init__(self, api_key: str, *, session: Optional[requests.Session] = None):
    self.api_key = api_key
    self.session = session or requests.Session()

  def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    url = f"{TMDB_BASE_URL}{path}"
    params = dict(params or {})
    params["api_key"] = self.api_key
    timeout = 30
    attempt = 0

    while True:
      attempt += 1
      resp = self.session.get(url, params=params, timeout=timeout)
      if resp.status_code == 429:
        retry_after = resp.headers.get("Retry-After")
        if retry_after and retry_after.isdigit():
          sleep_s = int(retry_after)
        else:
          sleep_s = min(60, int(2 ** min(attempt, 6))) + random.random()
        time.sleep(sleep_s)
        continue

      if 500 <= resp.status_code < 600:
        sleep_s = min(30, int(2 ** min(attempt, 5))) + random.random()
        time.sleep(sleep_s)
        continue

      resp.raise_for_status()
      return resp.json()