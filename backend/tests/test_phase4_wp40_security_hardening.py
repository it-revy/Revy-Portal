import io
import os
import tempfile
import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.crm.invoice_service import ProformaInvoiceService
from app.crm.model import Account, Opportunity
from app.crm.service import CrmService
from app.files.storage import AzureBlobStorageProvider, LocalStorageProvider


def test_production_security_guard_rejects_default_jwt_and_owner_db(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("JWT_SECRET", "breakfast_platform_super_secret_jwt_key_2026_xyz")
    monkeypatch.setenv("DATABASE_URL", "postgresql://neondb_owner:SecretPass99@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require")
    s_dev = Settings()
    s_dev.validate_production_security()  # development/testing must not break

    for env_name in ("production", "staging"):
        monkeypatch.setenv("ENVIRONMENT", env_name)
        monkeypatch.setenv("JWT_SECRET", "breakfast_platform_super_secret_jwt_key_2026_xyz")
        monkeypatch.setenv("DATABASE_URL", "postgresql://revy_app_user:AppSecret99@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require")
        s_default_jwt = Settings()
        with pytest.raises(RuntimeError, match="JWT_SECRET") as exc_info:
            s_default_jwt.validate_production_security()
        assert "SecretPass99" not in str(exc_info.value)

        monkeypatch.setenv("JWT_SECRET", "short_secret")
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            Settings().validate_production_security()

        monkeypatch.setenv("JWT_SECRET", "A" * 48)
        for bad_user in ("neondb_owner", "revy_migration_owner"):
            monkeypatch.setenv("DATABASE_URL", f"postgresql://{bad_user}:SecretPass99@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require")
            with pytest.raises(RuntimeError, match=bad_user) as db_exc:
                Settings().validate_production_security()
            assert "SecretPass99" not in str(db_exc.value)

        monkeypatch.setenv("DATABASE_URL", "postgresql://postgres:SecretPass99@localhost:5432/breakfast_db")
        with pytest.raises(RuntimeError, match="postgres"):
            Settings().validate_production_security()

        monkeypatch.setenv("DATABASE_URL", "")
        with pytest.raises(RuntimeError, match="DATABASE_URL"):
            Settings().validate_production_security()

        monkeypatch.setenv("DATABASE_URL", "postgresql://revy_app_user:AppSecret99@ep-bold-mud-b5210bnt-pooler.c-7.us-east-2.aws.neon.tech/neondb?sslmode=require")
        Settings().validate_production_security()


def test_local_storage_blocks_path_traversal_and_azure_fails_closed(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        provider = LocalStorageProvider(base_dir=tmpdir)
        saved = provider.save_file(io.BytesIO(b"hello"), "signatures/2026/test.png")
        assert os.path.commonpath([os.path.realpath(tmpdir), os.path.realpath(saved)]) == os.path.realpath(tmpdir)
        assert provider.get_file("signatures/2026/test.png") == b"hello"
        assert provider.delete_file("signatures/2026/test.png") is True

        for bad_path in (
            "",
            "   ",
            ".",
            "./",
            "../outside.txt",
            "signatures/../../outside.txt",
            "/etc/passwd",
            "\\Windows\\win.ini",
            "C:\\Windows\\win.ini",
            "bad\x00.png",
        ):
            with pytest.raises(ValueError):
                provider.save_file(io.BytesIO(b"x"), bad_path)
            with pytest.raises(ValueError):
                provider.get_file(bad_path)
            with pytest.raises(ValueError):
                provider.delete_file(bad_path)

        # Simulate symlink/realpath escape outside base_dir
        orig_realpath = os.path.realpath
        outside_target = os.path.abspath(os.path.join(tmpdir, "..", "escaped.png"))
        monkeypatch.setattr(
            os.path,
            "realpath",
            lambda p: outside_target if "symlink_escape" in str(p) else orig_realpath(p),
        )
        with pytest.raises(ValueError, match="Path traversal"):
            provider.save_file(io.BytesIO(b"x"), "symlink_escape.png")

    az = AzureBlobStorageProvider("DefaultEndpointsProtocol=https;AccountName=test", "container")
    with pytest.raises(NotImplementedError):
        az.save_file(io.BytesIO(b"x"), "a.png")
    with pytest.raises(NotImplementedError):
        az.get_file("a.png")
    with pytest.raises(NotImplementedError):
        az.delete_file("a.png")


def test_signature_upload_validation_and_sanitization(monkeypatch):
    from app.core.database import SessionLocal
    import app.files.storage as storage_mod

    with tempfile.TemporaryDirectory() as tmpdir:
        monkeypatch.setattr(storage_mod, "get_storage_provider", lambda: LocalStorageProvider(base_dir=tmpdir))
        db = SessionLocal()
        try:
            svc = ProformaInvoiceService(db)
            actor = SimpleNamespace(id="u1", roles=["CRM_ADMIN"], permissions=["*"], name="Admin", active_role="CRM_ADMIN")

            # Reject empty payload, mismatched ext/MIME, invalid magic bytes, invalid ext, invalid MIME
            with pytest.raises(ValueError, match="cannot be empty"):
                svc.upload_signature_image(actor, b"", "sig.png", "image/png")
            with pytest.raises(ValueError, match="Unsupported file format"):
                svc.upload_signature_image(actor, b"\x89PNG\r\n\x1a\nfake", "evil.html", "image/png")
            with pytest.raises(ValueError, match="Unsupported file format"):
                svc.upload_signature_image(actor, b"\x89PNG\r\n\x1a\nfake", "sig.png", "text/html")
            with pytest.raises(ValueError, match="Unsupported file format"):
                svc.upload_signature_image(actor, b"\x89PNG\r\n\x1a\nfake", "sig.png", "image/jpeg")
            with pytest.raises(ValueError, match="Unsupported file format"):
                svc.upload_signature_image(actor, b"data", "sig.svg", "image/svg+xml")
            with pytest.raises(ValueError, match="Invalid PNG image header"):
                svc.upload_signature_image(actor, b"<script>alert(1)</script>", "fake.png", "image/png")
            with pytest.raises(ValueError, match="Invalid JPEG image header"):
                svc.upload_signature_image(actor, b"<script>alert(1)</script>", "fake.jpg", "image/jpeg")

            # Valid ext + paired MIME + valid magic header succeeds even with traversal prefix
            updated = svc.upload_signature_image(actor, b"\x89PNG\r\n\x1a\nfake", "../../evil\\sig.png", "image/png")
            assert updated.signature_image_url.startswith("/api/v1/crm/company-settings/signature/image?v=")
            updated_jpg = svc.upload_signature_image(actor, b"\xff\xd8\xff\xe0fake_jpg", "dir/sig.jpg", "image/jpeg")
            assert updated_jpg.signature_image_url.startswith("/api/v1/crm/company-settings/signature/image?v=")
            sig_dir = os.path.join(tmpdir, "signatures")
            assert os.path.isdir(sig_dir)
            files = os.listdir(sig_dir)
            assert len(files) == 2 and all(f.startswith("signature_") for f in files)
        finally:
            db.close()


def test_revenue_reporting_decimal_precision_and_empty_aggregates():
    from app.core.database import SessionLocal

    db = SessionLocal()
    created_opp_ids = []
    acc = None
    try:
        svc = CrmService(db)
        actor = SimpleNamespace(id="u1", roles=["CRM_ADMIN"], permissions=["*"])

        # Empty/baseline check should never fail on NULL aggregates
        empty_summary = svc.get_pipeline_summary(actor)
        assert empty_summary["success"] is True
        assert isinstance(empty_summary["totalOpenValue"], float)
        assert isinstance(empty_summary["openPipelineValueByCurrency"], dict)

        acc = Account(
            id=str(uuid.uuid4()),
            account_id=f"ACC-DEC-{uuid.uuid4().hex[:6]}",
            name="Decimal Precision Account",
            is_active=True,
        )
        db.add(acc)
        db.flush()

        for val in (Decimal("0.10"), Decimal("0.20")):
            opp = Opportunity(
                id=str(uuid.uuid4()),
                opportunity_id=f"OPP-DEC-{uuid.uuid4().hex[:6]}",
                name="Decimal Deal",
                account_id=acc.id,
                status="Open",
                stage="Enquiry",
                currency="SGD",
                estimated_value=val,
            )
            db.add(opp)
            created_opp_ids.append(opp.id)
        db.commit()

        summary = svc.get_pipeline_summary(actor)
        metrics = svc.get_sales_hub_revenue_metrics(actor)
        assert summary["openPipelineValueByCurrency"]["SGD"] == 0.3
        assert metrics["openPipelineValueByCurrency"]["SGD"] == 0.3
    finally:
        if created_opp_ids:
            db.query(Opportunity).filter(Opportunity.id.in_(created_opp_ids)).delete(synchronize_session=False)
        if acc is not None:
            db.query(Account).filter(Account.id == acc.id).delete(synchronize_session=False)
        db.commit()
        db.close()
