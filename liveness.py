import math
import random
from collections import deque
from dataclasses import dataclass
from typing import Deque, Optional, Tuple

import cv2
import mediapipe as mp


LEFT_EYE_IDX = [33, 160, 158, 133, 153, 144]
RIGHT_EYE_IDX = [362, 385, 387, 263, 373, 380]


@dataclass
class AuthState:
    challenge_started_at: float
    blink_count: int = 0
    challenge_name: str = ""
    challenge_prompt: str = ""
    authenticated: bool = False
    denied: bool = False
    reason: str = ""


class LivenessAuthenticator:
    def __init__(
        self,
        blink_target: int = 2,
        ear_threshold: float = 0.20,
        challenge_timeout_s: float = 10.0,
        min_motion_std: float = 2.0,
        history_size: int = 45,
    ) -> None:
        self.blink_target = blink_target
        self.ear_threshold = ear_threshold
        self.challenge_timeout_s = challenge_timeout_s
        self.min_motion_std = min_motion_std
        self.face_center_history: Deque[Tuple[float, float]] = deque(maxlen=history_size)

        self.auth_state: Optional[AuthState] = None
        self._eyes_closed_prev = False

        self.face_mesh = None
        # Some mediapipe builds expose only Tasks API (no mp.solutions).
        if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
            self._mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self._mp_face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
            )

    @staticmethod
    def _random_challenge() -> Tuple[str, str]:
        challenge_name = random.choice(["blink", "move_head"])
        if challenge_name == "blink":
            return challenge_name, "Challenge: Blink naturally 2 times"
        return challenge_name, "Challenge: Move your head left/right"

    def reset(self) -> None:
        self.auth_state = None
        self._eyes_closed_prev = False
        self.face_center_history.clear()

    def start_if_needed(self, now_s: float) -> None:
        if self.auth_state is None:
            challenge_name, challenge_prompt = self._random_challenge()
            self.auth_state = AuthState(
                challenge_started_at=now_s,
                challenge_name=challenge_name,
                challenge_prompt=challenge_prompt,
            )

    def process_frame(
        self,
        frame_bgr,
        face_box: Optional[Tuple[int, int, int, int]],
        now_s: float,
    ) -> Tuple[Optional[AuthState], dict]:
        diagnostics = {
            "ear": None,
            "motion_std": None,
            "face_mesh_available": self.face_mesh is not None,
        }
        if self.auth_state is None:
            return None, diagnostics

        elapsed = now_s - self.auth_state.challenge_started_at
        if elapsed > self.challenge_timeout_s and not self.auth_state.authenticated:
            self.auth_state.denied = True
            self.auth_state.reason = "Challenge timeout (possible spoof/deepfake)"
            return self.auth_state, diagnostics

        if face_box is None:
            return self.auth_state, diagnostics

        x, y, w, h = face_box
        cx = x + (w / 2.0)
        cy = y + (h / 2.0)
        self.face_center_history.append((cx, cy))
        diagnostics["motion_std"] = self._motion_std()

        if self.face_mesh is not None:
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            results = self.face_mesh.process(frame_rgb)
            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark
                ear_left = self._eye_aspect_ratio(landmarks, LEFT_EYE_IDX)
                ear_right = self._eye_aspect_ratio(landmarks, RIGHT_EYE_IDX)
                ear_avg = (ear_left + ear_right) / 2.0
                diagnostics["ear"] = ear_avg

                eyes_closed = ear_avg < self.ear_threshold
                if eyes_closed and not self._eyes_closed_prev:
                    self.auth_state.blink_count += 1
                self._eyes_closed_prev = eyes_closed

                challenge_name = self.auth_state.challenge_name
                if challenge_name == "blink":
                    if self.auth_state.blink_count >= self.blink_target:
                        self.auth_state.authenticated = True
                        self.auth_state.reason = "Live user verified (blink challenge)"
                elif challenge_name == "move_head":
                    if (diagnostics["motion_std"] or 0.0) >= self.min_motion_std:
                        self.auth_state.authenticated = True
                        self.auth_state.reason = "Live user verified (head-motion challenge)"
        else:
            # Fallback mode when face-mesh API is unavailable.
            if (diagnostics["motion_std"] or 0.0) >= (self.min_motion_std * 1.5):
                self.auth_state.authenticated = True
                self.auth_state.reason = "Live user verified (motion fallback)"

        return self.auth_state, diagnostics

    @staticmethod
    def _distance(a, b) -> float:
        return math.sqrt(((a.x - b.x) ** 2) + ((a.y - b.y) ** 2))

    def _eye_aspect_ratio(self, landmarks, idx) -> float:
        p1, p2, p3, p4, p5, p6 = [landmarks[i] for i in idx]
        vertical = self._distance(p2, p6) + self._distance(p3, p5)
        horizontal = max(self._distance(p1, p4), 1e-6)
        return vertical / (2.0 * horizontal)

    def _motion_std(self) -> float:
        if len(self.face_center_history) < 5:
            return 0.0
        xs = [p[0] for p in self.face_center_history]
        ys = [p[1] for p in self.face_center_history]
        x_mean = sum(xs) / len(xs)
        y_mean = sum(ys) / len(ys)
        x_var = sum((x - x_mean) ** 2 for x in xs) / len(xs)
        y_var = sum((y - y_mean) ** 2 for y in ys) / len(ys)
        return math.sqrt(x_var + y_var)
