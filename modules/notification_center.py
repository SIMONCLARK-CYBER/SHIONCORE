import html
import logging

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select, text

from app.config import settings
from core.i18n import normalize_language
from database.database import SessionLocal
from database.models import User

router = Router(name="notification_center")
logger = logging.getLogger("SHION_CORE.notifications")


TEXTS = {
    "en": {
        "title": "SHION CORE | Admin Notification",
        "usage": "Usage: /notify_admins your message",
        "too_long": "Notification must not exceed 3500 characters.",
        "sent": "Notification saved. Delivered: {delivered} of {total}.",
        "empty": "No notifications have been recorded.",
        "history": "SHION CORE | Recent Notifications",
        "cleared": "Notification history cleared. Deleted: {deleted}.",
        "admin": "Admin",
        "delivered": "Delivered",
    },
    "fa": {
        "title": "SHION CORE | اعلان مدیریتی",
        "usage": "روش استفاده: /notify_admins متن اعلان",
        "too_long": "متن اعلان نباید بیشتر از ۳۵۰۰ کاراکتر باشد.",
        "sent": "اعلان ثبت شد. تحویل موفق: {delivered} از {total}.",
        "empty": "هنوز اعلانی ثبت نشده است.",
        "history": "SHION CORE | آخرین اعلان‌ها",
        "cleared": "تاریخچه اعلان‌ها پاک شد. تعداد حذف‌شده: {deleted}.",
        "admin": "مدیر",
        "delivered": "تحویل موفق",
    },
    "de": {
        "title": "SHION CORE | Admin-Benachrichtigung",
        "usage": "Verwendung: /notify_admins Nachricht",
        "too_long": "Die Nachricht darf maximal 3500 Zeichen enthalten.",
        "sent": "Benachrichtigung gespeichert. Zugestellt: {delivered} von {total}.",
        "empty": "Es wurden noch keine Benachrichtigungen gespeichert.",
        "history": "SHION CORE | Letzte Benachrichtigungen",
        "cleared": "Verlauf gelöscht. Entfernt: {deleted}.",
        "admin": "Administrator",
        "delivered": "Zugestellt",
    },
    "tr": {
        "title": "SHION CORE | Yönetici Bildirimi",
        "usage": "Kullanım: /notify_admins mesajınız",
        "too_long": "Bildirim 3500 karakteri aşamaz.",
        "sent": "Bildirim kaydedildi. İletilen: {delivered}/{total}.",
        "empty": "Henüz bildirim kaydedilmedi.",
        "history": "SHION CORE | Son Bildirimler",
        "cleared": "Bildirim geçmişi temizlendi. Silinen: {deleted}.",
        "admin": "Yönetici",
        "delivered": "İletildi",
    },
    "fr": {
        "title": "SHION CORE | Notification administrateur",
        "usage": "Utilisation : /notify_admins votre message",
        "too_long": "La notification ne doit pas dépasser 3500 caractères.",
        "sent": "Notification enregistrée. Envoyées : {delivered} sur {total}.",
        "empty": "Aucune notification enregistrée.",
        "history": "SHION CORE | Notifications récentes",
        "cleared": "Historique effacé. Supprimées : {deleted}.",
        "admin": "Administrateur",
        "delivered": "Envoyées",
    },
    "es": {
        "title": "SHION CORE | Notificación de administrador",
        "usage": "Uso: /notify_admins tu mensaje",
        "too_long": "La notificación no puede superar los 3500 caracteres.",
        "sent": "Notificación guardada. Entregadas: {delivered} de {total}.",
        "empty": "No hay notificaciones registradas.",
        "history": "SHION CORE | Notificaciones recientes",
        "cleared": "Historial borrado. Eliminadas: {deleted}.",
        "admin": "Administrador",
        "delivered": "Entregadas",
    },
    "it": {
        "title": "SHION CORE | Notifica amministratore",
        "usage": "Uso: /notify_admins il tuo messaggio",
        "too_long": "La notifica non può superare 3500 caratteri.",
        "sent": "Notifica salvata. Consegnate: {delivered} su {total}.",
        "empty": "Nessuna notifica registrata.",
        "history": "SHION CORE | Notifiche recenti",
        "cleared": "Cronologia cancellata. Eliminate: {deleted}.",
        "admin": "Amministratore",
        "delivered": "Consegnate",
    },
    "nl": {
        "title": "SHION CORE | Beheerdersmelding",
        "usage": "Gebruik: /notify_admins je bericht",
        "too_long": "De melding mag maximaal 3500 tekens bevatten.",
        "sent": "Melding opgeslagen. Afgeleverd: {delivered} van {total}.",
        "empty": "Er zijn geen meldingen geregistreerd.",
        "history": "SHION CORE | Recente meldingen",
        "cleared": "Meldingsgeschiedenis gewist. Verwijderd: {deleted}.",
        "admin": "Beheerder",
        "delivered": "Afgeleverd",
    },
    "pt": {
        "title": "SHION CORE | Notificação do administrador",
        "usage": "Uso: /notify_admins sua mensagem",
        "too_long": "A notificação não pode exceder 3500 caracteres.",
        "sent": "Notificação salva. Entregues: {delivered} de {total}.",
        "empty": "Nenhuma notificação registrada.",
        "history": "SHION CORE | Notificações recentes",
        "cleared": "Histórico apagado. Excluídas: {deleted}.",
        "admin": "Administrador",
        "delivered": "Entregues",
    },
    "ru": {
        "title": "SHION CORE | Уведомление администратора",
        "usage": "Использование: /notify_admins ваше сообщение",
        "too_long": "Уведомление не должно превышать 3500 символов.",
        "sent": "Уведомление сохранено. Доставлено: {delivered} из {total}.",
        "empty": "Уведомлений пока нет.",
        "history": "SHION CORE | Последние уведомления",
        "cleared": "История очищена. Удалено: {deleted}.",
        "admin": "Администратор",
        "delivered": "Доставлено",
    },
    "ar": {
        "title": "SHION CORE | إشعار إداري",
        "usage": "الاستخدام: /notify_admins رسالتك",
        "too_long": "يجب ألا يتجاوز الإشعار 3500 حرف.",
        "sent": "تم حفظ الإشعار. تم التسليم: {delivered} من {total}.",
        "empty": "لا توجد إشعارات مسجلة.",
        "history": "SHION CORE | آخر الإشعارات",
        "cleared": "تم مسح سجل الإشعارات. المحذوف: {deleted}.",
        "admin": "المسؤول",
        "delivered": "تم التسليم",
    },
    "zh": {
        "title": "SHION CORE | 管理员通知",
        "usage": "用法：/notify_admins 通知内容",
        "too_long": "通知不能超过3500个字符。",
        "sent": "通知已保存。成功送达：{delivered}/{total}。",
        "empty": "暂无通知记录。",
        "history": "SHION CORE | 最近通知",
        "cleared": "通知记录已清除。删除：{deleted}。",
        "admin": "管理员",
        "delivered": "已送达",
    },
    "ja": {
        "title": "SHION CORE | 管理者通知",
        "usage": "使用方法：/notify_admins メッセージ",
        "too_long": "通知は3500文字以内にしてください。",
        "sent": "通知を保存しました。配信成功：{delivered}/{total}。",
        "empty": "通知履歴はありません。",
        "history": "SHION CORE | 最近の通知",
        "cleared": "通知履歴を削除しました。削除数：{deleted}。",
        "admin": "管理者",
        "delivered": "配信成功",
    },
    "ko": {
        "title": "SHION CORE | 관리자 알림",
        "usage": "사용법: /notify_admins 메시지",
        "too_long": "알림은 3500자를 초과할 수 없습니다.",
        "sent": "알림이 저장되었습니다. 전송 성공: {delivered}/{total}.",
        "empty": "등록된 알림이 없습니다.",
        "history": "SHION CORE | 최근 알림",
        "cleared": "알림 기록이 삭제되었습니다. 삭제: {deleted}.",
        "admin": "관리자",
        "delivered": "전송 성공",
    },
}


