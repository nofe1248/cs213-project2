from __future__ import annotations

import argparse
import datetime as _dt
import os
import random
import re
import sys
import time
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import json

import requests

import psycopg2
import psycopg2.extras


from opencc import OpenCC  

from pypinyin import Style, pinyin  
import pycantonese
from unidecode import unidecode  
import pycountry  
from pykakasi import kakasi as _kakasi  
from hangul_romanize import Transliter  
from hangul_romanize.rule import academic as _hangul_rule  

import pycountry_convert as pc_convert  

TMDB_BASE_URL = "https://api.themoviedb.org/3"

MAX_MOVIE_TITLE_LEN = 100
MAX_PERSON_NAME_LEN = 30
MAX_ALT_TITLE_LEN = 250

_opencc_t2s = OpenCC("t2s")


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


@dataclass(frozen=True)
class DebugRef:
	kind: str
	seq: int

	def __str__(self) -> str:
		return f"@{self.kind}:{self.seq}"


def _configure_utf8_stdio() -> None:
	if os.name != "nt":
		return
	for stream in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
		try:
			if stream is not None and hasattr(stream, "reconfigure"):
				stream.reconfigure(encoding="utf-8")
		except Exception:
			pass


_configure_utf8_stdio()

_TONE_SUPERS = {
    "1": "¹",
    "2": "²",
    "3": "³",
    "4": "⁴",
    "5": "⁵",
    "6": "⁶",
}


def _apply_tone_superscripts(jyutping_token: str) -> str:
    m = re.match(r"^(.*?)([1-6])$", jyutping_token)
    if not m:
        return jyutping_token
    base, tone = m.group(1), m.group(2)
    return f"{base}{_TONE_SUPERS.get(tone, tone)}"

def _smart_titlecase_words(text: str) -> str:
	parts = re.split(r"(\s+)", text.strip())
	out: List[str] = []
	for part in parts:
		if part.isspace() or part == "":
			out.append(part)
			continue
		hy_parts = part.split("-")
		hy_out = []
		for hp in hy_parts:
			if hp:
				hy_out.append(hp[:1].upper() + hp[1:])
			else:
				hy_out.append(hp)
		out.append("-".join(hy_out))
	return "".join(out)


def _to_simplified(text: str) -> str:
	if _opencc_t2s is None:
		return text
	try:
		return _opencc_t2s.convert(text)
	except Exception:
		return text


def _truncate(text: Optional[str], max_len: int) -> Optional[str]:
	if text is None:
		return None
	t = text.strip()
	if len(t) <= max_len:
		return t
	return t[:max_len].rstrip()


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


def standardize_title(
	raw: str,
	*,
	prefer_jyutping: bool,
	prefer_japanese: bool = False,
) -> str:
	return (
		transliterate(
			raw,
			prefer_jyutping=prefer_jyutping,
			prefer_japanese=prefer_japanese,
		)
		.strip()
	)


def canonical_key(text: str) -> str:
	text = text.strip()
	if _has_kana(text):
		text = _romanize_japanese(text)
	if _has_hangul(text):
		text = _romanize_korean(text)
	if _has_cjk(text):
		text = _to_simplified(text)
	folded = unidecode(text)
	folded = folded.lower()
	folded = re.sub(r"[^a-z0-9]+", "", folded)
	return folded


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
					_smart_titlecase_words(
						transliterate(
							first_raw,
							prefer_jyutping=False,
							prefer_japanese=True,
						)
					)
					or None,
					_smart_titlecase_words(
						transliterate(
							surname_raw,
							prefer_jyutping=False,
							prefer_japanese=True,
						)
					)
					or None,
				)
		romaji = transliterate(
			name,
			prefer_jyutping=False,
			prefer_japanese=True,
		)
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


@dataclass(frozen=True)
class DbConfig:
	host: str = "localhost"
	port: int = 5432
	dbname: str = "filmdb"
	user: str = "postgres"
	password: str = "12345678"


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
					# Exponential backoff with jitter
					sleep_s = min(60, int(2 ** min(attempt, 6))) + random.random()
				time.sleep(sleep_s)
				continue

			if 500 <= resp.status_code < 600:
				sleep_s = min(30, int(2 ** min(attempt, 5))) + random.random()
				time.sleep(sleep_s)
				continue

			resp.raise_for_status()
			return resp.json()


