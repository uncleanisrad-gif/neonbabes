"""Apple-Silicon stand-in for FlashAttention-3's flash_attn_func (Neon Heroines, 2026-12-16).
Same call shape: q, k, v as (B, L, H, D); returns (out (B, L, H, D), None). Uses PyTorch SDPA (MPS/CPU).
Grouped-query heads are expanded like FA does."""
import torch
import torch.nn.functional as F


def flash_attn_func(q, k, v, softmax_scale=None, causal=False, *args, **kwargs):
    dtype = q.dtype
    q, k, v = (t.transpose(1, 2) for t in (q, k, v))  # -> (B, H, L, D)
    k, v = k.to(q.dtype), v.to(q.dtype)
    if q.shape[1] != k.shape[1]:
        rep = q.shape[1] // k.shape[1]
        k, v = k.repeat_interleave(rep, dim=1), v.repeat_interleave(rep, dim=1)
    out = F.scaled_dot_product_attention(q, k, v, is_causal=causal, scale=softmax_scale)
    return out.transpose(1, 2).to(dtype), None
