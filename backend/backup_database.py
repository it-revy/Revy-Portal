import sys
import os
import json
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.core.config import settings
from sqlalchemy import create_engine, text

engine = create_engine(settings.DATABASE_URL)
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
backup_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_backups")
os.makedirs(backup_dir, exist_ok=True)
backup_file = os.path.join(backup_dir, f"database_pre_migration_backup_{timestamp}.json")

tables_to_backup = [
    "users",
    "roles",
    "user_roles",
    "permissions",
    "role_permissions",
    "employees",
    "departments",
    "breakfast_records",
    "breakfast_orders",
    "breakfast_order_items",
    "breakfast_daily_entries",
    "breakfast_additional_orders",
    "breakfast_money_transactions",
    "breakfast_settings",
    "breakfast_reasons",
    "crm_opportunities",
    "leads",
    "lead_communications",
    "accounts",
    "contacts",
    "bms_beverages",
    "bms_beverage_entries"
]

backup_data = {}
with engine.connect() as conn:
    for table_name in tables_to_backup:
        try:
            result = conn.execute(text(f"SELECT * FROM {table_name}")).fetchall()
            # Convert rows to dicts
            rows = [dict(row._mapping) for row in result]
            # Convert non-serializable objects (datetime, Decimal, etc.)
            for r in rows:
                for k, v in r.items():
                    if hasattr(v, "isoformat"):
                        r[k] = v.isoformat()
                    elif not isinstance(v, (str, int, float, bool, list, dict, type(None))):
                        r[k] = str(v)
            backup_data[table_name] = rows
            print(f"Backed up table '{table_name}': {len(rows)} records")
        except Exception as e:
            print(f"Skipping table '{table_name}': {e}")

with open(backup_file, "w", encoding="utf-8") as f:
    json.dump(backup_data, f, indent=2)

print(f"\nSUCCESS: Backup created at {backup_file}")