async def get_language(telegram_user):
    detected = normalize_language(telegram_user.language_code)

    async with SessionLocal() as session:
        user = await session.scalar(
            select(User).where(
                User.telegram_id == telegram_user.id
            )
        )

        if user is None:
            user = User(
                telegram_id=telegram_user.id,
                username=telegram_user.username,
                first_name=telegram_user.first_name,
                language_code=detected,
                language_source="auto",
            )
            session.add(user)
            await session.commit()
            return detected

        user.username = telegram_user.username
        user.first_name = telegram_user.first_name

        if user.language_source == "auto":
            user.language_code = detected
            await session.commit()
            return detected

        await session.commit()
        return normalize_language(user.language_code)


async def get_saved_language(telegram_id: int) -> str:
    # get_chat زبان کاربر را برنمی‌گرداند، پس از دیتابیس خوانده می‌شود
    async with SessionLocal() as session:
        language = await session.scalar(
            select(User.language_code).where(
                User.telegram_id == telegram_id
            )
        )

    return normalize_language(language)


def tr(language, key, **kwargs):
    language = normalize_language(language)
    translations = TEXTS.get(language, TEXTS["en"])
    value = translations.get(key, TEXTS["en"][key])
    return value.format(**kwargs)


async def ensure_table():
    async with SessionLocal() as session:
        await session.execute(text("""
            CREATE TABLE IF NOT EXISTS shion_notifications (
                id BIGSERIAL PRIMARY KEY,
                message TEXT NOT NULL,
                created_by BIGINT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                delivered_count INTEGER NOT NULL DEFAULT 0
            )
        """))
        await session.commit()


