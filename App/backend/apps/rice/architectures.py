"""
Architectures des classifieurs de riz.

Copie fidèle du notebook `01_rice_exploration_and_scratch_models.ipynb` : les noms
d'attributs doivent rester identiques pour que les `state_dict` sauvegardés se chargent.
"""
import torch
import torch.nn as nn


class CBAM(nn.Module):
    def __init__(self, c, reduction=8, kernel=7):
        super().__init__()
        self.mlp = nn.Sequential(nn.Linear(c, c // reduction), nn.ReLU(inplace=True), nn.Linear(c // reduction, c))
        self.spatial = nn.Conv2d(2, 1, kernel, padding=kernel // 2, bias=False)

    def forward(self, x):
        channel_w = torch.sigmoid(self.mlp(x.mean((2, 3))) + self.mlp(x.amax((2, 3))))
        x = x * channel_w[:, :, None, None]
        spatial_w = torch.sigmoid(self.spatial(torch.cat([x.mean(1, keepdim=True), x.amax(1, keepdim=True)], 1)))
        return x * spatial_w


def conv_block(cin, cout, attention=False, pool=True):
    layers = [nn.Conv2d(cin, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True),
              nn.Conv2d(cout, cout, 3, padding=1, bias=False), nn.BatchNorm2d(cout), nn.ReLU(inplace=True)]
    if attention:
        layers.append(CBAM(cout))
    if pool:
        layers.append(nn.MaxPool2d(2))
    return nn.Sequential(*layers)


class DeepCNN(nn.Module):
    def __init__(self, widths=(32, 64, 128, 256), attention=False, dropout=0.3, num_classes=5):
        super().__init__()
        chans = [3, *widths]
        self.features = nn.Sequential(*[conv_block(chans[i], chans[i + 1], attention, pool=i < len(widths) - 1)
                                        for i in range(len(widths))])
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(dropout),
                                  nn.Linear(widths[-1], num_classes))

    def forward(self, x):
        return self.head(self.features(x))


class TransformerBlock(nn.Module):
    def __init__(self, dim, heads, mlp_ratio, drop):
        super().__init__()
        self.norm1, self.norm2 = nn.LayerNorm(dim), nn.LayerNorm(dim)
        self.attn = nn.MultiheadAttention(dim, heads, dropout=drop, batch_first=True)
        self.mlp = nn.Sequential(nn.Linear(dim, dim * mlp_ratio), nn.GELU(), nn.Dropout(drop),
                                 nn.Linear(dim * mlp_ratio, dim), nn.Dropout(drop))
        self.keep_attn, self.attn_weights = False, None      # keep_attn=True -> mémorise l'attention (rollout)

    def forward(self, x):
        h = self.norm1(x)
        h, self.attn_weights = self.attn(h, h, h, need_weights=self.keep_attn)
        x = x + h
        return x + self.mlp(self.norm2(x))


class ViT(nn.Module):
    def __init__(self, img_size=128, patch=16, dim=192, depth=6, heads=3, mlp_ratio=4, drop=0.1, num_classes=5):
        super().__init__()
        n_patches = (img_size // patch) ** 2
        self.patch_embed = nn.Conv2d(3, dim, kernel_size=patch, stride=patch)
        self.cls = nn.Parameter(torch.randn(1, 1, dim) * 0.02)
        self.pos = nn.Parameter(torch.randn(1, n_patches + 1, dim) * 0.02)
        self.drop = nn.Dropout(drop)
        self.blocks = nn.Sequential(*[TransformerBlock(dim, heads, mlp_ratio, drop) for _ in range(depth)])
        self.norm, self.head = nn.LayerNorm(dim), nn.Linear(dim, num_classes)
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.trunc_normal_(m.weight, std=0.02)
                nn.init.zeros_(m.bias)

    def forward(self, x):
        x = self.patch_embed(x).flatten(2).transpose(1, 2)
        x = torch.cat([self.cls.expand(len(x), -1, -1), x], 1) + self.pos
        x = self.blocks(self.drop(x))
        return self.head(self.norm(x[:, 0]))
