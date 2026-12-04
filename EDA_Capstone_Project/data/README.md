# Data files

`ecommerce-transactions-cleaned.csv` is the cleaned 2,000,801-row dataset generated from the supplied raw CSV.

A compressed copy `ecommerce-transactions-cleaned.csv.gz` is also provided in the working folder. It can be loaded directly with pandas:
```python
df = pd.read_csv("ecommerce-transactions-cleaned.csv.gz")
```

The raw source CSV is not copied into this repository. Keep large CSV files out of ordinary Git commits; upload them to the shared Google Drive folder instead.
