# 功能补完计划（feature-first）

> 2026-12-04（P0 同步 2026-12-05；鼠标能力审计见 §7.8）· 分支按功能分层（见 §9）· fork-only，不进上游 PR。

## 0. 原则

1. **先做功能，再做设备适配。** 一个能力只实现一次（协议 + 设备 API + RPC + Studio），设备通过"能力声明 + 每 PID quirk"接入；不为单个设备写分支逻辑。
2. **适配模型对齐上游 OpenRazer。** 上游是「设备类 `METHODS`（声明）+ `switch (usb_pid)`（quirk）+ `dbus_methods`（通用实现）」；本仓库对应「生成数据 + 本地能力表 + `protocol/*` + `core/device.py`」。有上游实现的先复用上游；上游没有的（如动态灵敏度）才按 ClickSync 抓包本地实现。
3. **新设备适配 = 数据行 + 测试行 + 真机记录**，不改功能代码。SE 是第一个按这个流程接入的设备，不是特例。

## 1. 上游模型 ↔ 本仓库

| 上游 OpenRazer | openrazer-win | 来源 |
|---|---|---|
| `driver/razerchromacommon.c` 的构建函数 | `openrazer_win/protocol/*.py` | 手写（按抓包/上游字节） |
| `driver/razermouse_driver.c` 的 `switch (usb_pid)` | `recipes.json`（生成）+ quirks 表（本地扩展） | 生成 / 手写 |
| `daemon/.../hardware/*.py` 设备类 `METHODS` | `devices.json`（生成）+ 本地能力表 | 生成 / 手写 |
| `daemon/.../dbus_methods/*.py` | `core/device.py` + `daemon/server.py` RPC | 手写 |
| udev / README / `test-pids.py` | `tests/` + `simulate_devices.py` + `docs/` | — |

### 1.1 上游是怎么进来的（现状）

- `tools/extract_device_db.py`：导入上游 daemon 设备类，导出 VID/PID、名称、类型、DPI 上限、轮询档位、矩阵、`METHODS`、图片 → `devices.json`。
- `tools/transpile_recipes.py`：解析上游内核驱动的 sysfs 处理函数，折叠 `switch (usb_pid)` → 按 PID 的步骤序列 → `recipes.json`，运行时由 `devices/recipes.py` 解释。
- `tools/transpile_keys.py`：Fn 翻译表与宏键 → `keys.json`。
- `tools/upstream_patches/*.patch`：未合并的上游 PR 在生成前补进 scratch 副本；反向 apply 成功 = 上游已合并，失败 = 需要 rebase。
- **不自动引入**：daemon 行为、效果引擎、Studio/托盘/CLI、传感器、板载按键、BLE、OpenRGB/Chroma 集成——全部本地实现，上游没有对应物。

## 2. 能力声明放在哪

- 上游有的能力：`devices.json` 的 `METHODS` + `recipes.json` 的属性 → `_feature('read:...', 'method')` 自动门控，天然"声明式"。
- 上游没有的能力：统一登记在 `openrazer_win/devices/features.py`（P0.5 已落地）。`SENSOR_PIDS`/`ONBOARD_BUTTON_PIDS` 已从 `core/device.py` 迁入 `FEATURES`，设备层只问 `features.supports(name, pid)`：

  ```python
  FEATURES = {
      'sensor': Feature(pids={0x00C0, 0x00C1, 0x00DE, 0x00DF, 0x00E2, 0x00E3, 0x00E5, 0x00E6},
                        access='read-write', evidence='...'),
      'dynamic_sensitivity': Feature(pids={0x00C0, 0x00C1, 0x00DE, 0x00DF, 0x00E5, 0x00E6},
                                     access='read-write', evidence='...'),
      'onboard_buttons': Feature(pids={0x0099, 0x007A, 0x007B, 0x00DE, 0x00DF},
                                 access='read-write', evidence='...'),
  }
  ```

  - 生成数据优先：上游 `METHODS`/`recipes` 覆盖的能力不重复登记。
  - registry 只放"上游没有、本仓库新增"的能力；每条带 `pids`、`access` 和证据。
  - 未登记的 PID 视为"尚未验证"，不提供该能力；新功能按同一方式登记（P1 的动态灵敏度已加一行）。

