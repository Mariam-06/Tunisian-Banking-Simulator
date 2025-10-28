# analyze_regions.py
import pandas as pd
import argparse

def load_logs(prefix):
    df = pd.read_csv(f"{prefix}agent_logs_2020_2029.csv")
    # guard: some runs prefix logs with r0_
    try:
        r0 = pd.read_csv(f"{prefix}r0_agent_logs_2020_2029.csv")
        if len(r0) > len(df): df = r0
    except Exception:
        pass
    return df

def kpis(df, year, gov):
    d = df[(df['year']==year) & (df['governorate']==gov)]
    if d.empty: return None
    out = {}
    out['n'] = len(d)
    out['satisfaction_mean'] = d['satisfaction'].mean()
    out['churn_rate'] = d['churned'].mean()
    out['mobile_usage_mean'] = d['channel_mobile_share'].mean()
    out['dsav_adoption'] = d['products'].str.contains('DigitalSavings').mean()
    out['splus_adoption'] = d['products'].str.contains('SavingsPlus').mean()
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2027)
    ap.add_argument("--gov", default="SOUSSE")
    ap.add_argument("--a_prefix", default="none_")
    ap.add_argument("--b_prefix", default="alt_")
    args = ap.parse_args()

    A = load_logs(args.a_prefix)
    B = load_logs(args.b_prefix)

    ka = kpis(A, args.year, args.gov)
    kb = kpis(B, args.year, args.gov)

    print(f"Region={args.gov}, Year={args.year}")
    print("A:", args.a_prefix, ka)
    print("B:", args.b_prefix, kb)
    if ka and kb:
        print("Delta (B - A):", {k: round(kb[k]-ka[k],4) for k in ka if k in kb and k!='n'})

if __name__ == "__main__":
    main()
