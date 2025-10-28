import pandas as pd
import re
from typing import Dict, Union

def preprocess_econ_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    """
    Processes Tunisian economic data with robust error handling
    Returns DataFrame with standardized columns:
    - GDP: Produit Intérieur Brut (MD)
    - INFLATION: Inflation (%)
    - IPC: INDICE DES PRIX (2015=100)
    - GDP_GROWTH: Calculated percentage change
    """
    processed = raw_data.copy()
    
    # Normalize column names
    processed.columns = [col.strip() for col in processed.columns]
    
    # Convert Year column
    year_col = next((col for col in processed.columns if 'year' in col.lower()), None)
    if not year_col:
        raise ValueError(f"Year column not found. Available columns: {list(processed.columns)}")
    
    processed['YEAR'] = pd.to_datetime(processed[year_col], format='%Y')
    processed.set_index('YEAR', inplace=True)
    
    # Economic indicator mapping with regex patterns
    INDICATOR_MAP = {
        'GDP': r'produit.*intérieur.*brut',
        'INFLATION': r'inflation.*%',
        'IPC': r'indice.*prix.*consommation'
    }
    
    # Map indicators
    for target, pattern in INDICATOR_MAP.items():
        match_cols = [col for col in processed.columns 
                     if re.search(pattern, col, re.IGNORECASE)]
        if match_cols:
            processed[target] = processed[match_cols[0]].astype(float)
    
    # Calculate derived metrics
    if 'GDP' in processed.columns:
        processed['GDP_GROWTH'] = processed['GDP'].pct_change() * 100
    
    # Select and order final columns
    final_cols = ['GDP', 'INFLATION', 'IPC', 'GDP_GROWTH']
    return processed[final_cols].dropna()