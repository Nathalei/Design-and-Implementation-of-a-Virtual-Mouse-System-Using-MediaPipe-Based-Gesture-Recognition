# GestureInteraction

基于 OpenCV 与 MediaPipe 的非接触式桌面手势交互系统。系统通过普通摄像头采集手部图像，识别手部关键点与手势状态，并将不同手势映射为鼠标、键盘、PPT 演示、媒体播放和系统音量控制操作。

## 功能

- 自动界面识别：根据当前前台窗口自动判断桌面、PPT 或音乐播放器场景，不需要手动切换模式。
- 鼠标控制：在任意界面都可以使用双指移动鼠标、捏合左键、三指双击、食指右键。
- PPT 控制：在 PPT 界面中可上一页、下一页、从当前页开始放映和退出放映。
- 媒体控制：在音乐播放器界面中可一键播放、握拳暂停、上一首、下一首，捏合手势保留为普通鼠标点击。
- 音量控制：使用类 OK 手势连续细节调节系统音量。
- 可视化面板：实时显示当前界面、手势、动作、FPS、前台进程和音量。
- 手势可视化反馈：不同手势使用不同颜色、关键点、进度环和动作提示，便于观察识别状态。
- 配置文件：摄像头、识别阈值、控制区域、冷却时间均可在 `config.json` 中调整。
- 防误触机制：连续稳定帧判断与动作冷却时间。
- 校准机制：运行时按 `c` 可根据当前两指距离保存点击阈值。
- 指标记录：触发动作时写入 `gesture_metrics.csv`，便于毕业设计实验统计。

## 操作精度优化

系统默认启用了多种防误触策略：

- 点击、右键、翻页、媒体控制均为边沿触发，同一个手势保持不放只触发一次。
- 两指捏合使用进入/释放双阈值，减少临界距离抖动导致的误点。
- 鼠标移动启用平滑和小范围死区，降低光标抖动。

如果仍然觉得容易误触，可以优先调整 `config.json`：

```json
{
  "mouse": {
    "smooth": 6,
    "click_distance": 43,
    "click_release_distance": 58,
    "stable_frames": 3,
    "click_confirm_frames": 5,
    "double_click_confirm_frames": 5,
    "right_click_confirm_frames": 6,
    "drag_confirm_frames": 4,
    "move_deadzone": 3,
    "drag_smooth": 2.2,
    "drag_deadzone": 0.5,
    "edge_margin": 0.08,
    "system_double_click_gap": 0.06
  }
}
```

想更稳：增大 `stable_frames`、`click_confirm_frames`、`right_click_confirm_frames`。  
想更灵敏：适当减小这些帧数。  
两指容易误点：减小 `click_distance` 或增大 `click_release_distance`。
拖拽不够精准：减小 `drag_smooth` 或 `drag_deadzone`；如果够不到桌面角落，可适当增大 `edge_margin`。  
音量采用绝对位置映射：OK 手势在控制区域最左侧约为 0%，最右侧约为 100%，中间位置按比例线性对应音量。

## 手势说明

| 手势 | 识别名称 | 主要作用 |
| :--- | :--- | :--- |
| 五指张开 | `open_palm` | PPT 界面中从当前页开始放映 / 音乐界面播放 |
| 食指和中指伸出 | `two_fingers` | 任意界面移动鼠标 |
| 食指和中指靠近 | `pinch` | 任意界面左键单击 |
| 食指、中指和无名指伸出 | `three_fingers` | 任意界面左键双击 |
| 仅食指伸出 | `index_only` | 右键单击 |
| 握拳 | `fist` | 鼠标拖拽 / 退出放映 / 音乐界面暂停 |
| 大拇指向上 | `thumb_up` | PPT 界面上一页 / 音乐界面上一首 |
| 仅拇指伸出 | `thumb_only` | 仅作为兼容识别显示，不触发控制动作 |
| 拇指弯曲且其余四指伸出 | `four_fingers` | PPT 界面下一页 / 音乐界面下一首 |
| 类 OK 手势 | `volume_pose` | 任意界面按手部横向位置线性调节音量 |

音乐播放器中，建议先使用 `three_fingers` 双击选中歌曲开始播放。系统会记录当前媒体状态，之后 `fist` 只用于暂停，`open_palm` 只用于继续播放，避免播放/暂停指令互相反向。

