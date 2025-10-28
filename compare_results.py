# compare_results.py
import argparse, pandas as pd

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a_prefix", required=True, help="e.g., none_ or bau_")
    ap.add_argument("--b_prefix", required=True, help="e.g., alt_")
    args = ap.parse_args()

    A = pd.read_csv(f"{args.a_prefix}sim_results_2020_2029.csv").sort_values("year")
    B = pd.read_csv(f"{args.b_prefix}sim_results_2020_2029.csv").sort_values("year")

    keys = ["mobile_usage_all","mobile_usage_retail","mobile_usage_corp",
            "churn_rate_all","avg_credit_all",
            "product_dsav_all","product_newcc_all"]
    keep = ["year"] + [c for c in keys if c in A.columns and c in B.columns]

    merged = A[keep].merge(B[keep], on="year", suffixes=("_A","_B"))
    for c in keys:
        if f"{c}_A" in merged and f"{c}_B" in merged:
            merged[f"delta_{c}"] = merged[f"{c}_B"] - merged[f"{c}_A"]
    print(merged.round(4).to_string(index=False))

if __name__ == "__main__":
    main()
