from pathlib import Path
import pandas as pd
import zipfile

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 200

def load_data(file):
    suffix = Path(file.name).suffix.lower()
    if suffix not in {'.csv', '.xlsx'}:
        raise ValueError('Unsupported file format')
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    if size > MAX_FILE_BYTES:
        raise ValueError('File exceeds 20 MB limit')
    if not size:
        raise ValueError('File is empty')
    if suffix == '.csv':
        df = pd.read_csv(file, nrows=MAX_ROWS + 1)
    else:
        with zipfile.ZipFile(file) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(e.file_size for e in entries) > 100 * 1024 * 1024:
                raise ValueError('Excel archive exceeds expansion limits')
        file.seek(0)
        df = pd.read_excel(file, nrows=MAX_ROWS + 1, engine='openpyxl')
    if any(len(str(column)) > 128 for column in df.columns):
        raise ValueError('Column names must be at most 128 characters')
    if df.empty:
        raise ValueError('Dataset must contain at least one data row')
    if len(df) > MAX_ROWS or len(df.columns) > MAX_COLUMNS:
        raise ValueError('Dataset exceeds 100,000 rows or 200 columns')
    return df
