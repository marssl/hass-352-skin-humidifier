# 352 Skin 加湿器重写验证

## 出处与版本

| 项目 | 依据 |
| --- | --- |
| 上游基线 | `main` 的 `aa9148e93ae25f3036851291040358e54c8836d1`，与远端分支核对一致。保留 MIT 许可证和原版权。 [冻结源码](https://github.com/jzhangdev/hass-352-skin-humidifier/tree/aa9148e93ae25f3036851291040358e54c8836d1) |
| 规范口径 | 将原请求的“圆满”按原码、Home System 按 Home Assistant 执行。定向检索未找到适用于该仓库的同名规范。 |
| Core 版本 | 2026-12-28 官方 stable feed 的 Core 默认值、官方发布标签和隔离实例版本均为 **2026.12.3**。候选的支持下限定在该版本，因为低版本未经兼容验收。 [稳定版来源](https://version.home-assistant.io/stable.json) [Core 发布标签](https://github.com/home-assistant/core/releases/tag/2026.12.3) |
| 接口基线 | 按 2026.12.3 的配置流、配置项生命周期和实体实现核对。Core 的 `humidifier` 实体会注册开关和目标湿度操作，所以上报状态使用同一设备下的原生二元传感器和传感器。 [配置流文档](https://contributors.home-assistant.io/core/integrations/config-flow/) [加湿器实体文档](https://contributors.home-assistant.io/core/entities/humidifier/) [Core 服务实现](https://github.com/home-assistant/core/blob/2026.12.3/homeassistant/components/humidifier/services.py) |
| 候选版本 | 集成 `manifest.json` 中的 **0.1.0** 是本地候选版本。 |

## 协议与能力

- 上游的 `GET https://app.352air.com/api/device/info/{deviceId}` 使用 `Authorization: Token …`，并从 `data.property` 读取字段。候选版用同一个接口校验填写的设备与令牌、执行轮询。采用 Home Assistant 的 TLS 校验，关闭重定向，错误信息省略响应体、URL 和令牌。 [原设备详情实现](https://github.com/jzhangdev/hass-352-skin-humidifier/blob/aa9148e93ae25f3036851291040358e54c8836d1/custom_components/352_skin_humidifier/api.py)
- 上游的 `turn_on`、`turn_off`、`set_mode`、`set_humidity` 只更新本地属性。另一公开项目描述了 352Life 与阿里云的账号登录、设备列表和写入链路，样例依赖不同的应用身份和厂商应用凭据，不能据此证明原 Token 适用于这些操作。令牌签发、账号发现和硬件写入仍缺少可沿用的授权接口。 [原实体实现](https://github.com/jzhangdev/hass-352-skin-humidifier/blob/aa9148e93ae25f3036851291040358e54c8836d1/custom_components/352_skin_humidifier/humidifier.py) [独立协议资料](https://github.com/geminiwen/hass-air352/blob/d021509c7f465cb68dff56b05810a058c94ba8d9/docs/INVESTIGATION.md)
- 公开产品资料把 Skin 标记为 H70，米家标识为 `bj352.humidifier.h70`。米家规格用于辨认型号。352 Token API 尚无可独立核对的型号字段、离线标记或提示灯字段。当前通过上游特有的目标湿度字段与有效电源状态识别响应。云端持续返回缓存时，实际联网状态未知。 [Skin 产品资料](https://home.miot-spec.com/p/bj352.humidifier.h70)

## 已验证

隔离实例使用 macOS arm64、Python 3.14.4、Core 2026.12.3、官方前端 20261125.7 和 Chromium 159，HA 与合成 352 服务均仅监听本机回环地址。合成服务提供设备详情、HTTP 401、404 和 503。测试运行实际安装的集成代码，只在隔离进程中把请求地址指向合成服务。

| 验收项 | 结果 |
| --- | --- |
| 图形添加 | 桌面从 **添加集成** 搜索 352 并进入中文表单。错误令牌出现中文提示，保留设备 ID；有效的合成令牌创建一台设备和五个实体。桌面和 390 px 手机视口均呈现遮蔽输入的配置框。 |
| 输入与重复 | 非法设备 ID、HTTP 404 分别得到对应错误。同一设备 ID 第二次添加被拒绝。 |
| 状态与离线 | 轮询回读将合成设备从开启、44%/55%、舒适，更新为关闭、58%/62%、睡眠。HTTP 503 使五个实体显示“不可用”，HTTP 200 恢复后五项读数恢复。 |
| 认证与生命周期 | 已加载设备收到 HTTP 401 后触发重认证。旧令牌被拒绝，替换后重新加载。重新配置、更换令牌和手动重载保留实体 ID。禁用卸载全部实体，重新启用恢复同一组实体。 |
| 使用界面 | 设备页和原生实体卡在 1365 × 900、390 × 844 两种浏览器视口显示五项读数。离线时仪表盘五行均显示“不可用”。在原始配置编辑器粘贴实际 YAML、保存，再从 HA 读取存储配置，内容与仓库 YAML 解析结果一致。 |
| 操作能力 | 记录的五个实体类型为 `binary_sensor` 和 `sensor`，集成域无写入服务。硬件命令及实际执行回读未验收，状态回读已验证。 |
| 静态与单元测试 | 上游未提供 CI 或测试门禁。本地运行 Ruff 检查和格式校验、`compileall`、`git diff --check`。七项合成单元测试覆盖读数、错误分类、网络异常脱敏、重定向设置、异常负载和凭据输入。 |

本地补充证据保存在工作区忽略的 `.lab/` 中，包括 `desktop-token-error.png`、`mobile-config.png`、设备与仪表盘截图、`desktop-dashboard-offline.png` 和 `unload.log`。隔离 Core 加载相机组件时记录了缺少可选的本机 `libturbojpeg`，352 配置、设备页和仪表盘验收继续完成。

可在安装 Core 2026.12.3 的隔离 Python 环境中复跑单元测试：

```sh
python -m unittest discover -s tests -v
```

## 352 云端遥测的未决项

集成尚未使用真实账户、真实 352 云服务或硬件验证。云端业务码含义及可合法取得新令牌的流程，仍需有权限的 352 接口资料；实际设备开关、湿度设定、模式切换和提示灯依赖可确认授权的写入或状态接口。

## 控制界面补验

在 `16186ac` 的五项遥测之上增加一张可选的原生控制卡。卡片引用用户自己核对的单个米家 `humidifier.*` 实体。卡片是仪表盘配置，沿用米家集成的实体、服务和授权；352 代码和集成清单版本维持 `0.1.0`。

| 来源 | 型号、授权与采用结论 |
| --- | --- |
| H70 公开 MIoT 规格 | `bj352.humidifier.h70` 即 352 Skin，规格 URN 为 `urn:miot-spec-v2:device:humidifier:0000A00E:bj352-h70:1`。点位 `2.1` 为电源、`2.3` 为模式、`2.6` 为目标湿度（30%–85%，步长 1），三者均声明可读、可写、可通知。环境湿度 `3.1` 为只读、可通知。规格版本尾号 `:1` 是协议规格版本，机身固件范围仍未知。公开规格只作为能力和测试依据。 [可读规格](https://home.miot-spec.com/spec/bj352.humidifier.h70) [官方规格 JSON](https://miot-spec.org/miot-spec-v2/instance?type=urn:miot-spec-v2:device:humidifier:0000A00E:bj352-h70:1) |
| XiaoMi/ha_xiaomi_home | 小米官方维护的 HA 集成。本次固定官方发行版 `v0.5.0`，提交 `75b3acb6325a3a8d295688b13904737d6738a6a5`。小米账号经 OAuth 2.0 登录，按地区和家庭导入已授权设备。当前方案使用其标准云控制分支，实机局域网能力不作预设。小米自定许可覆盖非商业用途的 Home Assistant 使用；本项目交付独立安装和卡片配置，许可证留在各自项目。 [官方版本](https://github.com/XiaoMi/ha_xiaomi_home/releases/tag/v0.5.0) [授权说明](https://github.com/XiaoMi/ha_xiaomi_home/blob/v0.5.0/doc/README_zh.md) [许可文本](https://github.com/XiaoMi/ha_xiaomi_home/blob/v0.5.0/LICENSE.md) |
| geminiwen/hass-air352 | 公开仓库固定在 `d021509c7f465cb68dff56b05810a058c94ba8d9`。README 标明 MIT，该提交没有单独的许可证文件。其 352Life/阿里云链路使用账号、应用身份和 IoT 授权；公开资料只给出通用品类，未确认 H70 或适用固件，且调查中的湿度字段 `SetHumidity` 与原仓库的 `targetHumidity` 有差异。直接适配需要确认 H70 的设备发现、写入字段和合法应用授权。本次采用米家原生实体，成本仅为一次授权与绑定一张卡。 [README](https://github.com/geminiwen/hass-air352/blob/d021509c7f465cb68dff56b05810a058c94ba8d9/README.md) [调查资料](https://github.com/geminiwen/hass-air352/blob/d021509c7f465cb68dff56b05810a058c94ba8d9/docs/INVESTIGATION.md) |

**区别两套模式编号。** H70 MIoT 的模式 1–5 依次是 Auto、Sleep、Skin、User、Humi，和 352 云端 `WorkMode` 的枚举不同。卡片由米家实体自己列出可选模式，旁边的 352 读数仍按原协议解释。公开规格列出的其他点位，例如灯光与屏幕，未列入本次控制卡。

### 隔离方法

Core **2026.12.3**，前端 **20261125.7**。读取公开的 H70 规格 JSON，用官方米家集成的规格解析、实体转换、`Humidifier` 平台和 `MIoTClient.set_prop_async` 云路由运行。规格下载、云写入传输、初次取值及设备通知为本地合成替身。测试配置项在隔离目录中注入，OAuth、米家账户发现和云连接未联网执行。官方米家实体在收到写入成功后会先更新 HA，本次用另一次独立的属性通知来验证后续设备状态可覆盖这一写入回显。 [实体转换](https://github.com/XiaoMi/ha_xiaomi_home/blob/v0.5.0/custom_components/xiaomi_home/miot/specs/specv2entity.py) [加湿器实体](https://github.com/XiaoMi/ha_xiaomi_home/blob/v0.5.0/custom_components/xiaomi_home/humidifier.py) [命令路由](https://github.com/XiaoMi/ha_xiaomi_home/blob/v0.5.0/custom_components/xiaomi_home/miot/miot_client.py)

| 验收项 | Core 2026.12.3 隔离结果 |
| --- | --- |
| 设备能力 | 官方平台把 H70 规格转换为 `xiaomi_home` 下的原生 `humidifier`。实体注册表的型号为 `bj352.humidifier.h70`。实体暴露开关、五种模式以及 30%–85% 目标湿度。 |
| 写入与路由 | 在浏览器原生卡上依次开机、把目标湿度从 55% 调到 56%、切换到睡眠并关机。官方云路由将四条命令发往同一个合成设备，模拟传输层捕获 `(点位, 值)` 依次为 `(2.1, true)`、`(2.6, 56)`、`(2.3, 2)`、`(2.1, false)`。 |
| 状态回读 | 独立模拟的设备通知将电源更新为开启、目标湿度更新为 62%、模式更新为 Skin（界面显示“舒适”），并将当前湿度更新为 49%。HA 读取新值，覆盖前一次命令回显。模拟米家设备离线时卡片显示不可用，恢复通知使卡片恢复。 |
| YAML、桌面与手机 | 将仓库卡片绑定合成 H70 后，与原仪表盘 YAML 一起通过中文界面的原始配置编辑器保存，回读 HA 存储配置一致。1365 × 900 和 390 × 844 视口均已检查。五项原有 352 遥测与米家控制卡同时显示。 |

本地证据保存在工作区忽略的 `.lab/` 中。`control-ui-exercise.log` 记录操作、独立回读及离线恢复，`miot-commands.jsonl` 记录合成传输的命令，`control-import.log` 记录 YAML 保存，`control-desktop.png`、`control-mobile.png` 和 `control-offline.png` 记录浏览器界面。

本次复跑七项单元测试、Ruff 检查与格式校验、`compileall` 和 Git 差异检查，均通过。隔离实例的可选发现组件有依赖加载错误，测试替身写入本地日志时也触发了阻塞 I/O 提示，相关操作、回读和界面检查均已完成。

实机验证仍需核对机身 H70、米家 App 地区与家庭、同一台设备的官方 `humidifier` 实体，以及固件和各模式下的设定行为。如果设备仅出现在 352Life 且无法导入米家，可以继续使用五项遥测。接入 352Life 直接控制仍需要能确认 H70 能力和应用授权的资料。
