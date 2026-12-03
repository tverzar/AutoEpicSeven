"""Create a global_en asset: full-size black image keeping only the given area of a screenshot.

    python -m dev_tools.assets.make_en_asset SCREENSHOT assets/global_en/x/NAME.png L T R B
"""
import sys

import cv2
import numpy as np


def make_asset(screenshot: str, output: str, area: tuple):
    image = cv2.imread(screenshot)
    l, t, r, b = area
    out = np.zeros_like(image)
    out[t:b, l:r] = image[t:b, l:r]
    cv2.imwrite(output, out)


if __name__ == '__main__':
    make_asset(sys.argv[1], sys.argv[2], tuple(int(x) for x in sys.argv[3:7]))
