# CS213 Project 2: TMDB Importer

This repository contains the source code and the report for project 2 of the CS213 course "Principles of Database Systems" of SUSTech (2025 Fall Semester). This workspace contains `tmdb_client.py`, a script that imports movies from TMDB into the local PostgreSQL database `filmdb`.

## Setup

In PowerShell:

```powershell
cd c:\Projects\cs213-project2
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r .\requirements.txt
```

## Run

Set your TMDB key (recommended):

```powershell
$env:TMDB_API_KEY = "YOUR_KEY_HERE"
```

Run the importer (defaults match your DB info):

```powershell
python .\tmdb_client.py --start-year 2019
```

Optional limits/controls:

```powershell
python .\tmdb_client.py --start-year 2019 --max-pages 5 --max-cast 10 --max-directors 3
```

## Database defaults

- Host: `localhost`
- Port: `5432`
- DB: `filmdb`
- User: `postgres`
- Password: `12345678`

Override with `--db-host`, `--db-port`, `--db-name`, `--db-user`, `--db-password`.
