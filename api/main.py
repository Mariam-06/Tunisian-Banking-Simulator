from fastapi import FastAPI, HTTPException, APIRouter
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
from pathlib import Path

# Initialize FastAPI app and router
app = FastAPI()
router = APIRouter()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "agent_logs_2020_2029.csv"

# Enable CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

@router.get("/api/summary")  # Include the /api prefix directly here
def get_summary():
    if not DATA_PATH.exists():
        raise HTTPException(status_code=404, detail="CSV file not found")

    df = pd.read_csv(DATA_PATH)

    overview = {
        "totalAgents": len(df['agent_id'].unique()),
        "retailClients": int(len(df) * 0.85),
        "corporateClients": int(len(df) * 0.15),
        "regionsActive": df['governorate'].nunique()
    }

    monthly = df.groupby('year').agg({
        'agent_id': 'count',
        'churned': 'sum'
    }).reset_index().rename(columns={'agent_id': 'active', 'churned': 'churn'})

    return {
        "overview": overview,
        "monthly": monthly.to_dict(orient='records'),
        "regions": [],
        "channels": [],
        "products": []
    }

# ✅ Register router with the app
app.include_router(router)
