"""Data ingestion, grading, and SQLite persistence for STAT2030."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ["sid", "name", "dept", "mid", "fin", "absent", "hw"]
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "stat2030.db"
DATA_PATH = PROJECT_ROOT / "data" / "scr.csv"


def calculate_grades(source: pd.DataFrame) -> pd.DataFrame:
    """Return normalized student rows with attendance, total, rank, and grade."""
    missing = sorted(set(REQUIRED_COLUMNS) - set(source.columns))
    if missing:
        raise ValueError(f"필수 컬럼이 없습니다: {', '.join(missing)}")
    df = source[REQUIRED_COLUMNS].copy()
    for column in ["mid", "fin", "absent", "hw"]:
        df[column] = pd.to_numeric(df[column], errors="raise")
    if df["sid"].duplicated().any():
        raise ValueError("sid(학번)는 중복될 수 없습니다.")
    if df[["mid", "fin", "absent", "hw"]].isna().any().any():
        raise ValueError("점수와 결석 횟수에는 빈 값이 없어야 합니다.")

    df["att"] = df["absent"].apply(
        lambda absent: 10 if absent <= 1 else 8 if absent <= 3 else 6 if absent <= 5 else 0
    )
    df["total"] = df["mid"] + df["fin"] + df["att"] + df["hw"]
    df["rank"] = df["total"].rank(method="min", ascending=False).astype(int)

    # Each cap is cumulative: A <= 30%, A+B <= 70%, A+B+C <= 95%.
    # Forced-F students are excluded from these seats.
    df = df.sort_values(["total", "sid"], ascending=[False, True], kind="stable").reset_index(drop=True)
    n = len(df)
    a_cap, ab_cap, abc_cap = int(n * .30), int(n * .70), int(n * .95)
    df["grade"] = "F"
    eligible = ~((df["att"] == 0) | (df["hw"] == 0))
    eligible_positions = list(df.index[eligible])
    a_slots = a_cap
    ab_slots = max(0, ab_cap - a_cap)
    c_slots = max(0, abc_cap - ab_cap)
    for offset, idx in enumerate(eligible_positions):
        if offset < a_slots:
            df.at[idx, "grade"] = "A"
        elif offset < a_slots + ab_slots:
            df.at[idx, "grade"] = "B"
        elif offset < a_slots + ab_slots + c_slots:
            df.at[idx, "grade"] = "C"
    return df


def filter_students(
    students: pd.DataFrame, sid: str = "", name: str = ""
) -> pd.DataFrame:
    """Filter students by either supplied identifier; combine supplied filters."""
    sid = sid.strip()
    name = name.strip()
    if not sid and not name:
        return students.iloc[0:0]

    match = pd.Series(True, index=students.index)
    if sid:
        match &= students["sid"].astype(str).str.strip() == sid
    if name:
        match &= students["name"].astype(str).str.strip() == name
    return students[match]


def grade_distribution(grades: pd.Series) -> pd.DataFrame:
    """Return grade counts, percentages, and chart-ready labels."""
    counts = grades.value_counts().reindex(["A", "B", "C", "F"], fill_value=0)
    total = int(counts.sum())
    result = pd.DataFrame({"grade": counts.index, "count": counts.values})
    result["percentage"] = (
        result["count"].div(total).mul(100).round(1) if total else 0.0
    )
    result["label"] = result.apply(
        lambda row: f"{row['count']}명 ({row['percentage']:.1f}%)", axis=1
    )
    result["grade_label"] = result.apply(
        lambda row: f"{row['grade']} · {row['label']}", axis=1
    )
    return result


def load_source(path: Path = DATA_PATH) -> pd.DataFrame:
    """Read CSV or Excel input based on extension."""
    if not path.exists():
        raise FileNotFoundError(f"입력 파일을 찾을 수 없습니다: {path}")
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xls", ".xlsm"}:
        return pd.read_excel(path)
    if suffix == ".csv":
        return pd.read_csv(path, encoding="utf-8-sig")
    raise ValueError("지원하는 입력 형식은 CSV, XLS, XLSX입니다.")


def initialize_database(db_path: Path = DB_PATH, source_path: Path = DATA_PATH) -> None:
    """Create the database/table even without source data; import when available."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS grades (
            sid TEXT PRIMARY KEY, name TEXT NOT NULL, dept TEXT,
            mid REAL NOT NULL, fin REAL NOT NULL, absent REAL NOT NULL,
            hw REAL NOT NULL, att REAL NOT NULL, total REAL NOT NULL,
            rank INTEGER NOT NULL, grade TEXT NOT NULL
        )""")
        if source_path.exists():
            graded = calculate_grades(load_source(source_path))
            graded["sid"] = graded["sid"].astype(str)
            graded.to_sql("grades", conn, if_exists="replace", index=False)
        conn.commit()
