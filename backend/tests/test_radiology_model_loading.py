"""radiology_ai: mimari ve eşik dosyası checkpoint'ten seçiliyor mu?"""
import json

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torchvision")

from app.services import radiology_ai  # noqa: E402
from ml.model_factory import build_model  # noqa: E402


def _save_checkpoint(path, backbone, image_size=224):
    model = build_model(backbone=backbone, num_classes=14, pretrained=False, dropout=0.5)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "config": {"model": {"backbone": backbone, "dropout": 0.5}, "data": {"image_size": image_size}},
        },
        path,
    )


@pytest.mark.parametrize("backbone", ["densenet121", "efficientnet_b4"])
def test_loads_backbone_and_youden_thresholds_from_checkpoint(tmp_path, monkeypatch, backbone):
    model_path = tmp_path / f"chestxray_{backbone}_best.pt"
    _save_checkpoint(model_path, backbone)
    thresholds = {name: 0.3 for name in radiology_ai.CLASSES}
    (tmp_path / f"chestxray_{backbone}_best_youden_thresholds.json").write_text(json.dumps(thresholds))
    monkeypatch.setenv("RADIOLOGY_MODEL_PATH", str(model_path))

    ai = radiology_ai.RadiologyAI()
    ai.load()

    assert ai.is_loaded
    assert ai.backbone == backbone
    assert ai.thresholds["Hernia"] == 0.3


def test_legacy_v2_checkpoint_defaults_to_efficientnet(tmp_path):
    path = tmp_path / "chestxray_v2_best.pt"
    assert radiology_ai.backbone_from_checkpoint({"config": {}}, path) == "efficientnet_b4"
    assert radiology_ai.backbone_from_checkpoint({}, tmp_path / "other.pt") == "densenet121"


def test_missing_model_does_not_load(tmp_path, monkeypatch):
    monkeypatch.setenv("RADIOLOGY_MODEL_PATH", str(tmp_path / "yok.pt"))
    ai = radiology_ai.RadiologyAI()
    ai.load()
    assert not ai.is_loaded
