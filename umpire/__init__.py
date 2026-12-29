"""Third Umpire Lab. Coordinates are metres and timestamps are seconds."""

import cv2

cv2.setNumThreads(1)


class LabError(ValueError):
    """A bounded, user-readable failure with a stable machine code."""

    def __init__(self, code, detail):
        self.code = code
        super().__init__(detail)


def require(condition, code, detail):
    if not condition:
        raise LabError(code, detail)
