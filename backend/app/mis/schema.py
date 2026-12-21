from typing import List, Optional, Literal
from pydantic import BaseModel, Field


ActivityStatusLiteral = Literal["Pending", "In Progress", "Complete"]
ReopenScopeLiteral = Literal["ACTIVITY", "STATUS_REMARKS"]
MisDepartmentCodeLiteral = Literal["LAB", "IT", "ADMIN"]


class MisActivityInput(BaseModel):
    id: Optional[str] = None
    sortOrder: Optional[int] = None
    plannedActivity: str = Field(..., min_length=1, max_length=2000)
    activityStatus: ActivityStatusLiteral = "Pending"
    remarks: Optional[str] = None


class MisRecordCreateRequest(BaseModel):
    misDate: Optional[str] = None  # YYYY-MM-DD, defaults to today IST
    activities: List[MisActivityInput] = Field(..., min_length=1)
    submit: bool = False


class MisRecordUpdateRequest(BaseModel):
    activities: List[MisActivityInput] = Field(..., min_length=1)


class MisStatusRemarksItemInput(BaseModel):
    activityId: str
    activityStatus: ActivityStatusLiteral
    remarks: Optional[str] = None


class MisStatusRemarksUpdateRequest(BaseModel):
    items: List[MisStatusRemarksItemInput] = Field(..., min_length=1)
    submit: bool = True


class MisReopenRequest(BaseModel):
    reopenScope: ReopenScopeLiteral
    reason: Optional[str] = Field(None, max_length=1000)


class MisUnlockMissedDateRequest(BaseModel):
    userId: str
    misDate: str  # YYYY-MM-DD
    reopenScope: ReopenScopeLiteral = "ACTIVITY"
    reason: Optional[str] = Field(None, max_length=1000)


class MisUserAssignmentRequest(BaseModel):
    userId: str
    departmentCode: Literal["LAB", "IT", "ADMIN", "Lab", "IT", "Admin"]
    roleCode: Literal["MIS_EMPLOYEE", "MIS_DEPT_ADMIN", "MIS_MANAGER", "MIS_ADMIN"] = "MIS_EMPLOYEE"


class MisAbsenceCreateRequest(BaseModel):
    userId: str
    absenceDate: str  # YYYY-MM-DD
    reason: str = Field(..., min_length=1, max_length=1000)
    preApproved: bool = False
