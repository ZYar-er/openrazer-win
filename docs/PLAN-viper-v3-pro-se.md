# Viper V3 Pro SE 功能补完计划

> 2026-12-04 · 分支 `viper-v3-pro-se-features`（基于 `bd140f3`）· fork-only，不进上游 PR。

## 0. 结论速览

1. **openrazer-win 缺什么**：相对上游缺少一组专用功能（§3）：HyperPolling 接收器配对与指示灯、充电灯效、Blade logo 开关、ARGB 控制器通道、经典键盘/小键盘效果等。对 SE 本身缺两项：**动态灵敏度**、**按键重映射**（传感器已在本分支完成）。
2. **上游怎么引入**：设备库、驱动配方、键表由 `tools/` 的三个生成器从上游源码转成 JSON；未合并的上游 PR 用 `tools/upstream_patches/*.patch` 在生成前补进 scratch 副本。**daemon 行为与所有特色功能是本仓库手写的，不自动同步**。
3. **上游完整吗**：对 SE 不完整。PR #2886（2026-10-05 合入）只带来 15 个基础方法，没有 class 0x0B 传感器、动态灵敏度或按键重映射。上游整体是"设备声明 + 驱动行为"的权威源，但不是功能全集。

## 1. openrazer-win 如何引入上游功能

### 1.1 自动生成的四份数据

| 生成器 | 输入 | 输出 | 说明 |
|---|---|---|---|
| `tools/extract_device_db.py` | 上游 `daemon/openrazer_daemon/hardware/*.py` | `openrazer_win/devices/data/devices.json` | 桩掉 dbus/gi/evdev 后导入设备类，导出 VID/PID、名称、类型、DPI 上限、轮询档位、矩阵、`METHODS`、图片；另有 `LOCAL_DEVICES` 补上游没有的设备（BLE 耳机等） |
| `tools/transpile_recipes.py` | 上游 `driver/razer*_driver.c` | `openrazer_win/devices/data/recipes.json` | 解析 sysfs 属性处理函数，把 `switch (device->usb_pid)` 折叠成按 PID 的步骤序列；运行时由 `openrazer_win/devices/recipes.py` 解释执行 |
| `tools/transpile_keys.py` | 上游键盘驱动的按键处理 | `openrazer_win/devices/data/keys.json` | driver mode 下 Fn 翻译表与宏键的 user-space 复刻 |
| `tools/build_docs_data.py` | 已生成的设备库 | `docs/devices.json` | 文档站点的设备表 |

设备数据的权威链是：**上游 C 驱动 + 上游 daemon 设备类 → JSON → Windows 运行时**。生成物不手改（CONTRIBUTING 明确要求）。

### 1.2 未合并的上游 PR

`tools/upstream_source.py` 在生成前把 `tools/upstream_patches/*.patch` 应用到上游 checkout 的 scratch 副本：

- patch 正常应用 → 按"上游将来会合并的样子"生成；
- 反向 apply 成功 → 上游已合并，补丁应删除；
- 正反向都失败 → 补丁需要 rebase，**sync 被阻塞**。

当前三个补丁：

| 补丁 | 内容 | 状态（对 master `8523c5e`） |
|---|---|---|
| `openrazer-2888-pro-type-ultra.patch` | Pro Type Ultra（PR #2888，未合并） | ❌ 不再适用：`driver/razerkbd_driver.c:374`，需 rebase |
| `openrazer-2975-basilisk-v4-pro.patch` | Basilisk V4 Pro（PR #2975，未合并） | ✅ 可应用 |
| `zz-local-mouse-dock-pro-transaction-id.patch` | Mouse Dock Pro 事务 ID 0xFF（本地发现，issue #22） | ✅ 可应用 |

### 1.3 不自动引入的部分（手写层）

- **daemon 行为**：上游 `daemon/openrazer_daemon/dbus_services/dbus_methods/*.py` 的方法实现不转译；openrazer-win 只取设备类的 `METHODS` 名字，在 `openrazer_win/core/device.py` 里手写等价实现。
- **RPC 面**：`openrazer_win/daemon/server.py` 的 `DEVICE_METHODS` 是手动维护的 allowlist。
- **特色功能**：效果引擎、Studio/托盘/CLI、持久化、BLE、传感器（class 0x0B）、板载按键（REP4）、OpenRGB/Chroma 集成等全部本地实现，上游没有对应物。
- 结论：**上游"有方法名"≠ 本仓库"有实现"；本仓库有些能力上游根本不存在。**

