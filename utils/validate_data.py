import pandas as pd
import chardet

def detect_encoding(file_path):
    with open(file_path, 'rb') as f:
        result = chardet.detect(f.read())
    return result['encoding']

def validate_csv(file_path):
    try:
        encoding = detect_encoding(file_path)
        test_df = pd.read_csv(file_path, encoding=encoding, nrows=5)
        print(f"✅ Valid CSV: {file_path} (Encoding: {encoding})")
        return True
    except Exception as e:
        print(f"❌ Invalid CSV: {file_path}\nError: {str(e)}")
        return False

if __name__ == '__main__':
    files = [
        'data/synthetic_agents.csv',
        'data/tunisia economic.csv'
    ]
    for f in files:
        validate_csv(f)