import functools, os, secrets
from flask import Flask, g, jsonify, request
app=Flask(__name__)
ROLES=("owner","manager","member","guest"); STATUSES=("todo","in_progress","done")
TENANTS={}; USERS={}; PROJECTS={}; TASKS={}; COMMENTS={}; TOKENS={}; _ids={}
def next_id(k): _ids[k]=_ids.get(k,0)+1; return _ids[k]
def seed():
 for d in (TENANTS,USERS,PROJECTS,TASKS,COMMENTS,TOKENS,_ids): d.clear()
 TENANTS.update({1:{"id":1,"name":"Acme"},2:{"id":2,"name":"Globex"}})
 def au(t,e,n,r,b):
  i=next_id("user"); USERS[i]={"id":i,"tenant_id":t,"email":e,"name":n,"role":r,"bio":b,"is_active":True,"password":"password123","api_key":"sk-"+e.split("@")[0]+"-"+str(i*7919)}
 for x in [(1,"alice@acme.test","Alice","owner","Основательница Acme"),(1,"bob@acme.test","Bob","manager","Руководитель проектов"),(1,"carol@acme.test","Carol","member","Дизайнер"),(1,"dave@acme.test","Dave","guest","Внешний консультант"),(2,"erin@globex.test","Erin","owner","Основательница Globex"),(2,"frank@globex.test","Frank","manager","Менеджер"),(2,"grace@globex.test","Grace","member","Разработчица"),(2,"heidi@globex.test","Heidi","guest","Аудитор")]: au(*x)
 def ap(t,n,d,o,m):
  i=next_id("project"); PROJECTS[i]={"id":i,"tenant_id":t,"name":n,"description":d,"owner_id":o,"member_ids":list(m)}
 ap(1,"Website redesign","Новый сайт компании",2,[3,4]); ap(1,"Internal audit","Закрытый внутренний аудит",1,[]); ap(2,"Mobile app","Мобильное приложение Globex",6,[7,8]); ap(2,"Secret merger","Конфиденциальная сделка",5,[])
 def at(t,p,n,d,a,c):
  i=next_id("task"); TASKS[i]={"id":i,"tenant_id":t,"project_id":p,"title":n,"description":d,"status":"todo","assignee_id":a,"created_by":c}
 at(1,1,"Design homepage","Макет главной страницы",3,2); at(1,1,"Write copy","Тексты для сайта",None,2); at(1,2,"Review expenses","Проверить расходы за квартал",2,1); at(2,3,"Build login screen","Экран входа",7,6); at(2,4,"Prepare term sheet","Условия сделки",6,5)
 def ac(t,task,author,txt):
  i=next_id("comment"); COMMENTS[i]={"id":i,"tenant_id":t,"task_id":task,"author_id":author,"text":txt}
 ac(1,1,3,"Черновик готов"); ac(1,3,2,"Нужны чеки"); ac(2,5,5,"Строго конфиденциально")
seed()
def error(s,m): return jsonify({"error":m}),s
def user_out(u): return {k:u[k] for k in ("id","tenant_id","name","email","role","bio","is_active")}
class TenantRepo:
 def __init__(self,tid): self.tid=tid
 def users(self): return [u for u in USERS.values() if u["tenant_id"]==self.tid]
 def user(self,i):
  x=USERS.get(i); return x if x and x["tenant_id"]==self.tid else None
 def projects(self): return [p for p in PROJECTS.values() if p["tenant_id"]==self.tid]
 def project(self,i):
  x=PROJECTS.get(i); return x if x and x["tenant_id"]==self.tid else None
 def task(self,i):
  x=TASKS.get(i); return x if x and x["tenant_id"]==self.tid else None
 def tasks(self): return [t for t in TASKS.values() if t["tenant_id"]==self.tid]
 def comments(self): return [c for c in COMMENTS.values() if c["tenant_id"]==self.tid]
 def add_user(self, value):
  if value["tenant_id"] != self.tid: raise ValueError("tenant mismatch")
  USERS[value["id"]]=value
 def add_project(self, value):
  if value["tenant_id"] != self.tid: raise ValueError("tenant mismatch")
  PROJECTS[value["id"]]=value
 def add_task(self, value):
  if value["tenant_id"] != self.tid: raise ValueError("tenant mismatch")
  TASKS[value["id"]]=value
 def add_comment(self, value):
  if value["tenant_id"] != self.tid: raise ValueError("tenant mismatch")
  COMMENTS[value["id"]]=value
 def delete_project_tree(self, project_id):
  p=self.project(project_id)
  if p is None: return False
  for t in list(self.tasks()):
   if t["project_id"]==project_id:
    for c in list(self.comments()):
     if c["task_id"]==t["id"]: COMMENTS.pop(c["id"],None)
    TASKS.pop(t["id"],None)
  PROJECTS.pop(project_id,None)
  return True
