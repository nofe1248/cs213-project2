def ensure_country(self, *, tmdb_country_code: Optional[str], tmdb_country_name: Optional[str]) -> str:
  iso = (tmdb_country_code or "").upper() or None
  name = (tmdb_country_name or "").strip() or (country_name_from_code(iso or "") if iso else "")
  name = name.strip() or "Unknown"

  with self.conn.cursor() as cur:
    cur.execute(
      "SELECT country_code FROM countries WHERE LOWER(country_name)=LOWER(%s) LIMIT 1",
      (name,),
    )
    row = cur.fetchone()
    if row:
      return str(row[0])

    if iso:
      cur.execute(
        "SELECT country_code FROM countries WHERE LOWER(country_code)=LOWER(%s) LIMIT 1",
        (iso,),
      )
      row = cur.fetchone()
      if row:
        return str(row[0])

    code = (iso or canonical_key(name)[:2] or "xx").lower()
    continent = continent_for_country(iso or "") if iso else "UNKNOWN"
    ins_sql = "INSERT INTO countries (country_code, country_name, continent) VALUES (%s,%s,%s)"
    ins_params = (code, name, continent)
    if self.debug:
      key = f"{code}|{name}|{continent}"
      if key not in self._debug_logged_country_inserts:
        self._debug_logged_country_inserts.add(key)
        self._log_insert(ins_sql, ins_params)
    cur.execute(ins_sql, ins_params)
    return code