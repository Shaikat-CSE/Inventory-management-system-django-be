import threading
from typing import Optional
from django.conf import settings


class TenantRouter:
    """
    Database router to direct tenant-scoped apps (e.g., 'inventory') to the
    currently selected tenant's database. Non-tenant apps use 'default'.

    Requirements:
    - Middleware must set threading.current_thread().tenant to the active tenant
    - settings.DATABASES must define per-tenant aliases like 'tenant_<id>'
    """

    tenant_app_labels = {"inventory"}

    def _tenant_db_alias(self) -> Optional[str]:
        tenant = getattr(threading.current_thread(), "tenant", None)
        if tenant is None:
            return None
        alias = f"tenant_{tenant.id}"
        # Only use alias if it is configured in DATABASES; otherwise fall back to default
        if alias in getattr(settings, 'DATABASES', {}):
            return alias
        return None

    def db_for_read(self, model, **hints):  # noqa: D401
        """Route reads for tenant apps to tenant DB; others to default."""
        if model._meta.app_label in self.tenant_app_labels:
            return self._tenant_db_alias() or "default"
        return "default"

    def db_for_write(self, model, **hints):  # noqa: D401
        """Route writes for tenant apps to tenant DB; others to default."""
        if model._meta.app_label in self.tenant_app_labels:
            alias = self._tenant_db_alias()
            return alias or "default"
        return "default"

    def allow_relation(self, obj1, obj2, **hints):  # noqa: D401
        """Allow any relation within the same DB; default safe behavior."""
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):  # noqa: D401
        """During normal runtime route per-tenant DBs; during migrations allow default."""
        if app_label in self.tenant_app_labels:
            # Allow applying tenant apps to default database during migration so tables exist
            # If you run per-tenant migrations separately, adjust here accordingly
            if getattr(settings, 'TENANT_MIGRATE_ON_DEFAULT', True):
                return db == 'default'
            # Else, require explicit tenant alias (advanced setups)
            tenant_alias = self._tenant_db_alias()
            return (tenant_alias is not None) and (db == tenant_alias)
        # Non-tenant apps (accounts, auth, etc.) migrate only on default
        return db == 'default'