## 运行环境

建议使用 Python 3.7.1。项目依赖见 `requirements.txt`。

```bash
pip install -r requirements.txt
python main.py
```

图形化控制面板入口：

```bash
python gui_app.py
```

## 文件结构

```text
main.py                  主程序入口
gui_app.py               PyQt5 图形化控制面板
HandTrackingModule.py    MediaPipe 手部检测封装
gesture_recognizer.py    手势规则识别与稳定帧判断
action_controller.py     鼠标、键盘、音量和自动界面控制
ui_panel.py              OpenCV 状态面板绘制
metrics.py               实验指标记录
config.py                配置加载与校准保存
config.json              系统参数配置
```

## 图形化控制面板

`gui_app.py` 提供 PyQt5 桌面前端：

- 左侧显示摄像头实时画面、手部关键点和控制区域。
- 左侧会根据识别到的手势显示不同颜色：双指移动为青色双点，捏合为粉色单点，张开手掌为黄色开始放映或播放进度环。
- 右侧提供启动/停止按钮、当前界面、当前手势、当前动作、FPS 和音量状态。
- 右侧滑块可实时调整点击阈值、稳定帧数和平滑系数。
- 点击“保存配置”会把当前参数写回 `config.json`。
- 底部显示识别次数、动作触发次数、平均 FPS 和误触标记次数。
- 如果发生误触，可以点击“标记误触”，后续可用于毕业设计测试统计。

## 手势可视化反馈

系统在摄像头画面上提供手势识别反馈：

| 手势 | 显示效果 | 说明 |
| :--- | :--- | :--- |
| `two_fingers` | 青色双点和连线 | 表示任意界面的鼠标移动 |
| `pinch` | 食指和中指合并为粉色单点 | 表示普通鼠标点击确认 |
| `three_fingers` | 紫色三指高亮和双击标记 | 表示直接触发左键双击 |
| `open_palm` | 黄色五指高亮和进度环 | 在 PPT 界面中表示从当前页开始放映，在音乐界面中表示播放 |
| `fist` | 橙色手掌中心点和拖拽进度环 | 表示拖拽、退出演示或音乐暂停 |
| `index_only` | 蓝色食指单点 | 表示右键动作 |
| `thumb_up` / `thumb_only` | 绿色拇指和向上箭头 | `thumb_up` 表示上一页或上一首，`thumb_only` 仅显示识别状态 |
| `four_fingers` | 紫色四指和向下箭头 | 表示下一页或下一首 |
| `volume_pose` | 湖蓝色圆环和音量条 | 表示 0-100% 线性音量调节 |

动作真正触发时，画面上方会短暂显示动作名称，同时在手部中心显示扩散圆环，用于区分“已识别手势”和“已触发动作”。

## 调参位置

常用参数位于 `config.json`：

- `mouse.double_click_confirm_frames`：三指双击手势需要稳定保持的帧数。
- `mouse.system_double_click_gap`：系统双击时两次点击之间的间隔。
- `mouse.drag_smooth`：拖拽平滑系数，数值越小越跟手。
- `mouse.drag_deadzone`：拖拽死区，数值越小越容易对细微移动响应。
- `mouse.edge_margin`：屏幕边缘吸附余量，数值越大越容易控制到桌面四个角落。
- `cooldowns.presentation_slide`：PPT 连续上一页/下一页的触发间隔，当前默认 1.0 秒。
- `cooldowns.media_track`：音乐上一首/下一首的二次触发保护间隔，当前默认 2.0 秒；同一手势保持不动不会连续切歌。
- `media.play_confirm_frames`：音乐播放手势需要稳定保持的帧数，数值越小响应越快。
- `cooldowns.volume`：音量调节的刷新间隔，数值越小响应越快。

## 毕业设计可扩展方向

- 增加 SVM、KNN 或 MLP 手势分类器，与规则识别进行准确率和实时性对比。
- 增加用户实验模块，统计不同光照、距离、背景下的识别准确率。
- 增加更完整的用户校准流程，自动适配不同手掌大小和摄像头距离。
- 增加无障碍辅助场景，例如常用程序启动、页面滚动、截图和快捷键控制。