### 1.4 同步流程（CONTRIBUTING）

```bash
git clone --depth 1 https://github.com/openrazer/openrazer /tmp/openrazer
python tools/extract_device_db.py  /tmp/openrazer openrazer_win/devices/data/devices.json
python tools/transpile_recipes.py  /tmp/openrazer openrazer_win/devices/data/recipes.json
python tools/transpile_keys.py     /tmp/openrazer openrazer_win/devices/data/keys.json
python tools/build_docs_data.py
pytest && python tools/simulate_devices.py && ruff check .
```

## 2. 当前数据层与上游的差距（2026-12-04 实测）

- 仓库内置数据的来源：`openrazer_win/_version.py` → `UPSTREAM_VERSION = '3.12.4+ea55c1b'`。
- 上游 master 当前：`8523c5e`（2026-11-25，Add support for Razer Reclusa X Mini 65%）。
- 用 `tools/` 在无补丁模式下重新生成后对比：
  - **上游新、仓库没有**：2 个设备 — Razer Mouse Dock V2 Pro（1532:00F1）、Razer Reclusa X Mini 65%（1532:02E3）。
  - **仓库有、上游没有**：4 个设备 — Basilisk V4 Pro ×2（PR #2975）、Pro Type Ultra ×2（PR #2888）。
  - 共有设备的方法集**没有差异**；SE 两个 PID 与上游完全一致（15 个基础方法）。
  - 驱动属性数量一致：kbd 55 / mouse 104 / accessory 80；差异只在新设备与补丁设备的 PID 分支。
- **同步阻塞项**：`openrazer-2888-pro-type-ultra.patch` 需要先 rebase，否则三个生成器都会拒绝运行。

## 3. openrazer-win 缺失的功能（上游有、本仓库未暴露）

> 上游用 per-zone 方法名（`get_logo_brightness`、`set_backlight_wave` 等），本仓库用带 `zone` 参数的通用方法。下表已做语义映射，只列**确实没有对应实现**的项。
>
> 已覆盖的映射：`get/set_<zone>_brightness` → `get_brightness/set_brightness(zone)`；`set_<zone>_<effect>` → `set_<effect>(zone)`；`set_*_effect` 家族 → 通用 `set_*`；`set_ripple_effect` 由本地 host-rendered ripple 等价覆盖。

| # | 功能 | 上游方法 | 受影响设备 | 实现落点 |
|---|---|---|---|---|
| 1 | HyperPolling 接收器指示灯模式 | `get/set_hyperpolling_wireless_dongle_indicator_led_mode` | 3（Viper Mini SE Wireless、HyperPolling Dongle、Viper V3 Pro Wireless） | `protocol/chroma.py` 已有配方数据，缺 device 方法 + RPC + Studio |
| 2 | HyperPolling 多指示灯模式 | `get/set_..._multi_indicator_led_modes` | 1（DeathAdder V4 Pro Wireless） | 同上 |
| 3 | 接收器配对/解绑 | `set_hyperpolling_wireless_dongle_pair/unpair` | 1（HyperPolling Dongle） | `protocol/chroma.py` 已有两个 build 函数但未被调用 |
| 4 | 充电灯效/颜色 | `set_charge_effect`、`set_charge_colour` | 11（Mamba/Lancehead 等无线） | `recipes.json` 已有 `write:charge_effect/colour`，缺 device API |
| 5 | Blade 笔记本 logo 开关 | `get/set_logo_active` | 34（全部 Blade） | 与亮度分开的独立开关，未实现 |
| 6 | ARGB 控制器通道配置 | `get/set_channel_size`、`get/set_channel_brightness`、`get_num_channels` | 1（Chroma Addressable RGB Controller） | 目前只当普通 accessory，通道能力未暴露 |
| 7 | 经典键盘效果 | `bw_set_static`、`bw_set_pulsate` | 9（BlackWidow Classic/Ultimate 2012/2013、DeathStalker 等） | 这批设备目前 `available_effects` 为空 |
| 8 | 小键盘 profile LED | `keypad_get/set_profile_led_{red,green,blue}` | 6（Nostromo/Orbweaver/Tartarus） | 未实现 |
| 9 |  Mug 杯垫在位检测 | `is_mug_present` | 1（Chroma Mug Holder） | 未实现 |
| 10 | DPI 档位候选表 | `available_dpi` | 2（DeathAdder 3.5G） | 未实现 |
| 11 | 宏灯效读取 | `get_macro_effect` | 66 | 只有 setter，读取缺失（低优先） |

