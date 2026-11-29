# 会话持久化、个人资料与0004上线过渡

本功能在 `codex/feat-auth-and-profile` 开发。本文是未来操作说明，本轮不连接或修改生产，不推送main。

## 会话与资料协议

- 两个前端使用同源localStorage的 `blog-token`，旧sessionStorage键清理，不作登录回退。首次升级旧会话可能需要重新登录一次。5173/5174开发端口不同源；同源跨应用测试可用本地8080网关。
- storage删除/clear同步退出；更换token会清理旧身份和菜单后重新恢复。503或网络错误保留token并显示可重试状态；认证401只清理对应当前token。旧请求不能覆盖新会话。
- `GET /api/auth/me`、登录返回增加nullable nickname、avatar_asset_id、bio。显示昵称取nickname，否则取本人邮箱前缀。
- `PATCH /api/auth/me/profile`限admin/editor自己的资料；省略字段保持原值，nickname/bio先strip、空白归None，avatar_asset_id:null清空。只允许本人ready JPEG/PNG/WebP附件。
- 公开文章author只含nickname、avatar_asset_id、bio。绑定为有效用户本人头像的ready图片可由media接口短时受控读取，未绑定与私密草稿附件继续隔离。
- 上传但未保存的头像使用本地预览。更换或清空后停止发放旧头像新链接；已签发CDN链接仍遵循现有有效期。

## 合入main前必须完成的门禁

1. 双前端 `npm test && npm run build`。
2. 真实独立PostgreSQL/Redis下执行测试脚本，包含 `alembic check`、0003→0004→0003→0004、旧数据保留、头像FK SET NULL。
3. Linux `python -m unittest discover -s deploy/tests -v` 全部通过，不能把Windows跳过的权限/flock测试算作通过。
4. 核对0001～0003未改、原有未跟踪文档未改/未暂存，无业务密钥或数据库进入提交。

## 为什么不能直接沿用生产旧接收入口

旧current中的artifact校验只接受schema_revision=0003，会在新代码开始运行前拒绝0004包。仅在新包内更新校验代码不能解决这次过渡。

这次新增schema.py，新的artifact/receiver同时识别0003/0004，新包要求包含0004迁移文件，禁止把包含0004迁移的包标成0003；备份元数据和数据库revision读取也保留双版本识别。

## 未来生产过渡步骤（另行批准后执行）

1. 安排发布窗口，读取当前提交、0003结构、健康与备份状态，保留旧应用镜像与0003归档。
2. 从已审阅且测试通过的功能提交取出五个公开文件：`artifact.py`、`schema.py`、`receive.py`、`flow_host.py`、`verify_flow.py`。逐一记录SHA256，在新的独立目录（例如 `/usr/local/lib/blog-flow-compat-0004/`）安装为root所有、不可被其他用户写入。不要覆盖不可变的旧release目录，不复制业务密钥。
3. 先验证独立入口能冷启动；对实际CI生成的0004下载包执行 `receive.py <包> --commit <完整SHA> --verify-only`，确认只校验、不部署。测试中也要保留对真实0003包的兼容。
4. 将正式Flow的主机脚本临时指向独立兼容目录的 `flow_host.py`，保持 `set -eu`、完整SHA变量、下载路径与现有流量gate，不运行首次迁移控制器。保存后才安排合入main并触发首次0004发布。
5. 新发布器校验0004包、构建镜像、备份0003库，再执行新迁移和健康检查。核对实际schema0004、当前完整提交、双前端、个人设置、公开作者、头像及飞书通知；再做0004备份与隔离恢复。
6. 若应用检查失败，恢复兼容旧应用容器，使用 `--no-deps` 跳过旧migrate任务，保留0004数据库。旧Alembic镜像不认识0004，不能让它再次执行upgrade，也不能自动downgrade生产数据。
7. 在0003应用回退窗口仍存在时继续使用独立兼容入口；否则current回到0003后，下一次发布又会走旧校验。待确定不再回退旧应用后，才考虑切回新current的版本化入口，并保留兼容材料。

测试机代码同步使用本地功能提交与git bundle，不依赖测试机直连GitHub。测试只能位于新隔离目录，不能读取历史部署、旧环境文件或旧数据库。
