import cv2
import numpy as np

WINDOW_SIZE_FRACTIONS = [0.25, 0.20, 0.15]
STRIDE_FRACTION = 0.05
VARIANCE_THRESHOLD = 200.0
GAUSSIAN_KERNEL = (5, 5)


def find_safe_zone(img_array: np.ndarray) -> tuple | None:
    gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
    gray = cv2.GaussianBlur(gray, GAUSSIAN_KERNEL, 0)

    img_h, img_w = gray.shape[:2]
    min_dim = min(img_w, img_h)

    best_candidate = None

    for fraction in WINDOW_SIZE_FRACTIONS:
        win_size = int(min_dim * fraction)
        if win_size < 10:
            continue

        stride = max(1, int(min_dim * STRIDE_FRACTION))

        for y in range(0, img_h - win_size + 1, stride):
            for x in range(0, img_w - win_size + 1, stride):
                roi = gray[y : y + win_size, x : x + win_size]
                variance = np.var(roi)

                if variance < VARIANCE_THRESHOLD:
                    if best_candidate is None or variance < best_candidate[4]:
                        best_candidate = (x, y, win_size, win_size, variance)

        if best_candidate is not None:
            break

    if best_candidate is not None:
        return best_candidate[:4]

    return None
