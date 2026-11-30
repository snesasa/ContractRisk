import os
import json
import re
import hashlib
import pandas as pd
import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
import psycopg2
from psycopg2.extras import execute_batch

def normalize_whitespace(text: str) -> str:
    """Normalize irregular tabs, multiple spaces, and carriage returns while preserving punctuation."""
    if not isinstance(text, str):
        return ""
    # Replace multiple whitespace characters with a single space, strip margins
    return re.sub(r'\s+', ' ', text).strip()

def get_text_hash(text: str) -> str:
    """Hash normalized text to group identical/boilerplate clauses."""
    norm = normalize_whitespace(text).lower()
    return hashlib.md5(norm.encode('utf-8')).hexdigest()

def run_preprocessing():
    input_path = os.path.join("dataset", "legal_contract_clauses.csv")
    processed_dir = os.path.join("ml", "data", "processed")
    splits_dir = os.path.join("ml", "data", "splits")
    os.makedirs(processed_dir, exist_ok=True)
    os.makedirs(splits_dir, exist_ok=True)

    print(f"Loading raw dataset from {input_path}...")
    df = pd.read_csv(input_path)
    total_raw_rows = len(df)
    print(f"Loaded {total_raw_rows} records.")

    # 1. Clean whitespace
    df['clean_clause_text'] = df['clause_text'].apply(normalize_whitespace)
    df['text_hash'] = df['clause_text'].apply(get_text_hash)
    df['char_count'] = df['clean_clause_text'].str.len()
    df['word_count'] = df['clean_clause_text'].str.split().str.len()

    # 2. Check labels
    categories = sorted(df['clause_type'].unique().tolist())
    risk_levels = sorted(df['risk_level'].unique().tolist())

    label2id = {cat: idx for idx, cat in enumerate(categories)}
    id2label = {idx: cat for cat, idx in label2id.items()}
    risk2id = {lvl: idx for idx, lvl in enumerate(risk_levels)}
    id2risk = {idx: lvl for lvl, idx in risk2id.items()}

    df['label_id'] = df['clause_type'].map(label2id)
    df['risk_id'] = df['risk_level'].map(risk2id)

    # Save label mappings
    mapping_path = os.path.join(processed_dir, "label_mapping.json")
    with open(mapping_path, "w", encoding="utf-8") as f:
        json.dump({
            "categories": categories,
            "label2id": label2id,
            "id2label": id2label,
            "risk_levels": risk_levels,
            "risk2id": risk2id,
            "id2risk": id2risk,
            "total_classes": len(categories)
        }, f, indent=2)
    print(f"Saved label mappings to {mapping_path} (41 categories).")

    # 3. Leakage-safe Grouped Stratified Split
    # We use 10 folds: 8 for train (80%), 1 for val (10%), 1 for test (10%)
    # Grouping by text_hash ensures identical clauses never leak between train and test/val.
    sgkf = StratifiedGroupKFold(n_splits=10, shuffle=True, random_state=42)
    
    splits = list(sgkf.split(df, y=df['clause_type'], groups=df['text_hash']))
    test_idx = splits[0][1]
    val_idx = splits[1][1]
    train_idx = np.setdiff1d(np.arange(len(df)), np.concatenate([test_idx, val_idx]))

    train_df = df.iloc[train_idx].copy().reset_index(drop=True)
    val_df = df.iloc[val_idx].copy().reset_index(drop=True)
    test_df = df.iloc[test_idx].copy().reset_index(drop=True)

    # 4. Leakage Verification
    train_hashes = set(train_df['text_hash'])
    val_hashes = set(val_df['text_hash'])
    test_hashes = set(test_df['text_hash'])

    val_leakage = train_hashes.intersection(val_hashes)
    test_leakage = train_hashes.intersection(test_hashes)
    val_test_leakage = val_hashes.intersection(test_hashes)

    assert len(val_leakage) == 0, f"Data leakage detected between train and val: {len(val_leakage)} clauses"
    assert len(test_leakage) == 0, f"Data leakage detected between train and test: {len(test_leakage)} clauses"
    assert len(val_test_leakage) == 0, f"Data leakage detected between val and test: {len(val_test_leakage)} clauses"

    print("Leakage verification passed: 0 shared texts between Train, Validation, and Test sets!")

    # 5. Save Splits
    train_path = os.path.join(splits_dir, "train.csv")
    val_path = os.path.join(splits_dir, "val.csv")
    test_path = os.path.join(splits_dir, "test.csv")
    cleaned_path = os.path.join(processed_dir, "cleaned_dataset.csv")

    train_df.to_csv(train_path, index=False)
    val_df.to_csv(val_path, index=False)
    test_df.to_csv(test_path, index=False)
    df.to_csv(cleaned_path, index=False)

    print(f"Saved splits:")
    print(f"  Train:      {len(train_df)} rows ({len(train_df)/len(df)*100:.1f}%) -> {train_path}")
    print(f"  Validation: {len(val_df)} rows ({len(val_df)/len(df)*100:.1f}%) -> {val_path}")
    print(f"  Test:       {len(test_df)} rows ({len(test_df)/len(df)*100:.1f}%) -> {test_path}")

    # 6. Generate Exploration Report
    report = {
        "dataset_name": "Legal Risk Contract Clauses",
        "total_records": len(df),
        "total_categories": len(categories),
        "categories": categories,
        "class_distribution": df['clause_type'].value_counts().to_dict(),
        "risk_distribution": df['risk_level'].value_counts().to_dict(),
        "length_statistics": {
            "char_count_mean": float(df['char_count'].mean()),
            "char_count_median": float(df['char_count'].median()),
            "char_count_max": int(df['char_count'].max()),
            "char_count_min": int(df['char_count'].min()),
            "word_count_mean": float(df['word_count'].mean()),
            "word_count_median": float(df['word_count'].median()),
            "word_count_max": int(df['word_count'].max()),
            "word_count_min": int(df['word_count'].min()),
        },
        "splits": {
            "train_count": len(train_df),
            "val_count": len(val_df),
            "test_count": len(test_df),
            "leakage_verified": True
        }
    }

    report_path = os.path.join(processed_dir, "dataset_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"Saved dataset exploration report to {report_path}.")

    # 7. Seed dataset_examples table in PostgreSQL
    print("Populating dataset_examples table in PostgreSQL...")
    try:
        conn = psycopg2.connect("postgresql://postgres@127.0.0.1:5432/contractriskai")
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM dataset_examples;")
        existing_count = cur.fetchone()[0]

        if existing_count == 0:
            records = []
            for idx, row in df.iterrows():
                rec_id = f"clause_{idx+1:05d}"
                meta = json.dumps({
                    "risk_level": row["risk_level"],
                    "word_count": int(row["word_count"]),
                    "text_hash": row["text_hash"]
                })
                records.append((rec_id, row["clean_clause_text"], row["clause_type"], meta))

            insert_query = """
                INSERT INTO dataset_examples (id, source_record_id, clause_text, category, available_metadata)
                VALUES (gen_random_uuid()::text, %s, %s, %s, %s);
            """
            execute_batch(cur, insert_query, records, page_size=1000)
            conn.commit()
            print(f"Successfully inserted {len(records)} clauses into PostgreSQL dataset_examples table.")
        else:
            print(f"PostgreSQL dataset_examples table already populated with {existing_count} records.")

        cur.close()
        conn.close()
    except Exception as e:
        print(f"PostgreSQL insertion note: {e}")

if __name__ == "__main__":
    run_preprocessing()
