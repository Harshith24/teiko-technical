# Teiko - Technical Assessemnt

Analysis of immune cell populations including data loading and summary statistics.

## Running the Code 

### Prerequisites

- Python 3.12+
- `cell-count.csv` in this directory (same folder as `load_data.py`)

### 1. Install dependencies

From the repository root:

```bash
pip install -r requirements.txt
```

### 2. Build the database

```bash
python3 load_data.py
```

This creates `cell-count.db` in the same directory and populates the tables from `cell-count.csv`.

### 3. Run the dashboard

```bash
streamlit run dashboard.py
```

In **GitHub Codespaces**, Streamlit may need to listen on all interfaces and disable browser auto-open:

```bash
streamlit run dashboard.py --server.address 0.0.0.0 --server.headless true
```

Then open the URL shown in the terminal (or use the “Ports” tab in Codespaces to open the forwarded port, usually 8501).

### Reproducing outputs

- **Database:** Re-run `python load_data.py` anytime to recreate `cell-count.db` from `cell-count.csv`.
- **Dashboard:** All figures and tables are computed from `cell-count.db`; re-running the steps above reproduces the same results.

---

## Relational Database Schema

The SQLite database uses a normalized 3NF with three tables. Total counts and relative frequencies are not stored; they are computed from `sample` when needed (e.g. in the dashboard).

### Tables

- **project** One row per study/project (`project_code`). 
- **subject** One row per subject: `subject_code`, `project_id` (FK), `condition`, `age`, `sex`, `treatment`, `response`. `(subject_code, project_id)` is unique. 
- **sample**  One row per sample: `sample_id` (unique), `subject_id` (FK), `sample_type`, `time_from_treatment_start`, and raw counts for `b_cell`, `cd8_t_cell`, `cd4_t_cell`, `nk_cell`, `monocyte`. 

### Design rationale

- Normalization Projects, subjects, and samples are separate entities with clear relationships. This avoids repeating subject/project metadata for every sample and keeps updates consistent.
- Foreign keys (`project_id`, `subject_id`, `sample_id`) enforce valid links and support joins for filtering (e.g. by condition, treatment, response).
- **3NF:** Every non-key attribute depends only on the primary key; no transitive dependencies. Totals and percentages are derived from sample in SQL; no summary table.

### Scaling (hundreds of projects, thousands of samples)

- Add indexes on frequently filtered/joined columns (e.g. `subject(project_id, condition, treatment, response)`, `sample(subject_id, time_from_treatment_start, sample_type)`) to keep queries fast as data grows.
- SQLite is fine for single-machine, read-heavy workloads at this scale. For much larger or concurrent write-heavy use, the same schema can be moved to PostgreSQL or another RDBMS with minimal query changes.
- The schema supports cross-project aggregations, time-series and baseline analyses, treatment/response and subgroup analyses, and on-the-fly computation of totals and relative frequencies from `sample` without storing redundant data.

---



### Design choices

I have a single script to parse the csv and load it into the DB so tha the DB can be recreated ith one command and no manyal SQL. Dashboard (streamlit) only reads the DB and not the csv directly so that the logic is using normalized tables. THis makes it easier to do analysis later. I used plotly to make he bboxplots and charts so users can zoom and inspect values. The requirements.txt lists python dependencies so the sme environment can be recreated. 

---

## Dashboard

After starting the app with:

```bash
streamlit run dashboard.py
```

open the URL printed in the terminal (e.g. **http://localhost:8501**). In GitHub Codespaces, use the forwarded URL for port 8501 (or the port Streamlit reports).

**Dashboard link (when running):** [http://localhost:8501](http://localhost:8501) (or the Codespaces port URL shown in the terminal or Ports tab.)


## MelanomaMales.sql File

I made this sql file to show my sql query for thiis question on the form: Considering Melanoma males, what is the average number of B cells for responders at time=0? Use two decimals (XXX.XX). The query just shows my throught process and is not meant to be executed with the other files and scripts. 