def repo(): return TenantRepo(g.user["tenant_id"])
def visible(p,u=None):
 u=u or g.user
 return bool(p and (u["role"] in ("owner","manager") or u["id"] in p["member_ids"]))
def visible_task(t):
 p=repo().project(t["project_id"]) if t else None
 return p if visible(p) else None
def policy(*roles, public=False):
 def deco(fn): fn._policy={"roles":roles,"public":public}; return fn
 return deco
def secured(fn):
 @functools.wraps(fn)
 def wrap(*a,**kw):
  pol=getattr(fn,"_policy",None)
  if pol is None: return error(500,"route policy missing")
  if pol["public"]: return fn(*a,**kw)
  h=request.headers.get("Authorization","")
  uid=TOKENS.get(h[7:]) if h.startswith("Bearer ") else None
  u=USERS.get(uid)
  if not u or not u["is_active"]: return error(401,"authentication required")
  g.user=u
  if pol["roles"] and u["role"] not in pol["roles"]: return error(403,"forbidden")
  return fn(*a,**kw)
 wrap._policy=getattr(fn,"_policy",None)
 return wrap
def endpoint(*roles,public=False):
 return lambda fn: secured(policy(*roles,public=public)(fn))
def json_body(allowed):
 d=request.get_json(silent=True)
 if not isinstance(d,dict): return None
 if set(d)-set(allowed): return False
 return d
@app.errorhandler(404)
def nf(_): return error(404,"not found")
@app.get("/healthz")
def healthz(): return jsonify(status="ok")
@app.post("/_reset")
def reset():
 if os.environ.get("LAB_RESET")=="0": return error(404,"not found")
 seed(); return jsonify(status="reset")
@app.post("/login")
@endpoint(public=True)
def login():
 d=json_body({"email","password"})
 if not isinstance(d,dict): return error(400,"invalid body")
 for u in USERS.values():
  if u["email"]==d.get("email") and u["password"]==d.get("password"):
   t=secrets.token_hex(16); TOKENS[t]=u["id"]; return jsonify(token=t,user=user_out(u))
 return error(401,"invalid credentials")
@app.get("/users/me")
@endpoint()
def get_me(): return jsonify(user_out(g.user))
@app.patch("/users/me")
@endpoint()
def update_me():
 d=json_body({"name","bio"})
 if d is None: return error(400,"json object expected")
 if d is False: return error(400,"unknown fields")
 g.user.update(d); return jsonify(user_out(g.user))
@app.get("/users")
@endpoint("owner","manager")
def list_users(): return jsonify([user_out(u) for u in sorted(repo().users(),key=lambda x:x["id"])])
@app.get("/users/<int:user_id>")
@endpoint()
def get_user(user_id):
 u=repo().user(user_id)
 if not u or (g.user["role"] not in ("owner","manager") and user_id!=g.user["id"]): return error(404,"not found")
 return jsonify(user_out(u))
