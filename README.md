# 352 Skin 加湿器 · Home Assistant

通过 Home Assistant 的设备页查看 352 Skin 加湿器的电源状态、当前湿度、目标湿度、室内温度和工作模式。支持使用简体中文或英文在界面中添加设备、更新令牌，以及在云端拒绝访问时重新认证。

## 版本与适用设备

- 安装下限为 **Home Assistant Core 2026.12.3**，也是本次隔离实测版本。2026-12-28 核对的官方 stable feed 默认值为同一版本。集成的本地候选版本为 **0.1.0**。
- 适用于已在 352 云端绑定、且设备详情接口返回 Skin 加湿器字段的设备。产品资料将 Skin 标为 H70（米家标识 `bj352.humidifier.h70`）。本集成连接 352 云端，米家标识仅用于辨认产品。
- 本版提供只读监测。上游仅展示设备详情读取，开关、模式和湿度设置方法只修改 Home Assistant 中的本地属性。已核查的 352Life 写入样例走另一条依赖厂商应用凭据的认证链路，未确认可在现有 Token 授权下使用。

## 安装和配置

1. 停用旧版时，从 `configuration.yaml` 移除旧的 `humidifier: … platform: 352_skin_humidifier` 条目。若旧模板引用了 `current_temperature`，用新设备页的室内温度传感器更新引用。
2. 将本仓库的 `custom_components/352_skin_humidifier/` 整个目录复制到 Home Assistant 配置目录的 `custom_components/` 下，然后重启 Home Assistant。
3. 打开 **设置 → 设备与服务 → 添加集成**，搜索 **352 Skin Humidifier**，输入已授权设备的 **设备 ID** 和 **352 云端令牌**。已有旧版配置的用户可复用仍有效的 `device_id` 和 `token`。令牌填写原文，去掉 `Token ` 前缀。每台设备添加一次。
4. 点击该集成下的设备，即可查看五项读数。主动轮换令牌时，在该配置项菜单中选择 **重新配置**。云端返回 HTTP 401 或 403 时，按 Home Assistant 提示重新认证。两种入口都更新当前设备的令牌，并保留实体 ID。

令牌填写框会遮蔽输入。Home Assistant 会把令牌保存在本地配置条目中，包含配置条目的备份也应按凭据保管。上游资料仅证实既有令牌和设备 ID 的使用方式。有新令牌获取需求时，需通过 352 提供的授权渠道取得。集成每 30 秒轮询；云端访问失败或无法读取该设备数据时显示“不可用”，恢复后自动更新。部分读数缺失或格式异常时，相应读数可显示“未知”。云端若持续返回缓存，界面显示的是最后一份云端报告。

## 导入中文仪表盘

1. 在 **设置 → 仪表盘** 新增一个独立仪表盘，打开它并进入编辑模式。
2. 从编辑菜单打开 **原始配置编辑器**，粘贴 [dashboard.yaml](dashboard.yaml) 的完整内容。
3. 对照 **设置 → 设备与服务 → 352 Skin Humidifier → 对应设备** 的实体设置，核对 YAML 中的五个 `entity:`。示例采用简体中文实例首次添加的默认 ID。若语言、设备名称或设备数量不同，将示例里的实体 ID 替换成实际值后保存。

仪表盘使用 Home Assistant 自带的实体卡，设备页同样可直接使用。

## 源码与验收

源自 [jzhangdev/hass-352-skin-humidifier](https://github.com/jzhangdev/hass-352-skin-humidifier/tree/aa9148e93ae25f3036851291040358e54c8836d1) 的 `main` 固定提交 `aa9148e93ae25f3036851291040358e54c8836d1`。保留 [MIT 许可和原版权](LICENSE)。另见[验证报告](VERIFICATION.md)。
