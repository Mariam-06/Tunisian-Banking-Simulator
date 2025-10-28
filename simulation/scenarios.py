SCENARIOS = {
    'baseline': {
        'label': 'Baseline Projection',
        'modifications': {}
    },
    'high_inflation': {
        'label': 'High Inflation (10%+)',
        'modifications': {
            'Inflation (%)': lambda x: x + 5,
            'GDP_growth': lambda x: x - 0.02
        }
    }
}

def apply_scenario(econ_data, scenario_name):
    """Modify economic data for scenario testing"""
    scenario = SCENARIOS[scenario_name]
    modified = econ_data.copy()
    
    for col, modifier in scenario['modifications'].items():
        modified[col] = modified[col].apply(modifier)
    
    return modified