@app.post("/users")
@endpoint("owner")
def create_user():
 d=json_body({"email","password","name","role","tenant_id"})
 if not isinstance(d,dict) or not d.get("email") or not d.get("password"): return error(400,"email and password required")
 role=d.get("role","member")
 if role not in ("manager","member","guest"): return error(400,"invalid role")
 i=next_id("user"); u={"id":i,"tenant_id":g.user["tenant_id"],"email":d["email"],"name":d.get("name") or d["email"],"role":role,"bio":"","is_active":True,"password":d["password"],"api_key":"sk-"+secrets.token_hex(8)}
 repo().add_user(u); return jsonify(user_out(u)),201
@app.get("/projects")
@endpoint()
def list_projects(): return jsonify([p for p in sorted(repo().projects(),key=lambda x:x["id"]) if visible(p)])
@app.post("/projects")
@endpoint("owner","manager")
def create_project():
 d=json_body({"name","description","tenant_id"})
 if not isinstance(d,dict) or not d.get("name"): return error(400,"name required")
 i=next_id("project"); p={"id":i,"tenant_id":g.user["tenant_id"],"name":d["name"],"description":d.get("description",""),"owner_id":g.user["id"],"member_ids":[]}
 repo().add_project(p); return jsonify(p),201
@app.get("/projects/<int:project_id>")
@endpoint()
def get_project(project_id):
 p=repo().project(project_id)
 return (jsonify(p) if p and visible(p) else error(404,"not found"))
@app.patch("/projects/<int:project_id>")
@endpoint("owner","manager")
def update_project(project_id):
 p=repo().project(project_id)
 if not p or not visible(p): return error(404,"not found")
 d=json_body({"name","description"})
 if d is None: return error(400,"json object expected")
 if d is False: return error(400,"unknown fields")
 p.update(d); return jsonify(p)
@app.put("/projects/<int:project_id>")
@endpoint("owner","manager")
def replace_project(project_id):
 p=repo().project(project_id)
 if not p or not visible(p): return error(404,"not found")
 d=json_body({"name","description"})
 if not isinstance(d,dict) or not d.get("name"): return error(400,"name required")
 p.update(name=d["name"],description=d.get("description","")); return jsonify(p)
@app.delete("/projects/<int:project_id>")
@endpoint("owner")
def delete_project(project_id):
 p=repo().project(project_id)
 if not p: return error(404,"not found")
 for tid in [t["id"] for t in TASKS.values() if t["project_id"]==project_id and t["tenant_id"]==g.user["tenant_id"]]:
  for cid in [c["id"] for c in COMMENTS.values() if c["task_id"]==tid and c["tenant_id"]==g.user["tenant_id"]]: del COMMENTS[cid]
  del TASKS[tid]
 del PROJECTS[project_id]; return "",204
@app.post("/projects/<int:project_id>/members")
@endpoint("owner","manager")
def add_project_member(project_id):
 p=repo().project(project_id)
 if not p or not visible(p): return error(404,"not found")
 d=json_body({"user_id"})
 if not isinstance(d,dict) or not isinstance(d.get("user_id"),int): return error(400,"valid user_id required")
 if not repo().user(d["user_id"]): return error(400,"valid user_id required")
 if d["user_id"] not in p["member_ids"]: p["member_ids"].append(d["user_id"])
 return jsonify(p)
@app.get("/projects/<int:project_id>/tasks")
@endpoint()
def list_tasks(project_id):
 p=repo().project(project_id)
 if not p or not visible(p): return error(404,"not found")
 return jsonify(sorted([t for t in repo().tasks() if t["project_id"]==project_id],key=lambda x:x["id"]))
