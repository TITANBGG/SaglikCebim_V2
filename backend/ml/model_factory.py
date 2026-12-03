"""Model construction shared by training, evaluation, and export."""

import torch.nn as nn
from torchvision import models


SUPPORTED_BACKBONES = ("densenet121", "efficientnet_b4")


def build_model(backbone="densenet121", num_classes=14, pretrained=True, dropout=0.5):
    """Build a multi-label classifier for a supported torchvision backbone."""
    if backbone == "densenet121":
        weights = models.DenseNet121_Weights.DEFAULT if pretrained else None
        model = models.densenet121(weights=weights)
        in_features = model.classifier.in_features
        model.classifier = nn.Sequential(
            nn.Dropout(p=dropout),
            nn.Linear(in_features, num_classes),
        )
    elif backbone == "efficientnet_b4":
        weights = models.EfficientNet_B4_Weights.DEFAULT if pretrained else None
        model = models.efficientnet_b4(weights=weights)
        in_features = model.classifier[1].in_features
        model.classifier = nn.Sequential(
            nn.Dropout(p=dropout),
            nn.Linear(in_features, num_classes),
        )
    else:
        raise ValueError(
            f"Unsupported backbone {backbone!r}. "
            f"Choose one of: {', '.join(SUPPORTED_BACKBONES)}."
        )

    return model
