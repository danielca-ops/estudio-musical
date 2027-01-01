"""Separador BS-RoFormer, solo para usarlo (no para entrenar).

Versión compacta, compatible con los pesos de Music-Source-Separation-Training
(Roman Solovyev, licencia MIT) y basada en la implementación de Phil Wang (MIT).
"""
import torch
import torch.nn.functional as F
from torch import nn

BANDAS = (2,) * 24 + (4,) * 12 + (12,) * 8 + (24,) * 8 + (48,) * 8 + (128, 129)
NFFT, SALTO = 2048, 512


class Norma(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.escala = dim ** 0.5
        self.gamma = nn.Parameter(torch.ones(dim))

    def forward(self, x):
        return F.normalize(x, dim=-1) * self.escala * self.gamma


class Posicion(nn.Module):
    """Posiciones rotatorias (RoPE) o polares (PoPE)."""
    def __init__(self, cabezas, dim, polar):
        super().__init__()
        self.polar = polar
        if polar:
            self.bias = nn.Parameter(torch.zeros(cabezas, dim))
            f = 10000 ** -(torch.arange(dim).float() / dim)
        else:
            f = 1.0 / 10000 ** (torch.arange(0, dim, 2).float() / dim)
        self.register_buffer("f", f, persistent=False)

    def forward(self, q, k):
        ang = torch.arange(q.shape[-2], device=q.device, dtype=torch.float32)[:, None] * self.f.float()
        if self.polar:
            sesgo = ang + self.bias.float().clamp(-2 * torch.pi, 0)[:, None]
            q, k = F.softplus(q.float()), F.softplus(k.float())
            q = torch.stack((q * ang.cos(), q * ang.sin()), -1).flatten(-2)
            k = torch.stack((k * sesgo.cos(), k * sesgo.sin()), -1).flatten(-2)
            return q, k
        c, s = ang.cos(), ang.sin()

        def girar(t):
            a, b = t.float().unflatten(-1, (-1, 2)).unbind(-1)
            return torch.stack((a * c - b * s, a * s + b * c), -1).flatten(-2)
        return girar(q), girar(k)


class Atencion(nn.Module):
    def __init__(self, dim, cabezas, dim_cab, polar):
        super().__init__()
        d = cabezas * dim_cab
        self.cabezas, self.escala = cabezas, dim_cab ** -0.5
        self.posicion = Posicion(cabezas, dim_cab, polar)
        self.norm = Norma(dim)
        self.to_qkv = nn.Linear(dim, d * 3, bias=False)
        self.to_gates = nn.Linear(dim, cabezas)
        self.to_out = nn.Sequential(nn.Linear(d, dim, bias=False))

    def forward(self, x):
        x = self.norm(x)
        b, n, _ = x.shape
        q, k, v = self.to_qkv(x).view(b, n, 3, self.cabezas, -1).permute(2, 0, 3, 1, 4)
        q, k = self.posicion(q, k)
        y = F.scaled_dot_product_attention(q.to(v.dtype), k.to(v.dtype), v, scale=self.escala)
        y = y * self.to_gates(x).transpose(1, 2)[..., None].sigmoid()
        return self.to_out(y.transpose(1, 2).flatten(2))


class Bloque(nn.Module):
    def __init__(self, dim, cabezas, dim_cab, polar):
        super().__init__()
        ff = nn.Module()
        ff.net = nn.Sequential(Norma(dim), nn.Linear(dim, dim * 4), nn.GELU(), nn.Identity(), nn.Linear(dim * 4, dim))
        self.layers = nn.ModuleList([nn.ModuleList([Atencion(dim, cabezas, dim_cab, polar), ff])])

    def forward(self, x):
        # por lotes pequeños: gasta mucha menos memoria
        lote = max(1, (28000 if x.device.type == "cpu" else 130000) // x.shape[1])
        sal = []
        for p in x.split(lote):
            at, ff = self.layers[0]
            p = at(p) + p
            sal.append(ff.net(p) + p)
        return torch.cat(sal)


class Division(nn.Module):
    def __init__(self, dim, entradas):
        super().__init__()
        self.entradas = entradas
        self.to_features = nn.ModuleList(nn.Sequential(Norma(e), nn.Linear(e, dim)) for e in entradas)

    def forward(self, x):
        return torch.stack([f(p) for p, f in zip(x.split(self.entradas, -1), self.to_features)], -2)


class Mascara(nn.Module):
    def __init__(self, dim, entradas, factor):
        super().__init__()
        self.to_freqs = nn.ModuleList(
            nn.Sequential(nn.Sequential(nn.Linear(dim, dim * factor), nn.Tanh(), nn.Linear(dim * factor, e * 2)),
                          nn.GLU(-1)) for e in entradas)

    def forward(self, x):
        return torch.cat([f(p) for p, f in zip(x.unbind(-2), self.to_freqs)], -1)


class BSRoformer(nn.Module):
    def __init__(self, dim, capas, instrumentos, factor, polar=False, cabezas=8, dim_cab=64):
        super().__init__()
        entradas = [4 * b for b in BANDAS]  # estéreo x complejo
        self.band_split = Division(dim, entradas)
        self.layers = nn.ModuleList(nn.ModuleList(Bloque(dim, cabezas, dim_cab, polar) for _ in range(2)) for _ in range(capas))
        self.final_norm = Norma(dim)
        self.mask_estimators = nn.ModuleList(Mascara(dim, entradas, factor) for _ in range(instrumentos))
        self.register_buffer("ventana", torch.hann_window(NFFT), persistent=False)

    def forward(self, audio):
        """audio (2, muestras) -> (instrumentos, 2, muestras)"""
        tipo = self.final_norm.gamma.dtype
        Z = torch.stft(audio, NFFT, SALTO, window=self.ventana, return_complex=True)  # c f t
        x = torch.view_as_real(Z).permute(2, 1, 0, 3).flatten(1)[None].to(tipo)        # 1 t (f c ri)
        x = self.band_split(x)
        for tiempo, frec in self.layers:
            x = tiempo(x[0].transpose(0, 1)).transpose(0, 1)
            x = frec(x)[None]
        x = self.final_norm(x)
        sal = []
        for m in self.mask_estimators:
            g = torch.view_as_complex(m(x)[0].float().unflatten(-1, (NFFT // 2 + 1, 2, 2)).contiguous()).permute(2, 1, 0)
            Y = Z * g
            Y[:, 0] = 0
            sal.append(torch.istft(Y, NFFT, SALTO, window=self.ventana, length=audio.shape[-1]))
        return torch.stack(sal)


def cargar(ruta, dim, capas, factor, indices, polar=False):
    """Carga solo los instrumentos pedidos, sin meter el resto en memoria."""
    with torch.device("meta"):
        m = BSRoformer(dim, capas, len(indices), factor, polar)
    pesos = torch.load(ruta, map_location="cpu", mmap=True, weights_only=True)
    pesos = pesos.get("state_dict", pesos.get("state", pesos))
    nuevo = {}
    lugar = {str(i): str(n) for n, i in enumerate(indices)}
    for k, v in pesos.items():
        if "rotary_embed" in k or k.endswith("inv_freqs"):
            continue
        p = k.split(".")
        if p[0] == "mask_estimators":
            if p[1] not in lugar:
                continue
            p[1] = lugar[p[1]]
            k = ".".join(p)
        nuevo[k.replace("pope_embed", "posicion")] = v.float()
    falta = m.load_state_dict(nuevo, strict=True, assign=True)
    for mod in m.modules():  # tablas que no van en los pesos
        if isinstance(mod, Posicion):
            n = len(mod.f) if polar else 2 * len(mod.f)
            mod.f = 10000 ** -(torch.arange(n).float() / n) if polar else 1.0 / 10000 ** (torch.arange(0, n, 2).float() / n)
    m.ventana = torch.hann_window(NFFT)
    return m.eval()
