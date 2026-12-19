"""Job-local motion tracker with gated global assignment, no biometric identity."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment


@dataclass
class Track:
    number: int
    box: np.ndarray
    velocity: np.ndarray
    last: float
    colors: np.ndarray

    def costs(self, boxes, now, colors):
        # Motion decays after 1.5 seconds without an observation.
        predicted = self.box + np.tile(self.velocity, 2) * min(now - self.last, 1.5)
        size = predicted[2:] - predicted[:2]
        sizes = boxes[:, 2:] - boxes[:, :2]
        intersection = np.maximum(
            0,
            np.minimum(predicted[2:], boxes[:, 2:])
            - np.maximum(predicted[:2], boxes[:, :2]),
        ).prod(axis=1)
        iou = intersection / (size.prod() + sizes.prod(axis=1) - intersection)
        delta = (boxes[:, :2] + boxes[:, 2:] - predicted[:2] - predicted[2:]) / 2
        distance = np.linalg.norm(delta, axis=1) / np.maximum(size[1], sizes[:, 1])
        # The bottom edge is less sensitive to a person being partially
        # occluded at head height. Blend observed and predicted location.
        feet = np.abs(boxes[:, 3] - predicted[3]) / size[1]
        stationary = (
            np.linalg.norm(
                (boxes[:, :2] + boxes[:, 2:] - self.box[:2] - self.box[2:]) / 2, axis=1
            )
            / size[1]
        )
        ratio = np.maximum(size / sizes, sizes / size).max(axis=1)
        color_distance = np.abs(colors - self.colors).mean(axis=1) / 255
        age_penalty = 0.04 * min(now - self.last, 2)
        cost = (
            0.28 * (1 - iou)
            + 0.32 * distance
            + 0.12 * stationary
            + 0.55 * feet
            + 0.1 * (ratio - 1)
            + 0.65 * color_distance
            + age_penalty
        )
        return np.where((distance <= 0.95) & (ratio <= 2.3), cost, 1e6)

    def observe(self, box, now, colors):
        self.colors = 0.7 * self.colors + 0.3 * colors
        if now > self.last:
            shift = box - self.box
            measured = (shift[:2] + shift[2:]) / (2 * (now - self.last))
            self.velocity = 0.6 * measured + 0.4 * self.velocity
        self.box, self.last = box, now


def clothing_colors(image, box):
    # Coarse upper/lower clothing medians only, discarded with the track.
    x, y, right, bottom = box
    band = (right - x) // 4
    middle = image[y:bottom, x + band : right - band]
    h = len(middle)
    return np.concatenate(
        [
            np.median(middle[int(h * a) : max(int(h * a) + 1, int(h * b))], axis=(0, 1))
            for a, b in [(0.2, 0.5), (0.55, 0.85)]
        ]
    )


class Tracker:
    def __init__(self, max_gap):
        self.max_gap = max_gap
        self.active = []
        self.next_id = 1

    def update(self, people, timestamp, image):
        self.active = [t for t in self.active if timestamp - t.last <= self.max_gap]
        if not people:
            return
        boxes = np.asarray([p["bbox"] for p in people], dtype=float)
        colors = np.stack([clothing_colors(image, p["bbox"]) for p in people])
        if self.active:
            costs = np.stack([t.costs(boxes, timestamp, colors) for t in self.active])
            # A dummy assignment allows a new arrival to remain unmatched
            # instead of forcing a poor match to an older track.
            costs = np.vstack([costs, np.full((len(people), len(people)), 1.05)])
            rows, cols = linear_sum_assignment(costs)
            for i, j in zip(rows, cols):
                if i >= len(self.active):
                    continue
                track = self.active[i]
                track.observe(boxes[j], timestamp, colors[j])
                people[j]["track_id"] = track.number
        for person, box, color in zip(people, boxes, colors):
            if "track_id" not in person:
                person["track_id"] = self.next_id
                self.active.append(
                    Track(self.next_id, box, np.zeros(2), timestamp, color)
                )
                self.next_id += 1
