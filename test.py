import numpy as np
import pandas as pd

# --------------------------- MATERIALITY LOGIC ---------------------------

# The lookup table used to determine the Base and Percentage based on the Benchmark size
MATERIALITY_BRACKETS = [
    {"lower": 0, "upper": 100000.0, "base": 2500, "pct": 0.02},
    {"lower": 100000, "upper": 500000.0, "base": 5000, "pct": 0.02},
    {"lower": 500000, "upper": 1000000.0, "base": 10000, "pct": 0.01},
    {"lower": 1000000, "upper": 5000000.0, "base": 16000, "pct": 0.009},
    {"lower": 5000000, "upper": 50000000.0, "base": 28000, "pct": 0.007},
    {"lower": 50000000, "upper": 500000000.0, "base": 88000, "pct": 0.006},
    {"lower": 500000000, "upper": np.inf, "base": 185000, "pct": 0.005},
]

def calculate_materiality(benchmark: float) -> float:
    """
    Applies the bracket logic to the chosen benchmark.
    Returns Planning Materiality rounded down to the nearest 1,000.
    """
    if benchmark <= 0:
        return 0.0
    for row in MATERIALITY_BRACKETS:
        if row["lower"] < benchmark <= row["upper"]:
            materiality = row["base"] + (row["pct"] * benchmark)
            return float((materiality // 1000) * 1000)  # Round down to nearest 1,000
    return 0.0

def perform_materiality_calculation(tb_df: pd.DataFrame) -> dict:
    """
    Scans TB for Revenue and Assets, determines the benchmark, 
    and calculates all audit thresholds.
    """
    df = tb_df.copy()
    df.columns = df.columns.str.strip()

    # Ensure AMOUNTS is numeric for calculation
    if 'AMOUNTS' not in df.columns:
        return {"error": "AMOUNTS column missing in TB"}

    df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce').fillna(0)
    print(df.head())
    df['Type_lower'] = df.get('Type', '').astype(str).str.lower()
    df['GL_Title_lower'] = df.get('ACCOUNT_DESCRIPTION', '').astype(str).str.lower()

    amt = df['AMOUNTS'].abs()  # Use absolute values for benchmark

    # 1. Calculate Total Revenue
    revenue_mask = df['Type_lower'].str.contains('revenue|grant', na=False)
    print(revenue_mask.head())
    total_revenue = amt[revenue_mask].sum()

    # 2. Calculate Total Assets
    asset_mask = df['Type_lower'].str.contains('asset', na=False)
    print(asset_mask.head())
    total_assets = amt[asset_mask].sum()

    # 3. Identify and Exclude Land/CIP from Assets
    exclude_keywords = ['land', 'cip', 'construction in progress', 'construction in process', 'inter fund receivable']
    exclude_mask = asset_mask & df['GL_Title_lower'].str.contains('|'.join(exclude_keywords), case=False, na=False)
    land_cip_amount = amt[exclude_mask].sum()

    # 4. Final Benchmark Determination (Higher of Revenue or Adjusted Assets)
    total_assets_adjusted = total_assets - land_cip_amount
    benchmark = max(total_revenue, total_assets_adjusted)

    # 5. Calculate Planning Materiality and derivative thresholds
    planning_materiality = calculate_materiality(benchmark)
    tolerable_misstatement = 0.75 * planning_materiality
    individual_significance = tolerable_misstatement / 3
    trivial_level = 0.05 * planning_materiality

    return {
        "total_revenue": float(total_revenue),
        "total_assets": float(total_assets),
        "land_cip_amount": float(land_cip_amount),
        "total_assets_adjusted": float(total_assets_adjusted),
        "benchmark": float(benchmark),
        "planning_materiality": float(planning_materiality),
        "tolerable_misstatement": float(tolerable_misstatement),
        "individual_significance": float(individual_significance),
        "trivial_level": float(trivial_level),
    }


data = r"/home/moksha/Documents/Capital_asset/uploaded_data/leland_house_20260324/06-30-2025/TB_3.xlsx"
test_df = pd.read_excel(data)
# Ensure AMOUNTS is numeric
# --- 2. Run the Functions ---
# (Ensure the functions calculate_materiality and perform_materiality_calculation are defined)
results = perform_materiality_calculation(test_df)

# --- 3. Print Results in a Readable Way ---
print("--- MATERIALITY TEST RESULTS ---")
print(f"Total Revenue:           ${results['total_revenue']:,.2f}")
print(f"Total Assets (Gross):    ${results['total_assets']:,.2f}")
print(f"Excluded (Land/CIP):     ${results['land_cip_amount']:,.2f}")
print(f"Adjusted Assets:         ${results['total_assets_adjusted']:,.2f}")
print("-" * 30)
print(f"Chosen Benchmark:        ${results['benchmark']:,.2f}")
print(f"Planning Materiality:    ${results['planning_materiality']:,.2f}")
print(f"Tolerable Misstatement:  ${results['tolerable_misstatement']:,.2f}")
print(f"Indiv. Significance:     ${results['individual_significance']:,.2f}")
print(f"Trivial Level:           ${results['trivial_level']:,.2f}")