## 3. 功能 backlog（feature-first 排序）

| 顺序 | 功能 | 能力来源 | 设备数 | 通用实现 | SE 适配 |
|---|---|---|---|---|---|
| P0 ✅ | 同步维护：rebase `openrazer-2888`，同步 2 个新设备 | 上游数据 | — | — | — |
| P0.5 ✅ | 统一能力表（registry） | 架构 | — | `devices/features.py` + 迁移现有 PID 表 | 把 SE 的 sensor 行放进去 |
| P1 ✅ | **动态灵敏度**（0x0B 0x90/0x91、0x10/0x11） | 本地新能力 | 先 SE，其他待证据 | protocol + device + RPC + Studio + tests | registry 加 SE 两 PID + 真机验证 |
| P2 ✅ | **按键重映射（REP4）** | 本地已有框架 | 现有 3 + SE（已探针） | 通用按钮框架 + 读写分级 | registry 加 SE 两 PID + 单 profile 回退（已真机验证） |
| P3 ✅ | HyperPolling 指示灯 / 多指示灯 / 配对解绑 | 上游数据 | 3 / 1 / 1 | device + RPC + Studio（配对仅 RPC） | 不适用 |
| P3 ✅ | 充电灯效/颜色 | 上游数据 | 11 | device + RPC | 不适用 |
| M1 ✅ | 传感器/动态灵敏度扩到 Viper V3 Pro、Viper V4 Pro | 本地能力 + ClickSync | 4 | registry + tests | 同代传感器，SE 已覆盖 |
| M2 ✅ | 仅 tracking 的传感器（DeathAdder V3 Pro/HyperSpeed） | 本地能力 + ClickSync | 6 | 拆分 rotation/tracking + Studio | 不适用 |
| M3 ✅ | available_dpi RPC 别名（DeathAdder 3.5G；dpi_choices 已有） | 上游数据 | 2 | device + RPC | 不适用 |
| P3 | ARGB 控制器通道配置（非鼠标） | 上游数据 | 1 | accessory 特化 | 不适用 |
| P4 | Blade logo active（非鼠标） | 上游数据 | 34 | device + RPC | 不适用 |
| P4 | bw 经典效果 / keypad profile LED（非鼠标） | 上游数据 | 9 / 6 | recipes 已有，补 device | 不适用 |
| P5 | mug / get_macro_effect（非鼠标；available_dpi 见 M3） | 上游数据 | 1 / 66 | 小项 | 不适用 |

> P1/P2 是 SE 能直接受益的通用功能；M1–M3 是鼠标优先项（SE 本身已与 ClickSync 对齐）；P3 以后的 ARGB/Blade/老键盘是社区价值、低于鼠标项。每个功能独立分支/PR。

## 4. 上游完整性（结论）

- **SE 的上游基线 = PR #2886**（`openrazer/openrazer#2886`）：作者 `ThEeLxD192`，2026-10-05 合入，+114/−1，8 个文件；修复 #2718 的轮询 `OSError 524`（单包 `set_polling_rate` + tx `0x1F`）；实机覆盖 15 个基础方法；**没有** class 0x0B 传感器、动态灵敏度、按键重映射。
- 上游是"设备声明 + 驱动行为"的权威源，不是功能全集；本地新能力只能走 registry + protocol，不能等上游。
- 注：ClickSync 文档里 #2886 这行的作者（Gavin Greer）与轮询实现（`set_polling_rate2`）和最终 PR 不一致，可能对应被替代的 #2718；以 #2886 与上游源码为准。

## 5. 功能适配模板（Definition of Done）

每个功能按同一流程落地——等价于上游「设备类 METHODS + driver switch + dbus 方法」：