def continent_for_country(country_code: str) -> str:
	cc = (country_code or "").upper()
	if not cc:
		return "UNKNOWN"

	if pc_convert is None:
		return "UNKNOWN"

	try:
		cont_code = pc_convert.country_alpha2_to_continent_code(cc)
		return {
			"AF": "AFRICA",
			"AS": "ASIA",
			"EU": "EUROPE",
			"NA": "NORTH AMERICA",
			"SA": "SOUTH AMERICA",
			"OC": "OCEANIA",
			"AN": "ANTARCTICA",
		}.get(cont_code, "UNKNOWN")
	except Exception:
		return "UNKNOWN"


def country_name_from_code(country_code: str) -> str:
	cc = (country_code or "").upper()
	if not cc:
		return "Unknown"
	try:
		c = pycountry.countries.get(alpha_2=cc)
		if c is None:
			return "Unknown"
		return getattr(c, "name", "Unknown")
	except Exception:
		return "Unknown"


def _year_from_date(date_str: Optional[str]) -> Optional[int]:
	if not date_str:
		return None
	try:
		return int(date_str.split("-")[0])
	except Exception:
		return None


def _year_from_person_date(date_str: Optional[str]) -> Optional[int]:
	return _year_from_date(date_str)


def _tmdb_gender_to_db(g: Any) -> Optional[str]:
	if g == 2:
		return "M"
	if g == 1:
		return "F"
	return None


def _prefer_jyutping_for_movie_country(country_code: str) -> bool:
	return (country_code or "").upper() == "HK"


def _prefer_jyutping_for_movie_country_name(country_name: Optional[str]) -> bool:
	if not country_name:
		return False
	return "hong kong" in country_name.lower()


def _prefer_japanese_for_movie_country(country_code: Optional[str], country_name: Optional[str]) -> bool:
	if (country_code or "").upper() == "JP":
		return True
	if country_name and "japan" in country_name.lower():
		return True
	return False


def _prefer_jyutping_for_person(place_of_birth: Optional[str]) -> bool:
	if not place_of_birth:
		return False
	return "hong kong" in place_of_birth.lower()


def _prefer_japanese_for_person(place_of_birth: Optional[str]) -> bool:
	if not place_of_birth:
		return False
	return "japan" in place_of_birth.lower()


