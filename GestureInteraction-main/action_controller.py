import time

import autopy
import numpy as np
import psutil
import win32api
import win32com.client
import win32con
import win32gui
import win32process
from comtypes import CLSCTX_ALL
from ctypes import POINTER, cast
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume


WM_APPCOMMAND = 0x0319
APPCOMMAND_MEDIA_NEXT_TRACK = 11
APPCOMMAND_MEDIA_PREV_TRACK = 12
APPCOMMAND_MEDIA_PLAY_PAUSE = 14
APPCOMMAND_MEDIA_PLAY = 46
APPCOMMAND_MEDIA_PAUSE = 47


class ActionController:
    def __init__(self, config):
        self.config = config
        self.screen_w, self.screen_h = autopy.screen.size()
        self.prev_x, self.prev_y = self._current_mouse_position()
        self.ignore_fist_until = 0
        self.dragging = False
        self.media_state = "unknown"
        self.last_actions = {}
        self.action_locks = {}
        self.active_process = ""
        self.active_title = ""
        self.context = "desktop"
        self.volume = self._init_volume()

    @property
    def mode(self):
        return self.context

    def close(self):
        self._release_drag()
        self._release_media_track_locks()

    def get_volume_scalar(self):
        if self.volume is None:
            return None
        return self.volume.GetMasterVolumeLevelScalar()

    def update_active_process(self):
        try:
            hwnd = win32gui.GetForegroundWindow()#获取前台窗口
            self.active_title = win32gui.GetWindowText(hwnd)#获取窗口标题
            pid = win32process.GetWindowThreadProcessId(hwnd)[-1]#获取进程ID
            self.active_process = psutil.Process(pid).name()#获取进程名
        except Exception:
            self.active_process = ""
            self.active_title = ""
        self.context = self._detect_context()#判断当前场景
        return self.active_process

    def handle(self, gesture, hand):#总动作入口
        self.update_active_process()
        self._release_locks_for(gesture.raw_name)

        if gesture.name == "warming_up":
            return ""

        if gesture.raw_name == "fist" and self.context != "media" and time.time() < self.ignore_fist_until:
            self._release_drag()
            return "fist_ignored"

        if gesture.name == "volume_pose":
            return self._handle_volume_gesture(gesture, hand)

        if gesture.name == "two_fingers":
            self._move_pointer(hand["lmList"][8])
            return "mouse_move"
    #根据当前场景进入
        if self.context == "presentation":
            return self._handle_presentation_mode(gesture, hand)
        if self.context == "media":
            return self._handle_media_mode(gesture, hand)
        return self._handle_mouse_mode(gesture, hand)

    def _handle_mouse_mode(self, gesture, hand):#处理桌面鼠标控制
        if gesture.name != "fist":
            self._release_drag()

        if gesture.name in ("two_fingers", "pinch"):
            self._move_pointer(hand["lmList"][8])
            min_frames = self.config["mouse"].get("click_confirm_frames", 5)
            if gesture.name == "pinch" and self._edge_ready("left_click", gesture, min_frames):
                return self._trigger_left_click()
            return "mouse_move"

        min_frames = self.config["mouse"].get("right_click_confirm_frames", 6)
        if gesture.name == "three_fingers" and self._edge_trigger("left_double_click", gesture, self.config["mouse"].get("double_click_confirm_frames", 5)):
            self._trigger_left_double_click()
            return "left_double_click"
        if gesture.name == "index_only" and self._edge_trigger("right_click", gesture, min_frames):
            autopy.mouse.click(button=autopy.mouse.Button.RIGHT, delay=0)
            return "right_click"

        if gesture.name == "fist" and gesture.stable_frames >= self.config["mouse"].get("drag_confirm_frames", 5):
            if not self.dragging:
                self._sync_pointer_state()
                autopy.mouse.toggle(None, True)
                self.dragging = True
            self._move_pointer(
                (hand["center"][0], hand["center"][1], 0),
                smooth_key="drag_smooth",
                deadzone_key="drag_deadzone",
            )
            return "drag"

        return ""

    def _handle_presentation_mode(self, gesture, hand):#处理PPT场景
        min_frames = self.config["mouse"].get("right_click_confirm_frames", 6)

        if gesture.name == "pinch":
            self._move_pointer(hand["lmList"][8])
            if self._edge_ready("left_click", gesture, self.config["mouse"].get("click_confirm_frames", 5)):
                return self._trigger_left_click()
            return "mouse_move"
        if gesture.name == "three_fingers" and self._edge_trigger("left_double_click", gesture, self.config["mouse"].get("double_click_confirm_frames", 5)):
            self._trigger_left_double_click()
            return "left_double_click"
        if gesture.name == "open_palm" and self._edge_trigger("presentation_start", gesture, self.config["presentation"].get("start_confirm_frames", 12), "presentation_key"):
            self.start_presentation_from_current()
            return "start_slideshow_current"
        if self._is_previous_gesture(gesture) and self._repeat_trigger("presentation_previous", gesture, min_frames, "presentation_slide"):
            self._release_drag()
            self.previous_presentation_slide()
            return "previous_slide"
        if gesture.name == "four_fingers" and self._repeat_trigger("presentation_next", gesture, min_frames, "presentation_slide"):
            self._release_drag()
            self.next_presentation_slide()
            return "next_slide"
        if gesture.name == "fist" and self._edge_trigger("presentation_exit", gesture, self.config["mouse"].get("drag_confirm_frames", 5), "presentation_key"):
            if self._powerpoint_show_running():
                self.exit_presentation()
                self.ignore_fist_until = time.time() + self.config["presentation"].get("exit_ignore_seconds", 1.0)
                return "exit_slideshow"
            return "presentation_fist_ignored"
        if gesture.name == "fist":
            self._release_drag()
            return "presentation_fist_ignored"
        return self._handle_mouse_mode(gesture, hand)

    def _handle_media_mode(self, gesture, hand):#处理媒体播放场景
        min_frames = self.config["mouse"].get("right_click_confirm_frames", 6)
        if gesture.name == "three_fingers" and self._edge_trigger("left_double_click", gesture, self.config["mouse"].get("double_click_confirm_frames", 5)):
            self._trigger_left_double_click()
            return "left_double_click"
        if gesture.name == "index_only" and self._edge_trigger("right_click", gesture, min_frames):
            autopy.mouse.click(button=autopy.mouse.Button.RIGHT, delay=0)
            return "right_click"
        if self._is_previous_gesture(gesture) and self._edge_trigger("media_previous", gesture, min_frames, "media_track"):
            self._release_drag()
            self._media_previous_track()
            return "media_previous"
        if gesture.name == "four_fingers" and self._edge_trigger("media_next", gesture, min_frames, "media_track"):
            self._release_drag()
            self._media_next_track()
            return "media_next"
        if gesture.name == "open_palm":
            if self._edge_trigger("media_play", gesture, self.config.get("media", {}).get("play_confirm_frames", 12), "media_play"):
                self._release_drag()
                return self._set_media_playing(True)
            return "media_cooling"
        if gesture.name == "pinch":
            self._move_pointer(hand["lmList"][8])
            if self._edge_ready("left_click", gesture, self.config["mouse"].get("click_confirm_frames", 5)):
                return self._trigger_left_click()
            return "mouse_move"
        if gesture.name == "fist":  
            if self._edge_trigger("media_pause", gesture, self.config["mouse"].get("drag_confirm_frames", 5), "media_pause"):
                self._release_drag()
                return self._set_media_playing(False)
            return "media_cooling"
        return self._handle_mouse_mode(gesture, hand)

    def _handle_volume_gesture(self, gesture, hand):
        self._release_drag()
        if self.volume is None:
            return "volume_unavailable"

        current_x, _ = self._map_point(hand["lmList"][8])
        if self._can_trigger("volume"):
            self._set_volume(current_x / self.screen_w)
            return "volume_adjust"
        return "volume_cooling"

    def _detect_context(self):#根据进程名和窗口标题判断当前场景
        process = self.active_process.lower()
        title = self.active_title.lower()
        if process in self._configured_processes("presentation_processes"):
            return "presentation"
        if process in self._configured_processes("music_processes"):
            return "media"
        if any(keyword in title for keyword in self._configured_keywords("music_title_keywords")):
            return "media"
        if self._powerpoint_show_running():
            return "presentation"
        return "desktop"

    def _configured_processes(self, key):
        return [name.lower() for name in self.config.get("apps", {}).get(key, [])]

    def _configured_keywords(self, key):
        return [name.lower() for name in self.config.get("apps", {}).get(key, [])]

    def next_presentation_slide(self):
        if not self._powerpoint_goto_relative(1):
            self._tap(autopy.key.Code.PAGE_DOWN)

    def previous_presentation_slide(self):
        if not self._powerpoint_goto_relative(-1):
            self._tap(autopy.key.Code.PAGE_UP)

    def start_presentation_from_current(self):
        if not self._powerpoint_start_current():
            self._tap(autopy.key.Code.F5, [autopy.key.Modifier.SHIFT])

    def exit_presentation(self):
        if not self._powerpoint_exit_show():
            self._tap(autopy.key.Code.ESCAPE)

    def _powerpoint_app(self):
        try:
            return win32com.client.GetActiveObject("PowerPoint.Application")
        except Exception:
            return None

    def _powerpoint_goto_relative(self, delta):
        app = self._powerpoint_app()
        if app is None:
            return False
        try:
            if app.SlideShowWindows.Count > 0:
                view = app.SlideShowWindows(1).View
                if delta > 0:
                    view.Next()
                else:
                    view.Previous()
                return True

            presentation = app.ActivePresentation
            current = app.ActiveWindow.View.Slide.SlideIndex
            target = max(1, min(presentation.Slides.Count, current + delta))
            app.ActiveWindow.View.GotoSlide(target)
            return True
        except Exception:
            return False

    def _powerpoint_start_current(self):
        app = self._powerpoint_app()
        if app is None:
            return False
        try:
            current = self._powerpoint_current_slide_index(app)
            if not current:
                return False
            try:
                app.Activate()
            except Exception:
                pass
            try:
                app.ActiveWindow.View.GotoSlide(current)
            except Exception:
                pass
            time.sleep(0.05)
            self._tap(autopy.key.Code.F5, [autopy.key.Modifier.SHIFT])
            return True
        except Exception:
            return False

    def _powerpoint_exit_show(self):
        app = self._powerpoint_app()
        if app is None:
            return False
        try:
            if app.SlideShowWindows.Count > 0:
                show_window = app.SlideShowWindows(1)
                presentation = show_window.Presentation
                slide_index = show_window.View.Slide.SlideIndex
                show_window.View.Exit()
                time.sleep(0.1)
                try:
                    presentation.Windows(1).View.GotoSlide(slide_index)
                except Exception:
                    try:
                        app.ActiveWindow.View.GotoSlide(slide_index)
                    except Exception:
                        pass
                return True
        except Exception:
            return False
        return False

    def _powerpoint_current_slide_index(self, app):
        try:
            if app.SlideShowWindows.Count > 0:
                return app.SlideShowWindows(1).View.Slide.SlideIndex
        except Exception:
            pass

        try:
            return app.ActiveWindow.View.Slide.SlideIndex
        except Exception:
            pass

        try:
            return app.ActiveWindow.Selection.SlideRange(1).SlideIndex
        except Exception:
            return None

    def _powerpoint_show_running(self):
        app = self._powerpoint_app()
        if app is None:
            return False
        try:
            return app.SlideShowWindows.Count > 0
        except Exception:
            return False

    def _move_pointer(self, point, smooth_key="smooth", deadzone_key="move_deadzone"):#把手部坐标映射到屏幕坐标
        x, y = self._map_point(point)
        #使用平滑系数减少光标跳动
        smooth = max(float(self.config["mouse"].get(smooth_key, self.config["mouse"].get("smooth", 5))), 1.0)
        #使用死区过滤微小抖动
        deadzone = float(self.config["mouse"].get(deadzone_key, self.config["mouse"].get("move_deadzone", 0)))
        if abs(x - self.prev_x) < deadzone and abs(y - self.prev_y) < deadzone:
            return
        cur_x = self.prev_x + (x - self.prev_x) / smooth
        cur_y = self.prev_y + (y - self.prev_y) / smooth
        cur_x = max(1, min(self.screen_w - 2, cur_x))
        cur_y = max(1, min(self.screen_h - 2, cur_y))
        autopy.mouse.move(cur_x, cur_y)
        self.prev_x, self.prev_y = cur_x, cur_y

    def _map_point(self, point):#将摄像头画面中的控制区域映射到屏幕范围
        region = self.config["control_region"]
        edge_margin = float(self.config["mouse"].get("edge_margin", 0.0))
        x_margin = self.screen_w * edge_margin
        y_margin = self.screen_h * edge_margin
        x = np.interp(point[0], (region["x1"], region["x2"]), (-x_margin, self.screen_w + x_margin))
        y = np.interp(point[1], (region["y1"], region["y2"]), (-y_margin, self.screen_h + y_margin))
        return x, y

    def _current_mouse_position(self):
        try:
            return autopy.mouse.location()
        except Exception:
            return self.screen_w / 2, self.screen_h / 2

    def _sync_pointer_state(self):
        self.prev_x, self.prev_y = self._current_mouse_position()

    def _release_drag(self):
        if self.dragging:
            autopy.mouse.toggle(None, False)
            self.dragging = False

    def _tap(self, code, modifiers=None):
        modifiers = modifiers or []
        autopy.key.toggle(code, True, modifiers)
        autopy.key.toggle(code, False, modifiers)

    def _media_play(self):
        self._media_app_command(APPCOMMAND_MEDIA_PLAY)

    def _media_pause(self):
        self._media_app_command(APPCOMMAND_MEDIA_PAUSE)

    def _media_toggle_play_pause(self):
        self._media_app_command(APPCOMMAND_MEDIA_PLAY_PAUSE)

    def _media_previous_track(self):
        self._media_app_command(APPCOMMAND_MEDIA_PREV_TRACK)
        self._remember_media_state("playing")

    def _media_next_track(self):
        self._media_app_command(APPCOMMAND_MEDIA_NEXT_TRACK)
        self._remember_media_state("playing")

    def _media_app_command(self, command):
        hwnd = win32gui.GetForegroundWindow()
        if hwnd:
            win32gui.PostMessage(hwnd, WM_APPCOMMAND, hwnd, command << 16)

    def _set_media_playing(self, should_play):
        target_state = "playing" if should_play else "paused"
        if self.media_state == target_state:
            return "media_play_ignored" if should_play else "media_pause_ignored"

        # Some desktop players treat separate Play/Pause commands like a toggle.
        # Once our own gestures know the previous state, one toggle reaches the
        # requested target without relying on unreliable audio-level probing.
        if self.media_state in ("playing", "paused"):
            self._media_toggle_play_pause()
        else:
            if should_play:
                self._media_play()
            else:
                self._media_pause()

        self._remember_media_state(target_state)
        return "media_play" if should_play else "media_pause"

    def _remember_media_state(self, state):
        self.media_state = state

    def _is_previous_gesture(self, gesture):
        return gesture.name == "thumb_up"

    def _trigger_left_click(self):
        autopy.mouse.click(button=autopy.mouse.Button.LEFT, delay=0)
        return "left_click"

    def _trigger_left_double_click(self):
        interval = self.config["mouse"].get("system_double_click_gap", 0.06)
        for _ in range(2):
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            time.sleep(interval)
        if self.context == "media":
            self._remember_media_state("playing")

    def _can_trigger(self, action_name):#动作冷却
        cooldown = self.config["cooldowns"].get(action_name, 0.4)
        now = time.time()
        if now - self.last_actions.get(action_name, 0) < cooldown:
            return False
        self.last_actions[action_name] = now
        return True

    def _edge_trigger(self, action_name, gesture, min_frames, cooldown_name=None):#边沿触发
        if gesture.stable_frames < min_frames:
            return False
        if self.action_locks.get(action_name) == gesture.raw_name:
            return False
        if not self._can_trigger(cooldown_name or action_name):
            return False
        self.action_locks[action_name] = gesture.raw_name
        return True

    def _edge_ready(self, action_name, gesture, min_frames):
        if gesture.stable_frames < min_frames:
            return False
        if self.action_locks.get(action_name) == gesture.raw_name:
            return False
        self.action_locks[action_name] = gesture.raw_name
        return True

    def _repeat_trigger(self, action_name, gesture, min_frames, cooldown_name=None):
        if gesture.stable_frames < min_frames:
            return False
        return self._can_trigger(cooldown_name or action_name)

    def _release_locks_for(self, raw_name):
        for action_name, locked_gesture in list(self.action_locks.items()):
            if action_name in ("media_previous", "media_next"):
                reset_gestures = {
                    "none",
                    "open_palm",
                    "fist",
                    "two_fingers",
                    "pinch",
                    "three_fingers",
                    "index_only",
                    "volume_pose",
                }
                if raw_name not in reset_gestures:
                    continue
            if locked_gesture != raw_name:
                del self.action_locks[action_name]

    def _release_media_track_locks(self):
        self.action_locks.pop("media_previous", None)
        self.action_locks.pop("media_next", None)

    def _set_volume(self, value):
        value = max(0.0, min(1.0, value))
        self.volume.SetMasterVolumeLevelScalar(value, None)

    def _init_volume(self):
        try:
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            return cast(interface, POINTER(IAudioEndpointVolume))
        except Exception:
            return None