优先级建议：1–4（游戏鼠标/无线外设日常可见）→ 5 → 6 → 7–8（老设备）→ 9–11。

## 4. 上游 OpenRazer 是否"完整"

### 4.1 对 SE：只有基础支持（PR #2886）

- PR：<https://github.com/openrazer/openrazer/pull/2886>，作者 `ThEeLxD192`，2026-10-05 合入，+114/−1，8 个文件。
- 修复 #2718 的轮询率 `OSError 524`：改用单包 `razer_chroma_misc_set_polling_rate` + transaction id `0x1F`（不是 `polling_rate2`）。
- 实机测试矩阵（有线 0x00DE + 无线 0x00DF）：`device_type`、`device_serial`、`firmware_version`、`dpi` 读写、`poll_rate`（125/500/1000）、`charge_level/status`、`idle_time`、`low_battery_threshold`、热插拔。
- daemon 设备类 `METHODS` 就是这 15 个基础方法；**没有** class 0x0B 传感器/智能追踪、角度校准、动态灵敏度、按键重映射。
- 注：ClickSync 文档里这一行的作者（Gavin Greer）与轮询实现（`set_polling_rate2`）和最终 #2886 不一致，可能对应被替代的 #2718；以 #2886 与上游源码为准（本仓库配方即单包 + tx 0x1F）。

### 4.2 全局：是权威源，不是功能全集

- 上游覆盖"设备声明 + 内核驱动行为"，并提供 daemon 的 per-device 方法实现；但本仓库尚未全部移植（§3）。
- 上游没有 Windows 端、GUI、托盘、RPC、OpenRGB/Chroma 集成；这些是 openrazer-win 的增量。
- 对 SE 这类新设备，上游只到基础支持；高级功能（传感器、动态灵敏度、按键重映射）需要本地逆向实现，可选择性回流上游。

## 5. SE 功能补完路线

### 5.1 现状矩阵

| 能力 | 证据 | openrazer-win |
|---|---|---|
| 固件/序列号/设备类型 | PR #2886、ClickSync 抓包 | ✅ 上游数据 |
| 电池/充电/低电量/睡眠 | PR #2886、ClickSync 抓包 | ✅ 上游数据 |
| DPI/DPI 档位/轮询率 | PR #2886、ClickSync 抓包 | ✅ 上游数据 |
| 传感器：旋转、对称距离、非对称截止 | ClickSync 抓包 + 本机实测 | ✅ `bd140f3`（真机读回 `01 01 06` / `00 04 01 0c 0b`） |
| 动态灵敏度（开关 + 模式） | ClickSync 抓包（0x0b/0x90/0x91、0x10/0x11） | ⬜ P1 |
| 按键重映射（REP4） | ClickSync 抓包（0x02/0x8c、0x02/0x0c） | ⬜ P2 |
| 设备模式 / Edition 等 | 非必需 | ⚪ 不做 |
| Synapse 中 SE 本身没有的选项 | ClickSync 结论 | 🚫 不做：game mode、充电限制、LED 亮度、auto sleep、time to dim、power mode、0x88/0x8c/0x8d 校准数据 |

### 5.2 P0 — 传感器（已完成）

`viper-v3-pro-se-sensor` 分支，提交 `bd140f3`：

- `SENSOR_PIDS` 加入 `0x00DE`/`0x00DF`；
- `tests/test_sensor.py` 参数化覆盖 4 个 PID；
- 真机（无线）验证：`0x94 → 01 01 06`（state=1，6°）、`0x8b → 00 04 01 01`、`0x85 → 00 04 01 0c 0b`（flag + 13/12 mm）；写入 −10°、非对称 13/12 后读回一致，恢复原值成功。

### 5.3 P1 — 动态灵敏度

- 协议（class 0x0B）：
  - 读开关 `0x90`，args `[0x01]` → 回 `[profileId, enabled]`；
  - 写开关 `0x10`，args `[0x01, 0/1]`；
  - 读模式 `0x91` → `[profileId, mode]`；
  - 写模式 `0x11`，args `[0x01, mode]`；`mode` 0/1/2 = classic/natural/jump。
- 代码落点：
  - `openrazer_win/protocol/sensor.py`（或新 `protocol/sensitivity.py`）：常量、`request` 复用；
  - `core/device.py`：`get_dynamic_sensitivity()`、`set_dynamic_sensitivity()`，capabilities 增 `dynamic_sensitivity`，daemon 启动恢复；
  - `daemon/server.py`：`DEVICE_METHODS` 加方法；
  - `client/__init__.py`：客户端封装（可选，`_call` 已可用）；
  - `studio/app/src/ui/device.rs`：Performance 页新增面板；
  - `tests/`：fake 模拟器补 0x0B 0x90/0x91/0x10/0x11。
