# Immersive-style Workbench and Service Profiles: Design

## Goal

将 PDF Translate Workbench 重构为更接近沉浸式翻译工作台的本地产品界面，并让用户安全管理多个可命名的 SiliconFlow API 配置。翻译时既可从远端模型目录选择模型，也能手动输入任意模型 ID。

## Product decisions

- 采用独立的“API 配置”设置中心，而不是翻译页内嵌抽屉。
- 左侧深色导航包含“翻译工作台”“任务历史”“术语与模型”“API 配置”；翻译页只展示当前激活配置的摘要。
- 视觉采用深色侧栏、浅色内容区、蓝紫操作强调色、低对比网格与渐变纹理；标题使用系统宋体风格字体，正文保持系统无衬线字体。
- API 配置支持多个命名配置；每个配置独立保存 API Key、连接状态、最后检查时间和激活状态。
- API Key 只存入 macOS Keychain。数据库只保存配置 ID、名称、服务地址、脱敏展示值、状态与时间；绝不保存完整密钥。
- 模型字段采用可编辑组合输入框：用户可键入任意模型 ID，也可打开由 SiliconFlow 拉取的候选列表。

## Information architecture

### 翻译工作台

顶部显示当前激活配置的名称、连接徽章和“管理配置”入口。主要卡片承担文件选择、语言方向和提交操作；高级区包含页码、并发、术语提示与模型组合输入框。模型区域显示：

- 可编辑模型输入框；
- 从远端目录选择的候选列表；
- “刷新模型”按钮；
- 最近一次刷新时间或非敏感错误提示。

任务历史保留当前进度条，并以卡片方式展示文件、语言方向、状态、输出和操作。

### API 配置

这是一个专门页面，而非弹窗。左列列出所有配置并显示激活状态；右列编辑选中配置：

- 配置名称；
- SiliconFlow API Key 输入（仅用于新建或替换，页面不回显明文）；
- 只读脱敏状态，例如 `sk-••••8a2f`；
- “测试连接”按钮；
- 当前连接状态、检查时间和可发现模型数；
- 保存、设为当前、删除配置操作。

删除当前激活配置时，如果还存在其他配置，自动激活最近可用配置；若无其他配置，工作台进入“请添加 API 配置”的受保护状态。

## Data and security model

新增 `service_profiles` 表，字段包含：`id`、`name`、`provider`、`api_base`、`is_active`、`key_hint`、`connection_status`、`last_checked_at`、`model_count`、`created_at`、`updated_at`。`key_hint` 是保存 Key 时派生的末四位脱敏值，仅用于界面展示。

Keychain 账户名从固定账户改为带 profile ID 的账户名，例如 `siliconflow-api-key:<profile-id>`。Keychain 是唯一能够读取完整 Key 的位置。

模型目录缓存按 profile ID 区分，成功拉取后缓存十分钟。手动刷新会使该 profile 的缓存失效并立即重新请求。失败时保留先前成功的缓存；若没有缓存，则提供默认模型。浏览器 API 仅返回模型 ID、刷新时间和不含密钥的状态。

## API contract

- `GET /api/profiles`：返回配置元数据与当前配置 ID，不返回完整 Key。
- `POST /api/profiles`：新建配置并将 Key 写入 Keychain。
- `PUT /api/profiles/{profile_id}`：更新名称，必要时替换 Key。
- `POST /api/profiles/{profile_id}/activate`：设为当前配置。
- `POST /api/profiles/{profile_id}/test`：以该配置调用 SiliconFlow 模型目录，返回脱敏连接结果。
- `DELETE /api/profiles/{profile_id}`：从 Keychain 与元数据中删除配置。
- `GET /api/profiles/{profile_id}/models`：返回该配置的缓存模型目录与元数据。
- `POST /api/profiles/{profile_id}/models/refresh`：使缓存失效并拉取模型目录。

旧的单一 `/api/settings` 接口在迁移期间保留兼容层：首次读取到旧 Key 时创建名为“默认 SiliconFlow”的配置并迁移至 profile Keychain 账户。完成迁移后，界面仅使用 profiles 接口。

## Translation data flow

1. 用户选择当前配置或在 API 配置页创建/激活一个配置。
2. 翻译页提交 PDF 和模型字段。手动模型值优先于候选列表状态。
3. `TaskManager` 读取当前 profile 的 Keychain Key，并在任务 metadata 中保存 profile ID 与模型 ID，不保存密钥。
4. `pdf2zh_runner` 只将该 Key 放入子进程环境变量。
5. 任务历史显示与该任务关联的配置名称和模型 ID，方便追溯。

## Error handling

- 未激活配置：翻译按钮禁用，并引导进入 API 配置页。
- 空名称、重复名称、空 Key：保存前返回明确字段错误。
- 测试失败：显示网络/API 错误的安全摘要，保留已保存 Key 与历史模型缓存。
- 模型刷新失败：手动输入保持可用；列表显示上次成功结果或默认模型。
- Keychain 不可用：不写入元数据，提示用户检查 macOS Keychain 权限。

## Testing

- Profile store：创建、切换、删除、当前配置迁移与非敏感序列化。
- Keychain adapter：Key 仅按 profile ID 存取，元数据不含明文。
- Model catalog：按配置缓存、强制刷新、失败回退。
- API：配置 CRUD、连接测试、模型刷新、无配置的提交保护。
- UI/API 组件测试：模型可手动输入，服务状态和脱敏 Key 存在于页面，密钥从不出现在 HTML/JSON 响应中。

## Scope boundaries

第一版只支持 SiliconFlow，不支持同步到云端或团队共享配置。术语管理保留为导航入口和后续扩展边界，本次不新增术语数据库或翻译供应商。

## Self-review

- 没有 TBD、TODO 或未定义的权限边界。
- 多配置、连接测试、脱敏状态、替换/删除、模型刷新与手动模型输入均有明确数据归属和接口。
- 视觉设计与功能分离：CSS/模板重构不会改变任务执行器的密钥隔离原则。
