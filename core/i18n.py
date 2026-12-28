
TRANSLATIONS = {
    "fa": {
        "welcome": "به SHION CORE خوش آمدید",
        "select_module": "یک ماژول انتخاب کنید:",
        "back": "بازگشت به منوی اصلی",
        "memory": "حافظه",
        "graph": "گراف",
        "download": "دانلود",
        "flow": "گردش کار",
        "vault": "خزانه",
        "radar": "رادار",
        "lab": "آزمایشگاه",
        "agents": "دستیارهای هوشمند",
        "status": "وضعیت سیستم",
    },
    "tr": {
        "welcome": "SHION CORE'a hoş geldiniz",
        "select_module": "Bir modül seçin:",
        "back": "Ana menüye dön",
        "memory": "Hafıza",
        "graph": "Graf",
        "download": "İndirme",
        "flow": "İş akışı",
        "vault": "Kasa",
        "radar": "Radar",
        "lab": "Laboratuvar",
        "agents": "Akıllı asistanlar",
        "status": "Sistem durumu",
    },
    "en": {
        "welcome": "Welcome to SHION CORE",
        "select_module": "Select a module:",
        "back": "Back to main menu",
        "memory": "Memory",
        "graph": "Graph",
        "download": "Download",
        "flow": "Workflow",
        "vault": "Vault",
        "radar": "Radar",
        "lab": "Lab",
        "agents": "Agents",
        "status": "System Status",
    },
}


def get_language(user):
    code = (user.language_code or "en").lower().split("-")[0]

    if code not in TRANSLATIONS:
        return "en"

    return code


def t(user, key):
    language = get_language(user)
    return TRANSLATIONS[language].get(
        key,
        TRANSLATIONS["en"].get(key, key)
    )
