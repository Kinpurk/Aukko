# Aukko

Aukko is a desktop app for creating fill-in-the-blank exercises from webpage text.

## Run

Install dependencies:

```powershell
py -m pip install -r requirements.txt
```

Start the app:

```powershell
py main.py
```

## How To Use

- Enter a text-heavy webpage URL and click `Start`.
- The app extracts suitable sentences and creates missing-word questions.
- Correctly answered sentences are saved in the left panel.
- Selenium is used only as an optional fallback for pages that need browser rendering.
