"""Інтеграційні тести REST API."""


def test_login_fails_with_wrong_password(client):
    assert client.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code == 401


def test_requires_auth(client):
    assert client.get("/api/students").status_code == 401


def test_roles_are_enforced(client, teacher, student):
    assert client.post("/api/faculties", json={"name": "Х", "code": "Х"}, headers=teacher).status_code == 403
    assert client.get("/api/students", headers=student).status_code == 403
    assert client.get("/api/admin/dashboard", headers=teacher).status_code == 403


def test_student_sees_only_own_transcript(client, student):
    me = client.get("/api/me/transcript", headers=student).json()
    other_id = me["student"]["id"] + 1
    assert client.get(f"/api/students/{other_id}/transcript", headers=student).status_code == 403


def test_full_grade_flow(client, admin):
    group = client.post("/api/groups", json={"name": "ТЕСТ-11", "course": 1, "specialty_id": 1}, headers=admin).json()
    st = client.post("/api/students", json={"last_name": "Тестовий", "first_name": "Студент", "record_book": "T0001",
                                            "group_id": group["id"], "username": "t0001", "password": "pass1"},
                     headers=admin).json()
    subj = client.post("/api/subjects", json={"name": "Тестування ПЗ", "credits": 4, "hours": 120,
                                              "assessment_type": "exam"}, headers=admin).json()
    a = client.post("/api/assignments", json={"subject_id": subj["id"], "teacher_id": 1, "group_id": group["id"],
                                             "semester": 1, "pairs_per_week": 2}, headers=admin).json()

    # 1-а спроба — незадовільно → борг, статус «боржник»
    g1 = client.post("/api/grades", json={"student_id": st["id"], "assignment_id": a["id"], "score": 45}, headers=admin)
    assert g1.status_code == 201 and g1.json()["passed"] is False
    s = client.get(f"/api/students/{st['id']}", headers=admin).json()
    assert s["status"] == "debtor" and s["open_debts"] == 1 and s["gpa"] == 45

    # перескладання — борг закривається, статус «навчається»
    g2 = client.post("/api/grades", json={"student_id": st["id"], "assignment_id": a["id"], "score": 88}, headers=admin)
    assert g2.json()["attempt"] == 2 and g2.json()["ects"] == "B"
    s = client.get(f"/api/students/{st['id']}", headers=admin).json()
    assert s["status"] == "active" and s["open_debts"] == 0 and s["gpa"] == 88

    # повторна оцінка за складену дисципліну заборонена
    assert client.post("/api/grades", json={"student_id": st["id"], "assignment_id": a["id"], "score": 99},
                       headers=admin).status_code == 409

    # студент бачить сповіщення
    login = client.post("/api/auth/login", json={"username": "t0001", "password": "pass1"}).json()
    notes = client.get("/api/me/notifications", headers={"Authorization": "Bearer " + login["access_token"]}).json()
    assert any("закрито" in n["message"] for n in notes)

    # автогенерація розкладу
    sched = client.post("/api/schedule/generate", json={"group_id": group["id"], "semester": 1}, headers=admin)
    assert sched.status_code == 200 and len(sched.json()) == 2


def test_teacher_cannot_grade_foreign_subject(client, teacher):
    mine = {a["id"] for a in client.get("/api/me/assignments", headers=teacher).json()}
    foreign = next(i for i in range(1, 100) if i not in mine)
    r = client.post("/api/grades", json={"student_id": 1, "assignment_id": foreign, "score": 80}, headers=teacher)
    assert r.status_code == 403


def test_reports_and_export(client, admin):
    for r in client.get("/api/reports", headers=admin).json():
        assert client.get(f"/api/reports/{r['code']}", headers=admin).status_code == 200
    resp = client.get("/api/reports/teacher-statistics/export?format=csv", headers=admin)
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/csv")


def test_settings_switch_gpa_strategy(client, admin):
    r = client.put("/api/admin/settings", json={"values": {"gpa_strategy": "weighted"}}, headers=admin)
    assert r.json()["values"]["gpa_strategy"] == "weighted"
    assert client.put("/api/admin/settings", json={"values": {"max_attempts": "0"}}, headers=admin).status_code == 422
    client.put("/api/admin/settings", json={"values": {"gpa_strategy": "arithmetic"}}, headers=admin)
