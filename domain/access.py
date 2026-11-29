from domain.model import BUSINESS, require

class AccessControl:
    @staticmethod
    def check(user, roles=BUSINESS):
        require(user is not None, "로그인이 필요합니다.", 401)
        require(user["status"] == "ACTIVE", "현재 계정 상태에서는 이용할 수 없습니다.", 403)
        require(roles is None or user["role"] in roles, "이 기능을 사용할 권한이 없습니다.", 403)
        return user["id"]

    @staticmethod
    def get(collection, ident):
        record = collection.get(ident)
        require(record is not None, "요청한 정보를 찾을 수 없습니다.", 404)
        return record

    @staticmethod
    def parties(project):
        return tuple(filter(None, (project["owner"], project.get("freelancer"))))

    @classmethod
    def participant(cls, user, project):
        ident = cls.check(user)
        require(ident in cls.parties(project), "협업 당사자만 접근할 수 있습니다.", 403)
        return ident

    @classmethod
    def active_parties(cls, state, parties):
        require(all(state["users"][ident]["status"] == "ACTIVE" for ident in parties),
                "당사자의 계정 상태를 확인해 주세요.", 409)
