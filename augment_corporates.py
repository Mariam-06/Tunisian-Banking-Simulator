# scripts/augment_corporates.py
import argparse, pandas as pd, numpy as np, re

LEGAL_FORMS = ["SARL","SUARL","SA","SAS"]
REG_ABBR = {
    "TUNIS":"TN","ARIANA":"AR","BEN_AROUS":"BA","MANOUBA":"MN","NABEUL":"NB","ZAGHOUAN":"ZG",
    "BIZERTE":"BZ","BEJA":"BJ","JENDOUBA":"JB","KEF":"KF","SILIANA":"SL","SOUSSE":"SS",
    "MONASTIR":"MS","MAHDIA":"MH","SFAX":"SX","KAIROUAN":"KR","KASSERINE":"KS","SIDI_BOUZID":"SB",
    "GAFSA":"GF","TOZEUR":"TZ","KEBILI":"KB","GABES":"GB","MEDENINE":"MD","TATAOUINE":"TT"
}
SECTOR_TOKENS = {
    "Manufacturing": ["Industries","Ateliers","Mécanique","Métal","Plastique","Textile"],
    "Construction":  ["BTP","Chantiers","Génie","Travaux","Immobilier"],
    "Trade":         ["Distribution","Commerce","Grossiste","Market","Import-Export"],
    "Services":      ["Services","Consulting","Solutions","Groupe","Holding"],
    "Agriculture":   ["Agri","Olive","Dattes","Agro","Filière"],
    "ICT":           ["Tech","Digital","Data","Cloud","Software"],
    "Finance":       ["Finance","Capital","Assur","Credit","Invest"],
    "Industry":      ["Indus","Énergie","Matériaux","Mines"]
}

def slugify(s):
    s = re.sub(r"[^A-Za-z0-9\- ]+", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def make_name(row):
    sec = row.get("SECTOR", "Services")
    gov = str(row.get("GOUVERNORAT", "TUNIS"))
    abbr = REG_ABBR.get(gov, "TN")
    base = np.random.choice(SECTOR_TOKENS.get(sec, ["Groupe"]))
    suffix = np.random.choice(["", " Plus", " Pro", " Global", " & Co."], p=[0.55,0.15,0.15,0.10,0.05])
    form = np.random.choice(LEGAL_FORMS, p=[0.55,0.20,0.20,0.05])
    return slugify(f"{base} {abbr}{suffix} {form}")

def ensure_unique(names):
    seen, out = {}, []
    for n in names:
        key = n.lower()
        if key not in seen:
            seen[key] = 1
            out.append(n)
        else:
            seen[key] += 1
            out.append(f"{n} - {seen[key]:03d}")
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp", help="Input CSV (e.g., data/synthetic_corporate.csv)")
    ap.add_argument("out", help="Output CSV (e.g., data/synthetic_corporate_aug.csv)")
    args = ap.parse_args()

    df = pd.read_csv(args.inp)
    if "CORP_ID" not in df.columns:
        df.insert(0, "CORP_ID", np.arange(1, len(df)+1, dtype=int))
    if "CORP_NAME" not in df.columns:
        names = [make_name(row) for _, row in df.iterrows()]
        df.insert(1, "CORP_NAME", ensure_unique(names))

    preferred = ["CORP_ID","CORP_NAME","SEGMENT","GOUVERNORAT","SECTOR","SIZE_BAND","employees",
                 "liquidity_ratio","credit_need","credit_line","exporter","digital_maturity",
                 "price_elasticity","svc_quality_sensitivity","relationship_depth","regional_presence",
                 "channel_preference","loyalty_score","trust"]
    cols = [c for c in preferred if c in df.columns] + [c for c in df.columns if c not in preferred]
    df = df[cols]
    df.to_csv(args.out, index=False, encoding="utf-8")
    print(f"✅ wrote {len(df):,} rows to {args.out}")

if __name__ == "__main__":
    main()
