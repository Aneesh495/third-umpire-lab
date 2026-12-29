"""Deterministic miniature pitch. Only the generator sees true positions."""

import cv2
import numpy as np

from .geometry import Camera

SIZE = (640, 360)
RADIUS = .036
HALF = .1143
TOP = .7112
BAIL = .012
CREASE = 1.2192
MARKER_HEIGHT = .14


def rig(index, rng):
    eye = np.array([(6.8, 3.2, 1.5), (-2.2, 10.4, 1.65)][index])
    forward = np.array([0, 3.1, .65]) - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    right /= np.linalg.norm(right)
    rotation = np.array([right, np.cross(forward, right), forward])
    f = [570., 725.][index]
    lens = np.array([[f, 0, 320], [0, f, 180], [0, 0, 1.]])
    distortion = np.array([-.06, .012, .0003, 0, 0])
    camera = Camera(lens, distortion, cv2.Rodrigues(rotation)[0], -rotation @ eye, 0.)
    world = [[x, y, z] for x in (-.8, .8) for y in (0., CREASE, 4., 6.) for z in (0., 1.2)]
    world.extend([[x, 0, z] for x in (-HALF, HALF) for z in (0., TOP)])
    pixels = camera.project(world) + rng.normal(0, .09, (len(world), 2))
    data = dict(world=world, pixels=pixels.tolist(), matrix=lens.tolist(), distortion=distortion.tolist())
    return camera, data


def background(camera):
    canvas = np.full((SIZE[1], SIZE[0], 3), (76, 125, 84), np.uint8)

    def polygon(points, color):
        cv2.fillConvexPoly(canvas, np.round(camera.project(points)).astype(np.int32), color, cv2.LINE_AA)

    def line(a, b, color, width):
        start, end = np.round(camera.project([a, b])).astype(int)
        cv2.line(canvas, start, end, color, width, cv2.LINE_AA)

    polygon([[-1.52, -2, 0], [1.52, -2, 0], [1.52, 8, 0], [-1.52, 8, 0]], (141, 182, 206))
    for y in (0, CREASE):
        line([-1.52, y, 0], [1.52, y, 0], (238, 248, 250), 2)
    for x in (-.08, 0, .08):
        line([x, 0, 0], [x, 0, TOP], (59, 117, 171), 4)
        line([x, 0, 0], [x, 0, TOP], (187, 224, 244), 2)
    line([-.10, 0, TOP + BAIL], [.10, 0, TOP + BAIL], (164, 214, 248), 2)
    return canvas


def render(camera, base, ball, bat):
    frame = base.copy()
    bat_uv, ball_uv = camera.project([np.asarray(bat) + [0, 0, MARKER_HEIGHT], ball])
    toe, handle = camera.project([np.asarray(bat) - [0, 0, .24], np.asarray(bat) + [0, 0, .53]])
    cv2.line(frame, tuple(toe.round().astype(int)), tuple(handle.round().astype(int)),
             (72, 108, 151), 6, cv2.LINE_AA)
    for uv, color in ((bat_uv, (232, 74, 31)), (ball_uv, (41, 43, 213))):
        center = tuple(np.round(uv * 16).astype(int))
        cv2.circle(frame, center, 60, color, -1, cv2.LINE_AA, shift=4)
    return frame


def detect(frame):
    """Centroids of high-chroma targets on the miniature rig."""
    blue, green, red = cv2.split(frame)
    result = []
    for channel in (red, blue):
        mask = (channel > 160) & (green < 105)
        ys, xs = np.nonzero(mask)
        if len(xs) < 12 or len(xs) > 140:
            result.append(None)
        else:
            result.append([float(xs.mean()), float(ys.mean())])
    return result
