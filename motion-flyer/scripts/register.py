"""Registers the gala-dinner visual onto flyer 3 (SIFT + RANSAC similarity):
  gala_to_flyer.npy       organizer (photo)  gala px -> flyer-3 px
  gala_logo_to_flyer.npy  logo               gala px -> flyer-3 px
usage: register.py flyer3.jpg gala.jpg out_dir
(the matrices shipped in sources/ come from this matching; a re-run can differ by a few pixels)"""
import os, sys
import cv2
import numpy as np

F3, GALA, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
f = cv2.imread(F3); g = cv2.imread(GALA)
sift = cv2.SIFT_create(6000)


def register(fbox, gbox, fzoom=1.0):
    fx0, fy0, fx1, fy1 = fbox; gx0, gy0, gx1, gy1 = gbox
    fc = f[fy0:fy1, fx0:fx1]
    if fzoom != 1:
        fc = cv2.resize(fc, None, fx=fzoom, fy=fzoom, interpolation=cv2.INTER_CUBIC)
    k1, d1 = sift.detectAndCompute(cv2.cvtColor(g[gy0:gy1, gx0:gx1], cv2.COLOR_BGR2GRAY), None)
    k2, d2 = sift.detectAndCompute(cv2.cvtColor(fc, cv2.COLOR_BGR2GRAY), None)
    ms = cv2.BFMatcher().knnMatch(d1, d2, k=2)
    good = [m for m, n in ms if m.distance < 0.75 * n.distance]
    p1 = np.float32([k1[m.queryIdx].pt for m in good]) + [gx0, gy0]
    p2 = np.float32([k2[m.trainIdx].pt for m in good]) / fzoom + [fx0, fy0]
    A, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=1.5)
    r = (p1 @ A[:, :2].T + A[:, 2]) - p2
    print(f'{inl.sum()}/{len(good)} inliers, scale {np.hypot(A[0, 0], A[1, 0]):.4f}, '
          f'residual {np.sqrt((r[inl[:, 0] > 0] ** 2).sum(1)).mean():.2f}px')
    return A


np.save(os.path.join(OUT, 'gala_to_flyer.npy'), register((540, 0, 1054, 700), (560, 700, 1686, 1700)))
np.save(os.path.join(OUT, 'gala_logo_to_flyer.npy'), register((95, 105, 490, 228), (455, 430, 1235, 670), 2.0))
