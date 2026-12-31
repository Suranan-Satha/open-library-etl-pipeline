# Open Library Automated ETL Pipeline

A lightweight Python ETL pipeline that extracts book metadata from the Open Library Search API, cleans and normalizes nested fields with Pandas, and loads deduplicated records into SQLite.

## Architecture

`Open Library API (JSON)` → `Extract (requests)` → `Transform (pandas)` → `Load (CSV + SQLite)`

## Features

- **Configurable extraction:** Accepts `--query` and `--limit` CLI arguments.
- **Data cleaning:** Flattens list fields (`author_name`, `language`), handles missing values, enforces integer/string types, and removes duplicate records by `work_key`.
- **Idempotent loading:** Uses `work_key` as the SQLite `PRIMARY KEY` with `INSERT OR REPLACE` so repeated runs do not create duplicate rows.
- **Logging:** Tracks row counts and pipeline status at each stage.

## Quick Start

```bash
pip install -r requirements.txt

# Run with default settings (sherlock holmes, 50 books)
python main.py

# Or pass a custom query and limit
python main.py --query "data engineering" --limit 20
```

Outputs are written to `data/books_clean.csv` and `data/books.db`.

## Database Schema (`books`)

| Column | Type | Description |
| :--- | :--- | :--- |
| `work_key` | TEXT (PK) | Unique Open Library work ID |
| `title` | TEXT | Book title |
| `author_name` | TEXT | Comma-separated author names |
| `first_publish_year` | INTEGER | First publication year (nullable) |
| `edition_count` | INTEGER | Total number of editions |
| `languages` | TEXT | Comma-separated language codes |
| `ebook_access` | TEXT | E-book availability status |
| `has_fulltext` | INTEGER | Full-text availability (`1` = yes, `0` = no) |