- 验收：写入后读回；两个 PID；有线/无线；daemon 重启恢复。
- 风险：低。ClickSync 抓包完整，协议字节明确。

### 5.4 P2 — 按键重映射（REP4）

- 已知格式（ClickSync）：
  - 读 `0x02/0x8C`，args `[0x01, src_low, src_high, 0…]` → 回 `[0x01, src, profileId, q0, q1, q2, q3, 0, 0]`（SE 特殊：`args[2]` 是 profileId，不是 sourceCode 高位）；
  - 写 `0x02/0x0C`，args `[0x01, src, 0x00, q0, q1, q2, q3, 0, 0]`；
  - source code：左键 1、右键 2、中键 3、后退 4、前进 5、底部键 0x60；
  - quadlet 示例：左键 `[01,01,01,00]`、DPI Cycle `[01,06,06,00]`、DPI Clutch `[0b,01,01,00]`。
- openrazer-win 现状：`protocol/buttons.py` 已有绑定模型与 REP4 读写；`probe_onboard_buttons` 会先读 `0x05/0x81`（profile 列表）、`0x05/0x84`（当前 profile）、`0x02/0x84`（按钮清单），再逐个读 `0x02/0x8C`；写入被 `ONBOARD_BUTTON_PIDS` 门控（目前只有 Basilisk V3、Viper Ultimate）。
- 需要真机探针确认：
  1. SE 是否回应 `0x02/0x84`（按钮清单）与 `0x05/0x81/0x84`（profile 清单）——ClickSync 从未发过，行为未知；
  2. 若支持：把 SE 两 PID 加入 `ONBOARD_BUTTON_PIDS`，先用现有 probe 读、再写一个无害绑定验证；
  3. 若不支持：为 SE 增加固定 6 槽位的读/写路径（跳过清单命令），`profileId=1`。
- 验收：读出现有 6 键绑定；改一个绑定→读回→恢复；Studio Buttons 面板显示。
- 风险：中（写入会持久化在鼠标，需要恢复步骤）。

### 5.5 P3 — 收尾

- 有线 0x00DE 全项验证（ClickSync 只在无线抓包；PR #2886 有线/无线都过，风险低）。
- 休眠/唤醒：无线休眠时命令超时（占位序列号 `RZ153200DF`），确认 Studio 的展示与重试逻辑不误报。
- 文档/CHANGELOG（若上游可接受）；`docs/devices.json` 重新生成。

### 5.6 P4 — 可选：回流上游

- 把传感器、动态灵敏度、按键重映射做成上游 C 驱动 + daemon 方法（class 0x0B、0x02 REP4）。
- 需要 Linux 实机测试；按 #2886 的格式附硬件测试矩阵；建议拆成多个 PR。

## 6. 建议顺序与分支

| 顺序 | 内容 | 分支 |
|---|---|---|
| 0 | 同步维护：rebase `openrazer-2888` 补丁，重新生成数据（带来 2 个新设备） | `sync-upstream-2026-12` |
| 1 | SE 传感器（已就绪） | `viper-v3-pro-se-sensor`（`bd140f3`） |
| 2 | SE 动态灵敏度 | `viper-v3-pro-se-sensitivity` |
| 3 | SE 按键重映射（先探针） | `viper-v3-pro-se-buttons` |
| 4 | 通用缺口：HyperPolling / 充电灯效 / Blade logo / ARGB 通道 | 每项一分支 |

每个功能独立 PR；本文件与其它 fork-only 计划不进入上游 PR。

## 7. 证据与复现命令

```bash
# 上游 PR #2886
gh pr view 2886 --repo openrazer/openrazer
gh pr diff 2886 --repo openrazer/openrazer

# 数据层差距（无补丁模式生成后对比 -- 见 §2）
python tools/extract_device_db.py  /tmp/openrazer /tmp/devices-new.json
python tools/transpile_recipes.py  /tmp/openrazer /tmp/recipes-new.json

# SE 真机探针
openrazer-win --direct list
openrazer-win --direct buttons          # P2 之前先看 SE 回应哪些命令
```

参考：`E:\Dev\ClickSync\docs\v3_pro_se_protocol.md`、`SE_IMPLEMENTATION_MAP.md`、`razer_synapse_command_table.md`。
