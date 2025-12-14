def load_existing(self, *, start_year: int) -> None:
  with self.conn.cursor() as cur:
    cur.execute(
      "SELECT title, year_released FROM movies WHERE year_released >= %s",
      (start_year,),
    )
    for title, year in cur.fetchall():
      if title and year:
        self._existing_movies.add((canonical_key(str(title)), int(year)))

    cur.execute("SELECT peopleid, first_name, surname, born, gender FROM people")
    for peopleid, first_name, surname, born, gender in cur.fetchall():
      first_norm = _truncate(first_name, MAX_PERSON_NAME_LEN) if first_name else None
      surname_norm = _truncate(surname, MAX_PERSON_NAME_LEN) or "Unknown"
      name_key = (first_norm, surname_norm)
      if name_key not in self._existing_people_by_name:
        self._existing_people_by_name[name_key] = int(peopleid)

      full = " ".join([p for p in [first_name, surname] if p])
      key = (canonical_key(full), born if born is not None else None, gender)
      self._existing_people[key] = int(peopleid)