import cv2
import time


class GestureVisualizer:
    def __init__(self, config):
        self.config = config
        self.tip_ids = [4, 8, 12, 16, 20]
        self.last_flash = None
        self.flash_until = 0
        self.colors = {
            "open_palm": (0, 220, 255),
            "two_fingers": (255, 255, 0),
            "pinch": (255, 0, 180),
            "three_fingers": (160, 80, 255),
            "index_only": (255, 120, 30),
            "fist": (0, 140, 255),
            "thumb_up": (70, 220, 80),
            "thumb_only": (70, 220, 80),
            "four_fingers": (210, 80, 255),
            "volume_pose": (220, 220, 0),
            "unknown": (160, 160, 160),
            "none": (160, 160, 160),
        }
        self.action_names = {
            "left_click": "LEFT CLICK",
            "right_click": "RIGHT CLICK",
            "drag": "DRAG",
            "previous_slide": "PREV SLIDE",
            "next_slide": "NEXT SLIDE",
            "left_double_click": "DOUBLE CLICK",
            "start_slideshow": "START",
            "start_slideshow_current": "START CURRENT",
            "exit_slideshow": "EXIT",
            "media_previous": "PREVIOUS",
            "media_next": "NEXT",
            "media_play": "PLAY",
            "media_play_pause": "PLAY/PAUSE",
            "media_pause": "PAUSE",
            "volume_up": "VOL +",
            "volume_down": "VOL -",
            "volume_adjust": "VOLUME",
        }

    def draw(self, img, hand, gesture, mode, action=""):
        if not hand or not gesture:
            return img

        raw_name = gesture.raw_name or "none"
        color = self.colors.get(raw_name, self.colors["unknown"])
        lm = hand["lmList"]
        bbox = hand["bbox"]
        center = hand["center"]

        self._draw_focus_box(img, bbox, color)
        self._draw_gesture_label(img, bbox, raw_name, gesture.name, color)

        if raw_name == "open_palm":
            self._draw_open_palm(img, lm, center, gesture, mode, color)
        elif raw_name == "two_fingers":
            self._draw_two_fingers(img, lm, gesture, mode, color)
        elif raw_name == "pinch":
            self._draw_pinch(img, lm, gesture, color)
        elif raw_name == "three_fingers":
            self._draw_three_fingers(img, lm, color)
        elif raw_name == "index_only":
            self._draw_index_only(img, lm, color)
        elif raw_name == "fist":
            self._draw_fist(img, center, bbox, gesture, color)
        elif raw_name in ("thumb_up", "thumb_only"):
            self._draw_thumb_only(img, lm, mode, color)
        elif raw_name == "four_fingers":
            self._draw_four_fingers(img, lm, center, mode, color)
        elif raw_name == "volume_pose":
            self._draw_volume_pose(img, lm, bbox, color)
        else:
            self._draw_active_tips(img, lm, gesture.fingers, color)

        self._draw_action_feedback(img, action, center, color)
        return img

    def _draw_open_palm(self, img, lm, center, gesture, mode, color):
        for tip_id in self.tip_ids:
            self._draw_tip(img, lm[tip_id], color, radius=11)
        target = self.config.get("presentation", {}).get("start_confirm_frames", 12)
        self._draw_progress_ring(img, center, gesture.stable_frames, target, color, radius=42)
        if mode == "presentation":
            label = "START PPT"
        elif mode == "media":
            label = "PLAY/PAUSE"
        else:
            label = "OPEN PALM"
        cv2.putText(img, label, (center[0] - 72, center[1] + 64), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 2)

    def _draw_two_fingers(self, img, lm, gesture, mode, color):
        index = lm[8]
        middle = lm[12]
        cv2.line(img, self._pt(index), self._pt(middle), color, 3)
        self._draw_tip(img, index, color, radius=13)
        self._draw_tip(img, middle, color, radius=13)
        if gesture.distance is not None:
            threshold = self.config["mouse"].get("click_distance", 43)
            release = self.config["mouse"].get("click_release_distance", threshold + 15)
            ratio = 1.0 - min(max((gesture.distance - threshold) / max(release - threshold, 1), 0.0), 1.0)
            if ratio > 0:
                mid = self._midpoint(index, middle)
                cv2.circle(img, mid, int(12 + ratio * 15), (255, 0, 180), 2)
        cv2.putText(img, "MOVE", (index[0] - 35, index[1] - 28), cv2.FONT_HERSHEY_SIMPLEX, 0.64, color, 2)

    def _draw_pinch(self, img, lm, gesture, color):
        index = lm[8]
        middle = lm[12]
        mid = self._midpoint(index, middle)
        cv2.line(img, self._pt(index), self._pt(middle), color, 2)
        cv2.circle(img, mid, 20, color, cv2.FILLED)
        cv2.circle(img, mid, 30, color, 3)
        cv2.putText(img, "PINCH", (mid[0] - 42, mid[1] - 34), cv2.FONT_HERSHEY_SIMPLEX, 0.68, color, 2)
        target = self.config["mouse"].get("click_confirm_frames", 5)
        self._draw_progress_ring(img, mid, gesture.stable_frames, target, color, radius=42)

    def _draw_index_only(self, img, lm, color):
        index = lm[8]
        self._draw_tip(img, index, color, radius=16)
        cv2.circle(img, self._pt(index), 28, color, 2)
        cv2.putText(img, "RIGHT", (index[0] - 45, index[1] - 34), cv2.FONT_HERSHEY_SIMPLEX, 0.64, color, 2)

    def _draw_three_fingers(self, img, lm, color):
        for tip_id in [8, 12, 16]:
            self._draw_tip(img, lm[tip_id], color, radius=12)
        mid = self._midpoint(lm[8], lm[16])
        cv2.circle(img, mid, 34, color, 2)
        cv2.putText(img, "DOUBLE", (mid[0] - 58, mid[1] - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.64, color, 2)

    def _draw_fist(self, img, center, bbox, gesture, color):
        cv2.circle(img, center, 24, color, cv2.FILLED)
        cv2.circle(img, center, 38, color, 3)
        x, y, w, h = bbox
        cv2.rectangle(img, (x - 26, y - 26), (x + w + 26, y + h + 26), color, 4)
        target = self.config["mouse"].get("drag_confirm_frames", 5)
        self._draw_progress_ring(img, center, gesture.stable_frames, target, color, radius=52)
        cv2.putText(img, "DRAG", (center[0] - 42, center[1] + 64), cv2.FONT_HERSHEY_SIMPLEX, 0.68, color, 2)

    def _draw_thumb_only(self, img, lm, mode, color):
        thumb = lm[4]
        self._draw_tip(img, thumb, color, radius=15)
        start = (thumb[0], thumb[1] + 48)
        end = (thumb[0], thumb[1] + 8)
        cv2.arrowedLine(img, start, end, color, 5, tipLength=0.35)
        label = "PREV" if mode in ("presentation", "media") else "THUMB"
        cv2.putText(img, label, (thumb[0] - 48, thumb[1] - 28), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 2)

    def _draw_four_fingers(self, img, lm, center, mode, color):
        for tip_id in [8, 12, 16, 20]:
            self._draw_tip(img, lm[tip_id], color, radius=11)
        start = (center[0], center[1] - 50)
        end = (center[0], center[1] - 8)
        cv2.arrowedLine(img, start, end, color, 5, tipLength=0.35)
        label = "NEXT" if mode in ("presentation", "media") else "FOUR"
        cv2.putText(img, label, (center[0] - 45, center[1] + 54), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 2)

    def _draw_volume_pose(self, img, lm, bbox, color):
        thumb = lm[4]
        index = lm[8]
        mid = self._midpoint(thumb, index)
        cv2.line(img, self._pt(thumb), self._pt(index), color, 3)
        cv2.circle(img, mid, 24, color, 3)
        self._draw_tip(img, thumb, color, radius=11)
        self._draw_tip(img, index, color, radius=11)
        x, y, w, _ = bbox
        bar_x = x - 20
        bar_y = max(30, y - 54)
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + w + 40, bar_y + 12), (70, 70, 70), cv2.FILLED)
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + w // 2 + 20, bar_y + 12), color, cv2.FILLED)
        cv2.putText(img, "VOLUME", (bar_x, bar_y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    def _draw_active_tips(self, img, lm, fingers, color):
        for index, is_up in enumerate(fingers or []):
            if is_up and index < len(self.tip_ids):
                self._draw_tip(img, lm[self.tip_ids[index]], color, radius=10)

    def _draw_tip(self, img, point, color, radius=10):
        pt = self._pt(point)
        cv2.circle(img, pt, radius + 5, (20, 20, 20), cv2.FILLED)
        cv2.circle(img, pt, radius, color, cv2.FILLED)
        cv2.circle(img, pt, radius + 6, color, 2)

    def _draw_focus_box(self, img, bbox, color):
        x, y, w, h = bbox
        cv2.rectangle(img, (x - 18, y - 18), (x + w + 18, y + h + 18), color, 2)

    def _draw_gesture_label(self, img, bbox, raw_name, stable_name, color):
        x, y, _, _ = bbox
        label = raw_name.upper()
        if stable_name == "warming_up":
            label += " ..."
        cv2.putText(img, label, (x - 18, max(30, y - 28)), cv2.FONT_HERSHEY_SIMPLEX, 0.75, color, 2)

    def _draw_progress_ring(self, img, center, frames, target, color, radius=36):
        target = max(int(target), 1)
        progress = min(max(frames / target, 0.0), 1.0)
        cv2.circle(img, center, radius, (70, 70, 70), 3)
        angle = int(progress * 360)
        cv2.ellipse(img, center, (radius, radius), -90, 0, angle, color, 5)
        cv2.putText(img, "{}/{}".format(min(frames, target), target), (center[0] - 23, center[1] + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1)

    def _draw_action_feedback(self, img, action, center, color):
        now = time.time()
        if action and action not in ("mouse_move", "volume_cooling"):
            self.last_flash = action
            self.flash_until = now + 0.35

        if not self.last_flash or now > self.flash_until:
            return

        action_key = self.last_flash.split(":")[0]
        label = self.action_names.get(action_key, action_key.upper())
        alpha = max((self.flash_until - now) / 0.35, 0.0)
        radius = int(32 + (1.0 - alpha) * 42)
        cv2.circle(img, center, radius, color, 3)
        self._draw_badge(img, label, color)

    def _draw_badge(self, img, label, color):
        h, w = img.shape[:2]
        text_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.82, 2)
        box_w = text_size[0] + 46
        x1 = max(20, (w - box_w) // 2)
        y1 = 24
        x2 = x1 + box_w
        y2 = y1 + 48
        overlay = img.copy()
        cv2.rectangle(overlay, (x1, y1), (x2, y2), (20, 20, 20), cv2.FILLED)
        cv2.addWeighted(overlay, 0.72, img, 0.28, 0, img)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
        cv2.putText(img, label, (x1 + 23, y1 + 32), cv2.FONT_HERSHEY_SIMPLEX, 0.82, (255, 255, 255), 2)

    def _pt(self, point):
        return int(point[0]), int(point[1])

    def _midpoint(self, p1, p2):
        return int((p1[0] + p2[0]) / 2), int((p1[1] + p2[1]) / 2)


class StatusPanel:#在画面左上角绘制状态面板
    def __init__(self, config):
        self.config = config

    def draw(self, img, mode, gesture, action, fps, active_process, volume=None):
        if self.config.get("ui", {}).get("show_region", True):
            region = self.config["control_region"]
            cv2.rectangle(
                img,
                (region["x1"], region["y1"]),
                (region["x2"], region["y2"]),
                (0, 255, 255),
                3,
            )

        if not self.config.get("ui", {}).get("show_panel", True):
            return img

        cv2.rectangle(img, (10, 10), (430, 185), (20, 20, 20), cv2.FILLED)
        rows = [
            ("Context", mode),
            ("Gesture", gesture.raw_name),
            ("Stable", str(gesture.stable_frames)),
            ("Action", action or "-"),
            ("FPS", str(int(fps))),
            ("Process", active_process or "-"),
        ]
        if volume is not None:
            rows.append(("Volume", "{}%".format(int(volume * 100))))

        y = 38
        for key, value in rows:
            cv2.putText(img, "{}: {}".format(key, value), (25, y), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (255, 255, 255), 1)
            y += 23
        return img
