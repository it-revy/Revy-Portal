"""Add Lead-owned contact and company columns and safely backfill from linked records

Revision ID: a8b9c0d1e2f3
Revises: f7a8b9c0d1e2
Create Date: 2026-12-13 23:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a8b9c0d1e2f3'
down_revision: Union[str, None] = 'f7a8b9c0d1e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


NEW_LEAD_COLUMNS = (
    ('contact_person_name', sa.String(length=200)),
    ('alternate_mobile', sa.String(length=50)),
    ('city', sa.String(length=100)),
    ('state', sa.String(length=100)),
    ('country', sa.String(length=100)),
    ('postal_code', sa.String(length=30)),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'leads' not in tables:
        return

    lead_cols = {c['name'] for c in inspector.get_columns('leads')}
    for col_name, col_type in NEW_LEAD_COLUMNS:
        if col_name not in lead_cols:
            op.add_column('leads', sa.Column(col_name, col_type, nullable=True))

    # Populate contact_person_name from existing first_name / last_name
    bind.execute(sa.text("""
        UPDATE leads
        SET contact_person_name = NULLIF(TRIM(COALESCE(first_name, '') || ' ' || COALESCE(last_name, '')), '')
        WHERE (contact_person_name IS NULL OR TRIM(contact_person_name) = '')
          AND (first_name IS NOT NULL OR last_name IS NOT NULL)
    """))

    # Safely backfill Lead-owned Contact fields from linked Contact where Lead fields are empty
    if 'contacts' in tables:
        if bind.dialect.name == 'postgresql':
            bind.execute(sa.text("""
                UPDATE leads l
                SET
                    contact_person_name = COALESCE(NULLIF(TRIM(l.contact_person_name), ''), c.name),
                    job_title = COALESCE(NULLIF(TRIM(l.job_title), ''), c.designation),
                    contact_email = COALESCE(NULLIF(TRIM(l.contact_email), ''), c.email),
                    mobile_phone = COALESCE(NULLIF(TRIM(l.mobile_phone), ''), c.mobile_number)
                FROM contacts c
                WHERE l.contact_id = c.id
            """))
        else:
            bind.execute(sa.text("""
                UPDATE leads
                SET
                    contact_person_name = COALESCE(NULLIF(TRIM(contact_person_name), ''), (SELECT c.name FROM contacts c WHERE c.id = leads.contact_id)),
                    job_title = COALESCE(NULLIF(TRIM(job_title), ''), (SELECT c.designation FROM contacts c WHERE c.id = leads.contact_id)),
                    contact_email = COALESCE(NULLIF(TRIM(contact_email), ''), (SELECT c.email FROM contacts c WHERE c.id = leads.contact_id)),
                    mobile_phone = COALESCE(NULLIF(TRIM(mobile_phone), ''), (SELECT c.mobile_number FROM contacts c WHERE c.id = leads.contact_id))
                WHERE contact_id IS NOT NULL
            """))

    # Safely backfill Lead-owned Company fields from linked Account where Lead fields are empty
    if 'accounts' in tables:
        if bind.dialect.name == 'postgresql':
            bind.execute(sa.text("""
                UPDATE leads l
                SET
                    company_name = COALESCE(NULLIF(TRIM(l.company_name), ''), a.name),
                    website_link = COALESCE(NULLIF(TRIM(l.website_link), ''), a.website),
                    industry = COALESCE(NULLIF(TRIM(l.industry), ''), a.industry),
                    company_email = COALESCE(NULLIF(TRIM(l.company_email), ''), a.email),
                    business_phone = COALESCE(NULLIF(TRIM(l.business_phone), ''), a.phone),
                    location = COALESCE(NULLIF(TRIM(l.location), ''), LEFT(a.address, 255)),
                    city = COALESCE(NULLIF(TRIM(l.city), ''), a.city),
                    state = COALESCE(NULLIF(TRIM(l.state), ''), a.state),
                    country = COALESCE(NULLIF(TRIM(l.country), ''), a.country),
                    postal_code = COALESCE(NULLIF(TRIM(l.postal_code), ''), a.pin_code)
                FROM accounts a
                WHERE l.account_id = a.id
            """))
        else:
            bind.execute(sa.text("""
                UPDATE leads
                SET
                    company_name = COALESCE(NULLIF(TRIM(company_name), ''), (SELECT a.name FROM accounts a WHERE a.id = leads.account_id)),
                    website_link = COALESCE(NULLIF(TRIM(website_link), ''), (SELECT a.website FROM accounts a WHERE a.id = leads.account_id)),
                    industry = COALESCE(NULLIF(TRIM(industry), ''), (SELECT a.industry FROM accounts a WHERE a.id = leads.account_id)),
                    company_email = COALESCE(NULLIF(TRIM(company_email), ''), (SELECT a.email FROM accounts a WHERE a.id = leads.account_id)),
                    business_phone = COALESCE(NULLIF(TRIM(business_phone), ''), (SELECT a.phone FROM accounts a WHERE a.id = leads.account_id)),
                    location = COALESCE(NULLIF(TRIM(location), ''), (SELECT SUBSTR(a.address, 1, 255) FROM accounts a WHERE a.id = leads.account_id)),
                    city = COALESCE(NULLIF(TRIM(city), ''), (SELECT a.city FROM accounts a WHERE a.id = leads.account_id)),
                    state = COALESCE(NULLIF(TRIM(state), ''), (SELECT a.state FROM accounts a WHERE a.id = leads.account_id)),
                    country = COALESCE(NULLIF(TRIM(country), ''), (SELECT a.country FROM accounts a WHERE a.id = leads.account_id)),
                    postal_code = COALESCE(NULLIF(TRIM(postal_code), ''), (SELECT a.pin_code FROM accounts a WHERE a.id = leads.account_id))
                WHERE account_id IS NOT NULL
            """))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'leads' not in inspector.get_table_names():
        return

    lead_cols = {c['name'] for c in inspector.get_columns('leads')}
    for col_name, _ in reversed(NEW_LEAD_COLUMNS):
        if col_name in lead_cols:
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('leads') as batch_op:
                    batch_op.drop_column(col_name)
            else:
                op.drop_column('leads', col_name)
