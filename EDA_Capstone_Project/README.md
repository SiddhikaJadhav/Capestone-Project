# Indian E-Commerce Transaction Analysis — EDA Capstone

## Included deliverables
- `notebooks/capstone-eda.ipynb` — full EDA notebook with cleaning, visualizations, statistical tests and business impact calculations.
- `scripts/data_cleaning.py` — chunked, reusable cleaning pipeline for the 2M-row CSV.
- `data/ecommerce-transactions-cleaned.csv` — cleaned 2,000,801-row dataset (available separately in the delivery files).
- `reports/data-cleaning-report.pdf` — 3-page data quality and cleaning report.
- `reports/eda-report.pdf` — 6-page EDA report with actual dataset findings and charts.
- `reports/executive-summary.pdf` — 1-page executive summary with quantified scenarios.
- `visualizations/` — six PNG charts.
- `.gitignore`, `requirements.txt`.

## Run the cleaning pipeline
```bash
pip install -r requirements.txt
python scripts/data_cleaning.py --input /path/to/ecommerce-transactions-raw.csv --output data/ecommerce-transactions-cleaned.csv --chunksize 100000
```
The script reads the raw file in chunks, calculates category medians in a first pass, then cleans and writes the output in a second pass.

## Open the notebook
Open `notebooks/capstone-eda.ipynb` in Jupyter or upload it to Google Colab. Set `DATA_PATH` to the location of the raw CSV (or update it to the cleaned CSV if you want to analyze the cleaned records).

## Actual data findings
The supplied file contains 2,030,000 rows and 30 columns. The cleaning output contains 2,000,801 rows after removing 29,199 duplicate non-null transaction IDs. The actual cleaned dataset return rate is about 15.03%, total revenue using the assignment formula is about ₹1,230.999 crore, and the top two states contribute about 27.04% of revenue. These results differ from some business-context hypotheses in the assignment; see the EDA report.

## Important assumptions and limitations
- On-time delivery uses a 5-day proxy because no official SLA is included.
- Interstate/intrastate is a rough proxy, not actual distance.
- Revenue uses `final_price × quantity × 1.18` as stated in the assignment.
- True profit margin cannot be calculated because `cost_of_goods` is absent.
- COD savings and revenue uplift are scenarios, not guaranteed results.
- Large data files are excluded from Git. Upload the cleaned dataset to Google Drive and share the folder with faculty.

## GitHub setup
```bash
git init
git add .
git commit -m "Add Indian e-commerce EDA capstone"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/eda-capstone-indian-ecommerce.git
git push -u origin main
```
