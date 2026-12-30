"""Recognition heads with explicit outputs for each training task."""

import torch
from torch import nn
from torchvision import models


class DebugCNN(nn.Module):
    """Small random-init network for checking the pipeline, not a reference model."""

    def __init__(self, features=128):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, 5, stride=2, padding=2), nn.ReLU(),
            nn.Conv2d(16, 32, 3, stride=2, padding=1), nn.ReLU(),
            nn.Conv2d(32, 64, 3, stride=2, padding=1), nn.ReLU(),
            nn.AdaptiveAvgPool2d((4, 4)), nn.Flatten(),
            nn.Linear(64 * 4 * 4, features), nn.ReLU())

    def forward(self, x):
        return self.features(x)


class TwoHeads(nn.Module):
    def __init__(self, backbone, width):
        super().__init__()
        self.backbone = backbone
        self.type_head = nn.Linear(width, 6)
        self.colour_head = nn.Linear(width, 2)

    def forward(self, image):
        features = self.backbone(image)
        return self.type_head(features), self.colour_head(features)


def _backbone(name, pretrained):
    if name == "debug_cnn":
        return DebugCNN(), 128
    if name == "resnet18":
        model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT if pretrained else None)
        width = model.fc.in_features
        model.fc = nn.Identity()
        return model, width
    if name == "mobilenet_v3_small":
        model = models.mobilenet_v3_small(
            weights=models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None)
        width = model.classifier[0].in_features
        model.classifier = nn.Identity()
        return model, width
    if name == "convnext_tiny":
        model = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None)
        width = model.classifier[-1].in_features
        model.classifier[-1] = nn.Identity()
        return model, width
    raise ValueError("Unknown backbone: " + str(name))


def square_model(name, *, task="occupancy", pretrained=False):
    """Return logits: (B,2), (B,13), or ((B,6),(B,2))."""
    if task not in ("occupancy", "piece", "all13"):
        raise ValueError("Unknown task")
    backbone, width = _backbone(name, pretrained)
    if task == "piece":
        return TwoHeads(backbone, width)
    return nn.Sequential(backbone, nn.Linear(width, 2 if task == "occupancy" else 13))


def occupancy_model(name, *, pretrained=False):
    return square_model(name, task="occupancy", pretrained=pretrained)


def piece_model(name, *, pretrained=False):
    return square_model(name, task="piece", pretrained=pretrained)
