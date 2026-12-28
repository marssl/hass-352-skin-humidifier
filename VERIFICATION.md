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

## 未决项

集成尚未使用真实账户、真实 352 云服务或硬件验证。云端业务码含义及可合法取得新令牌的流程，仍需有权限的 352 接口资料；实际设备开关、湿度设定、模式切换和提示灯依赖可确认授权的写入或状态接口。
