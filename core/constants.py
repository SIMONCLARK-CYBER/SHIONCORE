
APP_NAME = "SHION CORE"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "Modular Telegram Automation Platform"

DEFAULT_LANGUAGE = "en"

MAX_MESSAGE_LENGTH = 4000
MAX_WORKFLOW_STEPS = 20
MAX_WORKFLOW_DELAY = 10

DEFAULT_CACHE_TTL = 300

DEFAULT_RATE_LIMIT = 10
DEFAULT_RATE_WINDOW = 60

SCHEDULER_INTERVAL = 30

SUPPORTED_LANGUAGES = [
    "fa",
    "en",
    "de",
    "tr",
    "fr",
    "es",
    "it",
    "nl",
    "pt",
    "ru",
    "ar",
    "zh",
    "ja",
    "ko",
]

MODULES = [
    "graph",
    "download",
    "memory",
    "flow",
    "vault",
    "radar",
    "lab",
    "agents",
    "system",
]

LOG_FORMAT = (
    "%(asctime)s | %(levelname)s | "
    "%(name)s | %(message)s"
)