1. **字节证据**：抓包 / 上游源码 / PR；写入 `protocol/*` 模块；单测断言请求字节。
2. **能力声明**：上游数据自动，或 registry 条目（PID → 读写级别 + 证据）。
3. **quirk**：能进 `recipes.json` 的进 recipes；不能的放模块表（如 `sensor` 的 flag 字节、SE 的 `profileId` 位置）。
4. **通用面**：device API → capabilities → RPC allowlist → client → Studio（用户可见时）。
5. **测试**：fake 模拟协议；参数化覆盖所有声明设备；`simulate_devices.py` 通过。
6. **真机**：读 → 写 → 读回 → 恢复；有线/无线都测；记录实际字节。
7. **文档**：README/CHANGELOG 按仓库惯例（小改动不写 CHANGELOG）。
8. **适配新设备**：只加 registry 行 + 测试行 + 真机记录，不改功能代码。

## 6. P1 — 动态灵敏度（feature-first 示例）

- **上游**：没有此方法，`METHODS` 里无法声明 → registry 负责。
- **协议**（class 0x0B）：
  - 读开关 `0x90`，args `[0x01]` → `[profileId, enabled]`；
  - 写开关 `0x10`，args `[0x01, 0/1]`；
  - 读模式 `0x91` → `[profileId, mode]`；
  - 写模式 `0x11`，args `[0x01, mode]`；`0`/`1`/`2` = classic / natural / jump。
- **实现落点**：`protocol/sensor.py`（或新模块）；`core/device.py` 方法 + capabilities；`daemon/server.py` allowlist；`client`；Studio Performance 面板；fake 模拟 0x90/0x91/0x10/0x11。
- **SE 适配**：registry 先登记 `0x00DE`/`0x00DF`；真机读当前值 → 切换 → 读回 → 恢复。
- **风险**：低。ClickSync 抓包完整。
- **状态（2026-12-04）**：已落地。`devices/features.py` 登记 `0x00DE`/`0x00DF`；`get_dynamic_sensitivity` / `set_dynamic_sensitivity` / `set_dynamic_sensitivity_mode` 已接入 RPC 与 Studio Performance 面板；模拟器与全量测试通过。真机（无线 `0x00DF`）读回 `01 00` / `01 02`，写入开关与 `natural` 后读回一致，并已恢复原值（关、jump）。Studio 已编译并通过测试，未在真机上点开验证。

## 7. P2 — 按键重映射（REP4）

- **现有通用框架**：`protocol/buttons.py`（绑定模型 + REP4 读写）、`probe_onboard_buttons`、`FEATURES['onboard_buttons']`（"已验证可写"）。
- **SE 证据**（ClickSync）：读 `0x02/0x8C`，回 `[0x01, src, profileId, q0..q3, 0, 0]`；写 `0x02/0x0C`，args `[0x01, src, 0x00, q0..q3, 0, 0]`；source code 1/2/3/4/5/0x60。
- **探针结果（2026-12-04，无线 `0x00DF`）**：`0x02/0x84` 回 8 个按钮（1/2/3/4/5/0x60/9/10）；`0x05/0x81` 回 1 个 profile；`0x05/0x84` 回 FAILURE；`0x02/0x8C` 两层都可读。走 A，不需要"固定槽位"模式。
- **写回验证（真机，已恢复原值）**：mouse、off、DPI cycle/clutch、key、media、double、hypershift、profile:next、wheelmode 全部往返；滚轮键与 DPI 键也可写；Hypershift 与普通层独立。现有绑定编码直接可用，无需新 quadlet。
- **适配项**：`get_onboard_profiles` 对单 profile 设备回退 `active=1`；`set_active_onboard_profile` 在只有一个 profile 时直接返回，无法读回 active 的固件按写入接受；registry 加 `0x00DE`/`0x00DF`。
- **状态（2026-12-04）**：已落地；模拟器测试、真机读写恢复通过。`0x05/0x84` 的失败是 SE 的实际行为，探针会把它记在 `errors` 里。
- **风险**：中（写入持久化）。先读、写前备份、验收后恢复。

## 7.5 P0 — 上游同步（2026-12-05）

