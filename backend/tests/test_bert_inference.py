import os
import json
import pytest
from ml.inference.classifier import ContractClauseClassifier, get_classifier

def test_model_checkpoint_and_eval_report_exist():
    model_dir = os.path.join("ml", "models", "bert_contract_classifier")
    report_path = os.path.join("ml", "evaluation", "test_evaluation_report.json")
    conf_path = os.path.join("ml", "evaluation", "confusion_matrix.json")

    assert os.path.exists(model_dir), "Trained model directory missing"
    assert os.path.exists(os.path.join(model_dir, "config.json")), "Model config.json missing"
    assert os.path.exists(report_path), "Evaluation report missing"
    assert os.path.exists(conf_path), "Confusion matrix missing"

    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)
    assert report["test_results"]["accuracy"] > 0.0
    assert "per_class_metrics" in report

def test_classifier_inference():
    clf = get_classifier()
    assert clf.is_ready(), "Classifier failed to load"

    # Governing Law sample
    res_law = clf.predict("This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware.")
    assert res_law["predicted_category"] != "Unclassified"
    assert 0.0 <= res_law["confidence"] <= 1.0
    assert res_law["predicted_category_id"] >= 0
    assert "model_version" in res_law

    # Anti-Assignment sample
    res_assign = clf.predict("Neither party may assign or transfer this Agreement without the prior written consent of the other party.")
    assert res_assign["predicted_category"] != "Unclassified"
    assert 0.0 <= res_assign["confidence"] <= 1.0

    # Empty input handling
    res_empty = clf.predict("   ")
    assert res_empty["predicted_category"] == "Other"
    assert res_empty["confidence"] == 0.0
    assert res_empty["is_confident"] is False

def test_classifier_batch():
    clf = get_classifier()
    results = clf.predict_batch([
        "This Agreement shall be effective as of January 1, 2025.",
        "In no event shall either party be liable for any consequential or indirect damages."
    ])
    assert len(results) == 2
    assert all("predicted_category" in r and "confidence" in r for r in results)
