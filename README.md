# Zippto Night Owl: are late-night orders making or losing money?
Nights lose ₹21.52 per order (day: +₹97.17). Report and CFO memo: `docs/report.pdf`. Answers with queries: `docs/answers.md`.

## Reproduce
Unzip the competition dataset's CSV and JSON files into `data/`, then:

    pip install duckdb pandas numpy scipy tabulate reportlab pyarrow
    python run.py && python analysis.py && python report.py

## Dashboard
    pip install -r requirements.txt
    streamlit run app.py