- **上游源**：`openrazer/openrazer` master `8523c5e3`（`v3.12.1-81-g8523c5e3`；`_version.py` 沿用 `3.12.4+<hash>` 约定）。
- **补丁**：`openrazer-2888-pro-type-ultra.patch` 按 `8523c5e3` rebase（Reclusa 占用了相同的 case 列表位置）；三个补丁均应用成功，Pro Type Ultra `0x0277/0x027B` 仍在库中。
- **新设备**：Razer Mouse Dock V2 Pro `0x00F1`（accessory）、Razer Reclusa X Mini 65% `0x02E3`（keyboard）。
- **上游修复**：BlackWidow Elite `0x0228` 的 wave 方向改为 `[1, 2]`；Huntsman V3 Pro TKL `0x02A7` 的灯光命令不再被忽略；BlackWidow V4 X `0x0293` 使用新的 Fn 媒体键翻译表 `chroma_keys_v4x`。
- **数据**：`devices.json` 297 台（296 HID + 1 BLE）、`recipes.json` 647 条（+10）、`keys.json` +1 表；`docs/devices.json` 297 条。
- **可复现**：重跑 `extract_device_db.py` / `transpile_recipes.py` / `transpile_keys.py`，输出与工作树逐字段一致。
- **文档统计**：297 / 288 USB / 647 recipes / 121 keyboards / 19 accessories / 177 matrices；README 三语、CONTRIBUTING、docs/index.html 已同步。
- **验证**：`pytest` 全绿、`ruff check .` 通过、`simulate_devices.py` 4574 checks / 296 devices 全过。
- **分支**：`sync-upstream-2026-12` 叠在 `feature-completion` 之上（fork-only，暂不单独开 PR）。

## 7.6 P3 — HyperPolling 指示灯（2026-12-05）

- **上游字节**（`razerchromacommon.c`）：单灯读 `0x07/0x90`、写 `0x07/0x10`（1..3，越界按上游夹到 1）；三灯读 `0x07/0x95`、写 `0x07/0x15`（0..4）；配对 `0x00/0x46` + `0x00/0x41`（pid 大端）；解绑 `0x00/0x42`。
- **设备**：单灯 `0x009F`/`0x00B3`/`0x00C1`；三灯 `0x00BF`；配对/解绑 `0x00B3`。`0x00BE` 有内核 recipes，但上游 daemon 未声明方法，按上游不提供。
- **实现**：`protocol/chroma.py` 补两个 get 与缺失的多灯 set 构造器；`core/device.py` 六个方法（严格 int 校验）+ `hyperpolling` 能力项 `{indicator, multi_indicator, pairing}`（无单灯/三灯时为 `None`）；`daemon/server.py` 加 RPC allowlist；`hid/fake.py` 模拟七个命令；`tests/test_hyperpolling.py` 覆盖字节、往返、门控、能力、校验与 daemon RPC。
- **Studio**：Performance 左栏 HyperPolling 面板；单灯三档、三灯各五档，三灯必须全部已知才允许写；配对/解绑本轮只保留 RPC，不做 UI。
- **验证**：1400 项 pytest、`ruff check .`、`simulate_devices.py` 4574 checks / 296 devices、Studio 129 tests（2 ignored）全过。四个设备都不在手，未做真机读写。
- **分支**：`hyperpolling-indicators` 叠在 `sync-upstream-2026-12` 之上。

## 7.7 P3 — 充电灯效/颜色（2026-12-05）

- **上游语义**：`setChargeEffect` 一字节，0 = 设备当前灯效，1 = 充电颜色；`setChargeColour` RGB 三字节（先强制 charge type 1，再写电池 LED）。
- **设备**：9 个无线鼠标（`0x0045`/`0x005A`/`0x006F`/`0x0072`/`0x007B`/`0x007D`/`0x0088`/`0x0090`/`0x00A8`）+ BlackWidow V3 Pro 有线/无线（`0x025A`/`0x025C`）。
- **实现**：`core/device.py` 两方法（effect 严格 0..1，colour 按既有 RGB 夹取），能力项 `charge_effect`/`charge_colour`；RPC allowlist；fake 增加 `(0x03,0x10)` 与 `charge_type`；`tests/test_charge_effect.py` 覆盖构造器、往返、门控、校验与 daemon RPC。
- **验证**：1419 项 pytest、`ruff check .`、4574 checks / 296 devices 全过。设备不在手，未做真机。
- **分支**：`charge-effects` 叠在 `hyperpolling-indicators` 之上。

