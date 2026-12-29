"""Camera model and two-ray intersection in the pitch coordinate system."""

from dataclasses import dataclass

import cv2
import numpy as np

from . import require


@dataclass
class Camera:
    matrix: np.ndarray
    distortion: np.ndarray
    rotation: np.ndarray
    translation: np.ndarray
    rms: float

    def project(self, xyz):
        points, _ = cv2.projectPoints(np.asarray(xyz, dtype=float).reshape(-1, 3), self.rotation,
                                      self.translation, self.matrix, self.distortion)
        return points.reshape(-1, 2)

    def ray(self, uv):
        point = cv2.undistortPoints(np.asarray(uv, dtype=float).reshape(1, 1, 2),
                                    self.matrix, self.distortion).ravel()
        rotation = cv2.Rodrigues(self.rotation)[0]
        origin = -rotation.T @ self.translation.ravel()
        direction = rotation.T @ np.r_[point, 1.]
        return origin, direction / np.linalg.norm(direction)


def calibrate(data):
    xyz = np.asarray(data["world"], dtype=float)
    uv = np.asarray(data["pixels"], dtype=float)
    matrix = np.asarray(data["matrix"], dtype=float)
    distortion = np.asarray(data["distortion"], dtype=float)
    require(8 <= len(xyz) <= 256 and xyz.shape == (len(xyz), 3) and uv.shape == (len(xyz), 2)
            and matrix.shape == (3, 3) and distortion.shape == (5,), "CALIBRATION", "Invalid camera dimensions")
    require(all(np.isfinite(a).all() for a in (xyz, uv, matrix, distortion))
            and np.linalg.matrix_rank(xyz - xyz.mean(axis=0)) == 3,
            "CALIBRATION", "Need finite points spanning three dimensions")
    require(np.all((matrix.diagonal()[:2] >= 100) & (matrix.diagonal()[:2] <= 10000))
            and np.max(abs(distortion)) <= .3 and np.allclose(matrix[2], [0, 0, 1])
            and np.allclose([matrix[0, 1], matrix[1, 0]], 0),
            "CALIBRATION", "Unsupported lens")
    ok, rotation, translation = cv2.solvePnP(xyz, uv, matrix, distortion)
    require(ok, "CALIBRATION", "Camera pose failed")
    camera = Camera(matrix, distortion, rotation, translation, 0.)
    delta = camera.project(xyz) - uv
    camera.rms = float(np.sqrt(np.mean(np.sum(delta**2, axis=1))))
    depth = (xyz @ cv2.Rodrigues(rotation)[0].T + translation.ravel())[:, 2]
    require(camera.rms <= 1 and np.all(depth > 0), "CALIBRATION", "Bad reprojection or negative depth")
    return camera


def check_grid(camera, calibration, grid):
    """Report withheld ruler residuals without refitting on the check points."""
    xyz = np.asarray(grid["world"], dtype=float)
    uv = np.asarray(grid["pixels"], dtype=float)
    require(4 <= len(xyz) <= 256 and xyz.shape == (len(xyz), 3) and uv.shape == (len(xyz), 2)
            and np.isfinite(xyz).all() and np.isfinite(uv).all(), "GRID", "Invalid check grid")
    survey = np.asarray(calibration["world"])
    distance = np.linalg.norm(xyz[:, None, :] - survey[None, :, :], axis=2)
    require(distance.min() > 1e-6, "GRID", "Check grid repeats a fitted survey point")
    residual = np.linalg.norm(camera.project(xyz) - uv, axis=1)
    return dict(count=len(xyz), residual_px=residual.tolist(),
                rms_px=float(np.sqrt(np.mean(residual**2))), max_px=float(residual.max()))


def intersect(a, b, first, second):
    origin_a, direction_a = a.ray(first)
    origin_b, direction_b = b.ray(second)
    cross = np.linalg.norm(np.cross(direction_a, direction_b))
    require(cross >= .15, "PARALLAX", "Insufficient stereo baseline")
    distances = np.linalg.lstsq(np.column_stack([direction_a, -direction_b]),
                                origin_b - origin_a, rcond=None)[0]
    require(np.min(distances) > 0, "PARALLAX", "Point behind a camera")
    point_a = origin_a + distances[0] * direction_a
    point_b = origin_b + distances[1] * direction_b
    return (point_a + point_b) / 2, float(np.linalg.norm(point_a - point_b))
