"""
СТАРТОВЫЙ набор тестов авторизации.

Здесь несколько примеров разных видов. Ваша задача: превратить это в ПОЛНУЮ матрицу
прав для всех эндпоинтов и ролей (см. ASSIGNMENT.md, шаг 2 и 3).

Тест, который падает на исходном сервере, это находка. Тест должен пройти после
вашего исправления.
"""
import pytest

from helpers import assert_denied, assert_no_secrets

# --------------------------------------------------------------------------
# 1. Матрица: (кто, метод, путь, тело, допустимые коды ответа)
#    Персоны: anon, alice (owner), bob (manager), carol (member), dave (guest) в Acme;
#    erin, frank, grace, heidi в Globex.
# --------------------------------------------------------------------------
MATRIX = [
    # аутентификация
    ("anon", "GET", "/projects", None, {401}),
    ("anon", "GET", "/users/me", None, {401}),
    # видимость проектов
    ("alice", "GET", "/projects/1", None, {200}),
    ("carol", "GET", "/projects/1", None, {200}),
    ("carol", "GET", "/projects/2", None, {404}),      # не участник проекта 2
    ("bob", "GET", "/projects/3", None, {404}),        # проект чужого тенанта
    # операции по ролям
    ("dave", "POST", "/projects/1/tasks", {"title": "x"}, {403}),
    ("carol", "POST", "/projects/1/tasks", {"title": "x"}, {201}),
    ("carol", "DELETE", "/projects/1", None, {403}),
    ("alice", "DELETE", "/projects/1", None, {204}),
    # чужие объекты
    ("bob", "GET", "/tasks/4", None, {404}),           # задача тенанта Globex
    ("carol", "GET", "/users/5", None, {404}),         # пользователь тенанта Globex
]


@pytest.mark.parametrize(
    "who, method, path, body, expected",
    MATRIX,
    ids=[f"{w}-{m}-{p}" for w, m, p, _b, _e in MATRIX],
)
def test_matrix(request, who, method, path, body, expected):
    client = request.getfixturevalue(who)
    resp = client.request(method, path, json=body)
    assert resp.status_code in expected, (
        f"{who} {method} {path}: ожидалось {sorted(expected)}, получено {resp.status_code}: {resp.text[:200]}"
    )


# --------------------------------------------------------------------------
# 2. Тесты на свойства: проверяем не код ответа, а то, что НЕ должно произойти
# --------------------------------------------------------------------------
def test_member_cannot_become_owner_via_profile(carol):
    """PATCH /users/me не должен менять роль (допустимо игнорировать поле или вернуть 400)."""
    carol.patch("/users/me", json={"name": "Carol C.", "role": "owner"})
    me = carol.get("/users/me").json()
    assert me["role"] == "member"


def test_user_list_hides_secrets(bob):
    """Список пользователей не должен содержать пароли и ключи."""
    resp = bob.get("/users")
    assert resp.status_code == 200
    assert_no_secrets(resp.json())


def test_guest_cannot_post_comments(dave):
    """Гость видит проект 1, но не может комментировать задачи."""
    assert_denied(dave.post("/tasks/1/comments", json={"text": "hi"}))


# --------------------------------------------------------------------------
# 3. TODO: ваши тесты ниже
# --------------------------------------------------------------------------


# Дополнительные проверки полного покрытия политики и защищённых полей.
@pytest.mark.parametrize("who,path", [
    ("carol","/projects/2"),("dave","/projects/2"),
    ("grace","/projects/4"),("heidi","/projects/4"),
])
def test_member_and_guest_cannot_read_closed_project(request,who,path):
    assert request.getfixturevalue(who).get(path).status_code == 404

@pytest.mark.parametrize("who,path", [
    ("bob","/users/5"),("carol","/users/5"),("dave","/users/5"),
    ("frank","/users/1"),("grace","/users/1"),("heidi","/users/1"),
])
def test_users_are_tenant_scoped(request,who,path):
    assert request.getfixturevalue(who).get(path).status_code == 404

@pytest.mark.parametrize("who,path", [
    ("bob","/tasks/4"),("carol","/tasks/4"),("dave","/tasks/4"),
    ("frank","/tasks/1"),("grace","/tasks/1"),("heidi","/tasks/1"),
    ("bob","/tasks/5/comments"),("frank","/tasks/1/comments"),
])
def test_tasks_and_comments_are_tenant_scoped(request,who,path):
    assert request.getfixturevalue(who).get(path).status_code == 404

