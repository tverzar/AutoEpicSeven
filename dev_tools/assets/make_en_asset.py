"""Create a global_en asset: full-size black image keeping only the given area of a screenshot.

    python -m dev_tools.assets.make_en_asset SCREENSHOT assets/global_en/x/NAME.png L T R B
    python -m dev_tools.assets.make_en_asset SCREENSHOT assets/global_en/x/NAME.png L T R B --auto [THRESHOLD]

With ``--auto`` the area is shrunk to the bounding box of bright text (all channels above
THRESHOLD, default 200) found inside L T R B, plus a 2 px margin.
"""
import sys

import cv2
import numpy as np


def text_bbox(image, area, threshold=200, margin=2):
    l, t, r, b = area
    mask = image[t:b, l:r].min(axis=2) > threshold
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        raise ValueError(f'No bright text in {area}')
    return (max(l + xs.min() - margin, 0), max(t + ys.min() - margin, 0),
            min(l + xs.max() + 1 + margin, image.shape[1]), min(t + ys.max() + 1 + margin, image.shape[0]))


def make_asset(screenshot: str, output: str, area: tuple, auto=False, threshold=200):
    image = cv2.imread(screenshot)
    if auto:
        area = text_bbox(image, area, threshold)
    l, t, r, b = area
    out = np.zeros_like(image)
    out[t:b, l:r] = image[t:b, l:r]
    cv2.imwrite(output, out)
    return area


if __name__ == '__main__':
    args = sys.argv[1:]
    auto = '--auto' in args
    if auto:
        i = args.index('--auto')
        thr = int(args[i + 1]) if len(args) > i + 1 else 200
        args = args[:i]
    else:
        thr = 200
    print(make_asset(args[0], args[1], tuple(int(x) for x in args[2:6]), auto=auto, threshold=thr))
