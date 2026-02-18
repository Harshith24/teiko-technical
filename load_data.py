import sqlite3
from pathlib import Path

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parent
DB_PATH = REPO_ROOT / "cell-count.db"
CSV_PATH = REPO_ROOT / "cell-count.csv"


def init_db(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    # Drop existing tables if they exist to allow re-running the script
    cur.execute("PRAGMA foreign_keys = OFF;")
    cur.execute("DROP TABLE IF EXISTS summary;")
    cur.execute("DROP TABLE IF EXISTS sample;")
    cur.execute("DROP TABLE IF EXISTS subject;")
    cur.execute("DROP TABLE IF EXISTS project;")
    cur.execute("PRAGMA foreign_keys = ON;")

    # Core entities
    cur.execute(
        """
        CREATE TABLE project (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_code TEXT NOT NULL UNIQUE
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE subject (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_code TEXT NOT NULL,
            project_id INTEGER NOT NULL,
            condition TEXT NOT NULL,
            age INTEGER,
            sex TEXT,
            treatment TEXT,
            response TEXT,
            UNIQUE(subject_code, project_id),
            FOREIGN KEY (project_id) REFERENCES project(id)
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE sample (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sample_id TEXT NOT NULL UNIQUE,
            subject_id INTEGER NOT NULL,
            sample_type TEXT NOT NULL,
            time_from_treatment_start INTEGER NOT NULL,
            b_cell INTEGER NOT NULL,
            cd8_t_cell INTEGER NOT NULL,
            cd4_t_cell INTEGER NOT NULL,
            nk_cell INTEGER NOT NULL,
            monocyte INTEGER NOT NULL,
            FOREIGN KEY (subject_id) REFERENCES subject(id)
        );
        """
    )

    # Summary table for Part 2 and 3
    cur.execute(
        """
        CREATE TABLE summary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sample_id TEXT NOT NULL,
            total_count INTEGER NOT NULL,
            population TEXT NOT NULL,
            count INTEGER NOT NULL,
            percentage REAL NOT NULL,
            FOREIGN KEY (sample_id) REFERENCES sample(sample_id)
        );
        """
    )

    conn.commit()


def load_raw_data(conn: sqlite3.Connection, df: pd.DataFrame) -> None:
    cur = conn.cursor()

    # Insert projects
    projects = sorted(df["project"].unique())
    project_id_map = {}
    for code in projects:
        cur.execute(
            "INSERT INTO project (project_code) VALUES (?);",
            (code,),
        )
        project_id_map[code] = cur.lastrowid

    subject_id_map = {}
    subject_cols = [
        "project",
        "subject",
        "condition",
        "age",
        "sex",
        "treatment",
        "response",
    ]
    subjects_df = df[subject_cols].drop_duplicates()
    for _, row in subjects_df.iterrows():
        project_code = row["project"]
        project_id = project_id_map[project_code]
        key = (project_code, row["subject"])
        cur.execute(
            """
            INSERT INTO subject (
                subject_code, project_id, condition,
                age, sex, treatment, response
            )
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                row["subject"],
                project_id,
                row["condition"],
                int(row["age"]) if not pd.isna(row["age"]) else None,
                row["sex"],
                row["treatment"],
                row["response"],
            ),
        )
        subject_id_map[key] = cur.lastrowid

    # Insert samples
    for _, row in df.iterrows():
        project_code = row["project"]
        subj_code = row["subject"]
        subject_id = subject_id_map[(project_code, subj_code)]

        cur.execute(
            """
            INSERT INTO sample (
                sample_id, subject_id, sample_type, time_from_treatment_start,
                b_cell, cd8_t_cell, cd4_t_cell, nk_cell, monocyte
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                row["sample"],
                subject_id,
                row["sample_type"],
                int(row["time_from_treatment_start"]),
                int(row["b_cell"]),
                int(row["cd8_t_cell"]),
                int(row["cd4_t_cell"]),
                int(row["nk_cell"]),
                int(row["monocyte"]),
            ),
        )

    conn.commit()


def build_summary_table(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("DELETE FROM summary;")

    cur.execute(
        """
        SELECT
            sample_id,
            (b_cell + cd8_t_cell + cd4_t_cell + nk_cell + monocyte) AS total_count,
            b_cell,
            cd8_t_cell,
            cd4_t_cell,
            nk_cell,
            monocyte
        FROM sample;
        """
    )

    rows = cur.fetchall()

    populations = [
        "b_cell",
        "cd8_t_cell",
        "cd4_t_cell",
        "nk_cell",
        "monocyte",
    ]

    for (
        sample_id,
        total_count,
        b_cell,
        cd8_t_cell,
        cd4_t_cell,
        nk_cell,
        monocyte,
    ) in rows:
        counts = {
            "b_cell": b_cell,
            "cd8_t_cell": cd8_t_cell,
            "cd4_t_cell": cd4_t_cell,
            "nk_cell": nk_cell,
            "monocyte": monocyte,
        }
        for pop in populations:
            count = counts[pop]
            percentage = (count / total_count) * 100 if total_count > 0 else 0.0
            cur.execute(
                """
                INSERT INTO summary (
                    sample_id, total_count, population, count, percentage
                )
                VALUES (?, ?, ?, ?, ?);
                """,
                (sample_id, total_count, pop, count, percentage),
            )

    conn.commit()


def main() -> None:
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV file not found at {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)

    conn = sqlite3.connect(DB_PATH)
    try:
        init_db(conn)
        load_raw_data(conn, df)
        build_summary_table(conn)
    finally:
        conn.close()

    print(f"Database created at {DB_PATH}")


if __name__ == "__main__":
    main()

