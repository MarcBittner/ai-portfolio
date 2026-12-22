"""A small transformer over the words of a page, with text, layout and image inputs."""
import torch
from torch import nn

from .features import CH, CW, MAXW, N_CLASSES

D = 64
PRETEXT = 128


class DocModel(nn.Module):
    def __init__(self, use=("text", "layout", "image")):
        super().__init__()
        self.use = tuple(use)
        self.char = nn.Embedding(128, 24, padding_idx=0)
        self.conv = nn.Conv1d(24, D, 3, padding=1)
        self.order = nn.Embedding(MAXW, D)
        self.layout = nn.Sequential(nn.Linear(4 * 9, D), nn.GELU(), nn.Linear(D, D))
        self.image = nn.Sequential(nn.Conv2d(1, 8, 3, 2, 1), nn.GELU(), nn.Conv2d(8, 16, 3, 2, 1), nn.GELU(), nn.Flatten(), nn.Linear(16 * (CH // 4) * (CW // 4), D))
        layer = nn.TransformerEncoderLayer(D, 4, 128, dropout=0.05, batch_first=True, activation="gelu")
        self.encoder = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
        self.head = nn.Linear(D, N_CLASSES)
        self.pretext = nn.Linear(D, PRETEXT)

    def hidden(self, b, drop=(), hide=None):
        n, m, c = b["chars"].shape
        x = torch.zeros(n, m, D) + self.order.weight[:m]
        if "text" in self.use and "text" not in drop:
            t = self.conv(self.char(b["chars"].view(n * m, c)).transpose(1, 2)).amax(2).view(n, m, D)
            if hide is not None:
                t = t * (~hide).unsqueeze(2)
            x = x + t
        if "layout" in self.use and "layout" not in drop:
            a = b["box"].unsqueeze(3) * (torch.tensor([1.0, 2.0, 4.0, 8.0]) * 3.14159)
            x = x + self.layout(torch.cat([b["box"], a.sin().flatten(2), a.cos().flatten(2)], 2))
        if "image" in self.use and "image" not in drop:
            x = x + self.image(b["crop"].reshape(n * m, 1, CH, CW)).view(n, m, D)
        return self.encoder(x, src_key_padding_mask=~b["mask"])

    def forward(self, b, drop=()):
        return self.head(self.hidden(b, drop))
