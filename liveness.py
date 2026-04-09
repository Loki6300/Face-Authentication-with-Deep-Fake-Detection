import math
import random
from collections import deque
from dataclasses import dataclass
from typing import Deque, Optional, Tuple, List, Dict
import numpy as np

@dataclass
class AuthState:
    challenge_started_at: float
    blink_count: int = 0
    challenge_name: str = ""
    challenge_prompt: str = ""
    authenticated: bool = False
    denied: bool = False
    reason: str = ""
    turned_left: bool = False
    turned_right: bool = False

class LivenessAuthenticator:
    def __init__(
        self,
        blink_target: int = 1,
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

    def get_pose_hint_dlib(self, landmarks_dict: Dict[str, List[Tuple[int, int]]], frame_shape: Tuple[int, int]) -> str:
        """
        Calculate head pose using Dlib's 68 landmarks.
        landmarks_dict is from face_recognition.face_landmarks()
        frame_shape: (height, width)
        """
        if not landmarks_dict:
            return "Face not detected"

        h, w = frame_shape
        
        # Key Points:
        # Nose Tip: nose_tip[2]
        # Eye Centers (approx)
        left_eye = np.mean(landmarks_dict['left_eye'], axis=0)
        right_eye = np.mean(landmarks_dict['right_eye'], axis=0)
        nose_tip = landmarks_dict['nose_tip'][2]
        chin = landmarks_dict['chin'][8]
        nose_bridge_top = landmarks_dict['nose_bridge'][0]

        # Normalize coordinates [0, 1]
        nt_x, nt_y = nose_tip[0]/w, nose_tip[1]/h
        le_x, le_y = left_eye[0]/w, left_eye[1]/h
        re_x, re_y = right_eye[0]/w, right_eye[1]/h
        ch_x, ch_y = chin[0]/w, chin[1]/h
        nb_x, nb_y = nose_bridge_top[0]/w, nose_bridge_top[1]/h

        # 1. Distance Check (Eye separation)
        eye_width = max(abs(re_x - le_x), 1e-6)
        if eye_width < 0.12: return "Move CLOSER to camera" # More relaxed
        if eye_width > 0.60: return "Move slightly BACK"   # More relaxed

        # 2. Centering Check (Nose tip)
        if nt_x < 0.25: return "Move your body to the RIGHT" # More relaxed
        if nt_x > 0.75: return "Move your body to the LEFT"  # More relaxed
        if nt_y < 0.20: return "Move LOWER"                   # More relaxed
        if nt_y > 0.80: return "Move HIGHER"                  # More relaxed

        # 3. Yaw (Rotation L/R)
        min_ex = min(le_x, re_x)
        max_ex = max(le_x, re_x)
        total_eye_span = max(max_ex - min_ex, 1e-6)
        yaw_ratio = (nt_x - min_ex) / total_eye_span
        
        if yaw_ratio < 0.25: return "Turn face slightly LEFT" # More relaxed
        if yaw_ratio > 0.75: return "Turn face slightly RIGHT" # More relaxed

        # 4. Pitch (Up/Down)
        upper = abs(nt_y - nb_y)
        lower = abs(ch_y - nt_y)
        pitch_ratio = upper / max(upper + lower, 1e-6)
        
        if pitch_ratio < 0.20: return "Look slightly DOWN" # More relaxed
        if pitch_ratio > 0.80: return "Look slightly UP"   # More relaxed

        return "Position Perfect"

    def _distance_tuple(self, p1: Tuple[int, int], p2: Tuple[int, int]) -> float:
        return math.sqrt((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2)

    def _eye_aspect_ratio_dlib(self, eye_pts: List[Tuple[int, int]]) -> float:
        # pts: 0=left corner, 1,2=top, 3=right corner, 4,5=bottom
        if len(eye_pts) < 6: return 0.5
        v1 = self._distance_tuple(eye_pts[1], eye_pts[5])
        v2 = self._distance_tuple(eye_pts[2], eye_pts[4])
        horiz = self._distance_tuple(eye_pts[0], eye_pts[3])
        return (v1 + v2) / (2.0 * max(horiz, 1e-6))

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

    def _random_challenge(self) -> Tuple[str, str]:
        challenges = [
            ("blink", "Blink your eyes naturally"),
            ("smile", "Smile widely for the camera"),
            ("turn_left", "Slowly turn your head to the LEFT"),
            ("turn_right", "Slowly turn your head to the RIGHT"),
            ("move_head", "Move your head LEFT then RIGHT")
        ]
        return random.choice(challenges)

    def process_frame(
        self,
        landmarks_dict: Optional[Dict[str, List[Tuple[int, int]]]],
        now_s: float,
    ) -> Tuple[Optional[AuthState], dict]:
        diagnostics = {
            "ear": None,
            "smile_ratio": None,
        }
        if self.auth_state is None:
            return None, diagnostics

        elapsed = now_s - self.auth_state.challenge_started_at
        if elapsed > self.challenge_timeout_s and not self.auth_state.authenticated:
            self.auth_state.denied = True
            self.auth_state.reason = "Challenge timeout (possible spoof/deepfake)"
            return self.auth_state, diagnostics

        if not landmarks_dict:
            return self.auth_state, diagnostics

        # 1. Blink Detection (EAR)
        ear_l = self._eye_aspect_ratio_dlib(landmarks_dict['left_eye'])
        ear_r = self._eye_aspect_ratio_dlib(landmarks_dict['right_eye'])
        ear_avg = (ear_l + ear_r) / 2.0
        diagnostics["ear"] = ear_avg

        eyes_closed = (ear_avg < self.ear_threshold)
        if eyes_closed and not self._eyes_closed_prev:
            self.auth_state.blink_count += 1
        self._eyes_closed_prev = eyes_closed

        # 2. Smile Detection
        m_left = landmarks_dict['top_lip'][0]
        m_right = landmarks_dict['top_lip'][6]
        e_left = landmarks_dict['left_eye'][0]
        e_right = landmarks_dict['right_eye'][3]
        
        mouth_width = self._distance_tuple(m_left, m_right)
        eye_dist = max(self._distance_tuple(e_left, e_right), 1e-6)
        smile_ratio = mouth_width / eye_dist
        diagnostics["smile_ratio"] = smile_ratio

        # 3. Yaw Detection
        nose_tip = landmarks_dict['nose_tip'][2]
        le_x = np.mean(landmarks_dict['left_eye'], axis=0)[0]
        re_x = np.mean(landmarks_dict['right_eye'], axis=0)[0]
        min_ex = min(le_x, re_x)
        total_span = max(abs(re_x - le_x), 1e-6)
        yaw_ratio = (nose_tip[0] - min_ex) / total_span

        if yaw_ratio < 0.25: self.auth_state.turned_left = True
        if yaw_ratio > 0.75: self.auth_state.turned_right = True

        chal = self.auth_state.challenge_name
        if chal == "blink" and self.auth_state.blink_count >= self.blink_target:
            self.auth_state.authenticated = True
            self.auth_state.reason = "Live user verified (blink)"
        elif chal == "smile" and smile_ratio > 1.10:
            self.auth_state.authenticated = True
            self.auth_state.reason = "Live user verified (smile)"
        elif chal in ["move_head", "turn_left", "turn_right"]:
            if (chal == "turn_left" and self.auth_state.turned_left) or \
               (chal == "turn_right" and self.auth_state.turned_right) or \
               (chal == "move_head" and self.auth_state.turned_left and self.auth_state.turned_right):
                self.auth_state.authenticated = True
                self.auth_state.reason = "Live user verified (head turn)"

        return self.auth_state, diagnostics

    def get_pose_hint(self, landmarks) -> str:
        """
        Calculate precise head pose and return a helpful instruction.
        Tuned for high-accuracy liveness check positioning.
        """
        if not landmarks:
            return "Face not detected"

        nose = landmarks[1]
        left_eye = landmarks[33]
        right_eye = landmarks[263]
        forehead = landmarks[10]
        chin = landmarks[152]

        # 1. Distance Check (Eye separation)
        eye_width = max(abs(right_eye.x - left_eye.x), 1e-6)
        if eye_width < 0.18:
            return "Move CLOSER to camera"
        if eye_width > 0.45:
            return "Move slightly BACK"

        # 2. Centering Check (Nose relative to frame center 0.5, 0.5)
        if nose.x < 0.35:
            return "Move your body to the RIGHT"
        if nose.x > 0.65:
            return "Move your body to the LEFT"
        if nose.y < 0.25:
            return "Move LOWER"
        if nose.y > 0.75:
            return "Move HIGHER"

        # 3. Yaw (Left/Right Rotation)
        min_x = min(left_eye.x, right_eye.x)
        yaw_ratio = (nose.x - min_x) / eye_width
        
        if yaw_ratio < 0.35: # Slightly more relaxed (was 0.38)
            return "Turn face slightly LEFT"
        if yaw_ratio > 0.65: # Slightly more relaxed (was 0.62)
            return "Turn face slightly RIGHT"

        # 4. Pitch (Up/Down Tilt)
        face_height = max(abs(chin.y - forehead.y), 1e-6)
        pitch_ratio = (nose.y - forehead.y) / face_height
        
        if pitch_ratio < 0.42:
            return "Look slightly DOWN"
        if pitch_ratio > 0.58:
            return "Look slightly UP"

        return "Position Perfect"

    def process_batch(self, frame_data_list: List[dict], challenge_name: str) -> dict:
        """
        Process a batch of (frame, landmarks) for a challenge.
        frame_data_list: list of {"frame": bgr, "landmarks": dict or None}
        """
        self.reset()
        self.auth_state = AuthState(
            challenge_started_at=0.0,
            challenge_name=challenge_name
        )
        
        pseudotime = 0.0
        for data in frame_data_list:
            landmarks = data.get("landmarks")
            state, diag = self.process_frame(landmarks, now_s=pseudotime)
            if state and state.authenticated:
                return {"pass": True, "reason": state.reason, "diagnostics": diag}
            pseudotime += 0.4

        reason = self.auth_state.reason if self.auth_state and self.auth_state.reason else f"Failed to detect {challenge_name}"
        return {"pass": False, "reason": reason, "diagnostics": {}}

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