class FilmDbImporter:
	def __init__(self, conn, tmdb: TMDBClient, *, debug: bool = False):
		self.conn = conn
		self.tmdb = tmdb
		self.debug = debug
		self._existing_movies: set[Tuple[str, int]] = set()
		self._existing_people: Dict[Tuple[str, Optional[int], Optional[str]], Any] = {}
		self._existing_people_by_name: Dict[Tuple[Optional[str], str], Any] = {}
		self._debug_logged_country_inserts: set[str] = set()
		self._next_movieid: Optional[int] = None
		self._next_peopleid: Optional[int] = None
		self._next_titleid: Optional[int] = None

	def _log_insert(self, sql: str, params: Tuple[Any, ...], returned: Optional[Dict[str, Any]] = None) -> None:
		if not self.debug:
			return
		def _to_jsonable(v: Any) -> Any:
			if isinstance(v, DebugRef):
				return str(v)
			return v

		payload = {
			"sql": sql,
			"params": [_to_jsonable(p) for p in params],
		}
		if returned:
			payload["returned"] = returned
		print("PLANNED_INSERT " + json.dumps(payload, ensure_ascii=False), file=sys.stdout)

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

	def _allocate_movieid(self) -> int:
		if self._next_movieid is None:
			with self.conn.cursor() as cur:
				cur.execute("SELECT COALESCE(MAX(movieid), 0) + 1 FROM movies")
				self._next_movieid = int(cur.fetchone()[0])
		mid = self._next_movieid
		self._next_movieid += 1
		return mid

	def _allocate_peopleid(self) -> int:
		if self._next_peopleid is None:
			with self.conn.cursor() as cur:
				cur.execute("SELECT COALESCE(MAX(peopleid), 0) + 1 FROM people")
				self._next_peopleid = int(cur.fetchone()[0])
		pid = self._next_peopleid
		self._next_peopleid += 1
		return pid

	def _allocate_titleid(self) -> int:
		if self._next_titleid is None:
			with self.conn.cursor() as cur:
				cur.execute("SELECT COALESCE(MAX(titleid), 0) + 1 FROM alt_titles")
				self._next_titleid = int(cur.fetchone()[0])
		tid = self._next_titleid
		self._next_titleid += 1
		return tid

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

	def movie_exists(self, std_title: str, year: int) -> bool:
		return (canonical_key(std_title), year) in self._existing_movies

	def insert_movie(
		self,
		*,
		std_title: str,
		country_code: str,
		year: int,
		runtime: Optional[int],
	) -> Any:
		movieid = self._allocate_movieid()
		sql = (
			"INSERT INTO movies (movieid, title, country, year_released, runtime) "
			"VALUES (%s,%s,%s,%s,%s)"
		)
		params = (movieid, std_title, country_code, year, runtime)
		with self.conn.cursor() as cur:
			cur.execute(sql, params)
		if self.debug:
			self._log_insert(sql, params, returned={"movieid": movieid})
		self._existing_movies.add((canonical_key(std_title), year))
		return movieid

	def insert_alt_title(self, *, movieid: Any, title: str) -> None:
		title = _truncate((title or ""), MAX_ALT_TITLE_LEN) or ""
		if not title:
			return
		if movieid is None:
			return
		with self.conn.cursor() as cur:
			cur.execute(
				"SELECT 1 FROM alt_titles WHERE movieid=%s AND title=%s",
				(movieid, title),
			)
			if cur.fetchone():
				return
			titleid = self._allocate_titleid()
			sql = "INSERT INTO alt_titles (titleid, movieid, title) VALUES (%s,%s,%s)"
			params = (titleid, movieid, title)
			cur.execute(sql, params)
			if self.debug:
				self._log_insert(sql, params, returned={"titleid": titleid})

	def get_or_create_person(
		self,
		*,
		name: str,
		born: Optional[int],
		died: Optional[int],
		gender: Optional[str],
		prefer_jyutping: bool,
		prefer_japanese: bool,
	) -> Any:
		first, surname = split_person_name(
			name,
			prefer_jyutping=prefer_jyutping,
			prefer_japanese=prefer_japanese,
		)
		surname = surname or (transliterate(name, prefer_jyutping=prefer_jyutping, prefer_japanese=prefer_japanese) or None) or "Unknown"
		born = int(born) if born is not None else 0
		gender = gender or "?"

		first = _truncate(first, MAX_PERSON_NAME_LEN)
		surname = _truncate(surname, MAX_PERSON_NAME_LEN) or "Unknown"
		name_key = (first, surname)
		existing_by_name = self._existing_people_by_name.get(name_key)
		if existing_by_name is not None:
			return existing_by_name
		full = " ".join([p for p in [first, surname] if p])
		canon = canonical_key(full)
		key = (canon, born, gender)
		if key in self._existing_people:
			existing_id = self._existing_people[key]
			self._existing_people_by_name.setdefault(name_key, existing_id)
			return existing_id

		for (k_canon, k_born, k_gender), existing_id in self._existing_people.items():
			if k_canon != canon:
				continue
			if born is not None and k_born is not None and born != k_born:
				continue
			if gender is not None and k_gender is not None and gender != k_gender:
				continue
			self._existing_people[key] = existing_id
			self._existing_people_by_name.setdefault(name_key, existing_id)
			return existing_id

		peopleid = self._allocate_peopleid()
		sql = (
			"INSERT INTO people (peopleid, first_name, surname, born, died, gender) "
			"VALUES (%s,%s,%s,%s,%s,%s)"
		)
		params = (peopleid, first, surname, born, died, gender)
		with self.conn.cursor() as cur:
			cur.execute(sql, params)
		if self.debug:
			self._log_insert(sql, params, returned={"peopleid": peopleid})
		self._existing_people[key] = peopleid
		self._existing_people_by_name[name_key] = peopleid
		return peopleid

	def insert_credit(self, *, movieid: Any, peopleid: Any, credited_as: str) -> None:
		with self.conn.cursor() as cur:
			cur.execute(
				"SELECT 1 FROM credits WHERE movieid=%s AND peopleid=%s AND credited_as=%s",
				(movieid, peopleid, credited_as),
			)
			if cur.fetchone():
				return
			sql = "INSERT INTO credits (movieid, peopleid, credited_as) VALUES (%s,%s,%s)"
			params = (movieid, peopleid, credited_as)
			cur.execute(sql, params)
			if self.debug:
				self._log_insert(sql, params)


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


