from domain.access import AccessControl as Access
from domain.model import ACTIVE_WORK, CATEGORIES, HOUR_72, add, budget, now, require, schedule, string, tags, today, uid

class NotificationService:
    def __init__(self, gateway):
        self.gateway = gateway

    def send(self, state, recipient, message, path):
        self.gateway.send(state, recipient, message, path)

class ProjectService:
    def __init__(self, notifications):
        self.notifications = notifications

    def get(self, state, ident):
        return Access.get(state["projects"], ident)

    def record(self, project, action, actor, reason="", **extra):
        stamp = now()
        project["history"].append(dict(action=action, actor=actor, reason=reason, time=stamp,
                                       proposal=project.get("selected"), **extra))
        project["updated"] = stamp

    def transition(self, project, status, actor, reason):
        previous = project["status"]
        if status != previous:
            project["status"] = status
            self.record(project, "상태 변경", actor, reason, previous=previous, status=status)

    def notify(self, state, project, actor, message, people=None):
        for person in set(people if people is not None else Access.parties(project)):
            if person != actor:
                self.notifications.send(state, person, message, f"project/{project['id']}")

    def save(self, state, user, data):
        actor = Access.check(user, ("CLIENT",))
        project = self.get(state, data["id"]) if data.get("id") else None
        if project:
            require(project["owner"] == actor, "공고 작성자만 수정할 수 있습니다.", 403)
            require(project["status"] == "OPEN", "모집 중인 공고만 직접 수정할 수 있습니다.", 409)
        category = tags(data, "categories", CATEGORIES)
        fields = dict(title=string(data, "title", "제목", 100),
                      description=string(data, "description", "작업 내용", 4000),
                      outcome=string(data, "outcome", "기대 결과", 2000),
                      category=category[0], categories=category,
                      skills=tags(data, "skills") if data.get("skills") else category,
                      budget=budget(data), **schedule(data, project.get("registrationDate", today()) if project else today()))
        if project is None:
            project = add(state["projects"], owner=actor, status="OPEN", registrationDate=today(),
                          terms=[], history=[], deliveries=[], progress=[], terminations=[], **fields)
            self.record(project, "프로젝트 등록", actor, status="OPEN")
        else:
            project.update(fields)
            self.record(project, "공고 수정", actor)
        return project["id"]

    @staticmethod
    def close_proposal(proposal, status, reason):
        proposal.update(status=status, closeReason=reason, closedAt=now())

    def end_negotiation(self, state, project, reason, actor=None):
        proposal = state["proposals"][project["selected"]]
        term = self.pending_term(project)
        if term:
            term["status"] = "EXPIRED" if actor is None else "REJECTED"
            self.decision(term, term["status"], actor)
        self.close_proposal(proposal, "CLOSED", reason)
        self.transition(project, "OPEN", actor, reason)
        project.pop("selected", None)
        project.pop("negotiationDue", None)
        self.notify(state, project, actor, f"최초 조율이 종료되었습니다. {reason}", (proposal["client"], proposal["freelancer"]))

    def cancel(self, state, user, data):
        actor = Access.check(user, ("CLIENT",))
        project = self.get(state, data.get("id"))
        require(project["owner"] == actor, "공고 작성자만 취소할 수 있습니다.", 403)
        require(data.get("confirm") is True, "취소에 동의해 주세요.")
        require(project["status"] in ("OPEN", "NEGOTIATING"), "협업 확정 전 프로젝트만 취소할 수 있습니다.", 409)
        self.cancel_open(state, project, actor, "공고 작성자가 프로젝트를 취소했습니다.")
        return project["id"]

    def cancel_open(self, state, project, actor, reason):
        for proposal in state["proposals"].values():
            if proposal["project"] == project["id"] and proposal["status"] in ("PENDING", "NEGOTIATING"):
                self.close_proposal(proposal, "CLOSED", reason)
                self.notify(state, project, actor, reason, (proposal["client"], proposal["freelancer"]))
        term = self.pending_term(project)
        if term:
            term["status"] = "CLOSED"
            self.decision(term, "CLOSED", actor)
        self.transition(project, "CANCELLED", actor, reason)

    @staticmethod
    def pending_term(project):
        terms = project["terms"]
        return terms[-1] if terms and terms[-1]["status"] == "PENDING" else None

    @staticmethod
    def pending_end(project):
        items = project["terminations"]
        return items[-1] if items and items[-1]["status"] == "PENDING" else None

    @staticmethod
    def decision(term, action, actor):
        term["decisions"].append(dict(action=action, actor=actor, time=now()))

    def refresh(self, state):
        stamp = now()
        for proposal in state["proposals"].values():
            if proposal["status"] == "PENDING" and stamp >= proposal["expires"]:
                self.close_proposal(proposal, "EXPIRED", "응답 기한 만료")
        for project in state["projects"].values():
            term = self.pending_term(project)
            if project["status"] == "NEGOTIATING":
                deadline = term["expires"] if term else project["negotiationDue"]
                if stamp >= deadline:
                    self.end_negotiation(state, project, "조율 기한 만료")
            elif term and term["kind"] == "CHANGE" and stamp >= term["expires"]:
                term["status"] = "EXPIRED"
                self.decision(term, "EXPIRED", None)
                self.record(project, "변경안 만료", None, "기존 합의 유지")
            termination = self.pending_end(project)
            if termination and stamp >= termination["expires"]:
                termination.update(status="EXPIRED", closedAt=stamp)
                self.record(project, "중도 종료 요청 만료", None)

    def progress(self, state, user, data):
        project = self.get(state, data.get("id"))
        actor = Access.participant(user, project)
        require(project["status"] in ACTIVE_WORK, "현재 상태에서는 진행 기록을 작성할 수 없습니다.", 409)
        kind = data.get("kind")
        require(kind in ("진행 공유", "질문", "답변", "참고 정보"), "기록 유형을 선택해 주세요.")
        entry = dict(author=actor, time=now(), kind=kind, body=string(data, "body", "진행 기록", 2000))
        project["progress"].append(entry)
        self.record(project, kind, actor)
        self.notify(state, project, actor, f"{project['title']}에 새 진행 기록이 있습니다.")
        return project["id"]

    def terminate(self, state, user, data):
        project = self.get(state, data.get("id"))
        actor = Access.participant(user, project)
        require(project["status"] in ACTIVE_WORK, "현재 상태에서는 중도 종료를 처리할 수 없습니다.", 409)
        pending = self.pending_end(project)
        action = data.get("decision")
        if action == "REQUEST":
            require(not pending, "이미 처리 중인 종료 요청이 있습니다.", 409)
            project["terminations"].append(dict(id=uid(), author=actor, reason=string(data, "reason", "종료 사유", 2000),
                                                time=now(), expires=now()+HOUR_72, status="PENDING"))
            label = "중도 종료 요청"
        else:
            require(pending is not None and data.get("terminationTime") == pending.get("id", pending["time"]),
                    "처리 가능한 종료 요청이 없습니다.", 409)
            require(action in ("ACCEPT", "REJECT", "WITHDRAW"), "종료 결정을 선택해 주세요.")
            require((actor == pending["author"]) == (action == "WITHDRAW"), "이 결정을 할 권한이 없습니다.", 403)
            pending.update(status={"ACCEPT": "ACCEPTED", "REJECT": "REJECTED", "WITHDRAW": "WITHDRAWN"}[action],
                           closedAt=now(), decidedBy=actor)
            label = {"ACCEPT": "중도 종료 동의", "REJECT": "중도 종료 거절", "WITHDRAW": "중도 종료 철회"}[action]
            if action == "ACCEPT":
                term = self.pending_term(project)
                if term:
                    term["status"] = "CLOSED"
                    self.decision(term, "CLOSED", actor)
                self.transition(project, "TERMINATED", actor, pending["reason"])
        self.record(project, label, actor)
        self.notify(state, project, actor, f"{project['title']} · {label}")
        return project["id"]

    def account_impact(self, state, ident):
        projects = state["projects"].values()
        return dict(active=[p for p in projects if ident in Access.parties(p) and p["status"] in (*ACTIVE_WORK, "ON_HOLD")],
                    open=[p for p in projects if ident == p["owner"] and p["status"] in ("OPEN", "NEGOTIATING")],
                    proposals=[p for p in state["proposals"].values() if ident in (p["client"], p["freelancer"])
                               and p["status"] in ("PENDING", "NEGOTIATING")])

    def apply_account_impact(self, state, ident, actor, reason, hold=False):
        impact = self.account_impact(state, ident)
        for project in impact["open"]:
            self.cancel_open(state, project, actor, reason)
        for proposal in impact["proposals"]:
            project = state["projects"][proposal["project"]]
            if proposal["status"] == "NEGOTIATING":
                self.end_negotiation(state, project, reason, actor)
            elif proposal["status"] == "PENDING":
                self.close_proposal(proposal, "CLOSED", reason)
                self.notify(state, project, ident, reason, (proposal["client"], proposal["freelancer"]))
        if hold:
            for project in impact["active"]:
                if project["status"] != "ON_HOLD":
                    project["priorStatus"] = project["status"]
                    self.transition(project, "ON_HOLD", actor, reason)
                self.notify(state, project, ident, reason)

    def lift_holds(self, state, ident, actor, reason):
        for project in state["projects"].values():
            parties = Access.parties(project)
            if project["status"] == "ON_HOLD" and ident in parties:
                if all(state["users"][person]["status"] == "ACTIVE" for person in parties):
                    self.transition(project, project.pop("priorStatus"), actor, reason)
                    self.notify(state, project, actor, "프로젝트 보류가 해제되었습니다.")
