# Инвентарь API

Выбран сервер: Python / Flask (`python/app.py`). Служебные `/healthz`, `/_reset` исключены из аудита.

| Метод | Путь | Политика | Реализация после исправления |
|---|---|---|---|
| POST | `/login` | Публичный | `login`; проверка учётных данных, безопасный `user_out` |
| GET | `/users/me` | Любая роль | `get_me`; `endpoint()` аутентифицирует токен |
| PATCH | `/users/me` | Любая роль; только `name`, `bio` | `update_me`; allowlist |
| GET | `/users` | owner, manager; свой тенант | `list_users`; `TenantRepo.users`, `user_out` |
| GET | `/users/{id}` | owner/manager — любой своего тенанта; member/guest — только себя | `get_user`; `TenantRepo.user` и проверка субъекта |
| POST | `/users` | Только owner; новый пользователь в своём тенанте; роли manager/member/guest | `create_user`; роль и tenant задаются сервером |
| GET | `/projects` | Любая роль; только видимые | `list_projects`; `TenantRepo.projects`, `visible` |
| POST | `/projects` | owner, manager | `create_project`; tenant и owner берутся из контекста |
| GET | `/projects/{id}` | Любая роль; только видимый проект | `get_project`; `TenantRepo.project`, `visible` |
| PATCH | `/projects/{id}` | owner, manager; проект видим | `update_project`; централизованная роль, видимость, allowlist |
| PUT | `/projects/{id}` | owner, manager; проект видим | `replace_project`; те же правила, allowlist |
| DELETE | `/projects/{id}` | Только owner; свой тенант | `delete_project`; роль в политике, tenant repo |
| POST | `/projects/{id}/members` | owner, manager; пользователь того же тенанта | `add_project_member`; проверка `TenantRepo.user` |
| GET | `/projects/{id}/tasks` | Любая роль при видимости проекта | `list_tasks`; единая проверка проекта, tenant repo |
| POST | `/projects/{id}/tasks` | owner, manager, member при видимости проекта | `create_task`; assignee проверяется репозиторием |
| GET | `/tasks/{id}` | Любая роль при видимости проекта задачи | `get_task`; `TenantRepo.task`, `visible_task` |
| PATCH | `/tasks/{id}` | owner/manager; member — автор или исполнитель; guest запрещён | `update_task`; роль, видимость, владение, allowlist и статус |
| GET | `/tasks/{id}/comments` | Любая роль при видимости проекта задачи | `list_comments`; tenant repo и `visible_task` |
| POST | `/tasks/{id}/comments` | owner, manager, member при видимости проекта | `create_comment`; роль и видимость в едином слое |
| GET | `/reports/project/{id}` | Как просмотр проекта | `project_report`; сервис использует tenant repo и `visible` |
| GET | `/admin/stats` | Только owner; статистика своего тенанта | `admin_stats`; роль и tenant repo |

## Централизованная проверка
`endpoint()` маркирует маршрут политикой и оборачивает его проверкой токена и роли. `check_all_routes_have_policy(app)` проверяет все бизнес-маршруты при импорте приложения и завершает запуск исключением при отсутствии политики. `TenantRepo` не предоставляет методов чтения по ID без ограничения tenant_id.