def is_admin(user_id):
    return user_id in settings.admins


@router.message(Command("notify_admins"))
async def notify_admins(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    language = await get_language(message.from_user)
    content = (message.text or "").partition(" ")[2].strip()

    if not content:
        await message.answer(tr(language, "usage"))
        return

    if len(content) > 3500:
        await message.answer(tr(language, "too_long"))
        return

    await ensure_table()

    delivered = 0

    for admin_id in settings.admins:
        try:
            admin_language = await get_saved_language(admin_id)

            await message.bot.send_message(
                admin_id,
                f"🔔 <b>{html.escape(tr(admin_language, 'title'))}</b>\n\n"
                f"{html.escape(content)}",
                parse_mode="HTML",
            )
            delivered += 1

        except Exception:
            logger.exception(
                "Could not deliver notification to admin %s",
                admin_id,
            )

    async with SessionLocal() as session:
        await session.execute(
            text("""
                INSERT INTO shion_notifications
                (message, created_by, delivered_count)
                VALUES (:message, :created_by, :delivered_count)
            """),
            {
                "message": content,
                "created_by": message.from_user.id,
                "delivered_count": delivered,
            },
        )
        await session.commit()

    await message.answer(
        tr(
            language,
            "sent",
            delivered=delivered,
            total=len(settings.admins),
        )
    )


@router.message(Command("notifications"))
async def notifications_history(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    language = await get_language(message.from_user)
    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(text("""
            SELECT id, message, created_by, created_at, delivered_count
            FROM shion_notifications
            ORDER BY id DESC
            LIMIT 10
        """))
        rows = result.mappings().all()

    if not rows:
        await message.answer(tr(language, "empty"))
        return

    lines = [
        f"📨 <b>{html.escape(tr(language, 'history'))}</b>\n"
    ]

    for row in rows:
        created_at = row["created_at"].strftime("%Y-%m-%d %H:%M")
        content = html.escape(row["message"][:250])

        lines.append(
            f"🆔 <code>{row['id']}</code>\n"
            f"🕒 {created_at}\n"
            f"👤 {html.escape(tr(language, 'admin'))}: "
            f"<code>{row['created_by']}</code>\n"
            f"📬 {html.escape(tr(language, 'delivered'))}: "
            f"{row['delivered_count']}\n"
            f"📝 {content}\n"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("notifications_clear"))
async def notifications_clear(message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    language = await get_language(message.from_user)
    await ensure_table()

    async with SessionLocal() as session:
        result = await session.execute(
            text("DELETE FROM shion_notifications")
        )
        deleted = result.rowcount or 0
        await session.commit()

    await message.answer(
        tr(language, "cleared", deleted=deleted)
    )
