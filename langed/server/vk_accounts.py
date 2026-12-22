"""
Заранее заведённые пользователи и привязка к ВКонтакте.

Администратор заводит пользователя по VK ID и отдаёт ему объекты до первого входа. При входе VK ID
берётся из Keycloak (привязка внешнего провайдера, которую нельзя подделать), а не из имени или почты.
"""
import logging
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from . import keycloak
from .models import (
    Convention, ConventionEvent, ConventionEventRegistration, Game, KeycloakIdentity, Registration, Run, Venue,
    VkAccount,
)

logger = logging.getLogger('mozilla_django_oidc')

User = get_user_model()

VK_ID_MAX = 2 ** 63 - 1
LINK_ATTEMPTS = 3
VK_LINK_RE = re.compile(r'^(?:https?://)?(?:www\.|m\.)?vk\.(?:com|ru)/([^/?#]+)/?(?:[?#].*)?$', re.IGNORECASE)
VK_ID_RE = re.compile(r'^(?:id)?([0-9]{1,19})$', re.IGNORECASE)

# Все объекты, владение которыми передаётся: (модель, поле «многие ко многим» с пользователями)
OWNED_M2M = (
    (Game, 'creators'),
    (Convention, 'organizers'),
    (ConventionEvent, 'organizers'),
    (Run, 'masters'),
)


def parse_vk_id(value):
    """VK ID из «123», «id123» или «https://vk.com/id123»; None — числового ID в строке нет"""
    text = str(value or '').strip()
    link = VK_LINK_RE.match(text)
    if link:
        text = link.group(1)
        # vk.com/123 — это не профиль: в ссылке ID всегда с приставкой id
        if not text.lower().startswith('id'):
            return None
    match = VK_ID_RE.match(text)
    vk_id = int(match.group(1)) if match else 0
    return vk_id if 0 < vk_id <= VK_ID_MAX else None


def fetch_vk_id(sub):
    """VK ID учётной записи Keycloak; None — ВКонтакте не привязан или Keycloak не ответил"""
    alias = settings.VK_IDP_ALIAS
    if not alias or not sub:
        return None
    try:
        return parse_vk_id(keycloak.federated_user_id(sub, alias))
    except keycloak.KeycloakError as exc:
        # Вход из-за этого не срываем: владение передастся при следующем входе
        logger.warning('Failed to read VK ID of %s: %s', sub, exc)
        return None


def is_placeholder(user):
    """Заведён заранее и ещё не входил: нет учётной записи Keycloak и пароля"""
    return not KeycloakIdentity.objects.filter(user=user).exists() and not user.has_usable_password()


def find_placeholder(vk_id):
    """Заранее заведённый пользователь с этим VK ID, который ещё не входил (или None)"""
    if vk_id is None:
        return None
    account = VkAccount.objects.select_related('user').filter(vk_id=vk_id).first()
    return account.user if account and is_placeholder(account.user) else None


def transfer_ownership(source, target):
    """Передаёт объекты и заявки пользователя source пользователю target"""
    for model, field in OWNED_M2M:
        for obj in model.objects.filter(**{field: source}):
            getattr(obj, field).add(target)
            getattr(obj, field).remove(source)
    for venue in Venue.objects.filter(created_by=source):
        venue.created_by = target
        venue.save(update_fields=['created_by', 'updated_at'])
    for model, field in ((Registration, 'run'), (ConventionEventRegistration, 'convention_event')):
        taken = model.objects.filter(user=target).values(field)
        model.objects.filter(user=source).exclude(**{f'{field}__in': taken}).update(user=target)


def _try_link(user, vk_id):
    """Одна попытка привязки; IntegrityError — ту же привязку параллельно создаёт другой запрос"""
    with transaction.atomic():
        account = VkAccount.objects.select_for_update().select_related('user').filter(vk_id=vk_id).first()
        if account is not None:
            if account.user_id == user.pk:
                return
            placeholder = account.user
            if not is_placeholder(placeholder):
                logger.warning('VK ID %s already belongs to user %s', vk_id, placeholder.pk)
                return
            transfer_ownership(placeholder, user)
            placeholder.delete()
            logger.info('Pre-created user %s merged into %s', vk_id, user.pk)
        # У пользователя мог быть другой VK ID: в Keycloak привязали новый аккаунт
        VkAccount.objects.update_or_create(user=user, defaults={'vk_id': vk_id})


def link_vk_account(user, vk_id):
    """
    Запоминает VK ID вошедшего пользователя. Если под этим VK ID был заранее заведён другой
    пользователь, который ещё не входил, его объекты переходят к вошедшему, а запись удаляется.
    """
    if vk_id is None:
        return
    for _ in range(LINK_ATTEMPTS):
        try:
            return _try_link(user, vk_id)
        except IntegrityError:
            # Пользователя с этим VK ID завели или привязали в этот же момент — смотрим заново
            logger.info('VK ID %s is being linked concurrently', vk_id)
    logger.error('Failed to link VK ID %s to user %s', vk_id, user.pk)


def _find_registered(vk_id):
    """Пользователь Langed, который уже входил через ВКонтакте с этим VK ID (или None)"""
    alias = settings.VK_IDP_ALIAS
    if not alias:
        return None
    try:
        sub = keycloak.find_user_id_by_idp(alias, str(vk_id))
    except keycloak.KeycloakError as exc:
        logger.warning('Failed to look up VK ID %s: %s', vk_id, exc)
        return None
    identity = KeycloakIdentity.objects.select_related('user').filter(sub=sub).first() if sub else None
    return identity.user if identity else None


def get_or_precreate(vk_id, first_name, last_name):
    """
    Пользователь с этим VK ID: уже известный, уже входивший или новый, заведённый заранее.
    Возвращает (пользователь, создан ли сейчас).
    """
    account = VkAccount.objects.select_related('user').filter(vk_id=vk_id).first()
    if account:
        return account.user, False
    registered = _find_registered(vk_id)
    try:
        with transaction.atomic():
            if registered:
                VkAccount.objects.update_or_create(user=registered, defaults={'vk_id': vk_id})
                return registered, False
            username = f'vk{vk_id}'
            suffix = 2
            while User.objects.filter(username=username).exists():
                username = f'vk{vk_id}-{suffix}'
                suffix += 1
            user = User.objects.create_user(username=username, first_name=first_name, last_name=last_name)
            VkAccount.objects.create(user=user, vk_id=vk_id)
            return user, True
    except IntegrityError:
        # Того же человека только что завёл другой администратор
        return VkAccount.objects.select_related('user').get(vk_id=vk_id).user, False
