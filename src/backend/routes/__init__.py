"""业务模块路由包（D0 契约）。

各成员把自己的 routes/<模块>.py 放在本目录下，
由杨思彤在 main.py 中统一 include_router 挂载。
所有业务接口必须使用 auth.py 提供的 Depends(get_current_user)
或 Depends(require_roles(*roles)) 做角色守卫。
"""
