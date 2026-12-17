# Матрица прав

Анонимный пользователь получает `401` на все бизнес-маршруты, кроме `POST /login`. Чужой тенант и невидимый проект дают `404`. Если объект виден, но роль не подходит, ответ `403`. Ошибка входной схемы — `400`.

| Операция | Разрешённые субъекты | Успех | Запрет/условие |
|---|---|---:|---|
| POST /login | Все | 200 | Неверные данные: 401 |
| GET /users/me | Все роли | 200 | — |
| PATCH /users/me | Все роли | 200 | Только name, bio |
| GET /users | owner, manager | 200 | member, guest: 403 |
| GET /users/{id} | owner, manager — все в тенанте; member, guest — только себя | 200 | Чужой тенант/чужой пользователь: 404 |
| POST /users | owner | 201 | Остальные: 403; недопустимая роль: 400 |
| GET /projects | Все роли | 200 | Только видимые проекты в выдаче |
| POST /projects | owner, manager | 201 | Остальные: 403 |
| GET /projects/{id} | Все роли при видимости | 200 | Чужой/невидимый: 404 |
| PATCH, PUT /projects/{id} | owner, manager при видимости | 200 | Недостаточная роль: 403; невидимый: 404 |
| DELETE /projects/{id} | owner | 204 | Остальные: 403; чужой: 404 |
| POST /projects/{id}/members | owner, manager | 200 | Другой tenant для user_id: 400 |
| GET /projects/{id}/tasks | Все роли при видимости | 200 | Невидимый проект: 404 |
| POST /projects/{id}/tasks | owner, manager, member при видимости | 201 | guest: 403; чужой assignee: 400 |
| GET /tasks/{id} | Все роли при видимости проекта | 200 | Чужой/невидимый: 404 |
| PATCH /tasks/{id} | owner, manager; member только автор/исполнитель | 200 | guest и посторонний member: 403; невидимый: 404 |
| GET /tasks/{id}/comments | Все роли при видимости проекта | 200 | Чужой/невидимый: 404 |
| POST /tasks/{id}/comments | owner, manager, member при видимости | 201 | guest: 403; невидимый: 404 |
| GET /reports/project/{id} | Все роли при видимости проекта | 200 | Чужой/невидимый: 404 |
| GET /admin/stats | owner | 200 | Остальные: 403; только свой tenant |

## Персоны
- Acme: alice — owner, bob — manager, carol — member, dave — guest.
- Globex: erin — owner, frank — manager, grace — member, heidi — guest.
- Для member/guest проект 1 виден Carol и Dave, проект 2 закрыт; проект 3 виден Grace и Heidi, проект 4 закрыт.
