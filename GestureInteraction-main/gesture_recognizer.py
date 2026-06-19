import math
from dataclasses import dataclass


@dataclass
class GestureState:#保存当前手势状态
    name: str#稳定后的手势名称
    raw_name: str#当前帧原始识别结果
    fingers: list#五指伸展状态
    stable_frames: int#连续识别到同一手势的帧数
    distance: float = None#两指距离


class GestureRecognizer:#基于几何规则识别手势
    def __init__(self, click_distance=43, click_release_distance=None, stable_frames=3):
        self.click_distance = click_distance#捏合进入阈值
        self.click_release_distance = click_release_distance or click_distance + 15#捏合释放阈值
        self.stable_frames = stable_frames#稳定帧阈值
        self.prev_raw = "none"#上一帧原始手势
        self.same_frames = 0#连续相同帧数
        self.pinch_active = False#当前是否处于捏合状态
    #每帧调用一次，统计连续相同手势的帧数

    def update(self, fingers, distance=None, hand=None):
        raw_name = self._classify(fingers, distance, hand)#得到原始手势
        if raw_name == self.prev_raw:
            self.same_frames += 1
        else:
            self.same_frames = 1
            self.prev_raw = raw_name

        stable_name = raw_name if self.same_frames >= self.stable_frames else "warming_up"
        return GestureState(
            name=stable_name,
            raw_name=raw_name,
            fingers=list(fingers),
            stable_frames=self.same_frames,
            distance=distance,
        )

    def reset(self):
        self.prev_raw = "none"
        self.same_frames = 0
        self.pinch_active = False
