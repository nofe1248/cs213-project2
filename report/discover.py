def discover_movies(
  tmdb: TMDBClient,
  *,
  start_year: int,
  end_date: str,
  min_runtime: Optional[int] = None,
  language: str = "en-US",
  region: Optional[str] = None,
  max_pages: Optional[int] = None,
) -> Iterable[Dict[str, Any]]:
  params: Dict[str, Any] = {
    "sort_by": "primary_release_date.asc",
    "primary_release_date.gte": f"{start_year}-01-01",
    "primary_release_date.lte": end_date,
    "include_adult": "false",
    "include_video": "false",
    "language": language,
    "page": 1,
  }
  if min_runtime is not None:
    params["with_runtime.gte"] = int(min_runtime)
  if region:
    params["region"] = region

  page = 1
  while True:
    if max_pages is not None and page > max_pages:
      return
    params["page"] = page
    data = tmdb.get("/discover/movie", params=params)
    results = data.get("results") or []
    if not results:
      return
    for r in results:
      yield r
    total_pages = int(data.get("total_pages") or page)
    page += 1
    if page > total_pages:
      return