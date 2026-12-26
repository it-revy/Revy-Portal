from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime
from fastapi import Request
from sqlalchemy.orm import Session
from app.audit.repository import AuditRepository
from app.audit.model import AuditLog

_ACTION_ENTITY_HINTS = {
    "CRM_ACCOUNT_": "ACCOUNT",
    "CRM_CONTACT_": "CONTACT",
    "CRM_LEAD_": "LEAD",
    "CRM_CUSTOMER_RESPONSE_": "LEAD",
    "CRM_NURTURING_": "LEAD",
    "CRM_COMMUNICATION_": "COMMUNICATION",
    "CRM_OPPORTUNITY_": "OPPORTUNITY",
    "CRM_MILESTONE_": "MILESTONE",
    "CRM_QUOTATION_ITEM_": "QUOTATION_ITEM",
    "CRM_QUOTATION_PACKAGE_": "QUOTATION_ITEM",
    "CRM_QUOTATION_ADDON_": "QUOTATION_ITEM",
    "CRM_QUOTATION_CUSTOM_ITEM_": "QUOTATION_ITEM",
    "CRM_QUOTATION_": "QUOTATION",
    "CRM_PROFORMA_INVOICE_": "PROFORMA_INVOICE",
    "CRM_PI_": "PROFORMA_INVOICE",
    "CRM_ORPHANED_PI_": "PROFORMA_INVOICE",
    "CRM_FINANCIAL_": "QUOTATION",
    "CRM_COMPANY_": "COMPANY_SETTINGS",
    "CRM_USER_": "CRM_USER",
    "CRM_CATALOGUE_CATEGORY_": "SERVICE_CATEGORY",
    "CRM_CATALOGUE_BILLING_UNIT_": "BILLING_UNIT",
    "CRM_CATALOGUE_REPORTING_UNIT_": "REPORTING_UNIT",
    "CRM_CATALOGUE_SAMPLE_TYPE_": "SAMPLE_TYPE",
    "CRM_CATALOGUE_TESTING_METHOD_": "TESTING_METHOD",
    "CRM_CATALOGUE_CURRENCY_": "CURRENCY",
    "CRM_CATALOGUE_TAX_CONFIG_": "TAX_CONFIGURATION",
    "CRM_CATALOGUE_SERVICE_": "SERVICE",
    "CRM_CATALOGUE_PACKAGE_VERSION_": "PACKAGE_VERSION",
    "CRM_CATALOGUE_PACKAGE_": "PACKAGE",
}


def _infer_crm_entity_type(action: str, target: Dict[str, Any]) -> Optional[str]:
    explicit = target.get("entityType") or target.get("entity_type") or target.get("entity")
    if explicit:
        raw = str(explicit).strip()
        pascal_map = {
            "ServiceCategory": "SERVICE_CATEGORY",
            "BillingUnit": "BILLING_UNIT",
            "ReportingUnit": "REPORTING_UNIT",
            "SampleType": "SAMPLE_TYPE",
            "TestingMethod": "TESTING_METHOD",
            "Currency": "CURRENCY",
            "TaxConfiguration": "TAX_CONFIGURATION",
            "Service": "SERVICE",
            "Package": "PACKAGE",
            "PackageVersion": "PACKAGE_VERSION",
            "OpportunityQuotation": "QUOTATION",
            "OpportunityQuotationItem": "QUOTATION_ITEM",
        }
        return pascal_map.get(raw, raw.upper())
    for prefix, etype in _ACTION_ENTITY_HINTS.items():
        if action.startswith(prefix):
            return etype
    return None


class AuditService:
    def __init__(self, db: Session):
        self.repo = AuditRepository(db)

    def log(
        self,
        action: str,
        request: Optional[Request] = None,
        target_info: Optional[Dict[str, Any]] = None,
        before_state: Optional[Dict[str, Any]] = None,
        after_state: Optional[Dict[str, Any]] = None,
        performed_by_employee_id: Optional[str] = None,
        performed_by_name: Optional[str] = None,
        role_used: Optional[str] = None,
        application: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        version_reference: Optional[str] = None,
        reason: Optional[str] = None,
        commit: bool = True,
    ) -> AuditLog:
        ip_address = None
        if request:
            ip_address = request.client.host if request.client else None
            user = getattr(request.state, "current_user", None)
            if user:
                actor_user_id = str(user.id) if getattr(user, "id", None) else actor_user_id
                performed_by_employee_id = performed_by_employee_id or user.employee_id
                performed_by_name = performed_by_name or user.name
                role_used = role_used or user.active_role

        target = target_info or {}
        resolved_app = application or ("CRM" if action.startswith("CRM_") else "BREAKFAST")
        resolved_record_id = (
            target.get("recordId")
            or target.get("target_record_id")
            or target.get("entity_id")
            or target.get("quotation_id")
            or target.get("proforma_invoice_id")
            or target.get("opportunity_id")
            or target.get("leadId")
            or target.get("milestone_id")
            or target.get("settings_id")
            or target.get("userId")
            or target.get("orderId")
            or target.get("requestId")
        )
        resolved_entity_type = entity_type or (_infer_crm_entity_type(action, target) if resolved_app == "CRM" else None)
        resolved_version_ref = version_reference or target.get("versionReference") or target.get("version_reference")
        resolved_reason = reason or target.get("reason")

        return self.repo.create(
            action=action,
            application=resolved_app,
            actor_user_id=actor_user_id,
            performed_by_employee_id=performed_by_employee_id,
            performed_by_name=performed_by_name,
            role_used=role_used,
            entity_type=resolved_entity_type,
            target_record_id=str(resolved_record_id) if resolved_record_id is not None else None,
            target_employee_id=target.get("targetEmployeeId") or target.get("target_employee_id"),
            target_employee_name=target.get("targetEmployeeName") or target.get("target_employee_name"),
            version_reference=resolved_version_ref,
            reason=resolved_reason,
            details=target.get("details"),
            before_state=before_state,
            after_state=after_state,
            ip_address=ip_address,
            commit=commit,
        )

    def get_logs(
        self,
        action: Optional[str] = None,
        employee_id: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        application: Optional[str] = None,
        entity_type: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        offset: int = 0,
        exclude_application: Optional[str] = None,
    ) -> List[AuditLog]:
        return self.repo.get_logs(
            action=action,
            employee_id=employee_id,
            search=search,
            limit=limit,
            application=application,
            entity_type=entity_type,
            actor_user_id=actor_user_id,
            date_from=date_from,
            date_to=date_to,
            offset=offset,
            exclude_application=exclude_application,
        )

    def get_crm_logs(
        self,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        actor_user_id: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[List[AuditLog], int]:
        return self.repo.get_logs_paginated(
            application="CRM",
            action=action,
            entity_type=entity_type,
            actor_user_id=actor_user_id,
            search=search,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