#核心手势分类函数
    def _classify(self, fingers, distance, hand=None):
        if not fingers:
            return "none"

        if fingers == [0, 0, 0, 0, 0]:
            if hand and self._is_thumb_up_pose(hand, fingers):
                return "thumb_up"
            return "fist"
        if hand and self._is_thumb_up_pose(hand, fingers):
            return "thumb_up"
        if fingers == [1, 1, 1, 1, 1]:
            return "open_palm"
        if fingers[1] == 1 and fingers[2] == 1 and sum(fingers) == 2:
            if distance is not None:
                if self.pinch_active and distance < self.click_release_distance:
                    return "pinch"
                if distance < self.click_distance:
                    self.pinch_active = True
                    return "pinch"
                self.pinch_active = False
            return "two_fingers"
        self.pinch_active = False
        if fingers == [0, 1, 1, 1, 0]:
            return "three_fingers"
        if fingers == [0, 1, 0, 0, 0]:
            return "index_only"
        if fingers == [1, 0, 0, 0, 0]:
            if hand and not self._is_thumb_side_pose(hand):
                return "fist"
            return "thumb_only"
        if fingers == [0, 1, 1, 1, 1]:
            return "four_fingers"
        if fingers == [1, 0, 1, 1, 1]:
            return "volume_pose"
        return "unknown"
    #判断是否为大拇指向上
    def _is_thumb_up_pose(self, hand, fingers):
        lm = hand.get("lmList", [])
        if len(lm) < 21:
            return False

        bbox = hand.get("bbox", (0, 0, 1, 1))
        hand_w = max(float(bbox[2]), 1.0)
        hand_h = max(float(bbox[3]), 1.0)
        tolerance = hand_h * 0.03

        thumb_tip = lm[4]
        thumb_ip = lm[3]
        thumb_mcp = lm[2]
        thumb_cmc = lm[1]
        palm_top = min(lm[idx][1] for idx in (5, 9, 13, 17))
        palm_center_x = sum(lm[idx][0] for idx in (0, 5, 9, 13, 17)) / 5.0
        palm_center_y = sum(lm[idx][1] for idx in (0, 5, 9, 13, 17)) / 5.0

        thumb_rise = thumb_mcp[1] - thumb_tip[1]
        thumb_drift = abs(thumb_tip[0] - thumb_mcp[0])
        thumb_length = ((thumb_tip[0] - thumb_mcp[0]) ** 2 + (thumb_tip[1] - thumb_mcp[1]) ** 2) ** 0.5
        thumb_to_palm = self._distance(thumb_tip, (palm_center_x, palm_center_y))
        thumb_ip_angle = self._joint_angle(thumb_mcp, thumb_ip, thumb_tip)
        thumb_mcp_angle = self._joint_angle(thumb_cmc, thumb_mcp, thumb_ip)

        thumb_points_up = (
            thumb_tip[1] < thumb_ip[1] - tolerance
            and thumb_tip[1] < thumb_mcp[1] - tolerance
            and thumb_tip[1] < palm_top - hand_h * 0.08
            and thumb_tip[1] < palm_center_y - hand_h * 0.22
            and thumb_rise > hand_h * 0.25
            and thumb_rise > thumb_drift * 0.8
            and thumb_length > max(hand_h * 0.28, hand_w * 0.18)
            and thumb_to_palm > max(hand_h * 0.36, hand_w * 0.30)
            and thumb_ip_angle > 145
            and thumb_mcp_angle > 115
        )
        if not thumb_points_up:
            return False

        return self._folded_finger_count(lm, hand_h) >= 3 and sum(fingers[1:]) <= 1

    def _is_thumb_side_pose(self, hand):
        lm = hand.get("lmList", [])
        if len(lm) < 21:
            return False

        bbox = hand.get("bbox", (0, 0, 1, 1))
        hand_w = max(float(bbox[2]), 1.0)
        hand_h = max(float(bbox[3]), 1.0)
        margin = hand_w * 0.08

        thumb_tip = lm[4]
        thumb_ip = lm[3]
        thumb_mcp = lm[2]
        thumb_cmc = lm[1]
        finger_mcp_x = [lm[idx][0] for idx in (5, 9, 13, 17)]
        palm_left = min(finger_mcp_x)
        palm_right = max(finger_mcp_x)
        palm_center_x = sum(lm[idx][0] for idx in (0, 5, 9, 13, 17)) / 5.0
        palm_center_y = sum(lm[idx][1] for idx in (0, 5, 9, 13, 17)) / 5.0
        horizontal_extension = abs(thumb_tip[0] - thumb_mcp[0])
        vertical_drift = abs(thumb_tip[1] - thumb_mcp[1])
        thumb_to_palm = self._distance(thumb_tip, (palm_center_x, palm_center_y))
        thumb_ip_angle = self._joint_angle(thumb_mcp, thumb_ip, thumb_tip)
        thumb_mcp_angle = self._joint_angle(thumb_cmc, thumb_mcp, thumb_ip)

        thumb_outside_palm = thumb_tip[0] < palm_left - margin * 1.8 or thumb_tip[0] > palm_right + margin * 1.8
        thumb_sideways = (
            horizontal_extension > hand_w * 0.28
            and horizontal_extension > vertical_drift * 1.15
            and thumb_to_palm > max(hand_w * 0.32, hand_h * 0.22)
            and thumb_ip_angle > 140
            and thumb_mcp_angle > 105
        )
        other_fingers_folded = self._folded_finger_count(lm, hand_h) >= 3
        return thumb_outside_palm and thumb_sideways and other_fingers_folded

    def _folded_finger_count(self, lm, hand_h):
        tolerance = hand_h * 0.03
        folded = 0
        for tip_id, pip_id, mcp_id in ((8, 6, 5), (12, 10, 9), (16, 14, 13), (20, 18, 17)):
            if lm[tip_id][1] > lm[pip_id][1] - tolerance or lm[tip_id][1] > lm[mcp_id][1]:
                folded += 1
        return folded

    def _distance(self, a, b):#计算两点距离
        return math.hypot(a[0] - b[0], a[1] - b[1])

    def _joint_angle(self, a, b, c):#计算三点夹角
        ba = (a[0] - b[0], a[1] - b[1])
        bc = (c[0] - b[0], c[1] - b[1])
        ba_len = math.hypot(*ba)
        bc_len = math.hypot(*bc)
        if ba_len == 0 or bc_len == 0:
            return 0
        cosine = (ba[0] * bc[0] + ba[1] * bc[1]) / (ba_len * bc_len)
        cosine = max(-1.0, min(1.0, cosine))
        return math.degrees(math.acos(cosine))
