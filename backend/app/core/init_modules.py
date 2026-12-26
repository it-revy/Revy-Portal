import logging
import threading
from app.core.database import SessionLocal, engine, Base
import app.models  # Ensures all models and tables are registered
from app.users.model import User
from app.employees.model import Employee
from app.roles.model import Role, Permission
from app.modules.model import Module, ModuleRole, UserModuleMembership

logger = logging.getLogger("revy.modules")
_INIT_MODULES_LOCK = threading.Lock()

def ensure_modules_and_memberships():
    """
    Centralized Module & Module-Role Initialization:
    1. Creates module tables and module_role_permissions table.
    2. Seeds the 9 authoritative modules (MIS, BMS, CRM, LMS, IMS, LEAVE, USERS, DWR, REPORTS).
    3. Seeds module-scoped roles with the standard naming convention (Module Prefix + Role Name).
    4. Maps module permissions directly to module roles.
    5. Migrates existing users and legacy global BMS roles into module-specific roles.
    Performs ONLY idempotent DML (never Base.metadata.create_all() at runtime).
    Optimized with batch fetching for lightning-fast execution.
    """
    with _INIT_MODULES_LOCK:
        _ensure_modules_and_memberships_locked()


def _ensure_modules_and_memberships_locked():
    db = SessionLocal()
    try:
        # 1. Batch load existing modules
        existing_modules = {m.code: m for m in db.query(Module).all()}

        modules_data = [
            {
                "code": "MIS",
                "name": "MIS",
                "description": "Management Information System — Daily Work Plan, Activity Tracking, Department Review & 45-Day Audit Log.",
                "is_active": True,
                "is_open_to_all": False
            },
            {
                "code": "BMS",
                "name": "Breakfast Management System",
                "description": "Daily meal attendance, catering orders, cutoff enforcement, and authoritative money ledger.",
                "is_active": True,
                "is_open_to_all": False
            },
            {
                "code": "CRM",
                "name": "Customer Relationship Management",
                "description": "Client accounts, lead pipeline, sales tracking, and customer communications.",
                "is_active": True,
                "is_open_to_all": False
            },
            {
                "code": "LMS",
                "name": "Laboratory Management System",
                "description": "Environmental sample tracking, biological/chemical test workflows, QA/QC audits, and digital lab certificates.",
                "is_active": False,
                "is_open_to_all": False
            },
            {
                "code": "IMS",
                "name": "Inventory Management System",
                "description": "Track plant materials, lab consumables, hardware inventory, real-time stock alerts, and procurement requisitions.",
                "is_active": False,
                "is_open_to_all": False
            },
            {
                "code": "LEAVE",
                "name": "Leave Management",
                "description": "Employee leave requests, manager approvals, vacation balance tracking, and corporate attendance calendar.",
                "is_active": False,
                "is_open_to_all": False
            },
            {
                "code": "USERS",
                "name": "User Management",
                "description": "User identities, reporting manager hierarchies, and module access control.",
                "is_active": True,
                "is_open_to_all": False
            },
            {
                "code": "DWR",
                "name": "Daily Work Report",
                "description": "Daily task logging, on-site project activities, progress reporting, and manager sign-off workflows.",
                "is_active": False,
                "is_open_to_all": False
            },
            {
                "code": "REPORTS",
                "name": "Reports",
                "description": "Consolidated statutory reports, platform audit trail analysis, compliance reports, and multi-format data exports.",
                "is_active": False,
                "is_open_to_all": False
            }
        ]

        modules_by_code = {}
        for m_data in modules_data:
            mod = existing_modules.get(m_data["code"])
            if not mod:
                mod = Module(**m_data)
                db.add(mod)
                db.flush()
                existing_modules[mod.code] = mod
            else:
                mod.name = m_data["name"]
                mod.description = m_data["description"]
                mod.is_active = m_data["is_active"]
                mod.is_open_to_all = m_data["is_open_to_all"]
            modules_by_code[mod.code] = mod

        # 2. Batch load existing module roles
        existing_module_roles = {(r.module_id, r.code): r for r in db.query(ModuleRole).all()}

        roles_data = [
            # --- MIS Roles ---
            {"module_code": "MIS", "code": "MIS_MANAGER", "name": "MIS Manager", "description": "Common Manager access across Lab, IT, and Admin departments, Admin MIS review, reopening, and 45-day audit history."},
            {"module_code": "MIS", "code": "MIS_DEPT_ADMIN", "name": "MIS Department Admin", "description": "Department Admin access for own MIS plus reviewing and reopening junior employees within their own department."},
            {"module_code": "MIS", "code": "MIS_EMPLOYEE", "name": "MIS Employee", "description": "Employee access to fill, submit, update same-day status/remarks, and resubmit reopened own MIS."},
            {"module_code": "MIS", "code": "MIS_ADMIN", "name": "MIS Admin", "description": "Administrative configuration and cross-department visibility for MIS."},

            # --- BMS Roles ---
            {"module_code": "BMS", "code": "BMS_ADMIN", "name": "BMS Admin", "description": "Full access to BMS operations, daily entry, employees, money, reports, and settings."},
            {"module_code": "BMS", "code": "BMS_BF_MANAGER", "name": "BMS BF Manager", "description": "Operational BMS management access with breakfast operations, daily entry, employee management, orders, and money ledgers."},
            {"module_code": "BMS", "code": "BMS_EMPLOYEE", "name": "BMS Employee", "description": "Employee-level BMS access to submit and view daily breakfast status."},
            {"module_code": "BMS", "code": "BMS_FINANCE_MANAGER", "name": "BMS Finance Manager", "description": "Finance-related BMS access to funds, ledgers, and approval workflows."},

            # --- CRM Roles ---
            {"module_code": "CRM", "code": "CRM_ADMIN", "name": "CRM Admin", "description": "Full administrative control over CRM configurations and leads."},
            {"module_code": "CRM", "code": "CRM_SALES_MANAGER", "name": "CRM Sales Manager", "description": "Sales team management, pipelines, and account allocations."},
            {"module_code": "CRM", "code": "CRM_SALES_EXECUTIVE", "name": "CRM Sales Executive", "description": "Field sales, customer follow-ups, and quotation management."},
            {"module_code": "CRM", "code": "CRM_SALES_COORDINATOR", "name": "CRM Sales Coordinator", "description": "Sales coordination, proposal scheduling, and client support."},
            {"module_code": "CRM", "code": "CRM_FINANCE_MANAGER", "name": "CRM Finance Manager", "description": "Financial oversight, invoicing, and revenue tracking in CRM."},

            # --- LMS Roles ---
            {"module_code": "LMS", "code": "LMS_ADMIN", "name": "LMS Admin", "description": "Full administrative management of Laboratory System protocols and configurations."},
            {"module_code": "LMS", "code": "LMS_RD_HEAD", "name": "LMS R&D Head", "description": "Research and Development head oversight of lab experiments and methods."},
            {"module_code": "LMS", "code": "LMS_SUPERVISOR", "name": "LMS Supervisor", "description": "Lab supervisor oversight, batch reviews, and sample sign-offs."},
            {"module_code": "LMS", "code": "LMS_TEAM", "name": "LMS Team", "description": "Lab testing team member, sample entry, and test execution."},

            # --- IMS Roles ---
            {"module_code": "IMS", "code": "IMS_ADMIN", "name": "IMS Admin", "description": "Full administrative control of Inventory Management System."},
            {"module_code": "IMS", "code": "IMS_INVENTORY_MANAGER", "name": "IMS Inventory Manager", "description": "Stock inventory oversight, warehouse transfers, and procurement."},
            {"module_code": "IMS", "code": "IMS_STORE_EXECUTIVE", "name": "IMS Store Executive", "description": "Material receipt, store issuance, and inventory count audits."},

            # --- Leave Management Roles ---
            {"module_code": "LEAVE", "code": "LEAVE_ADMIN", "name": "Leave Management Admin", "description": "Full administrative control over leave policies, calendars, and approvals."},

            # --- User Management Roles ---
            {"module_code": "USERS", "code": "USER_MANAGEMENT_ADMIN", "name": "User Management Admin", "description": "Full administrative control over user accounts, managers, and module assignments."},

            # --- DWR Roles ---
            {"module_code": "DWR", "code": "DWR_ADMIN", "name": "DWR Admin", "description": "Full administrative access to Daily Work Report management."},

            # --- Reports Roles ---
            {"module_code": "REPORTS", "code": "REPORTS_ADMIN", "name": "Reports Admin", "description": "Full administrative access to Statutory & Audit Reports."}
        ]

        roles_by_module_and_code = {}
        for r_data in roles_data:
            mod = modules_by_code.get(r_data["module_code"])
            if not mod:
                continue
            key = (mod.id, r_data["code"])
            r = existing_module_roles.get(key)
            if not r:
                r = ModuleRole(
                    module_id=mod.id,
                    code=r_data["code"],
                    name=r_data["name"],
                    description=r_data["description"]
                )
                db.add(r)
                db.flush()
                existing_module_roles[key] = r
            else:
                r.name = r_data["name"]
                r.description = r_data["description"]
            roles_by_module_and_code[(mod.code, r_data["code"])] = r

        # 3. Batch assign permissions to module roles
        all_perms = {p.code: p for p in db.query(Permission).all()}

        bms_employee_perms = [
            all_perms[c] for c in ["breakfast.submit", "breakfast.view_own", "breakfast.history_own", "bms.beverages.view", "bms.beverages.submit"]
            if c in all_perms
        ]
        bms_finance_perms = [
            all_perms[c] for c in [
                "breakfast.submit", "breakfast.view_own", "breakfast.history_own", "breakfast.report",
                "breakfast.money.view", "breakfast.money.report",
                "finance.breakfast_fund.view", "finance.breakfast_fund.request.view",
                "finance.breakfast_fund.request.approve", "finance.breakfast_fund.request.reject",
                "finance.breakfast_fund.provide", "finance.breakfast_fund.report"
            ] if c in all_perms
        ]
        bms_admin_perms = [
            p for p in all_perms.values()
            if p.module in ["BREAKFAST", "MONEY", "FINANCE", "AUDIT"] and p.code != "*"
        ]

        bms_admin_role = roles_by_module_and_code.get(("BMS", "BMS_ADMIN"))
        if bms_admin_role:
            bms_admin_role.permissions = bms_admin_perms

        bms_bf_manager_role = roles_by_module_and_code.get(("BMS", "BMS_BF_MANAGER"))
        if bms_bf_manager_role:
            bms_bf_manager_excluded_codes = {
                # 1. Director Dashboard & 2. Director Analytics
                "breakfast.dashboard.view",
                # 3. Finance Fund Request
                "finance.breakfast_fund.view",
                "finance.breakfast_fund.request.view",
                "finance.breakfast_fund.request.approve",
                "finance.breakfast_fund.request.reject",
                "finance.breakfast_fund.provide",
                "finance.breakfast_fund.report",
                # 4. Audit Log
                "breakfast.audit.view",
            }
            bms_bf_manager_role.permissions = [
                p for p in bms_admin_perms
                if p.code not in bms_bf_manager_excluded_codes
            ]

        bms_emp_role = roles_by_module_and_code.get(("BMS", "BMS_EMPLOYEE"))
        if bms_emp_role:
            bms_emp_role.permissions = bms_employee_perms

        bms_fin_role = roles_by_module_and_code.get(("BMS", "BMS_FINANCE_MANAGER"))
        if bms_fin_role:
            bms_fin_role.permissions = bms_finance_perms

        # Deactivate retired BMS Director Analytics role if present in DB
        retired_roles = db.query(ModuleRole).filter(
            ModuleRole.code.in_(["BMS_DIRECTOR_ANALYTICS", "DIRECTOR_ANALYTICS"])
        ).all()
        for r in retired_roles:
            r.is_active = False
            r.permissions = []

        user_admin_role = roles_by_module_and_code.get(("USERS", "USER_MANAGEMENT_ADMIN"))
        if user_admin_role:
            user_admin_role.permissions = [
                all_perms[c] for c in ["users.view", "users.create", "users.edit", "users.deactivate", "user.password.reset"]
                if c in all_perms
            ]

        # CRM Module Roles Permissions (P3-DEC-06 & P3-DEC-07)
        crm_admin_role = roles_by_module_and_code.get(("CRM", "CRM_ADMIN"))
        if crm_admin_role:
            crm_admin_role.permissions = [p for p in all_perms.values() if p.module == "CRM"]

        crm_sales_mgr_role = roles_by_module_and_code.get(("CRM", "CRM_SALES_MANAGER"))
        if crm_sales_mgr_role:
            crm_sales_mgr_role.permissions = [
                p for p in all_perms.values()
                if p.module == "CRM" and p.code not in ("crm.user.manage", "crm.catalogue.manage", "crm.audit.view")
            ]

        crm_sales_exec_role = roles_by_module_and_code.get(("CRM", "CRM_SALES_EXECUTIVE"))
        if crm_sales_exec_role:
            crm_sales_exec_role.permissions = [
                all_perms[c] for c in [
                    "crm.dashboard.view", "crm.lead.view", "crm.lead.create", "crm.lead.edit",
                    "crm.lead.status.update", "crm.account.view", "crm.account.create", "crm.account.edit",
                    "crm.contact.view", "crm.contact.create", "crm.contact.edit", "crm.communication.view",
                    "crm.communication.create", "crm.catalogue.view",
                    "crm.opportunity.view", "crm.opportunity.edit",
                    "crm.quotation.view", "crm.quotation.write", "crm.quotation.activate", "crm.pi.view",
                ] if c in all_perms
            ]

        crm_sales_coord_role = roles_by_module_and_code.get(("CRM", "CRM_SALES_COORDINATOR"))
        if crm_sales_coord_role:
            crm_sales_coord_role.permissions = [
                all_perms[c] for c in [
                    "crm.dashboard.view", "crm.lead.view", "crm.lead.create", "crm.lead.edit",
                    "crm.account.view", "crm.account.create", "crm.account.edit", "crm.contact.view", "crm.contact.edit",
                    "crm.communication.view", "crm.communication.create", "crm.catalogue.view",
                    "crm.opportunity.view", "crm.opportunity.edit",
                    "crm.quotation.view", "crm.quotation.write", "crm.quotation.activate", "crm.pi.view",
                ] if c in all_perms
            ]

        crm_fin_mgr_role = roles_by_module_and_code.get(("CRM", "CRM_FINANCE_MANAGER"))
        if crm_fin_mgr_role:
            crm_fin_mgr_role.permissions = [
                all_perms[c] for c in [
                    "crm.dashboard.view", "crm.lead.view", "crm.account.view", "crm.contact.view",
                    "crm.opportunity.view", "crm.quotation.view", "crm.pi.view",
                ] if c in all_perms
            ]

        # MIS Module Roles Permissions
        mis_emp_role = roles_by_module_and_code.get(("MIS", "MIS_EMPLOYEE"))
        if mis_emp_role:
            mis_emp_role.permissions = [
                all_perms[c] for c in ["mis.own.view", "mis.own.create", "mis.own.edit"]
                if c in all_perms
            ]

        mis_dept_admin_role = roles_by_module_and_code.get(("MIS", "MIS_DEPT_ADMIN"))
        if mis_dept_admin_role:
            mis_dept_admin_role.permissions = [
                all_perms[c] for c in [
                    "mis.own.view", "mis.own.create", "mis.own.edit",
                    "mis.dept.view", "mis.dept.reopen"
                ] if c in all_perms
            ]

        mis_manager_role = roles_by_module_and_code.get(("MIS", "MIS_MANAGER"))
        if mis_manager_role:
            mis_manager_role.permissions = [p for p in all_perms.values() if p.module == "MIS"]

        mis_admin_role = roles_by_module_and_code.get(("MIS", "MIS_ADMIN"))
        if mis_admin_role:
            mis_admin_role.permissions = [p for p in all_perms.values() if p.module == "MIS"]

        # Ensure the 3 core MIS Departments (Lab, IT, Admin) exist cleanly in departments table
        from app.employees.model import Department
        existing_depts_by_code = {d.code.upper(): d for d in db.query(Department).all() if d.code}
        existing_depts_by_name = {d.name.strip().lower(): d for d in db.query(Department).all()}
        mis_departments = [
            ("LAB", "Lab", "Laboratory & Research Operations"),
            ("IT", "IT", "Information Technology & Portal Engineering"),
            ("ADMIN", "Admin", "Administration, Operations & Support"),
        ]
        for d_code, d_name, d_desc in mis_departments:
            d_obj = existing_depts_by_code.get(d_code) or existing_depts_by_name.get(d_name.lower())
            if not d_obj:
                d_obj = Department(code=d_code, name=d_name, description=d_desc)
                db.add(d_obj)
                db.flush()
            else:
                if not d_obj.code:
                    d_obj.code = d_code
                if not d_obj.description:
                    d_obj.description = d_desc

        # 4. Migrate users & memberships
        bms_mod = modules_by_code.get("BMS")
        all_roles = {r.code: r for r in db.query(Role).all()}
        it_global_role = all_roles.get("IT_ADMIN")
        dir_global_role = all_roles.get("DIRECTOR")

        # Handle legacy memberships that had obsolete role codes (e.g. BMS_FINANCE, BMS_VIEWER, BMS_MANAGER)
        legacy_role_mapping = {
            "BMS_VIEWER": "BMS_EMPLOYEE",
            "BMS_DIRECTOR_ANALYTICS": "BMS_EMPLOYEE",
            "DIRECTOR_ANALYTICS": "BMS_EMPLOYEE",
            "BMS_FINANCE": "BMS_FINANCE_MANAGER",
            "BMS_MANAGER": "BMS_ADMIN"
        }
        all_memberships = db.query(UserModuleMembership).filter(UserModuleMembership.module_id == bms_mod.id).all()
        existing_mem_map = {m.user_id: m for m in all_memberships}

        for mem in all_memberships:
            if mem.role and mem.role.code in legacy_role_mapping:
                new_code = legacy_role_mapping[mem.role.code]
                target_role = roles_by_module_and_code.get(("BMS", new_code))
                if target_role:
                    mem.role_id = target_role.id

        users = db.query(User).all()
        for u in users:
            # Sync user name and phone from employee
            if u.employee:
                if not u.name:
                    u.name = u.employee.name or u.username
                if not u.phone:
                    u.phone = u.employee.phone or ""
            elif not u.name:
                u.name = u.username

            user_role_codes = [r.code for r in u.roles]

            has_it_admin = "IT_ADMIN" in user_role_codes
            has_director = "DIRECTOR" in user_role_codes or "CEO" in user_role_codes

            target_bms_role_code = None
            if "BREAKFAST_ADMIN" in user_role_codes or "BMS_ADMIN" in user_role_codes:
                target_bms_role_code = "BMS_ADMIN"
            elif "FINANCE_MANAGER" in user_role_codes or "BMS_FINANCE_MANAGER" in user_role_codes or u.username in ["finance.manager", "financemanager"]:
                target_bms_role_code = "BMS_FINANCE_MANAGER"
            elif has_it_admin:
                target_bms_role_code = "BMS_ADMIN"
            elif "EMPLOYEE" in user_role_codes or u.employee:
                target_bms_role_code = "BMS_EMPLOYEE"

            if target_bms_role_code and (u.employee or target_bms_role_code == "BMS_ADMIN"):
                assigned_bms_role = roles_by_module_and_code.get(("BMS", target_bms_role_code))
                mem = existing_mem_map.get(u.id)

                if not mem:
                    mem = UserModuleMembership(
                        user_id=u.id,
                        module_id=bms_mod.id,
                        role_id=assigned_bms_role.id if assigned_bms_role else None,
                        is_active=True
                    )
                    db.add(mem)
                    existing_mem_map[u.id] = mem
                else:
                    # Do not demote existing module roles to employee during startup sweep
                    if assigned_bms_role:
                        if not mem.role_id or target_bms_role_code in ["BMS_ADMIN", "BMS_FINANCE_MANAGER", "BMS_BF_MANAGER"]:
                            mem.role_id = assigned_bms_role.id
                            mem.is_active = True

            # Cleanse user.roles to ONLY hold Global Roles: IT_ADMIN and/or DIRECTOR
            new_global_roles = []
            if has_it_admin and it_global_role:
                new_global_roles.append(it_global_role)
            if has_director and dir_global_role and dir_global_role not in new_global_roles:
                new_global_roles.append(dir_global_role)

            if {r.id for r in u.roles} != {r.id for r in new_global_roles}:
                u.roles = new_global_roles

        # 5. Cleanse obsolete global roles from user associations
        obsolete_global_role_codes = ["EMPLOYEE", "BREAKFAST_ADMIN", "FINANCE_MANAGER", "DIRECTOR_ANALYTICS", "CEO"]
        for obs_code in obsolete_global_role_codes:
            obs_role = all_roles.get(obs_code)
            if obs_role:
                if obs_role.users:
                    obs_role.users = []
                if obs_role.permissions:
                    obs_role.permissions = []

        # 6. Deactivate legacy un-prefixed module roles so dropdowns only show official module roles
        legacy_obsolete_module_roles = [
            "BMS_VIEWER", "BMS_FINANCE", "BMS_MANAGER",
            "SALES_EXECUTIVE", "SALES_MANAGER",
            "LAB_TECHNICIAN", "QA_QC_MANAGER"
        ]
        for (m_id, r_code), r_obj in existing_module_roles.items():
            if r_code in legacy_obsolete_module_roles:
                r_obj.is_active = False

        # 7. Ensure standard CRM Admin user exists for development/testing
        from app.core.security import get_password_hash
        crm_admin_role = roles_by_module_and_code.get(("CRM", "CRM_ADMIN"))
        crm_mod = modules_by_code.get("CRM")
        if crm_mod and crm_admin_role:
            crm_admin_user = db.query(User).filter(User.username == "crm.admin").first()
            if not crm_admin_user:
                crm_admin_user = User(
                    name="CRM Administrator",
                    username="crm.admin",
                    email="crm.admin@revy.test",
                    password_hash=get_password_hash("CrmAdmin123!"),
                    status="active"
                )
                db.add(crm_admin_user)
                db.flush()
            
            mem = db.query(UserModuleMembership).filter(
                UserModuleMembership.user_id == crm_admin_user.id,
                UserModuleMembership.module_id == crm_mod.id
            ).first()
            if not mem:
                mem = UserModuleMembership(
                    user_id=crm_admin_user.id,
                    module_id=crm_mod.id,
                    role_id=crm_admin_role.id,
                    is_active=True
                )
                db.add(mem)
            else:
                mem.role_id = crm_admin_role.id
                mem.is_active = True

        # Ensure Initial BMS Beverages exist
        from app.breakfast.beverage_model import BmsBeverage
        existing_bevs = {b.name: b for b in db.query(BmsBeverage).all()}
        default_beverages = [
            ("Tea", "Traditional hot brewed tea", 1),
            ("Green Tea", "Refreshing herbal green tea", 2),
            ("Coffee", "Hot freshly brewed coffee", 3),
        ]
        for bev_name, bev_desc, bev_order in default_beverages:
            if bev_name not in existing_bevs:
                db.add(BmsBeverage(
                    name=bev_name,
                    description=bev_desc,
                    unit="Cups",
                    display_order=bev_order,
                    is_active=True
                ))

        db.commit()
        logger.info("Successfully synced modules, module roles, permissions, and migrated all user assignments.")
    except Exception as e:
        db.rollback()
        logger.error(f"Error during ensure_modules_and_memberships: {e}", exc_info=True)
        raise
    finally:
        db.close()