## 7.8 鼠标能力审计（2026-12-05，ClickSync 对照）

**SE 本身没有缺口。** 本机 `capabilities()` 与 ClickSync 的 SE 矩阵、命令表逐项一致：

- 已覆盖：轮询率（125/500/1000）、DPI 与 DPI stages（含当前档）、按键 REP4（普通/Hypershift）、电量/充电/睡眠/低电量、传感器开关/抬起/非对称截止、传感器角度、动态灵敏度（开关 + classic/natural/jump）、板载按键（8 键，单 profile）。SE 无 HyperPolling 指示灯，ClickSync 亦然。
- ClickSync 抓包确认 SE 不支持、故不实现：Game Mode（`0x00/0x88`）、LED 亮度（`0x07/0x82`）、Auto Sleep（`0x87`）、Time to Dim（`0x8B`）、Power Mode（`0x90`）、充电上限（`0x93`）、低电模式（`0x96`）、CPU Boost、传感器阈值/校准数据（`0x88/0x8C/0x8D`）、加速曲线（`0x92/0x93`）。
- 因此 SE 不需要新命令；剩余鼠标工作是把同一套能力覆盖到同代设备。

**鼠标缺口（ClickSync 矩阵为证据）：**

| 能力 | ClickSync 标记 | 本地 registry | 缺口 |
|---|---|---|---|
| 动态灵敏度 | Viper V3 Pro `0x00C0/0x00C1`、Viper V4 Pro `0x00E5/0x00E6` | 仅 SE `0x00DE/0x00DF` | 4 PID |
| 传感器角度 + tracking | 同上 4 PID | Basilisk V4 Pro + SE | 4 PID |
| 仅 tracking（无角度） | DeathAdder V3 Pro `0x00B6/0x00B7/0x00C2/0x00C3`、DeathAdder V3 HyperSpeed `0x00C4/0x00C5` | 无 | 6 PID，需拆分 rotation |
| available_dpi | —（上游数据） | 无 | DeathAdder 3.5G `0x0016/0x0029` |
| HyperPolling 单灯 | Viper V3 Pro `0x00C1`（P3 已含） | 已有 | 无 |

- **M1 ✅（本次）**：`sensor` 与 `dynamic_sensitivity` 扩到 Viper V3 Pro/V4 Pro 四个 PID。字节与 SE 相同（class 0x0B；`0x10/0x90`、`0x11/0x91`、`0x14/0x94`、`0x03/0x83`、`0x0B/0x8B`、`0x05/0x85`），四个 PID 的 `read:dpi` txid 都是 `0x1F`，与 ClickSync 的 `TX_DEFAULT` 一致。证据是 ClickSync 矩阵与构造器，未在本机真机验证。
- **M2 ✅（本次）**：新增 `sensor_tracking` registry 行（`0x00B6/0x00B7/0x00C2/0x00C3/0x00C4/0x00C5`）。rotation 命令只认 `sensor` 行；state/lift/config 认两行。`get_sensor` 在 tracking-only 上把 rotation 读作 `None`，`_sensor_ranges` 的 `rotation` 也为 `None`，`restore_sensor` 只恢复距离；Studio 隐藏 Rotation 控件。证据为 ClickSync 矩阵与构造器，未在真机验证。对称距离仍按已验证鼠标的 STATE→LIFT 顺序发送；ClickSync 对非 SE 机型只发 lift，需真机确认。
- **M3 ✅（本次）**：`available_dpi` 仅 DeathAdder 3.5G 两台；本机已有专用 `deathadder35g` 类和 `dpi_choices`，本次给该类补上 `available_dpi()` 并加入 RPC allowlist，返回 `[450, 900, 1800, 3500]`；Studio 继续读 `dpi_choices`，无需改动。
- **真机回归（2026-12-05，SE 无线 `0x00DF`）**：当前代码经直连与 daemon RPC 两条路径读→写→读回→恢复通过——rotation `6 → -10 → 6`，symmetric `2 → asymmetric 20/10 → symmetric 2`，dynamic `off/jump → on/natural → off/jump`；按钮探针 16 bindings（8 键 × 2 层）、1 profile，`0x05/0x84` 仍回 FAILURE（SE 已知）。Studio release 构建通过（`studio/target/release/openrazer-studio.exe`）。
- **非鼠标**：ARGB 通道、Blade logo、老键盘效果、mug/get_macro_effect 全部降到鼠标项之后。

