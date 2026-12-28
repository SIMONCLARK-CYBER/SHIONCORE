import importlib

MODULES = [
    "app.config",
    "app.bot",
    "core.logger",
    "core.redis",
    "core.security",
    "core.i18n",
    "core.users",
    "core.router",
    "core.workflow_engine",
    "core.workflow_scheduler",
    "core.error_handler",
    "core.statistics",
    "core.cache_manager",
    "core.rate_limiter",
    "core.feature_flags",
    "core.audit",
    "core.notifications",
    "core.system_monitor",
    "core.task_manager",
    "core.event_bus",
    "core.constants",
    "core.health",
    "database.models",
    "database.database",
    "modules.graph",
    "modules.download",
    "modules.memory",
    "modules.flow",
    "modules.vault",
    "modules.radar",
    "modules.lab",
    "modules.agents",
    "modules.system",
    "modules.health",
    "modules.statistics",
]


def test_all_modules_import():
    failures = []

    for module_name in MODULES:
        try:
            importlib.import_module(module_name)
        except Exception as exc:
            failures.append(f"{module_name}: {type(exc).__name__}: {exc}")

    assert not failures, "\n".join(failures)