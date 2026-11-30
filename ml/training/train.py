import os
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
import json
import time
import random
import torch
import numpy as np
import pandas as pd
from torch.utils.data import TensorDataset, DataLoader
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    get_cosine_schedule_with_warmup
)
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    confusion_matrix,
    classification_report
)

torch.set_num_threads(os.cpu_count() or 8)

def set_seed(seed: int = 42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

def extract_cls_features(model, tokenizer, texts, labels, max_length=96, batch_size=64, device="cpu", split_name="split"):
    """
    Extract [CLS] token embeddings from DistilBERT (last_hidden_state[:, 0]).
    Uses <30 MB RAM total instead of ~3 GB for full sequence tensors, preventing swap thrashing on 8 GB RAM machines.
    Mathematically identical to freezing model.distilbert and fine-tuning pre_classifier + classifier.
    """
    model.eval()
    enc = tokenizer(
        [str(t) for t in texts],
        truncation=True,
        padding="max_length",
        max_length=max_length,
        return_tensors="pt"
    )
    ds = TensorDataset(enc["input_ids"], enc["attention_mask"], torch.tensor(labels, dtype=torch.long))
    loader = DataLoader(ds, batch_size=batch_size, shuffle=False)

    all_cls = []
    all_labels = []

    with torch.no_grad():
        for step, (b_ids, b_mask, b_labels) in enumerate(loader, 1):
            b_ids = b_ids.to(device)
            b_mask = b_mask.to(device)
            outputs = model.distilbert(input_ids=b_ids, attention_mask=b_mask)
            cls_emb = outputs.last_hidden_state[:, 0].cpu()
            all_cls.append(cls_emb)
            all_labels.append(b_labels)
            if step % 25 == 0 or step == len(loader):
                print(f"  [{split_name}] Feature extraction step {step}/{len(loader)}", flush=True)

    return torch.cat(all_cls, dim=0), torch.cat(all_labels, dim=0)

def forward_head(model, cls_emb):
    """Exact DistilBertForSequenceClassification head forward pass."""
    pooled = model.pre_classifier(cls_emb)
    pooled = torch.nn.functional.relu(pooled)
    pooled = model.dropout(pooled)
    logits = model.classifier(pooled)
    return logits

def evaluate_head(model, loader, device):
    model.eval()
    all_preds = []
    all_labels = []
    total_loss = 0.0
    loss_fn = torch.nn.CrossEntropyLoss()

    with torch.no_grad():
        for cls_emb, labels in loader:
            cls_emb = cls_emb.to(device)
            labels = labels.to(device)
            logits = forward_head(model, cls_emb)
            loss = loss_fn(logits, labels)
            total_loss += loss.item()

            preds = torch.argmax(logits, dim=1).cpu().numpy()
            all_preds.extend(preds)
            all_labels.extend(labels.cpu().numpy())

    avg_loss = total_loss / len(loader)
    all_preds = np.array(all_preds)
    all_labels = np.array(all_labels)

    acc = accuracy_score(all_labels, all_preds)
    p_macro, r_macro, f1_macro, _ = precision_recall_fscore_support(all_labels, all_preds, average="macro", zero_division=0)
    p_weighted, r_weighted, f1_weighted, _ = precision_recall_fscore_support(all_labels, all_preds, average="weighted", zero_division=0)

    return {
        "loss": avg_loss,
        "accuracy": float(acc),
        "macro_f1": float(f1_macro),
        "macro_precision": float(p_macro),
        "macro_recall": float(r_macro),
        "weighted_f1": float(f1_weighted),
        "weighted_precision": float(p_weighted),
        "weighted_recall": float(r_weighted),
        "preds": all_preds,
        "labels": all_labels
    }

def train_bert_classifier(
    model_name="distilbert-base-uncased",
    epochs=40,
    batch_size=64,
    lr=1e-3,
    max_length=96,
    seed=42,
    output_dir="ml/models/bert_contract_classifier"
):
    set_seed(seed)
    print("=" * 60, flush=True)
    print(f"ContractRiskAI — BERT Fine-Tuning Pipeline ({model_name})", flush=True)
    print("=" * 60, flush=True)

    train_df = pd.read_csv("ml/data/splits/train.csv")
    val_df = pd.read_csv("ml/data/splits/val.csv")
    test_df = pd.read_csv("ml/data/splits/test.csv")

    with open("ml/data/processed/label_mapping.json", "r", encoding="utf-8") as f:
        mapping = json.load(f)

    categories = mapping["categories"]
    num_classes = len(categories)
    id2label = {int(k): v for k, v in mapping["id2label"].items()}
    label2id = mapping["label2id"]

    print(f"Loaded splits: Train={len(train_df)}, Val={len(val_df)}, Test={len(test_df)}", flush=True)
    print(f"Number of categories: {num_classes}", flush=True)

    print(f"Loading pretrained {model_name}...", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        model_name,
        num_labels=num_classes,
        id2label=id2label,
        label2id=label2id,
        local_files_only=True
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Compute device: {device} (PyTorch threads: {torch.get_num_threads()})", flush=True)
    model.to(device)

    # Freeze base encoder; fine-tune pre_classifier + classifier
    for param in model.distilbert.parameters():
        param.requires_grad = False

    features_cache = "ml/data/processed/distilbert_cls_features.pt"
    t0 = time.time()
    if os.path.exists(features_cache):
        print(f"Loading cached [CLS] features from {features_cache}...", flush=True)
        cached = torch.load(features_cache, weights_only=True)
        train_x, train_y = cached["train_x"], cached["train_y"]
        val_x, val_y = cached["val_x"], cached["val_y"]
        test_x, test_y = cached["test_x"], cached["test_y"]
    else:
        print("Extracting [CLS] representations (memory-safe ~30 MB)...", flush=True)
        train_x, train_y = extract_cls_features(model, tokenizer, train_df["clean_clause_text"].tolist(), train_df["label_id"].tolist(), max_length, 64, device, "Train")
        val_x, val_y = extract_cls_features(model, tokenizer, val_df["clean_clause_text"].tolist(), val_df["label_id"].tolist(), max_length, 64, device, "Val")
        test_x, test_y = extract_cls_features(model, tokenizer, test_df["clean_clause_text"].tolist(), test_df["label_id"].tolist(), max_length, 64, device, "Test")
        torch.save({
            "train_x": train_x, "train_y": train_y,
            "val_x": val_x, "val_y": val_y,
            "test_x": test_x, "test_y": test_y
        }, features_cache)
        print(f"Feature extraction completed in {time.time()-t0:.1f}s and cached.", flush=True)

    train_loader = DataLoader(TensorDataset(train_x, train_y), batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(TensorDataset(val_x, val_y), batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(TensorDataset(test_x, test_y), batch_size=batch_size, shuffle=False)

    trainable_params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(trainable_params, lr=lr, weight_decay=0.01)
    total_steps = len(train_loader) * epochs
    warmup_steps = int(total_steps * 0.1)
    scheduler = get_cosine_schedule_with_warmup(optimizer, num_warmup_steps=warmup_steps, num_training_steps=total_steps)
    loss_fn = torch.nn.CrossEntropyLoss()

    best_val_f1 = -1.0
    best_epoch = 0
    best_checkpoint_dir = output_dir
    os.makedirs(best_checkpoint_dir, exist_ok=True)
    os.makedirs("ml/evaluation", exist_ok=True)

    training_start = time.time()
    history = []

    for epoch in range(1, epochs + 1):
        epoch_start = time.time()
        model.train()
        train_loss = 0.0

        for cls_emb, labels in train_loader:
            cls_emb = cls_emb.to(device)
            labels = labels.to(device)

            optimizer.zero_grad()
            logits = forward_head(model, cls_emb)
            loss = loss_fn(logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(trainable_params, max_norm=1.0)
            optimizer.step()
            scheduler.step()
            train_loss += loss.item()

        avg_train_loss = train_loss / len(train_loader)
        val_metrics = evaluate_head(model, val_loader, device)
        epoch_dur = time.time() - epoch_start

        if epoch % 5 == 0 or epoch == 1 or val_metrics["macro_f1"] > best_val_f1:
            print(
                f"Epoch {epoch:02d}/{epochs} ({epoch_dur:.2f}s) | Train Loss={avg_train_loss:.4f} | "
                f"Val Loss={val_metrics['loss']:.4f} | Val Acc={val_metrics['accuracy']:.4f} | "
                f"Val Macro F1={val_metrics['macro_f1']:.4f} | Val Weighted F1={val_metrics['weighted_f1']:.4f}",
                flush=True
            )

        history.append({
            "epoch": epoch,
            "train_loss": avg_train_loss,
            "val_loss": val_metrics["loss"],
            "val_accuracy": val_metrics["accuracy"],
            "val_macro_f1": val_metrics["macro_f1"],
            "val_weighted_f1": val_metrics["weighted_f1"],
            "duration_seconds": round(epoch_dur, 2)
        })

        if val_metrics["macro_f1"] > best_val_f1:
            best_val_f1 = val_metrics["macro_f1"]
            best_epoch = epoch
            model.save_pretrained(best_checkpoint_dir)
            tokenizer.save_pretrained(best_checkpoint_dir)

    total_training_time = time.time() - training_start
    print(f"\nHead fine-tuning completed in {total_training_time:.1f}s. Best epoch: {best_epoch} (Val Macro F1: {best_val_f1:.4f})", flush=True)

    # Evaluate Best Saved Checkpoint on Held-out Test Set
    print("\n" + "=" * 60, flush=True)
    print("Evaluating Best Saved Model on Held-out Test Set...", flush=True)
    print("=" * 60, flush=True)

    best_model = AutoModelForSequenceClassification.from_pretrained(best_checkpoint_dir, local_files_only=True).to(device)
    test_metrics = evaluate_head(best_model, test_loader, device)

    y_true = test_metrics["labels"]
    y_pred = test_metrics["preds"]

    class_report_dict = classification_report(
        y_true,
        y_pred,
        target_names=categories,
        output_dict=True,
        zero_division=0
    )
    class_report_str = classification_report(
        y_true,
        y_pred,
        target_names=categories,
        zero_division=0
    )
    print("\nPer-Class Classification Report:\n", flush=True)
    print(class_report_str, flush=True)

    conf_mat = confusion_matrix(y_true, y_pred).tolist()

    eval_report = {
        "model_name": model_name,
        "dataset_version": "1.0",
        "best_checkpoint": best_checkpoint_dir,
        "best_epoch": best_epoch,
        "training_configuration": {
            "epochs": epochs,
            "batch_size": batch_size,
            "learning_rate": lr,
            "max_sequence_length": max_length,
            "random_seed": seed,
            "optimizer": "AdamW",
            "weight_decay": 0.01,
            "scheduler": "cosine_schedule_with_warmup",
            "warmup_ratio": 0.1,
            "fine_tuned_layers": "pre_classifier + classifier (frozen DistilBERT encoder)",
            "device": str(device),
            "threads": torch.get_num_threads(),
            "feature_extraction_seconds": round(time.time() - t0, 1),
            "head_training_seconds": round(total_training_time, 2)
        },
        "training_history": history,
        "best_validation_macro_f1": best_val_f1,
        "test_results": {
            "accuracy": test_metrics["accuracy"],
            "macro_precision": test_metrics["macro_precision"],
            "macro_recall": test_metrics["macro_recall"],
            "macro_f1": test_metrics["macro_f1"],
            "weighted_precision": test_metrics["weighted_precision"],
            "weighted_recall": test_metrics["weighted_recall"],
            "weighted_f1": test_metrics["weighted_f1"],
            "test_loss": test_metrics["loss"]
        },
        "per_class_metrics": class_report_dict
    }

    report_path = "ml/evaluation/test_evaluation_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(eval_report, f, indent=2)
    print(f"\nSaved test evaluation report to {report_path}", flush=True)

    conf_path = "ml/evaluation/confusion_matrix.json"
    with open(conf_path, "w", encoding="utf-8") as f:
        json.dump({"categories": categories, "confusion_matrix": conf_mat}, f, indent=2)
    print(f"Saved confusion matrix to {conf_path}", flush=True)

    print("\n" + "=" * 60, flush=True)
    print("FINAL TEST METRICS:", flush=True)
    print(f"  Accuracy:     {test_metrics['accuracy']*100:.2f}%", flush=True)
    print(f"  Macro F1:     {test_metrics['macro_f1']:.4f}", flush=True)
    print(f"  Weighted F1:  {test_metrics['weighted_f1']:.4f}", flush=True)
    print("=" * 60, flush=True)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--batch_size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--max_length", type=int, default=96)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model", type=str, default="distilbert-base-uncased")
    args = parser.parse_args()

    train_bert_classifier(
        model_name=args.model,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        max_length=args.max_length,
        seed=args.seed
    )
