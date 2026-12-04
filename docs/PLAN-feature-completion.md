# 功能补完计划（feature-first）

> 2026-12-04（P0 同步 2026-12-05）· 分支 `feature-completion` + `sync-upstream-2026-12` · fork-only，不进上游 PR。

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
      'sensor': Feature(pids={0x00E2, 0x00E3, 0x00DE, 0x00DF},
                        access='read-write', evidence='...'),
      'dynamic_sensitivity': Feature(pids={0x00DE, 0x00DF},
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
| P3 | ARGB 控制器通道配置 | 上游数据 | 1 | accessory 特化 | 不适用 |
| P4 | Blade logo active | 上游数据 | 34 | device + RPC | 不适用 |
| P4 | bw 经典效果 / keypad profile LED | 上游数据 | 9 / 6 | recipes 已有，补 device | 不适用 |
| P5 | mug presence / available_dpi / get_macro_effect | 上游数据 | 1 / 2 / 66 | 小项 | 不适用 |

> P1/P2 是 SE 能直接受益的通用功能；P3 以后是社区价值、与 SE 无关。每个功能独立分支/PR。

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

## 8. 与 SE 无关的通用功能顺序

1. **P0 ✅**：rebase `openrazer-2888-pro-type-ultra.patch`；重新生成数据（新增 Mouse Dock V2 Pro `0x00F1`、Reclusa X Mini 65% `0x02E3`）。
2. **P3 ✅**：HyperPolling（recipes 与 `protocol/chroma.py` 已有，只缺 device/RPC/UI）→ 充电灯效（11 设备，已完成）→ ARGB 通道（剩余）。
3. **P4**：Blade logo（34）、bw/keypad 老设备。
4. **P5**：mug、available_dpi、get_macro_effect。

## 9. 分支与交付

| 顺序 | 分支 | 内容 |
|---|---|---|
| P0 ✅ | `sync-upstream-2026-12` | rebase 补丁 + 重新生成 + 2 个新设备（叠在 `feature-completion` 之上） |
| P0.5 ✅ | `feature-completion` | 统一能力表，迁移 `SENSOR_PIDS`/`ONBOARD_BUTTON_PIDS`（已在本分支落地） |
| P1 ✅ | `feature-completion` | 动态灵敏度（SE 首个适配；已在本分支落地） |
| P2 ✅ | `feature-completion` | 按键重映射（SE 已适配；已在本分支落地） |
| P3 ✅ | `hyperpolling-indicators` | HyperPolling 指示灯/多指示灯/配对（配对仅 RPC；叠在 sync 分支之上） |
| P3 ✅ | `charge-effects` | 充电灯效/颜色（9 鼠标 + BlackWidow V3 Pro 两型；device + RPC；叠在 HyperPolling 之上） |
| P3+ | 每功能一分支 | ARGB / Blade logo / 老设备 |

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
