"""Training helpers from the course project notebook."""
import numpy as np
import torch
from torch import nn
from project_quantizer import calibrate, quantise, quantise_input, int_forward, fake_quant


class MLP(nn.Module):
    def __init__(self, sizes):
        super().__init__()
        self.fc = nn.ModuleList([nn.Linear(a, b) for a, b in zip(sizes[:-1], sizes[1:])])
        self.drop = nn.Dropout(0.3)
        self.fq = None

    def forward(self, x):
        if self.fq: x = fake_quant(x, self.fq['act_max'][0], 8)
        for i, fc in enumerate(self.fc):
            w = fake_quant(fc.weight, fc.weight.detach().abs().max(), self.fq['bits']) if self.fq else fc.weight
            x = x @ w.T + fc.bias
            if i < len(self.fc) - 1:
                x = torch.relu(x)
                if self.fq: x = fake_quant(x, self.fq['act_max'][i + 1], 8)
                if i == 0: x = self.drop(x)
        return x

def train(m, X, y, epochs, lr, seed):
    torch.manual_seed(seed); opt = torch.optim.Adam(m.parameters(), lr=lr)
    Xtr, ytr = torch.tensor(X), torch.tensor(y)
    for _ in range(epochs):
        m.train()
        for idx in torch.randperm(len(X)).split(32):
            opt.zero_grad(); nn.functional.cross_entropy(m(Xtr[idx]), ytr[idx]).backward(); opt.step()
    m.eval(); return m

def params_of(m): return [(fc.weight.detach().numpy().copy(), fc.bias.detach().numpy().copy()) for fc in m.fc]

def float_forward(params, A):
    for i, (W, b) in enumerate(params):
        A = A @ W.T + b
        if i < len(params) - 1: A = np.maximum(A, 0)
    return A

def accuracy(s, y): return float((s.argmax(1) == y).mean())

def make_model(X, y, Xt, yt, sizes, method, bits, seed):
    """Train float, then quantise your way: method 'float', 'ptq' or 'qat'."""
    torch.manual_seed(seed); f = train(MLP(sizes), X, y, 60, 1e-3, seed); P = params_of(f)
    cal = X[np.random.default_rng(0).choice(len(X), 300, replace=False)]; act = calibrate(P, cal)
    print(f'  float accuracy {accuracy(float_forward(P, Xt), yt):.3f}')
    if method == 'float': return 'float', P
    if method == 'qat':
        m = MLP(sizes); m.load_state_dict(f.state_dict()); m.fq = dict(bits=bits, act_max=act)
        P = params_of(train(m, X, y, 15, 3e-4, seed + 1000))
    L = quantise(P, act, bits)
    print(f'  {method} {bits}-bit accuracy {accuracy(int_forward(L, quantise_input(Xt, L[0]["in_scale"])), yt):.3f}')
    return 'int8', L

def save(path, kind, model, bits, name, mu, sd):
    d = dict(kind=kind, name=name, mu=mu, sd=sd)
    if kind == 'float':
        for i, (W, b) in enumerate(model): d[f'W{i}'], d[f'b{i}'] = W, b
    else:
        d['bits'] = bits
        for i, L in enumerate(model):
            for k, v in L.items(): d[f'{k}{i}'] = v
    np.savez(path, **d); print('saved', path)

