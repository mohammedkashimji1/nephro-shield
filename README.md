# NephroShield

[**Open the live demo ↗**](https://mohammedkashimji1.github.io/projects/nephro-shield/) · [All project demos](https://mohammedkashimji1.github.io/projects/)

Compare precomputed model outputs for five fictional cases. This read-only demo accepts no patient data and is not intended for clinical use.

Created by [Mohammed Kashimji](https://github.com/mohammedkashimji1)

NephroShield is a Python research prototype for exploring renal function estimates and medication review using five built-in ward and ICU cases. Its ShiftPass module turns a case into an I-PASS handoff, multilingual handout or FHIR R4 bundle.

> **Use synthetic data only.** This prototype has no authentication or clinical validation. Keep the server on localhost. Do not enter real patient details or use its recommendations for patient care.

## Try a sample case

The CLI and API use the Python standard library and SQLite. They were tested with Python 3.12. Run the commands from the repository root. On Windows, you can use `py` in place of `python3`.

```bash
python3 cli.py list-ward
python3 cli.py formulary
python3 cli.py audit case_1_sarcopenic_afib --format ipass
python3 cli.py audit case_1_sarcopenic_afib --format fhir
```

The first command lists the five sample cases and their IDs. The second lists the 30 formulary entries. Substitute a different case ID in either audit command to compare outputs.

| Output | Value for `--format` |
| --- | --- |
| Review summary | `text` (default) |
| Complete evaluation | `json` |
| Shift handoff in Markdown | `ipass` |
| FHIR R4 bundle in JSON | `fhir` |
| Handout in English, Hindi or Kannada | `handout-en`, `handout-hi`, `handout-kn` |

## Run the local API

```bash
python3 server.py --host 127.0.0.1 --port 8765
```

Open the [health endpoint](http://127.0.0.1:8765/api/health) to check the service. A fresh database reports five cases and 30 formulary entries. Press Ctrl+C to stop the server.

| GET endpoint | Response |
| --- | --- |
| `/api/formulary` | Medication entries |
| `/api/patients` | Demo cases and evaluations |
| `/api/patients/{id}` | A single case with its evaluation |
| `/api/fhir/{id}` | A FHIR bundle for the selected case |

The repository includes the CLI and backend. The optional HTML frontend is absent, so opening `/` returns a JSON service status. The server accepts a separate HTML file through `--ui`.

## Code and storage

- [engine.py](engine.py) contains the model calculations, formulary, handoff templates and export logic.
- [db.py](db.py) seeds the example cases and manages SQLite storage. By default, both interfaces use `nephroguard_v3.db` in the system temporary directory.
- [cli.py](cli.py) provides the commands above. [server.py](server.py) exposes the HTTP endpoints and accepts `--db` for a separate database.
