
from aiogram import Router

# Workflow
from modules.workflow_scheduling import router as workflow_scheduling_router
from modules.flow import router as flow_router
from modules.workflow_status import router as workflow_status_router
from modules.workflow_details import router as workflow_details_router
from modules.workflow_rename import router as workflow_rename_router
from modules.workflow_duplicate import router as workflow_duplicate_router
from modules.workflow_export import router as workflow_export_router
from modules.workflow_import import router as workflow_import_router

# Smart Reactions
from modules.smart_reactions import router as reactions_router

# System Monitoring
from modules.system_status import router as system_status_router
from modules.runtime_monitor import router as runtime_monitor_router
from modules.error_monitor import router as error_monitor_router
from modules.database_monitor import router as database_monitor_router
from modules.redis_monitor import router as redis_monitor_router
from modules.admin_dashboard import router as admin_dashboard_router

# Management
from modules.security_manager import router as security_manager_router
from modules.user_manager import router as user_manager_router
from modules.backup_manager import router as backup_manager_router
from modules.analytics import router as analytics_router
from modules.notification_center import router as notification_center_router
from modules.plugin_manager import router as plugin_manager_router

# Command Center
from modules.command_center import router as command_center_router

from core.workflow_commands import register_workflow_commands


router = Router(name="shion_core")


# IMPORTANT:
# Scheduling router must be registered before flow_router
# because flow_router may contain older schedule handlers.

router.include_router(workflow_scheduling_router)

router.include_router(flow_router)
router.include_router(workflow_status_router)
router.include_router(workflow_details_router)
router.include_router(workflow_rename_router)
router.include_router(workflow_duplicate_router)
router.include_router(workflow_export_router)
router.include_router(workflow_import_router)


# Smart Reactions
router.include_router(reactions_router)


# System Monitoring
router.include_router(system_status_router)
router.include_router(runtime_monitor_router)
router.include_router(error_monitor_router)
router.include_router(database_monitor_router)
router.include_router(redis_monitor_router)
router.include_router(admin_dashboard_router)


# Management
router.include_router(security_manager_router)
router.include_router(user_manager_router)
router.include_router(backup_manager_router)
router.include_router(analytics_router)
router.include_router(notification_center_router)
router.include_router(plugin_manager_router)


# Command Center
router.include_router(command_center_router)


# Telegram command menu
router.startup.register(register_workflow_commands)
