# aggregate_by_region.py
import pandas as pd
from pathlib import Path

IN = Path("agent_logs_2020_2029.csv")
OUT = Path("region_aggregates_2020_2029.csv")

def has_product(s, name):
    return s.fillna("").astype(str).str.contains(fr'(?:^|,){name}(?:,|$)', regex=True)

def main():
    df = pd.read_csv(IN)
    # safe booleans
    df['churned'] = df['churned'].astype(bool)
    if 'channel_mobile_share' not in df.columns:
        # fallback if needed
        df['channel_mobile_share'] = (df['channel'].astype(str).str.lower() == 'mobile').astype(float)

    # active for product adoption
    active = df[~df['churned']].copy()
    active['newcc'] = has_product(active['products'], 'NewCreditCard').astype(float)
    active['dsav']  = has_product(active['products'], 'DigitalSavings').astype(float)

    base = df.groupby(['year','governorate','segment']).agg(
        avg_credit=('credit_need','mean'),
        mobile_usage=('channel_mobile_share','mean'),
        churn_rate=('churned','mean'),
        n=('agent_id','count')
    )
    prod = active.groupby(['year','governorate','segment']).agg(
        product_newcc=('newcc','mean'),
        product_dsav=('dsav','mean')
    )
    out = base.join(prod, how='left').reset_index()
    out.to_csv(OUT, index=False)
    print(f"wrote {OUT} with {len(out):,} rows")

if __name__ == "__main__":
    main()