## 8. 与 SE 无关的通用功能顺序（2026-12-05 改为鼠标优先）

1. **P0 ✅**：rebase `openrazer-2888-pro-type-ultra.patch`；重新生成数据（新增 Mouse Dock V2 Pro `0x00F1`、Reclusa X Mini 65% `0x02E3`）。
2. **P3 ✅**：HyperPolling（recipes 与 `protocol/chroma.py` 已有，只缺 device/RPC/UI）→ 充电灯效（11 设备，已完成）。
3. **M1 ✅**：传感器/动态灵敏度扩到 Viper V3 Pro、Viper V4 Pro（ClickSync 证据）。
4. **M2 ✅**：仅 tracking 的传感器（DeathAdder V3 Pro/HyperSpeed，6 PID，拆分 rotation/tracking）。
5. **M3 ✅**：available_dpi RPC 别名（DeathAdder 3.5G，2 PID；dpi_choices 已有）。
6. **非鼠标（低优先）**：ARGB 通道（1）、Blade logo（34）、bw/keypad 老设备（9/6）、mug/get_macro_effect。

## 9. 分支与交付

| 顺序 | 分支 | 内容 |
|---|---|---|
| P0 ✅ | `sync-upstream-2026-12` | rebase 补丁 + 重新生成 + 2 个新设备（叠在 `feature-completion` 之上） |
| P0.5 ✅ | `feature-completion` | 统一能力表，迁移 `SENSOR_PIDS`/`ONBOARD_BUTTON_PIDS`（已在本分支落地） |
| P1 ✅ | `feature-completion` | 动态灵敏度（SE 首个适配；已在本分支落地） |
| P2 ✅ | `feature-completion` | 按键重映射（SE 已适配；已在本分支落地） |
| P3 ✅ | `hyperpolling-indicators` | HyperPolling 指示灯/多指示灯/配对（配对仅 RPC；叠在 sync 分支之上） |
| P3 ✅ | `charge-effects` | 充电灯效/颜色（9 鼠标 + BlackWidow V3 Pro 两型；device + RPC；叠在 HyperPolling 之上） |
| M1 ✅ | `mouse-sensor-family` | Viper V3 Pro/V4 Pro 的传感器与动态灵敏度（ClickSync 证据；叠在 charge-effects 之上） |
| M2 | `mouse-tracking-sensors` | DeathAdder V3 Pro/HyperSpeed 的 tracking 传感器 |
| M3 ✅ | `mouse-available-dpi` | DeathAdder 3.5G 的 available_dpi RPC 别名（dpi_choices 已有） |
| P4+ | 每功能一分支 | 非鼠标：ARGB / Blade logo / 老键盘 / mug |

- 本文件与其它 fork-only 计划不进入上游 PR；上游 PR 需明确要求后再开。
- 每个 PR 带字节证据 + 模拟器测试 + 真机读回记录。

## 10. 复现与证据

```bash
# 上游 PR #2886
gh pr view 2886 --repo openrazer/openrazer
gh pr diff 2886 --repo openrazer/openrazer

# 数据层对比（无补丁模式生成）
python tools/extract_device_db.py  /tmp/openrazer /tmp/devices-new.json
python tools/transpile_recipes.py  /tmp/openrazer /tmp/recipes-new.json

# 真机探针
openrazer-win --direct list
openrazer-win --direct buttons
```

参考：`E:\Dev\ClickSync\docs\v3_pro_se_protocol.md`、`SE_IMPLEMENTATION_MAP.md`、`razer_synapse_command_table.md`。
