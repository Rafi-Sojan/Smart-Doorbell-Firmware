"""Team 24 quantizer from Assignment 4 (symmetric PTQ/QAT, int32 accumulation)."""
import numpy as np
import torch


def quantise_tensor(W, bits):
    """Symmetric, per-tensor quantisation of a weight matrix.
    Returns (Wq, scale): Wq is an int8 array with values in -(2**(bits-1)-1) .. +(2**(bits-1)-1),
    and W is approximately Wq * scale.
    Clues: qmax = 2**(bits-1) - 1. The scale maps the largest |W| onto qmax.
    Round with np.floor(v + 0.5) (that is what the board does), then clip, then .astype(np.int8)."""
    W = np.asarray(W, dtype=np.float32)
    if not 2 <= bits <= 8:
        raise ValueError('bits must be between 2 and 8')
    if W.size == 0 or not np.isfinite(W).all():
        raise ValueError('W must be a non-empty finite array')
    qmax = 2 ** (bits - 1) - 1
    maxabs = np.max(np.abs(W))
    scale = np.float32(maxabs / qmax) if maxabs > 0 else np.float32(1.0)
    Wq = np.clip(np.floor(W / scale + np.float32(0.5)), -qmax, qmax).astype(np.int8)
    return Wq, scale


def calibrate(params, Xcal):
    """Run the FLOAT model on calibration data and return, for every layer, the largest |value|
    that flows INTO it: [max|input|, max of layer-0 output after ReLU, max of layer-1 output after ReLU]."""
    if not params:
        raise ValueError('params must contain at least one layer')
    A = np.asarray(Xcal, dtype=np.float32)
    if A.ndim != 2 or len(A) == 0 or not np.isfinite(A).all():
        raise ValueError('Xcal must be a non-empty finite 2-D array')
    act_max = []
    for i, (W, b) in enumerate(params):
        largest = np.max(np.abs(A))
        act_max.append(np.float32(largest if largest > 0 else 1.0))
        A = A @ np.asarray(W, dtype=np.float32).T + np.asarray(b, dtype=np.float32)
        if i < len(params) - 1:
            A = np.maximum(A, np.float32(0.0))
    return act_max


def quantise(params, act_max, bits):
    """Post-training quantisation of the whole model.
    For every layer i, return a dict with:
      Wq        int8 weights from quantise_tensor(W, bits)
      w_scale   their scale
      in_scale  scale of the 8-bit activations coming INTO layer i  (= act_max[i] / 127)
      bq        int32 bias. Clue: the accumulator of layer i counts in units of in_scale * w_scale,
                so the bias must be expressed in the same units before it is added.
    Activations are always 8-bit; only the weights use `bits`."""
    if len(act_max) != len(params):
        raise ValueError('act_max must provide one range per layer input')
    if not 2 <= bits <= 8:
        raise ValueError('bits must be between 2 and 8')
    layers = []
    for (W, b), largest in zip(params, act_max):
        largest = np.float32(largest)
        if not np.isfinite(largest) or largest <= 0:
            raise ValueError('activation ranges must be finite and positive')
        Wq, w_scale = quantise_tensor(W, bits)
        in_scale = np.float32(largest / np.float32(127.0))
        bias_scale = np.float32(in_scale * w_scale)
        b_float = np.floor(np.asarray(b, dtype=np.float32) / bias_scale + np.float32(0.5))
        limits = np.iinfo(np.int32)
        if not np.isfinite(b_float).all() or np.any(b_float < limits.min) or np.any(b_float > limits.max):
            raise OverflowError('quantised bias does not fit int32')
        layers.append(dict(Wq=Wq, w_scale=w_scale, in_scale=in_scale, bq=b_float.astype(np.int32)))
    return layers


def quantise_input(A, in_scale):
    return np.clip(np.floor(A / in_scale + 0.5), -127, 127).astype(np.int8)


def int_forward(layers, Xq):
    """Int8-weight inference with int32 accumulation on inputs Xq (N, 600); returns float scores.
    This is exactly what the board does (read src/doorbell_gesture/mlp.h):
      acc = Xq @ Wq.T + bq                 in int32 (cast BEFORE multiplying, or int8 overflows)
      hidden layers: a = clip(floor(acc * M + 0.5), 0, 127)     ReLU and requantise in one step,
                     M = in_scale * w_scale / (next layer's in_scale), computed in np.float32
      last layer:    scores = acc * in_scale * w_scale"""
    A = np.asarray(Xq)
    if A.ndim != 2 or not layers:
        raise ValueError('Xq must be a 2-D batch and layers must be non-empty')
    if not np.issubdtype(A.dtype, np.integer) or np.any(A < -127) or np.any(A > 127):
        raise ValueError('Xq must contain integer values in [-127, 127]')
    A = A.astype(np.int8, copy=False)
    for i, layer in enumerate(layers):
        Wq = np.asarray(layer['Wq'])
        bq = np.asarray(layer['bq'])
        if Wq.dtype != np.int8 or bq.dtype != np.int32:
            raise TypeError('Wq must be int8 and bq must be int32')
        if A.shape[1] != Wq.shape[1] or bq.shape != (Wq.shape[0],):
            raise ValueError(f'incompatible activation, weight, or bias shape at layer {i}')
        # Cast operands before matmul: int8 multiplication would overflow before accumulation.
        acc = A.astype(np.int32) @ Wq.astype(np.int32).T + bq
        if i < len(layers) - 1:
            next_scale = np.float32(layers[i + 1]['in_scale'])
            requant = np.float32(float(layer['in_scale']) * float(layer['w_scale']) / float(next_scale))
            A = np.clip(np.floor(acc.astype(np.float32) * requant + np.float32(0.5)), 0, 127).astype(np.int8)
        else:
            out_scale = np.float32(float(layer['in_scale']) * float(layer['w_scale']))
            return acc.astype(np.float32) * out_scale
    raise RuntimeError('integer-accumulation inference did not reach an output layer')


def fake_quant(x, maxabs, bits):
    """Symmetric fake quantisation with the board-matched half-up rounding rule.
    The returned tensor has quantized forward values and identity straight-through gradients."""
    if not 2 <= bits <= 8:
        raise ValueError('bits must be between 2 and 8')
    if not torch.is_floating_point(x):
        raise TypeError('x must be a floating-point tensor')
    bound = torch.as_tensor(maxabs, dtype=x.dtype, device=x.device).detach()
    if bound.numel() != 1 or not bool(torch.isfinite(bound).all()) or bool((bound < 0).any()):
        raise ValueError('maxabs must be one finite non-negative value')
    qmax = 2 ** (bits - 1) - 1
    scale = torch.where(bound > 0, bound / qmax, torch.ones_like(bound))
    q = torch.clamp(torch.floor(x / scale + 0.5), -qmax, qmax) * scale
    return x + (q - x).detach()

