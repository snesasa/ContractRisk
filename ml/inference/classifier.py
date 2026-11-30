import os
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
import json
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModelForSequenceClassification

class ContractClauseClassifier:
    """
    Reusable BERT Inference Service for Contract Clause Classification.
    Classifies legal contract clauses into 41 categories supported by the dataset.
    """

    def __init__(
        self,
        model_dir: str = "ml/models/bert_contract_classifier",
        mapping_path: str = "ml/data/processed/label_mapping.json",
        max_length: int = 128,
        device: str = None
    ):
        self.model_dir = model_dir
        self.mapping_path = mapping_path
        self.max_length = max_length

        if device:
            self.device = torch.device(device)
        else:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        self.model = None
        self.tokenizer = None
        self.id2label = {}
        self.label2id = {}
        self.categories = []
        self.model_version = "distilbert-base-uncased-v1.0"

        self._load_labels()
        self._load_model()

    def _load_labels(self):
        if os.path.exists(self.mapping_path):
            with open(self.mapping_path, "r", encoding="utf-8") as f:
                mapping = json.load(f)
            self.categories = mapping.get("categories", [])
            self.label2id = mapping.get("label2id", {})
            self.id2label = {int(k): v for k, v in mapping.get("id2label", {}).items()}
        else:
            print(f"Warning: Label mapping file not found at {self.mapping_path}")

    def _load_model(self):
        if os.path.exists(self.model_dir):
            try:
                print(f"Loading BERT classifier from {self.model_dir} on {self.device}...")
                self.tokenizer = AutoTokenizer.from_pretrained(self.model_dir, local_files_only=True)
                self.model = AutoModelForSequenceClassification.from_pretrained(
                    self.model_dir,
                    local_files_only=True
                )
                self.model.to(self.device)
                self.model.eval()
                print("BERT classifier loaded successfully.")
            except Exception as e:
                print(f"Error loading model from {self.model_dir}: {e}")
                self.model = None
                self.tokenizer = None
        else:
            print(f"Model checkpoint directory not found yet: {self.model_dir}")

    def is_ready(self) -> bool:
        return self.model is not None and self.tokenizer is not None

    def predict(self, clause_text: str) -> dict:
        """
        Predict legal category for a single contract clause.
        Returns predicted category, confidence score, and category ID.
        """
        if not clause_text or not clause_text.strip():
            return {
                "predicted_category": "Other",
                "predicted_category_id": -1,
                "confidence": 0.0,
                "model_version": self.model_version,
                "is_confident": False
            }

        if not self.is_ready():
            # If model checkpoint isn't ready, retry loading once
            self._load_model()
            if not self.is_ready():
                return {
                    "predicted_category": "Unclassified",
                    "predicted_category_id": -1,
                    "confidence": 0.0,
                    "model_version": self.model_version,
                    "is_confident": False,
                    "error": "Model not loaded"
                }

        inputs = self.tokenizer(
            clause_text,
            truncation=True,
            padding="max_length",
            max_length=self.max_length,
            return_tensors="pt"
        )

        input_ids = inputs["input_ids"].to(self.device)
        attention_mask = inputs["attention_mask"].to(self.device)

        with torch.no_grad():
            outputs = self.model(input_ids=input_ids, attention_mask=attention_mask)
            logits = outputs.logits
            probs = F.softmax(logits, dim=1).squeeze(0)

            confidence, pred_id_tensor = torch.max(probs, dim=0)
            pred_id = int(pred_id_tensor.item())
            conf_score = float(confidence.item())

        predicted_category = self.id2label.get(pred_id, "Unknown")
        is_confident = conf_score >= 0.40

        return {
            "predicted_category": predicted_category if is_confident else "Other/Uncertain",
            "raw_category": predicted_category,
            "predicted_category_id": pred_id,
            "confidence": round(conf_score, 4),
            "model_version": self.model_version,
            "is_confident": is_confident
        }

    def predict_batch(self, clause_texts: list[str], batch_size: int = 32) -> list[dict]:
        """
        Predict categories for a list of clause texts in batches.
        """
        results = []
        for i in range(0, len(clause_texts), batch_size):
            batch = clause_texts[i:i + batch_size]
            for text in batch:
                results.append(self.predict(text))
        return results

# Singleton instance for backend reuse
_classifier_instance = None

def get_classifier(model_dir="ml/models/bert_contract_classifier") -> ContractClauseClassifier:
    global _classifier_instance
    if _classifier_instance is None or not _classifier_instance.is_ready():
        _classifier_instance = ContractClauseClassifier(model_dir=model_dir)
    return _classifier_instance
