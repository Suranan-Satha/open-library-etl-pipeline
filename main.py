import argparse
import logging
import sqlite3
from pathlib import Path

import pandas as pd
import requests

API_URL = "https://openlibrary.org/search.json"
USER_AGENT = "BookETLPipeline/1.0 (student-learning-project)"
DATA_DIR = Path("data")
CSV_PATH = DATA_DIR / "books_clean.csv"
DB_PATH = DATA_DIR / "books.db"

KEEP_COLS = [
    "key",
    "title",
    "author_name",
    "first_publish_year",
    "edition_count",
    "language",
    "ebook_access",
    "has_fulltext",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def list_to_str(val, default: str = "Unknown") -> str:
    if isinstance(val, list) and val:
        return ", ".join(str(x) for x in val)
    return default


def extract(query: str, limit: int) -> list[dict]:
    logging.info("Extracting up to %d books for query: '%s'", limit, query)
    response = requests.get(
        API_URL,
        params={"q": query, "limit": limit},
        headers={"User-Agent": USER_AGENT},
        timeout=15,
    )
    response.raise_for_status()
    books = response.json().get("docs", [])
    logging.info("Extracted %d raw records", len(books))
    return books


def transform(books: list[dict]) -> pd.DataFrame:
    if not books:
        logging.warning("No records to transform")
        return pd.DataFrame(
            columns=[
                "work_key",
                "title",
                "author_name",
                "first_publish_year",
                "edition_count",
                "languages",
                "ebook_access",
                "has_fulltext",
            ]
        )

    df = pd.DataFrame(books).reindex(columns=KEEP_COLS).copy()
    df = df.rename(columns={"key": "work_key", "language": "languages"})

    df["author_name"] = df["author_name"].apply(lambda x: list_to_str(x, "Unknown"))
    df["languages"] = df["languages"].apply(lambda x: list_to_str(x, "unknown"))
    df["title"] = df["title"].fillna("Untitled").astype(str).str.strip()
    df["ebook_access"] = df["ebook_access"].fillna("unknown").astype(str).str.strip()

    df["first_publish_year"] = pd.to_numeric(
        df["first_publish_year"], errors="coerce"
    ).astype("Int64")
    df["edition_count"] = (
        pd.to_numeric(df["edition_count"], errors="coerce").fillna(0).astype(int)
    )
    df["has_fulltext"] = df["has_fulltext"].eq(True).astype(int)

    df = df.dropna(subset=["work_key"])
    df["work_key"] = df["work_key"].astype(str).str.strip()
    df = df[df["work_key"] != ""]
    df = df.drop_duplicates(subset=["work_key"])

    logging.info("Transformed down to %d clean unique records", len(df))
    return df


def load(df: pd.DataFrame) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    logging.info("Saved clean CSV to %s", CSV_PATH)

    rows = [
        (
            r.work_key,
            r.title,
            r.author_name,
            None if pd.isna(r.first_publish_year) else int(r.first_publish_year),
            int(r.edition_count),
            r.languages,
            r.ebook_access,
            int(r.has_fulltext),
        )
        for r in df.itertuples(index=False)
    ]

    conn = sqlite3.connect(DB_PATH)
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    work_key TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    author_name TEXT,
                    first_publish_year INTEGER,
                    edition_count INTEGER,
                    languages TEXT,
                    ebook_access TEXT,
                    has_fulltext INTEGER
                )
            """)
            if rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO books (
                        work_key, title, author_name, first_publish_year,
                        edition_count, languages, ebook_access, has_fulltext
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )
        total = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    finally:
        conn.close()

    logging.info("Loaded into %s (total rows in books table: %d)", DB_PATH, total)


def run_pipeline(query: str, limit: int) -> None:
    raw_books = extract(query, limit)
    clean_df = transform(raw_books)
    load(clean_df)
    logging.info("Pipeline finished successfully!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Open Library ETL Pipeline")
    parser.add_argument("--query", default="sherlock holmes", help="Search keyword")
    parser.add_argument("--limit", type=int, default=50, help="Number of books to fetch")
    args = parser.parse_args()
    run_pipeline(args.query, args.limit)