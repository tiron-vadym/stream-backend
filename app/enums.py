from enum import Enum


class UserRole(str, Enum):
    chief = "chief"
    member = "member"


class ExpeditionStatus(str, Enum):
    draft = "draft"
    ready = "ready"
    active = "active"
    finished = "finished"


class MemberState(str, Enum):
    invited = "invited"
    confirmed = "confirmed"
