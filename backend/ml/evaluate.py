"""
SağlıkCebim - Model Değerlendirme Scripti
Eğitilmiş modelin detaylı performans analizi.

Kullanım:
    python evaluate.py --model ../models/chestxray_densenet121_best.pt
"""

import argparse
import json
import logging
import os
import platform
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import (
    classification_report,
    roc_auc_score,
    roc_curve,
)
from torch.amp import autocast
from torch.utils.data import DataLoader, Subset

from augmentation import get_val_transforms
from data_paths import resolve_data_paths
from dataset import ChestXrayDataset
from model_factory import build_model
from patient_split import patient_group_split

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def load_model(checkpoint_path, device):
    """Eğitilmiş modeli yükle."""
    checkpoint = torch.load(checkpoint_path, map_location=device)
    config = checkpoint["config"]
    model_cfg = config["model"]

    model = build_model(
        backbone=model_cfg.get("backbone", "densenet121"),
        num_classes=model_cfg["num_classes"],
        pretrained=False,
        dropout=model_cfg["dropout"],
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model = model.to(device)
    model.eval()
    return model, config


def find_optimal_thresholds(labels, predictions):
    """Her sınıf için Youden's J statistic ile optimal threshold bul."""
    thresholds = []
    for i in range(labels.shape[1]):
        if labels[:, i].sum() == 0 or labels[:, i].sum() == len(labels):
            thresholds.append(0.5)
            continue
        fpr, tpr, thresh = roc_curve(labels[:, i], predictions[:, i])
        j_scores = tpr - fpr
        best_idx = np.argmax(j_scores)
        thresholds.append(float(thresh[best_idx]))
    return thresholds


def find_f1_optimal_thresholds(labels, predictions, min_threshold=0.05):
    """Her sınıf için F1-optimal threshold bul (precision-recall dengesi)."""
    from sklearn.metrics import precision_recall_curve

    thresholds = []
    for i in range(labels.shape[1]):
        if labels[:, i].sum() == 0 or labels[:, i].sum() == len(labels):
            thresholds.append(0.5)
            continue
        precision, recall, thresh = precision_recall_curve(labels[:, i], predictions[:, i])
        # precision/recall have n+1 elements, thresh has n elements
        p = precision[:-1]
        r = recall[:-1]
        f1_scores = np.where(
            (p + r) > 0,
            2 * p * r / (p + r),
            0,
        )
        best_idx = np.argmax(f1_scores)
        best_thr = max(float(thresh[best_idx]), min_threshold)
        thresholds.append(best_thr)
    return thresholds


def main():
    parser = argparse.ArgumentParser(description="Model Değerlendirme")
    parser.add_argument("--model", type=str, required=True, help="Model checkpoint yolu")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Cihaz: {device}")

    model, config = load_model(args.model, device)
    data_cfg = config["data"]
    train_cfg = config["training"]

    image_size = data_cfg.get("image_size", 224)
    transform = get_val_transforms(image_size, config)

    data_cfg = resolve_data_paths(data_cfg)
    image_dir = data_cfg["data_dir"]
    image_subdir = os.path.join(image_dir, "images")
    if not os.path.isdir(image_subdir):
        image_subdir = image_dir

    calibration_dataset = ChestXrayDataset(
        csv_path=data_cfg["image_list"],
        image_dir=image_subdir,
        image_list_path=data_cfg.get("train_list"),
        transform=transform,
    )
    train_indices, val_indices = patient_group_split(
        calibration_dataset.patient_ids,
        val_ratio=data_cfg.get("val_split", 0.15),
        random_state=data_cfg.get("split_seed", 42),
    )
    val_dataset = Subset(calibration_dataset, val_indices)
    test_dataset = ChestXrayDataset(
        csv_path=data_cfg["image_list"],
        image_dir=image_subdir,
        image_list_path=data_cfg.get("test_list"),
        transform=transform,
    )
    training_patient_ids = set(calibration_dataset.patient_ids[train_indices])
    validation_patient_ids = set(calibration_dataset.patient_ids[val_indices])
    test_patient_ids = set(test_dataset.patient_ids)
    if training_patient_ids & test_patient_ids or validation_patient_ids & test_patient_ids:
        raise ValueError(
            "The official test list overlaps patients in the training/validation lists."
        )

    num_workers = 0 if platform.system() == "Windows" else train_cfg["num_workers"]
    test_loader = DataLoader(
        test_dataset,
        batch_size=train_cfg["batch_size"],
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True,
    )
    val_loader = DataLoader(
        val_dataset,
        batch_size=train_cfg["batch_size"],
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True,
    )

    logger.info(f"Doğrulama kalibrasyon seti: {len(val_dataset)} görüntü")
    logger.info(f"Test seti: {len(test_dataset)} görüntü")

    def predict(loader):
        labels, predictions = [], []
        with torch.no_grad():
            for images, batch_labels in loader:
                images = images.to(device)
                with autocast("cuda", enabled=(device.type == "cuda")):
                    outputs = model(images)
                predictions.append(torch.sigmoid(outputs).cpu().numpy())
                labels.append(batch_labels.numpy())
        return np.concatenate(labels, axis=0), np.concatenate(predictions, axis=0)

    val_labels, val_preds = predict(val_loader)
    all_labels, all_preds = predict(test_loader)

    # Ham tahminleri kaydet (makale tablolari/sekilleri: paper_figures.py)
    model_path = Path(args.model)
    pred_path = model_path.with_name(f"{model_path.stem}_predictions.npz")
    np.savez_compressed(
        pred_path,
        class_names=np.array(ChestXrayDataset.CLASSES),
        backbone=np.array(config["model"].get("backbone", "densenet121")),
        test_labels=all_labels,
        test_preds=all_preds,
        test_images=np.asarray(test_dataset.image_names, dtype=str),
        test_patients=np.asarray(test_dataset.patient_ids, dtype=str),
        val_labels=val_labels,
        val_preds=val_preds,
        val_images=np.asarray(calibration_dataset.image_names, dtype=str)[val_indices],
        val_patients=np.asarray(calibration_dataset.patient_ids, dtype=str)[val_indices],
    )
    logger.info(f"Tahminler kaydedildi: {pred_path}")

    # AUROC
    class_names = ChestXrayDataset.CLASSES
    logger.info("=" * 60)
    logger.info("SINIF BAZLI AUROC")
    logger.info("=" * 60)

    aurocs = []
    for i, name in enumerate(class_names):
        if all_labels[:, i].sum() > 0:
            auc = roc_auc_score(all_labels[:, i], all_preds[:, i])
            aurocs.append(auc)
            logger.info(f"  {name:25s}: {auc:.4f}")
        else:
            aurocs.append(0.0)
            logger.info(f"  {name:25s}: N/A (örneksiz)")

    logger.info(f"\n  Ortalama AUROC: {np.mean(aurocs):.4f}")

    # Optimal threshold'lar
    thresholds = find_optimal_thresholds(val_labels, val_preds)
    logger.info("\n" + "=" * 60)
    logger.info("OPTİMAL THRESHOLD'LAR")
    logger.info("=" * 60)
    for name, thr in zip(class_names, thresholds):
        logger.info(f"  {name:25s}: {thr:.3f}")

    # Binary classification raporu
    binary_preds = (all_preds > np.array(thresholds)).astype(int)
    logger.info("\n" + "=" * 60)
    logger.info("SINIFLANDIRMA RAPORU")
    logger.info("=" * 60)
    report = classification_report(
        all_labels, binary_preds, target_names=class_names, zero_division=0
    )
    logger.info("\n" + report)

    # Threshold'ları kaydet
    threshold_data = {name: float(thr) for name, thr in zip(class_names, thresholds)}
    threshold_path = model_path.with_name(f"{model_path.stem}_youden_thresholds.json")
    with open(threshold_path, "w", encoding="utf-8") as f:
        json.dump(threshold_data, f, indent=2)
    logger.info(f"Youden's J doğrulama eşikleri kaydedildi: {threshold_path}")

    # F1-optimal threshold'lar
    f1_thresholds = find_f1_optimal_thresholds(val_labels, val_preds, min_threshold=0.05)
    logger.info("\n" + "=" * 60)
    logger.info("F1-OPTİMAL THRESHOLD'LAR")
    logger.info("=" * 60)
    for name, thr in zip(class_names, f1_thresholds):
        logger.info(f"  {name:25s}: {thr:.3f}")

    # F1-optimal classification raporu
    f1_binary_preds = (all_preds > np.array(f1_thresholds)).astype(int)
    logger.info("\n" + "=" * 60)
    logger.info("F1-OPTİMAL SINIFLANDIRMA RAPORU")
    logger.info("=" * 60)
    f1_report = classification_report(
        all_labels, f1_binary_preds, target_names=class_names, zero_division=0
    )
    logger.info("\n" + f1_report)

    # F1-optimal threshold'ları kaydet
    f1_threshold_data = {name: float(thr) for name, thr in zip(class_names, f1_thresholds)}
    f1_threshold_path = model_path.with_name(f"{model_path.stem}_f1_thresholds.json")
    with open(f1_threshold_path, "w", encoding="utf-8") as f:
        json.dump(f1_threshold_data, f, indent=2)
    logger.info(f"F1-optimal doğrulama eşikleri kaydedildi: {f1_threshold_path}")


if __name__ == "__main__":
    main()