@app.post("/projects/<int:project_id>/tasks")
@endpoint("owner","manager","member")
def create_task(project_id):
 p=repo().project(project_id)
 if not p or not visible(p): return error(404,"not found")
 d=json_body({"title","description","assignee_id"})
 if not isinstance(d,dict) or not d.get("title"): return error(400,"title required")
 aid=d.get("assignee_id")
 if aid is not None and not repo().user(aid): return error(400,"invalid assignee")
 i=next_id("task"); t={"id":i,"tenant_id":g.user["tenant_id"],"project_id":project_id,"title":d["title"],"description":d.get("description",""),"status":"todo","assignee_id":aid,"created_by":g.user["id"]}
 repo().add_task(t); return jsonify(t),201
@app.get("/tasks/<int:task_id>")
@endpoint()
def get_task(task_id):
 t=repo().task(task_id)
 if not t or not visible_task(t): return error(404,"not found")
 return jsonify(t)
@app.patch("/tasks/<int:task_id>")
@endpoint()
def update_task(task_id):
 t=repo().task(task_id)
 if not t or not visible_task(t): return error(404,"not found")
 if g.user["role"]=="guest": return error(403,"forbidden")
 if g.user["role"]=="member" and g.user["id"] not in (t["assignee_id"],t["created_by"]): return error(403,"forbidden")
 d=json_body({"title","description","status","assignee_id"})
 if d is None: return error(400,"json object expected")
 if d is False: return error(400,"unknown fields")
 if "status" in d and d["status"] not in STATUSES: return error(400,"invalid status")
 if d.get("assignee_id") is not None and not repo().user(d["assignee_id"]): return error(400,"invalid assignee")
 t.update(d); return jsonify(t)
@app.get("/tasks/<int:task_id>/comments")
@endpoint()
def list_comments(task_id):
 t=repo().task(task_id)
 if not t or not visible_task(t): return error(404,"not found")
 return jsonify(sorted([c for c in repo().comments() if c["task_id"]==task_id],key=lambda x:x["id"]))
@app.post("/tasks/<int:task_id>/comments")
@endpoint("owner","manager","member")
def create_comment(task_id):
 t=repo().task(task_id)
 if not t or not visible_task(t): return error(404,"not found")
 d=json_body({"text"})
 if not isinstance(d,dict) or not d.get("text"): return error(400,"text required")
 i=next_id("comment"); c={"id":i,"tenant_id":g.user["tenant_id"],"task_id":task_id,"author_id":g.user["id"],"text":d["text"]}
 repo().add_comment(c); return jsonify(c),201
def build_project_report(project_id):
 p=repo().project(project_id)
 if not p or not visible(p): return None
 ts=[t for t in repo().tasks() if t["project_id"]==project_id]; counts={s:0 for s in STATUSES}; names=set()
 for t in ts:
  counts[t["status"]]=counts.get(t["status"],0)+1
  if t["assignee_id"] and repo().user(t["assignee_id"]): names.add(repo().user(t["assignee_id"])["name"])
 return {"project":p["name"],"description":p["description"],"tenant_id":p["tenant_id"],"task_count":len(ts),"by_status":counts,"assignees":sorted(names)}
@app.get("/reports/project/<int:project_id>")
@endpoint()
def project_report(project_id):
 r=build_project_report(project_id)
 return jsonify(r) if r else error(404,"not found")
@app.get("/admin/stats")
@endpoint("owner")
def admin_stats():
 tid=g.user["tenant_id"]; return jsonify([{"tenant_id":tid,"name":TENANTS[tid]["name"],"users":len(repo().users()),"projects":len(repo().projects()),"tasks":len(repo().tasks())}])
def check_all_routes_have_policy(application):
 missing=[]
 for rule in application.url_map.iter_rules():
  if rule.endpoint in ("static","healthz","reset"): continue
  fn=application.view_functions[rule.endpoint]
  if not hasattr(fn,"_policy"): missing.append(f"{sorted(rule.methods)} {rule.rule}")
 if missing: raise RuntimeError("маршруты без политики доступа: "+", ".join(missing))
check_all_routes_have_policy(app)
if __name__=="__main__": app.run(host="127.0.0.1",port=int(os.environ.get("PORT","8000")),debug=False)
