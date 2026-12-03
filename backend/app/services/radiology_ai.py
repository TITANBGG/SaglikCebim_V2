import json
import torch
import torch.nn as nn
from torchvision import models, transforms
from PIL import Image
import numpy as np
from pathlib import Path
import sys

# ML modülünü import edebilmek için yolu ekle
backend_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_root))

from ml.gradcam import GradCAM, create_heatmap_overlay

MODEL_PATH = backend_root / "models" / "chestxray_v2_best.pt"
THRESHOLDS_PATH = backend_root / "models" / "chestxray_v2_thresholds.json"

CLASSES = [
    "Atelectasis", "Cardiomegaly", "Effusion", "Infiltration",
    "Mass", "Nodule", "Pneumonia", "Pneumothorax",
    "Consolidation", "Edema", "Emphysema", "Fibrosis",
    "Pleural_Thickening", "Hernia",
]

TR_NAMES = {
    "Atelectasis": "Atelektazi",
    "Cardiomegaly": "Kardiyomegali",
    "Effusion": "Efüzyon",
    "Infiltration": "İnfiltrasyon",
    "Mass": "Kitle",
    "Nodule": "Nodül",
    "Pneumonia": "Pnömoni",
    "Pneumothorax": "Pnömotoraks",
    "Consolidation": "Konsolidasyon",
    "Edema": "Ödem",
    "Emphysema": "Amfizem",
    "Fibrosis": "Fibrozis",
    "Pleural_Thickening": "Plevral Kalınlaşma",
    "Hernia": "Herni",
}

class RadiologyAI:
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.thresholds = {c: 0.5 for c in CLASSES}
        self.gradcam = None
        self.is_loaded = False
        
    def load(self):
        if self.is_loaded:
            return
            
        if not MODEL_PATH.exists():
            print(f"Warning: Model not found at {MODEL_PATH}")
            return
            
        checkpoint = torch.load(MODEL_PATH, map_location=self.device, weights_only=False)
        model = models.efficientnet_b4(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier = nn.Sequential(
            nn.Dropout(p=0.2),
            nn.Linear(in_features, 14),
        )
        model.load_state_dict(checkpoint["model_state_dict"])
        model = model.to(self.device)
        model.eval()
        self.model = model
        
        self.gradcam = GradCAM(self.model)
        
        if THRESHOLDS_PATH.exists():
            with open(THRESHOLDS_PATH, "r") as f:
                self.thresholds = json.load(f)
                
        self.is_loaded = True

    def analyze(self, image_path: str, save_heatmap_dir: str):
        self.load()
        if self.model is None:
            raise Exception("Model yuklenemedi. Lutfen models/chestxray_v2_best.pt dosyasinin varligini kontrol edin.")
            
        original_image = Image.open(image_path).convert("RGB")
        
        transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        ])
        
        input_tensor = transform(original_image).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            outputs = self.model(input_tensor)
            probs = torch.sigmoid(outputs)[0].cpu().numpy()
            
        # Tüm sınıfları skora göre sırala
        top_indices = np.argsort(probs)[::-1]

        confirmed = []   # prob >= threshold
        borderline = []  # threshold * 0.85 <= prob < threshold

        for idx in top_indices:
            cls_name = CLASSES[idx]
            prob = float(probs[idx])
            thr = self.thresholds.get(cls_name, 0.5)

            if prob >= thr * 1.5:
                severity = "high"
            elif prob >= thr:
                severity = "medium"
            elif prob >= thr * 0.85:
                severity = "borderline"
            else:
                continue  # eşiğin çok altı — gösterme

            entry = {
                "finding_type": cls_name,
                "tr_name": TR_NAMES[cls_name],
                "description": (
                    f"{TR_NAMES[cls_name]} tespit edildi "
                    f"(Model: %{prob*100:.1f}, Eşik: %{thr*100:.1f})"
                    if severity != "borderline" else
                    f"{TR_NAMES[cls_name]} — sınırda değer, klinik korelasyon önerilir "
                    f"(Model: %{prob*100:.1f}, Eşik: %{thr*100:.1f})"
                ),
                "confidence": prob,
                "severity": severity,
                "location": "Genel (Isı Haritasına bakınız)",
                "suggested_actions": (
                    ["Klinik korelasyon", "Uzman hekim onayı"]
                    if severity in ("medium", "high") else
                    ["Klinik değerlendirme önerilir"]
                ),
            }
            if severity in ("medium", "high"):
                confirmed.append(entry)
            else:
                borderline.append(entry)

            if len(confirmed) >= 3:
                break

        # 3 bulgu göster: confirmed önce, eksik kalanı borderline'dan tamamla
        pool = confirmed + borderline
        findings = pool[:3]
        for f in findings:
            f["confidence"] = round(float(f["confidence"]), 4)
            
        # En yüksek skorlu 1. sınıf için Heatmap (Isı haritası) oluştur
        top_class_idx = int(top_indices[0])
        cam = self.gradcam.generate(input_tensor, top_class_idx)
        overlay = create_heatmap_overlay(original_image, cam)
        
        # Orijinal resmin boyutlarına göre resize da yapılabilir ama GradCAM zaten orijinal boyuta döndürüyor
        heatmap_filename = Path(image_path).stem + "_heatmap.jpg"
        heatmap_path = Path(save_heatmap_dir) / heatmap_filename
        overlay.save(heatmap_path, "JPEG", quality=90)
        
        return findings, heatmap_filename

radiology_ai = RadiologyAI()
