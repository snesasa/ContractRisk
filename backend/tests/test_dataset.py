import os
import json
import pandas as pd
import pytest

def test_dataset_splits_exist():
    train_path = os.path.join("ml", "data", "splits", "train.csv")
    val_path = os.path.join("ml", "data", "splits", "val.csv")
    test_path = os.path.join("ml", "data", "splits", "test.csv")

    assert os.path.exists(train_path), "Train split missing"
    assert os.path.exists(val_path), "Validation split missing"
    assert os.path.exists(test_path), "Test split missing"

    df_train = pd.read_csv(train_path)
    df_val = pd.read_csv(val_path)
    df_test = pd.read_csv(test_path)

    total = len(df_train) + len(df_val) + len(df_test)
    assert total == 9447, f"Total split rows {total} does not equal raw count 9447"
    assert len(df_train) == 7557
    assert len(df_val) == 945
    assert len(df_test) == 945

def test_no_data_leakage():
    df_train = pd.read_csv(os.path.join("ml", "data", "splits", "train.csv"))
    df_val = pd.read_csv(os.path.join("ml", "data", "splits", "val.csv"))
    df_test = pd.read_csv(os.path.join("ml", "data", "splits", "test.csv"))

    train_hashes = set(df_train['text_hash'])
    val_hashes = set(df_val['text_hash'])
    test_hashes = set(df_test['text_hash'])

    assert len(train_hashes.intersection(val_hashes)) == 0, "Train and Val share identical clauses!"
    assert len(train_hashes.intersection(test_hashes)) == 0, "Train and Test share identical clauses!"
    assert len(val_hashes.intersection(test_hashes)) == 0, "Val and Test share identical clauses!"

def test_label_mapping():
    mapping_path = os.path.join("ml", "data", "processed", "label_mapping.json")
    assert os.path.exists(mapping_path), "label_mapping.json missing"

    with open(mapping_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["total_classes"] == 41
    assert len(data["categories"]) == 41
    assert len(data["label2id"]) == 41
    assert len(data["id2label"]) == 41
    assert data["risk_levels"] == ["high", "low", "medium"]
