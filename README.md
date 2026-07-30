# Outflow Decoder v2.0

Enterprise Financial Reconciliation – Phase 2

Professional Flask application with full validation, column-alias engine, live progress, and clear diagnostics.

## What changed in v2.0

- **Column Alias Engine** – automatically recognises `Name 1`, `Employee Name`, `Mandate Number`, etc.
- **Precise error messages** – every failure tells you *what*, *where*, and *how to fix it*
- **Live processing progress** – stage-by-stage feedback
- **Balance validation** – shows whether totals reconcile
- **Processing summary** – records, match rate, duplicates, timing
- **No more generic “Something went wrong”**

Business logic, matching algorithm and output workbook structure are **unchanged**.

## Required Input

| Sheet            | Logical columns                          |
|------------------|------------------------------------------|
| `statement`      | Unique ID, Outflow                       |
| `Remita_outflow` | Unique ID, Name, Mandate No              |

Many name variants are accepted automatically.

## Local Run

```bash
cd outflow_decoder_v2
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export SECRET_KEY="long-random-string"
export APP_USERNAME="aluko_femi"
export APP_PASSWORD="5881aluko"

python app.py
```

## Deploy to Render

1. Push this folder to GitHub
2. Render → New → Blueprint
3. After deploy, set Environment variables:
   - `APP_USERNAME` = `aluko_femi`
   - `APP_PASSWORD` = `5881aluko`
4. Redeploy

## Output

`Decoded_Outflow_Report.xlsx` with sheets:

1. Matched_Decoded
2. Unmatched_Undecoded
3. Duplicate_Names
4. Duplicate_Unique_IDs
