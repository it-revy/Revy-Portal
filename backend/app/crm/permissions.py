from typing import Any, Set
from fastapi import Depends, HTTPException, status
from app.core.dependencies import CurrentUser, get_current_user, require_permission
from app.core.exceptions import PermissionDeniedError


def _extract_normalized_roles(user: Any) -> Set[str]:
    if not user:
        return set()
    roles = getattr(user, "roles", []) or []
    normalized = {str(r).upper().replace(" ", "_") for r in roles}
    active_role = str(getattr(user, "active_role", "") or "").upper().replace(" ", "_")
    if active_role:
        normalized.add(active_role)
    module_roles = getattr(user, "module_roles", {}) or {}
    crm_mod_roles = module_roles.get("CRM", [])
    if isinstance(crm_mod_roles, list):
        for r in crm_mod_roles:
            normalized.add(str(r).upper().replace(" ", "_"))
    elif isinstance(crm_mod_roles, str) and crm_mod_roles.strip():
        normalized.add(crm_mod_roles.upper().replace(" ", "_"))
    return normalized


def is_crm_admin_only(user: Any) -> bool:
    """
    Strictly checks explicit CRM_ADMIN module role membership (no Global Admin * bypass).
    Required by P3-DEC-07 (CRM audit logs) and orphaned-PI reconciliation.
    """
    if not user:
        return False
    module_roles = getattr(user, "module_roles", {}) or {}
    crm_role = module_roles.get("CRM")
    if isinstance(crm_role, list):
        if any(str(r).upper().replace(" ", "_") == "CRM_ADMIN" for r in crm_role):
            return True
    elif isinstance(crm_role, str) and crm_role.upper().replace(" ", "_") == "CRM_ADMIN":
        return True

    raw_roles = getattr(user, "roles", []) or []
    return any(str(r).upper().replace(" ", "_") == "CRM_ADMIN" for r in raw_roles)


def is_crm_admin_or_manager(user: Any) -> bool:
    """
    Returns True if user is CRM Admin, CRM Sales Manager, or Global Admin.
    """
    if not user:
        return False
    if getattr(user, "is_global_admin", False) or getattr(user, "is_admin", False) or getattr(user, "is_superuser", False):
        return True
    normalized_roles = _extract_normalized_roles(user)
    allowed_roles = {
        "CRM_ADMIN",
        "CRM_SALES_MANAGER",
        "CRM_MANAGER",
        "IT_ADMIN",
        "DIRECTOR",
        "CEO",
        "SUPER_ADMIN",
        "ADMIN",
    }
    return bool(normalized_roles.intersection(allowed_roles))


def is_crm_commercial_writer(user: Any) -> bool:
    """
    P3-DEC-06: Sales roles (CRM_SALES_MANAGER, CRM_SALES_EXECUTIVE, CRM_SALES_COORDINATOR),
    CRM_ADMIN, and Global Admins (IT_ADMIN, DIRECTOR) may create/edit Draft quotations
    and activate/deactivate quotations. CRM_FINANCE_MANAGER is strictly read-only.
    """
    if not user:
        return False
    if getattr(user, "is_global_admin", False) or getattr(user, "is_admin", False) or getattr(user, "is_superuser", False):
        return True
    normalized_roles = _extract_normalized_roles(user)
    if "CRM_FINANCE_MANAGER" in normalized_roles and not normalized_roles.intersection({
        "CRM_ADMIN", "CRM_SALES_MANAGER", "CRM_SALES_EXECUTIVE", "CRM_SALES_COORDINATOR", "IT_ADMIN", "DIRECTOR"
    }):
        return False
    allowed = {
        "CRM_ADMIN",
        "CRM_SALES_MANAGER",
        "CRM_MANAGER",
        "CRM_SALES_EXECUTIVE",
        "CRM_SALES_COORDINATOR",
        "IT_ADMIN",
        "DIRECTOR",
    }
    if normalized_roles.intersection(allowed):
        return True
    all_perms = set(getattr(user, "permissions", []) or []).union(set(getattr(user, "all_permissions", []) or []))
    return "crm.quotation.write" in all_perms or "crm.quotation.activate" in all_perms or "*" in all_perms


def is_crm_user(user: Any) -> bool:
    """
    Returns True if user has CRM read access (any CRM role or global admin).
    """
    if not user:
        return False
    if is_crm_admin_or_manager(user):
        return True

    normalized_roles = _extract_normalized_roles(user)
    module_roles = getattr(user, "module_roles", {}) or {}
    if module_roles.get("CRM"):
        return True
    if "CRM" in (getattr(user, "modules", []) or []):
        return True

    all_perms = set(getattr(user, "permissions", []) or []).union(set(getattr(user, "all_permissions", []) or []))
    if any(p.startswith("crm.") for p in all_perms) or "*" in all_perms:
        return True

    crm_roles = {
        "CRM_SALES_EXECUTIVE",
        "CRM_EXECUTIVE",
        "CRM_SALES_COORDINATOR",
        "CRM_FINANCE_MANAGER",
        "CRM_REP",
        "SALES_REP",
        "CRM_USER",
    }
    return bool(normalized_roles.intersection(crm_roles)) or any(r.startswith("CRM_") for r in normalized_roles)


def require_crm_read(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not is_crm_user(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. CRM user authorization required.",
        )
    return current_user


def require_crm_write(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not is_crm_admin_or_manager(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Only CRM Admin and CRM Manager are authorized for this operation.",
        )
    return current_user


def require_crm_quotation_view(current_user: CurrentUser = Depends(require_permission("crm.quotation.view"))) -> CurrentUser:
    return current_user


def require_crm_quotation_write(current_user: CurrentUser = Depends(require_permission("crm.quotation.write"))) -> CurrentUser:
    return current_user


def require_crm_quotation_activate(current_user: CurrentUser = Depends(require_permission("crm.quotation.activate"))) -> CurrentUser:
    return current_user


def require_crm_pi_view(current_user: CurrentUser = Depends(require_permission("crm.pi.view"))) -> CurrentUser:
    return current_user


def require_crm_admin_only(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Strictly requires explicit CRM_ADMIN role (no Global Admin * bypass without CRM_ADMIN)."""
    if not is_crm_admin_only(current_user):
        raise PermissionDeniedError("Access denied. Strictly CRM_ADMIN role required.")
    return current_user


def require_crm_audit_viewer(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """
    P3-DEC-07: Only CRM_ADMIN may view CRM audit history.
    Separate from Breakfast audit permissions and does not allow Global Admin * bypass
    unless the user explicitly holds CRM_ADMIN.
    """
    if not is_crm_admin_only(current_user):
        raise PermissionDeniedError("Access denied. Only CRM_ADMIN may access CRM audit history.")
    return current_user