def pick_primary_country(movie_details: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
	pcs = movie_details.get("production_countries") or []
	if pcs and isinstance(pcs, list):
		iso = (pcs[0].get("iso_3166_1") or "").upper() or None
		name = (pcs[0].get("name") or "").strip() or None
		if iso or name:
			return iso, name

	# Fallback: origin country (usually for TV)
	oc = (movie_details.get("origin_country") or [])
	if oc:
		return str(oc[0]).upper(), None
	return None, None


def import_new_movies(
	*,
	api_key: str,
	db: DbConfig,
	start_year: int,
	language: str,
	region: Optional[str],
	max_pages: Optional[int],
	min_runtime: Optional[int],
	max_cast: int,
	max_directors: int,
	max_inserted: Optional[int],
	debug: bool,
) -> None:
	tmdb = TMDBClient(api_key)
	end_date = _dt.date.today().isoformat()

	conn = psycopg2.connect(
		host=db.host,
		port=db.port,
		dbname=db.dbname,
		user=db.user,
		password=db.password,
	)
	try:
		conn.set_client_encoding("UTF8")
	except Exception:
		pass
	conn.autocommit = False
	importer = FilmDbImporter(conn, tmdb, debug=debug)
	importer.load_existing(start_year=start_year)
	if debug:
		print(
			"DEBUG mode: executing INSERTs to get real IDs, then rolling back at end."
		)

	inserted = 0
	skipped = 0
	try:
		for m in discover_movies(
			tmdb,
			start_year=start_year,
			end_date=end_date,
			min_runtime=min_runtime,
			language=language,
			region=region,
			max_pages=max_pages,
		):
			tmdb_id = m.get("id")
			if not tmdb_id:
				continue

			details = tmdb.get(f"/movie/{tmdb_id}", params={"language": language})
			release_year = _year_from_date(details.get("release_date"))
			if release_year is None or release_year < start_year:
				continue

			tmdb_country_code, tmdb_country_name = pick_primary_country(details)
			prefer_jyutping_movie = _prefer_jyutping_for_movie_country(
				tmdb_country_code or ""
			) or _prefer_jyutping_for_movie_country_name(tmdb_country_name)
			prefer_japanese_movie = _prefer_japanese_for_movie_country(
				tmdb_country_code,
				tmdb_country_name,
			)
			country_code = importer.ensure_country(
				tmdb_country_code=tmdb_country_code,
				tmdb_country_name=tmdb_country_name,
			)

			raw_title = (details.get("title") or details.get("original_title") or "").strip()
			std_title = standardize_title(
				raw_title,
				prefer_jyutping=prefer_jyutping_movie,
				prefer_japanese=prefer_japanese_movie,
			)
			std_title = _truncate(std_title, MAX_MOVIE_TITLE_LEN) or "Unknown"

			if importer.movie_exists(std_title, release_year):
				skipped += 1
				continue

			runtime = details.get("runtime")
			runtime_int = int(runtime) if isinstance(runtime, int) else None
			if min_runtime is not None:
				if runtime_int is None or runtime_int < int(min_runtime):
					skipped += 1
					continue

			movieid = importer.insert_movie(
				std_title=std_title,
				country_code=country_code,
				year=release_year,
				runtime=runtime_int,
			)
			print(f"Inserted movie: {std_title} ({release_year}) [movieid={movieid}], release_year={release_year}, runtime={runtime_int}, country={country_code}", file=sys.stderr)

			try:
				alt = tmdb.get(f"/movie/{tmdb_id}/alternative_titles")
				for t in (alt.get("titles") or []):
					title = t.get("title")
					if title:
						importer.insert_alt_title(movieid=movieid, title=str(title))
			except requests.HTTPError:
				pass

			credits = tmdb.get(f"/movie/{tmdb_id}/credits")
			crew = credits.get("crew") or []
			cast = credits.get("cast") or []

			directors = [c for c in crew if c.get("job") == "Director"]
			directors = directors[: max(0, max_directors)]
			cast = cast[: max(0, max_cast)]

			for d in directors:
				person_id = d.get("id")
				person_name = d.get("name") or ""
				if not person_id or not person_name:
					continue
				pdata = tmdb.get(f"/person/{person_id}")
				prefer_jyut = _prefer_jyutping_for_person(pdata.get("place_of_birth"))
				prefer_jpn = _prefer_japanese_for_person(pdata.get("place_of_birth"))
				born = _year_from_person_date(pdata.get("birthday"))
				died = _year_from_person_date(pdata.get("deathday"))
				gender = _tmdb_gender_to_db(pdata.get("gender"))
				pid = importer.get_or_create_person(
					name=str(person_name),
					born=born,
					died=died,
					gender=gender,
					prefer_jyutping=prefer_jyut,
					prefer_japanese=prefer_jpn,
				)
				importer.insert_credit(movieid=movieid, peopleid=pid, credited_as="D")

			for a in cast:
				person_id = a.get("id")
				person_name = a.get("name") or ""
				if not person_id or not person_name:
					continue
				pdata = tmdb.get(f"/person/{person_id}")
				prefer_jyut = _prefer_jyutping_for_person(pdata.get("place_of_birth"))
				prefer_jpn = _prefer_japanese_for_person(pdata.get("place_of_birth"))
				born = _year_from_person_date(pdata.get("birthday"))
				died = _year_from_person_date(pdata.get("deathday"))
				gender = _tmdb_gender_to_db(pdata.get("gender"))
				pid = importer.get_or_create_person(
					name=str(person_name),
					born=born,
					died=died,
					gender=gender,
					prefer_jyutping=prefer_jyut,
					prefer_japanese=prefer_jpn,
				)
				importer.insert_credit(movieid=movieid, peopleid=pid, credited_as="A")

			if not debug:
				conn.commit()
			inserted += 1
			if inserted % 25 == 0:
				print(f"Inserted {inserted} movies...", file=sys.stderr)
			if max_inserted is not None and inserted >= max_inserted:
				break

		print(
			f"Done. Inserted={inserted}, skipped(existing)={skipped}",
			file=sys.stderr,
		)
	except Exception:
		try:
			conn.rollback()
		except Exception:
			pass
		raise
	finally:
		if debug:
			try:
				conn.rollback()
			except Exception:
				pass
		conn.close()


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
	p = argparse.ArgumentParser(description="Import recent TMDB movies into filmdb")
	p.add_argument(
		"--api-key",
		default=os.environ.get("TMDB_API_KEY"),
		help="TMDB API key (or set TMDB_API_KEY env var)",
	)
	p.add_argument("--start-year", type=int, default=2019)
	p.add_argument("--language", default="en-US")
	p.add_argument("--region", default=None)
	p.add_argument(
		"--max-pages",
		type=int,
		default=None,
		help="Optional cap for TMDB discover pages",
	)
	p.add_argument(
		"--min-runtime",
		type=int,
		default=None,
		help="Only import movies with runtime >= this many minutes",
	)
	p.add_argument("--max-cast", type=int, default=10)
	p.add_argument("--max-directors", type=int, default=3)
	p.add_argument(
		"--debug",
		action="store_true",
		help="Print planned INSERT statements but do not execute them",
	)
	p.add_argument("--db-host", default="localhost")
	p.add_argument("--db-port", type=int, default=5432)
	p.add_argument("--db-name", default="filmdb")
	p.add_argument("--db-user", default="postgres")
	p.add_argument("--db-password", default="12345678")
	p.add_argument(
		"--max-inserted",
		type=int,
		default=None,
		help="Maximum number of movies to insert",
	)
	return p.parse_args(argv)


def main(argv: Sequence[str]) -> int:
	args = parse_args(argv)
	if not args.api_key:
		print("Missing TMDB API key. Use --api-key or set TMDB_API_KEY.", file=sys.stderr)
		return 2

	db = DbConfig(
		host=args.db_host,
		port=args.db_port,
		dbname=args.db_name,
		user=args.db_user,
		password=args.db_password,
	)

	import_new_movies(
		api_key=args.api_key,
		db=db,
		start_year=args.start_year,
		language=args.language,
		region=args.region,
		max_pages=args.max_pages,
		max_inserted=args.max_inserted,
		min_runtime=args.min_runtime,
		max_cast=args.max_cast,
		max_directors=args.max_directors,
		debug=bool(args.debug),
	)
	return 0


if __name__ == "__main__":
	raise SystemExit(main(sys.argv[1:]))

