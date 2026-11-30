# 评论、点赞与0006上线过渡

本轮从main的008606f创建codex/feat-comments-likes。生产0005状态由操作者确认；开发/验收不连接生产、不推送main。

## 数据与交互

0006新增comments及posts.likes_count；旧likes列仅用于只读初始化：GREATEST(COALESCE(likes,0),0)，之后所有新点赞只增likes_count，保留旧列和旧公开likes字段。若旧BIGINT计数超过INTEGER容量，迁移会回滚，必须在维护前单独核查，不能静默截断。

评论root_id统一指向一级根；parent_id指向实际回复对象，父回复删除后可为NULL。主评论撤审隐藏整个线程；删除主评论级联删除回复，删除文章级联删除评论，删除用户仅清空user_id。回复对象的非公开资料不会出现在公开DTO。正文/昵称仅纯文本插值，邮箱只出现在授权审核响应中，ip_hash不出现在公开或审核DTO中。

IP以服务端JWT_SECRET按用途分离做HMAC，不存明文；现有可信代理链产生request.client，不直接相信请求转发头。独立签名随机访客cookie只用于互动防刷，HttpOnly、SameSite=Lax，APP_ENV=production时Secure，本地HTTP正常回传。密钥轮换会使原访客签名失效；不得将它当作永久身份或复用需要统计同意的analytics标识。

评论IP/访客各3次/分钟，相同内容同文章IP或访客60秒去重。点赞访客/账号24小时去重，重复返回200及already_liked=true；真实流量超额才返回429/Retry-After。Redis异常503，不清会话、不静默接受未验证JWT；无凭据才按访客处理。只有admin/editor免审。

Redis预留带随机owner；已知flush回滚后仅释放属于该owner的预留，限频预算仍计尝试。数据库COMMIT结果不明确时保留预留并返回503；不能盲目再次递增。提交成功但Redis确认失败也保留防重。此方案提供短窗防刷，不是Redis/PostgreSQL分布式exactly-once事务，也不保证清cookie/换IP后仍永久一人一票。数据库UPDATE RETURNING原子加一，显式保持文章updated_at不变。

## 首次0006不能直接使用0005接收目录

008606f的schema.py只接受0003/0004/0005。flow_host.py调用同目录receive.py；receive在解包并执行新包代码之前调用artifact.verify，因此新包不能自行升级一个会拒收0006的旧入口。

未来生产操作顺序（本轮不执行）：

1. 从最终经审阅且测试通过的0006功能提交导出artifact.py、schema.py、receive.py、flow_host.py、verify_flow.py，逐文件记录SHA256，在新的root专用receiver-0006目录安装。保留receiver-0005和不可变release，不复制runtime.env或业务密钥。
2. 新入口冷启动verify-only，验证真实0005与新0006格式2制品及完整源码SHA，确认兼容0003/0004/0005/0006，同时拒绝高迁移清单伪装成旧版本。
3. 正式Flow先指向receiver-0006/verify_flow.py，仅保存；随后经另行批准合入main，得到该完整SHA的CI制品。不要将只校验成功通知当作部署成功。
4. 预构建后进入维护窗口，冻结写入，创建并验证0005备份，确认旧likes计数在INTEGER范围内，再用兼容receive接收实际CI包，迁移0006并检查健康、评论隐私/审核权限、点赞和前后台。
5. 运行新0006工具的backup.py --drill，核验评论内容、关联及likes_count恢复。0005备份恢复路径不查询comments；0006指纹包含comments，categories/site_settings在0005/0006都包含，历史投影排除likes_count。
6. 验收后恢复写入/定时备份，Flow再指向receiver-0006/flow_host.py。固定路径不随current回退，完整SHA、流量gate和部署锁保持。
7. 应急仅回旧应用：--no-deps，仅backend/frontend-web/frontend-admin/gateway，跳过旧migrate，不降级数据库。保留维护写冻结与兼容receiver；旧0005备份脚本不认识0006，需继续使用新版本备份工具。

0006 downgrade会删除comments及新likes_count，不改旧likes、文章、用户、附件或0001～0005迁移；评论和新点赞计数会丢失，必须先备份。数据库往返测试不等于授权生产降级。

## 验收

双前端测试/构建、375px模拟数据浏览器检查，独立PostgreSQL/Redis集成并发/故障测试，0005→0006→0005→0006，alembic check，0003/0004/0005/0006备份恢复及deploy/tests全量。实际计数和输出以.local交付证据为准，不复用旧验收数字。
