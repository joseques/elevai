"""Anomaly detection on MIMII slider: learn 'normal' per machine id, score held-out normal vs abnormal.
Usage: python -I detect.py <dir containing slider/id_XX/{normal,abnormal}/*.wav> [out.json]"""
import sys, os, glob, json
import numpy as np, soundfile as sf
from sklearn.decomposition import PCA
from sklearn.metrics import roc_auc_score
from sklearn.covariance import LedoitWolf

SR, NFFT, HOP, NMEL, CTX = 16000, 1024, 512, 64, 5

def mel_fb(sr=SR, n_fft=NFFT, n_mels=NMEL):
    hz2mel = lambda f: 2595 * np.log10(1 + f / 700); mel2hz = lambda m: 700 * (10 ** (m / 2595) - 1)
    pts = mel2hz(np.linspace(hz2mel(0), hz2mel(sr / 2), n_mels + 2))
    bins = np.floor((n_fft + 1) * pts / sr).astype(int); fb = np.zeros((n_mels, n_fft // 2 + 1))
    for m in range(1, n_mels + 1):
        l, c, r = bins[m - 1], bins[m], bins[m + 1]
        fb[m - 1, l:c] = (np.arange(l, c) - l) / max(c - l, 1); fb[m - 1, c:r] = (r - np.arange(c, r)) / max(r - c, 1)
    return fb
FB = mel_fb(); WIN = np.hanning(NFFT)

def logmel(path):
    x, sr = sf.read(path, dtype='float32'); x = x[:, 0] if x.ndim > 1 else x
    n = 1 + (len(x) - NFFT) // HOP
    fr = np.lib.stride_tricks.as_strided(x, (n, NFFT), (x.strides[0] * HOP, x.strides[0])) * WIN
    p = np.abs(np.fft.rfft(fr, axis=1)) ** 2
    return 10 * np.log10(p @ FB.T + 1e-10), float(np.sqrt((x ** 2).mean()))

def stack(m):  # (T, NMEL) -> (T-CTX+1, NMEL*CTX)
    return np.concatenate([m[i:len(m) - CTX + 1 + i] for i in range(CTX)], axis=1)

def pauc(y, s, p=0.1):
    return roc_auc_score(y, s, max_fpr=p)

def run_id(d, seed=0):
    nf = sorted(glob.glob(f'{d}/normal/*.wav')); af = sorted(glob.glob(f'{d}/abnormal/*.wav'))
    rng = np.random.default_rng(seed); nf = list(rng.permutation(nf))
    test_n, train_n = nf[:len(af)], nf[len(af):]
    feats = {f: logmel(f) for f in train_n + test_n + af}
    y = np.r_[np.zeros(len(test_n)), np.ones(len(af))]; test = test_n + af
    # 1) dumb baseline: loudness distance from normal
    rms_tr = np.array([feats[f][1] for f in train_n]); mu, sd = rms_tr.mean(), rms_tr.std() + 1e-9
    s_rms = np.array([abs(feats[f][1] - mu) / sd for f in test])
    # 2) Mahalanobis on file-level mean+std of log-mel
    emb = lambda f: np.r_[feats[f][0].mean(0), feats[f][0].std(0)]
    E = np.array([emb(f) for f in train_n]); lw = LedoitWolf().fit(E)
    s_mah = lw.mahalanobis(np.array([emb(f) for f in test]))
    # 3) PCA reconstruction of 5-frame context windows (linear analogue of DCASE autoencoder)
    X = np.concatenate([stack(feats[f][0]) for f in train_n]); m0, s0 = X.mean(0), X.std(0) + 1e-6
    pca = PCA(n_components=32, random_state=seed).fit((X - m0) / s0)
    def rec(f):
        Z = (stack(feats[f][0]) - m0) / s0; R = pca.inverse_transform(pca.transform(Z)); return float(((Z - R) ** 2).mean())
    s_pca = np.array([rec(f) for f in test])
    out = {'n_train': len(train_n), 'n_test_normal': len(test_n), 'n_abnormal': len(af)}
    for k, s in [('loudness', s_rms), ('mahalanobis', s_mah), ('pca_recon', s_pca)]:
        out[k] = {'auc': round(roc_auc_score(y, s), 3), 'pauc': round(pauc(y, s), 3)}
    # operating point for best method: threshold at 95th pct of normal-test scores -> recall on abnormal
    best = max(['loudness', 'mahalanobis', 'pca_recon'], key=lambda k: out[k]['auc'])
    s = {'loudness': s_rms, 'mahalanobis': s_mah, 'pca_recon': s_pca}[best]
    thr = np.percentile(s[y == 0], 95); out['best'] = best
    out['recall_at_5pct_false_alarms'] = round(float((s[y == 1] > thr).mean()), 3)
    return out

if __name__ == '__main__':
    root = sys.argv[1]; res = {}
    for d in sorted(glob.glob(f'{root}/**/id_*', recursive=True)):
        res[os.path.basename(d)] = run_id(d); print(os.path.basename(d), json.dumps(res[os.path.basename(d)]), flush=True)
    if len(sys.argv) > 2: json.dump(res, open(sys.argv[2], 'w'), indent=1)
