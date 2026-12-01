import sqlite3

import pandas as pd
import pytest

from grading import (
    calculate_grades,
    filter_students,
    grade_distribution,
    initialize_database,
    load_source,
)


def source_frame(rows):
    return pd.DataFrame(rows, columns=["sid", "name", "dept", "mid", "fin", "absent", "hw"])


def test_attendance_cutoffs_and_forced_failures():
    source = source_frame([
        (1, "A", "X", 40, 40, 1, 10),
        (2, "B", "X", 40, 40, 2, 0),
        (3, "C", "X", 40, 40, 4, 10),
        (4, "D", "X", 40, 40, 6, 10),
    ])
    result = calculate_grades(source).set_index("sid")
    assert result["att"].to_dict() == {1: 10, 2: 8, 3: 6, 4: 0}
    assert result.loc[1, "total"] == 100
    assert result.loc[2, "grade"] == "F"
    assert result.loc[4, "grade"] == "F"


def test_grade_quotas_are_bounded(tmp_path):
    n = 20
    source = source_frame([
        (i, f"Student {i}", "X", n - i + 1, 0, 0, 10)
        for i in range(1, n + 1)
    ])
    result = calculate_grades(source)
    counts = result["grade"].value_counts().to_dict()
    assert result["rank"].tolist() == list(range(1, n + 1))
    assert counts.get("A", 0) <= 6
    assert counts.get("A", 0) + counts.get("B", 0) <= 14
    assert counts.get("A", 0) + counts.get("B", 0) + counts.get("C", 0) <= 19


def test_ties_have_competition_ranks_and_deterministic_grade_seats():
    source = source_frame([
        (3, "C", "X", 20, 20, 0, 10),
        (1, "A", "X", 20, 20, 0, 10),
        (2, "B", "X", 20, 20, 0, 10),
        (4, "D", "X", 10, 10, 0, 10),
    ])
    result = calculate_grades(source).set_index("sid")
    assert [result.loc[i, "rank"] for i in [1, 2, 3, 4]] == [1, 1, 1, 4]


def test_csv_loading_and_database_import_use_only_tmp_path(tmp_path):
    csv_path = tmp_path / "scr.csv"
    db_path = tmp_path / "test.db"
    csv_path.write_text(
        "sid,name,dept,mid,fin,absent,hw\n101,Kim,Stats,35,37,1,9\n"
        "102,Lee,Stats,30,30,2,8\n",
        encoding="utf-8",
    )
    loaded = load_source(csv_path)
    assert loaded.loc[0, "name"] == "Kim"

    initialize_database(db_path=db_path, source_path=csv_path)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT sid, name, att, total, rank, grade FROM grades"
        ).fetchone()
    assert row == ("101", "Kim", 10.0, 91.0, 1, "B")


def test_database_table_is_created_without_input_data(tmp_path):
    db_path = tmp_path / "empty.db"
    missing_csv = tmp_path / "missing.csv"
    initialize_database(db_path=db_path, source_path=missing_csv)
    with sqlite3.connect(db_path) as conn:
        table = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='grades'"
        ).fetchone()
    assert table == ("grades",)


def test_missing_columns_are_rejected():
    with pytest.raises(ValueError, match="필수 컬럼"):
        calculate_grades(pd.DataFrame({"sid": [1]}))


def test_lookup_accepts_either_field_and_requires_both_when_supplied():
    students = pd.DataFrame([
        {"sid": "101", "name": "Kim"},
        {"sid": "102", "name": "Kim"},
        {"sid": "103", "name": "Lee"},
    ])

    assert filter_students(students, sid="101")["sid"].tolist() == ["101"]
    assert filter_students(students, name="Kim")["sid"].tolist() == ["101", "102"]
    assert filter_students(students, sid="101", name="Lee").empty
    assert filter_students(students).empty


def test_grade_distribution_includes_counts_percentages_and_labels():
    grades = pd.Series(["A", "A", "B", "F"], name="grade")

    distribution = grade_distribution(grades)

    assert distribution["grade"].tolist() == ["A", "B", "C", "F"]
    assert distribution["count"].tolist() == [2, 1, 0, 1]
    assert distribution["percentage"].tolist() == [50.0, 25.0, 0.0, 25.0]
    assert distribution["label"].tolist() == ["2명 (50.0%)", "1명 (25.0%)", "0명 (0.0%)", "1명 (25.0%)"]
