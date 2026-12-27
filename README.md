# Zippto Night Owl

Are late-night orders making or losing money? **Losing Rs 21.52 per night order** (day: +97.17).

- Report: [docs/report.pdf](docs/report.pdf)
- CFO memo: [docs/cfo_memo.pdf](docs/cfo_memo.pdf)
- Live dashboard: https://zippto-night-owl-rsvsbzuqgcsgwsnxxzaahu.streamlit.app
- SQL: [sql/](sql/)

## Run it
```bash
pip install -r requirements.txt playwright matplotlib
# unzip the dataset into data/
python run.py data
python analysis/experiment.py
python analysis/bonus.py
python analysis/crosscheck.py data
playwright install chromium && python analysis/make_docs.py
streamlit run app.py
```
`app_data/` and `outputs/` are committed so the dashboard runs without the raw files.