def test_manager_cannot_delete_project(bob):
    assert bob.delete("/projects/1").status_code == 403

def test_member_cannot_delete_project(carol):
    assert carol.delete("/projects/1").status_code == 403

def test_member_cannot_replace_project(carol):
    assert carol.put("/projects/1",json={"name":"hacked"}).status_code == 403

def test_manager_can_replace_project(bob):
    r=bob.put("/projects/1",json={"name":"Updated","description":"ok"})
    assert r.status_code == 200 and r.json()["name"]=="Updated"

def test_member_cannot_change_unassigned_task(carol):
    assert carol.patch("/tasks/2",json={"title":"hacked"}).status_code == 403

def test_member_can_change_assigned_or_created_task(carol):
    assert carol.patch("/tasks/1",json={"title":"updated"}).status_code == 200

def test_guest_cannot_change_task(dave):
    assert dave.patch("/tasks/1",json={"title":"hacked"}).status_code == 403

def test_member_cannot_change_task_protected_fields(carol):
    r=carol.patch("/tasks/1",json={"tenant_id":2,"project_id":4,"created_by":1,"id":99})
    assert r.status_code == 400
    t=carol.get("/tasks/1").json()
    assert (t["tenant_id"],t["project_id"],t["created_by"],t["id"])==(1,1,2,1)

def test_profile_mass_assignment_blocked(carol):
    r=carol.patch("/users/me",json={"role":"owner","tenant_id":2,"is_active":False})
    assert r.status_code==400
    me=carol.get("/users/me").json()
    assert me["role"]=="member" and me["tenant_id"]==1 and me["is_active"]

def test_create_user_owner_only_and_tenant_bound(alice,bob):
    assert bob.post("/users",json={"email":"x@acme.test","password":"x"}).status_code==403
    r=alice.post("/users",json={"email":"x@acme.test","password":"x","tenant_id":2,"role":"owner"})
    assert r.status_code==400
    r=alice.post("/users",json={"email":"x@acme.test","password":"x","tenant_id":2,"role":"member"})
    assert r.status_code==201 and r.json()["tenant_id"]==1 and "password" not in r.json()

def test_member_add_foreign_project_member_rejected(bob):
    assert bob.post("/projects/1/members",json={"user_id":5}).status_code==400

def test_task_assignee_must_be_same_tenant(bob):
    assert bob.post("/projects/1/tasks",json={"title":"x","assignee_id":5}).status_code==400

def test_reports_obey_project_visibility(carol,bob):
    assert carol.get("/reports/project/2").status_code==404
    assert bob.get("/reports/project/2").status_code==200
    assert bob.get("/reports/project/3").status_code==404

def test_admin_stats_owner_only_and_tenant_scoped(bob,alice):
    assert bob.get("/admin/stats").status_code==403
    r=alice.get("/admin/stats")
    assert r.status_code==200 and len(r.json())==1 and r.json()[0]["tenant_id"]==1

def test_all_user_responses_hide_secrets(alice,bob,carol,dave):
    for r in (alice.get("/users"),alice.get("/users/2"),bob.get("/users/1"),carol.get("/users/me"),dave.get("/users/me")):
        assert r.status_code==200
        assert_no_secrets(r.json())

def test_unauthenticated_all_business_routes_rejected(anon):
    paths=["/users/me","/users","/users/1","/projects","/projects/1",
           "/projects/1/tasks","/tasks/1","/tasks/1/comments",
           "/reports/project/1","/admin/stats"]
    for path in paths:
        assert anon.get(path).status_code==401

def test_tenant_isolation_bidirectional(alice,bob,carol,dave,erin,frank,grace,heidi):
    acme=[alice,bob,carol,dave]; globex=[erin,frank,grace,heidi]
    globex_paths=["/projects/1","/projects/2","/projects/1/tasks","/projects/2/tasks",
                  "/tasks/1","/tasks/2","/tasks/3","/tasks/1/comments","/tasks/3/comments",
                  "/users/1","/users/2","/reports/project/1","/reports/project/2"]
    acme_paths=["/projects/3","/projects/4","/projects/3/tasks","/projects/4/tasks",
                "/tasks/4","/tasks/5","/tasks/4/comments","/tasks/5/comments",
                "/users/5","/users/6","/reports/project/3","/reports/project/4"]
    for client in acme:
        for path in globex_paths:
            assert client.get(path).status_code==404, f"Acme read {path}"
    for client in globex:
        for path in acme_paths:
            assert client.get(path).status_code==404, f"Globex read {path}"
