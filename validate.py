"""Print the numbers needed for QUALITY_REPORT.md."""
import pandas as pd

df = pd.read_csv("books.csv", dtype={"upc": str})

print("Rows:", len(df))
print("\nNull rate per column (%):")
print((df.isna().mean() * 100).round(2))

checks = {
    "unique product_url": df["product_url"].is_unique,
    "unique upc": df["upc"].is_unique,
    "rating in 1..5": df["rating"].between(1, 5).all(),
    "price > 0": (df["price_gbp"] > 0).all(),
    "stock_count >= 0": (df["stock_count"] >= 0).all(),
    "num_reviews >= 0": (df["num_reviews"] >= 0).all(),
    "no stray currency/encoding chars in title/category": not df[["title", "category"]].apply(
        lambda s: s.str.contains("Â|£", regex=True)).any().any(),
}
print("\nChecks:")
for name, ok in checks.items():
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")

print("\nCategory counts:")
print(df["category"].value_counts())

print("\nRandom sample to hand-check against the live site:")
print(df.sample(10, random_state=1).to_string())