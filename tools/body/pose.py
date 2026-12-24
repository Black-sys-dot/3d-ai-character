"""Bends the skin exactly like app/web/body.js does on the graphics card, to look at poses offline."""
import numpy as np


def quat(axis, angle): a = np.asarray(axis, float); a = a / np.linalg.norm(a); return np.r_[a * np.sin(angle / 2), np.cos(angle / 2)]
def mul(a, b): return np.r_[a[3] * b[:3] + b[3] * a[:3] + np.cross(a[:3], b[:3]), a[3] * b[3] - a[:3] @ b[:3]]
def turn(q, v): u = q[..., :3]; t = 2 * np.cross(u, v); return v + q[..., 3:] * t + np.cross(u, t)


def place(names, joints, turns):
    """turns = {bone: quaternion in her own space, applied at the bone's root before its parents'} -> per bone (q, t) with x -> q x + t."""
    done = {}
    def go(k):
        if k in done: return done[k]
        h, _, parent = joints[k]; q = turns.get(k, np.r_[0, 0, 0, 1.]); up = go(parent) if parent in joints else (np.r_[0, 0, 0, 1.], np.zeros(3)); Q = mul(up[0], q); done[k] = (Q, turn(up[0], h) + up[1] - turn(Q, h)); return done[k]
    for k in names: go(k)
    return np.array([done[k][0] for k in names]), np.array([done[k][1] for k in names])


def bend(v, W, C, Q, T):
    main = Q[W.argmax(1)]; s = np.where(main @ Q.T < 0, -1, 1); q = (W * s) @ Q; q /= np.linalg.norm(q, axis=1, keepdims=True)
    c = np.zeros_like(C)
    for j in np.nonzero(W.max(0) > 0)[0]: c += W[:, j:j + 1] * (turn(np.broadcast_to(Q[j], (len(C), 4)), C) + T[j])
    return turn(q, v - C) + c, q
