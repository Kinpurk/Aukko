# Aukko

Aukko is a desktop app for creating fill-in-the-blank exercises from webpage text.

## Run

Install dependencies on Windows PowerShell:

```powershell
py -m pip install -r requirements.txt
```

Install dependencies on Linux or macOS:

```bash
python3 -m pip install -r requirements.txt
```

Start the app on Windows PowerShell:

```powershell
py main.py
```

Start the app on Linux or macOS:

```bash
python3 main.py
```

## Tests

Run automated tests on Windows PowerShell:

```powershell
py scripts/run_tests.py
```

Run automated tests on Linux or macOS:

```bash
python3 scripts/run_tests.py
```

## How To Use

- Enter a text-heavy webpage URL and click `Start`.
- The app extracts suitable sentences and creates missing-word questions.
- Correctly answered sentences are saved in the left panel.
- Selenium is used only as an optional fallback for pages that need browser rendering.
