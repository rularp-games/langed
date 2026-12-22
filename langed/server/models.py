from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from auditlog.registry import auditlog

from .sorting import SORT_NAME_LENGTH, SortNameMixin


def event_local_date(value, convention_event):
    """Дата (без времени) в часовом поясе города проведения конвента"""
    import pytz
    try:
        return value.astimezone(pytz.timezone(convention_event.city.timezone)).date()
    except Exception:
        return value.date()


def date_outside_event_error(value, convention_event, subject):
    """
    Текст ошибки, если дата не попадает в даты проведения конвента (иначе None).
    Сравнение — в часовом поясе города проведения. subject — «прогона» или «события».
    """
    local_date = event_local_date(value, convention_event)
    if convention_event.date_start <= local_date <= convention_event.date_end:
        return None
    return (
        f'Дата {subject} ({local_date.strftime("%d.%m.%Y")}) должна быть в пределах дат '
        f'проведения конвента ({convention_event.date_start.strftime("%d.%m.%Y")} — '
        f'{convention_event.date_end.strftime("%d.%m.%Y")})'
    )


class Region(models.Model):
    """Модель региона"""
    
    name = models.CharField(max_length=255, verbose_name='Название')
    
    class Meta:
        verbose_name = 'Регион'
        verbose_name_plural = 'Регионы'
        ordering = ['name']

    def __str__(self):
        return self.name


class City(models.Model):
    """Модель города"""
    
    TIMEZONE_CHOICES = [
        ('Europe/Kaliningrad', 'Калининград (UTC+2)'),
        ('Europe/Moscow', 'Москва (UTC+3)'),
        ('Europe/Samara', 'Самара (UTC+4)'),
        ('Asia/Yekaterinburg', 'Екатеринбург (UTC+5)'),
        ('Asia/Omsk', 'Омск (UTC+6)'),
        ('Asia/Krasnoyarsk', 'Красноярск (UTC+7)'),
        ('Asia/Irkutsk', 'Иркутск (UTC+8)'),
        ('Asia/Yakutsk', 'Якутск (UTC+9)'),
        ('Asia/Vladivostok', 'Владивосток (UTC+10)'),
        ('Asia/Magadan', 'Магадан (UTC+11)'),
        ('Asia/Kamchatka', 'Камчатка (UTC+12)'),
    ]
    
    name = models.CharField(max_length=255, verbose_name='Название')
    region = models.ForeignKey(
        Region,
        on_delete=models.PROTECT,
        related_name='cities',
        verbose_name='Регион',
        null=True,
        blank=True
    )
    timezone = models.CharField(
        max_length=50,
        choices=TIMEZONE_CHOICES,
        default='Europe/Moscow',
        verbose_name='Часовой пояс'
    )
    
    class Meta:
        verbose_name = 'Город'
        verbose_name_plural = 'Города'
        ordering = ['name']

    def __str__(self):
        if self.region:
            return f'{self.name} ({self.region.name})'
        return self.name


class Game(SortNameMixin, models.Model):
    """Модель игры"""

    # Тип игры: кабинетная ролевая, настольная ролевая или другое (настольные, карточные, спектакли)
    KIND_CHOICES = [
        ('larp', 'КРИ'),
        ('ttrpg', 'НРИ'),
        ('other', 'Другое'),
    ]
    DEFAULT_KIND = 'larp'
    
    name = models.CharField(max_length=255, verbose_name='Название')
    # Ключ естественной сортировки по названию (см. server.sorting), считается при сохранении
    sort_name = models.CharField(max_length=SORT_NAME_LENGTH, blank=True, editable=False, db_index=True)
    kind = models.CharField(
        max_length=10,
        choices=KIND_CHOICES,
        default=DEFAULT_KIND,
        db_index=True,
        verbose_name='Тип'
    )
    creators = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='games',
        verbose_name='Создатели',
        blank=True
    )
    poster = models.ImageField(
        upload_to='games/posters/',
        blank=True,
        null=True,
        verbose_name='Постер'
    )
    announcement = models.TextField(blank=True, verbose_name='Анонс')
    red_flags = models.TextField(blank=True, verbose_name='Красные флаги')
    authors_text = models.TextField(
        blank=True,
        verbose_name='Авторы (текстом)',
        help_text='Авторы, ещё не зарегистрированные на портале: «Имя Фамилия (ссылка), …»'
    )
    source_url = models.URLField(max_length=500, blank=True, verbose_name='Источник')
    age_rating = models.CharField(
        max_length=3,
        blank=True,
        choices=[(value, value) for value in ('0+', '6+', '12+', '13+', '14+', '16+', '18+', '21+')],
        verbose_name='Возрастной рейтинг'
    )

    # Состав игры: null — не указано (нет ограничения)
    players_min = models.PositiveIntegerField(null=True, blank=True, verbose_name='Минимум игроков')
    players_max = models.PositiveIntegerField(null=True, blank=True, verbose_name='Максимум игроков')

    female_roles_min = models.PositiveIntegerField(null=True, blank=True, verbose_name='Минимум женских ролей')
    female_roles_max = models.PositiveIntegerField(null=True, blank=True, verbose_name='Максимум женских ролей')

    male_roles_min = models.PositiveIntegerField(null=True, blank=True, verbose_name='Минимум мужских ролей')
    male_roles_max = models.PositiveIntegerField(null=True, blank=True, verbose_name='Максимум мужских ролей')

    technicians = models.PositiveIntegerField(default=0, verbose_name='Игротехники')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Игра'
        verbose_name_plural = 'Игры'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def clean(self):
        # Сравниваем только заполненные границы: null — не указано
        ranges = (
            ('players', 'Минимум игроков не может быть больше максимума'),
            ('female_roles', 'Минимум женских ролей не может быть больше максимума'),
            ('male_roles', 'Минимум мужских ролей не может быть больше максимума'),
        )
        for prefix, message in ranges:
            low = getattr(self, f'{prefix}_min')
            high = getattr(self, f'{prefix}_max')
            if low is not None and high is not None and low > high:
                raise ValidationError(message)


class Convention(SortNameMixin, models.Model):
    """Модель конвента"""
    
    name = models.CharField(max_length=255, verbose_name='Название')
    # Ключ естественной сортировки по названию (см. server.sorting), считается при сохранении
    sort_name = models.CharField(max_length=SORT_NAME_LENGTH, blank=True, editable=False, db_index=True)
    organizers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='organized_conventions',
        verbose_name='Организаторы',
        blank=True
    )
    description = models.TextField(blank=True, verbose_name='Описание')
    source_url = models.URLField(max_length=500, blank=True, verbose_name='Источник')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Конвент'
        verbose_name_plural = 'Конвенты'
        ordering = ['sort_name']

    def __str__(self):
        return self.name


class ConventionLink(models.Model):
    """Модель внешней ссылки конвента"""
    
    LINK_TYPE_CHOICES = [
        ('vk', 'ВКонтакте'),
        ('telegram', 'Telegram'),
        ('website', 'Сайт'),
        ('discord', 'Discord'),
        ('youtube', 'YouTube'),
        ('other', 'Другое'),
    ]
    
    convention = models.ForeignKey(
        Convention,
        on_delete=models.CASCADE,
        related_name='links',
        verbose_name='Конвент'
    )
    url = models.URLField(max_length=500, verbose_name='URL')
    link_type = models.CharField(
        max_length=20,
        choices=LINK_TYPE_CHOICES,
        default='other',
        verbose_name='Тип ссылки'
    )
    title = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Название',
        help_text='Опциональное название ссылки (если не указано, используется тип)'
    )
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Ссылка конвента'
        verbose_name_plural = 'Ссылки конвентов'
        ordering = ['link_type', 'title']

    def __str__(self):
        return f'{self.convention.name} — {self.get_link_type_display()}'
    
    def get_display_title(self):
        """Возвращает название для отображения"""
        return self.title if self.title else self.get_link_type_display()


class ConventionEvent(models.Model):
    """Модель проведения конвента"""
    
    convention = models.ForeignKey(
        Convention,
        on_delete=models.CASCADE,
        related_name='events',
        verbose_name='Конвент'
    )
    organizers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='organized_convention_events',
        verbose_name='Организаторы',
        blank=True
    )
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name='convention_events',
        verbose_name='Город'
    )
    venue = models.ForeignKey(
        'Venue',
        on_delete=models.SET_NULL,
        related_name='convention_events',
        verbose_name='Площадка',
        null=True,
        blank=True
    )
    date_start = models.DateField(verbose_name='Дата начала')
    date_end = models.DateField(verbose_name='Дата окончания')
    
    # Поля регистрации участников
    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Лимит участников',
        help_text='Максимальное количество участников (если не указано — без ограничений)'
    )
    registration_open = models.BooleanField(
        default=False,
        verbose_name='Регистрация открыта'
    )
    source_url = models.URLField(max_length=500, blank=True, verbose_name='Источник')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Проведение конвента'
        verbose_name_plural = 'Проведения конвентов'
        ordering = ['date_start']

    def __str__(self):
        return f'{self.convention.name} — {self.city.name} ({self.date_start.strftime("%d.%m.%Y")} - {self.date_end.strftime("%d.%m.%Y")})'

    def clean(self):
        if self.date_start > self.date_end:
            raise ValidationError('Дата начала не может быть позже даты окончания')
    
    def get_confirmed_registrations_count(self):
        """Возвращает количество подтверждённых регистраций"""
        return self.event_registrations.filter(status='confirmed').count()
    
    def get_pending_registrations_count(self):
        """Возвращает количество ожидающих регистраций"""
        return self.event_registrations.filter(status='pending').count()
    
    def get_available_slots(self):
        """Возвращает количество свободных мест (None если без ограничений)"""
        if self.capacity is None:
            return None
        confirmed = self.get_confirmed_registrations_count()
        return max(0, self.capacity - confirmed)
    
    def is_full(self):
        """Проверяет, заполнен ли конвент"""
        if self.capacity is None:
            return False
        return self.get_available_slots() == 0


class Venue(SortNameMixin, models.Model):
    """Модель площадки (место проведения)"""
    
    name = models.CharField(max_length=255, verbose_name='Название')
    # Ключ естественной сортировки по названию (см. server.sorting), считается при сохранении
    sort_name = models.CharField(max_length=SORT_NAME_LENGTH, blank=True, editable=False, db_index=True)
    address = models.TextField(blank=True, verbose_name='Адрес')
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name='venues',
        verbose_name='Город'
    )
    description = models.TextField(blank=True, verbose_name='Описание')
    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Вместимость'
    )
    # Кто добавил площадку на портал: правит её и помещения наравне с организаторами
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='created_venues',
        verbose_name='Создатель'
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Площадка'
        verbose_name_plural = 'Площадки'
        ordering = ['sort_name']

    def __str__(self):
        return f'{self.name} ({self.city.name})'


class Room(models.Model):
    """Модель помещения на площадке"""
    
    venue = models.ForeignKey(
        Venue,
        on_delete=models.CASCADE,
        related_name='rooms',
        verbose_name='Площадка'
    )
    name = models.CharField(max_length=255, verbose_name='Название')
    blackbox = models.BooleanField(default=False, verbose_name='Blackbox')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Помещение'
        verbose_name_plural = 'Помещения'
        ordering = ['name']

    def __str__(self):
        blackbox_mark = ' [blackbox]' if self.blackbox else ''
        return f'{self.name}{blackbox_mark} — {self.venue.name}'


class Run(models.Model):
    """Модель прогона (сеанс игры)"""
    
    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name='runs',
        verbose_name='Игра'
    )
    masters = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='runs',
        verbose_name='Мастера',
        blank=True
    )
    date = models.DateTimeField(verbose_name='Дата и время прогона')
    duration = models.PositiveIntegerField(
        default=180,
        verbose_name='Продолжительность (минут)',
        help_text='Продолжительность прогона в минутах'
    )
    city = models.ForeignKey(
        City,
        on_delete=models.PROTECT,
        related_name='runs',
        verbose_name='Город'
    )
    rooms = models.ManyToManyField(
        Room,
        related_name='runs',
        verbose_name='Помещения',
        blank=True
    )
    convention_event = models.ForeignKey(
        ConventionEvent,
        on_delete=models.SET_NULL,
        related_name='scheduled_runs',
        verbose_name='Проведение конвента',
        null=True,
        blank=True
    )
    max_players = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Максимум игроков',
        help_text='Если не указано, берётся из игры'
    )
    registration_open = models.BooleanField(
        default=True,
        verbose_name='Регистрация открыта'
    )
    # Отменённый прогон не удаляется: записавшиеся видят отмену и причину, заявки сохраняются
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='Отменён')
    cancel_reason = models.CharField(max_length=500, blank=True, verbose_name='Причина отмены')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Прогон'
        verbose_name_plural = 'Прогоны'
        ordering = ['date']

    def __str__(self):
        return f'{self.game.name} — {self.city.name} ({self.date.strftime("%d.%m.%Y %H:%M")})'
    
    def clean(self):
        # Проверяем, что дата прогона попадает в даты проведения конвента
        # (в часовом поясе города проведения)
        if self.convention_event and self.date:
            error = date_outside_event_error(self.date, self.convention_event, 'прогона')
            if error:
                raise ValidationError(error)
    
    def get_max_players(self):
        """
        Максимальное количество игроков для этого прогона: лимит прогона, иначе максимум игры.
        None — лимита нет (в игре максимум не указан).
        """
        if self.max_players is not None:
            return self.max_players
        return self.game.players_max
    
    def get_registered_count(self):
        """Возвращает количество зарегистрированных игроков"""
        return self.registrations.filter(
            status__in=['confirmed', 'pending'],
            is_technician=False
        ).count()
    
    def get_available_slots(self):
        """Возвращает количество свободных мест (None, если лимита нет)"""
        max_players = self.get_max_players()
        if max_players is None:
            return None
        registered = self.get_registered_count()
        return max(0, max_players - registered)
    
    def is_full(self):
        """Проверяет, заполнен ли прогон (без лимита — никогда)"""
        return self.get_available_slots() == 0


class CommonEvent(models.Model):
    """Модель общего события расписания (ужин, завтрак, заезд и т.п.)
    
    Общие события отображаются во всех помещениях площадки.
    """
    
    convention_event = models.ForeignKey(
        ConventionEvent,
        on_delete=models.CASCADE,
        related_name='common_events',
        verbose_name='Проведение конвента'
    )
    name = models.CharField(max_length=255, verbose_name='Название')
    date = models.DateTimeField(verbose_name='Дата и время начала')
    duration = models.PositiveIntegerField(
        default=60,
        verbose_name='Продолжительность (минут)',
        help_text='Продолжительность события в минутах'
    )
    description = models.TextField(blank=True, verbose_name='Описание')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Общее событие'
        verbose_name_plural = 'Общие события'
        ordering = ['date']

    def __str__(self):
        return f'{self.name} — {self.date.strftime("%d.%m.%Y %H:%M")}'
    
    def clean(self):
        # Проверяем, что дата события попадает в даты проведения конвента
        # (в часовом поясе города проведения)
        if self.convention_event and self.date:
            error = date_outside_event_error(self.date, self.convention_event, 'события')
            if error:
                raise ValidationError(error)


class Registration(models.Model):
    """Модель регистрации игрока на прогон"""
    
    ROLE_CHOICES = [
        ('any', 'Любая'),
        ('female', 'Женская'),
        ('male', 'Мужская'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Ожидает подтверждения'),
        ('confirmed', 'Подтверждена'),
        ('rejected', 'Отклонена'),
        ('cancelled', 'Отменена'),
        ('waitlist', 'В листе ожидания'),
    ]
    
    run = models.ForeignKey(
        Run,
        on_delete=models.CASCADE,
        related_name='registrations',
        verbose_name='Прогон'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='registrations',
        verbose_name='Пользователь'
    )
    role_preference = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='any',
        verbose_name='Предпочтение по роли'
    )
    is_technician = models.BooleanField(
        default=False,
        verbose_name='Игротехник'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус'
    )
    comment = models.TextField(
        blank=True,
        verbose_name='Комментарий',
        help_text='Дополнительная информация от игрока'
    )
    contact = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        verbose_name='Контакт',
        help_text='Как связаться с человеком — видят только те, кто отвечает на заявку. '
                  'Пусто — не захотел указывать, NULL — заявка подана до появления поля'
    )
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата регистрации')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Регистрация'
        verbose_name_plural = 'Регистрации'
        ordering = ['created_at']
        unique_together = ['run', 'user']

    def __str__(self):
        role_info = ' (игротехник)' if self.is_technician else ''
        return f'{self.user.username} → {self.run.game.name}{role_info}'
    
    def clean(self):
        # Проверяем, что пользователь не является мастером этого прогона
        if hasattr(self, 'run') and hasattr(self, 'user'):
            if self.run.masters.filter(id=self.user.id).exists():
                raise ValidationError('Мастер не может зарегистрироваться как игрок на свой прогон')
            
            # Если прогон привязан к проведению конвента, проверяем подтверждённую регистрацию
            if self.run.convention_event:
                has_confirmed_registration = ConventionEventRegistration.objects.filter(
                    convention_event=self.run.convention_event,
                    user=self.user,
                    status='confirmed'
                ).exists()
                if not has_confirmed_registration:
                    raise ValidationError(
                        'Записаться на игры конвента могут только подтверждённые участники конвента'
                    )


class ConventionEventRegistration(models.Model):
    """Модель регистрации участника на проведение конвента"""
    
    STATUS_CHOICES = [
        ('pending', 'Ожидает подтверждения'),
        ('confirmed', 'Подтверждена'),
        ('rejected', 'Отклонена'),
        ('cancelled', 'Отменена'),
    ]
    
    convention_event = models.ForeignKey(
        ConventionEvent,
        on_delete=models.CASCADE,
        related_name='event_registrations',
        verbose_name='Проведение конвента'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='convention_event_registrations',
        verbose_name='Пользователь'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус'
    )
    comment = models.TextField(
        blank=True,
        verbose_name='Комментарий',
        help_text='Дополнительная информация от участника'
    )
    contact = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        verbose_name='Контакт',
        help_text='Как связаться с человеком — видят только те, кто отвечает на заявку. '
                  'Пусто — не захотел указывать, NULL — заявка подана до появления поля'
    )
    admin_comment = models.TextField(
        blank=True,
        verbose_name='Комментарий организатора',
        help_text='Заметка организатора (не видна участнику)'
    )
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата регистрации')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Регистрация на конвент'
        verbose_name_plural = 'Регистрации на конвент'
        ordering = ['created_at']
        unique_together = ['convention_event', 'user']

    def __str__(self):
        return f'{self.user.username} → {self.convention_event.convention.name} ({self.get_status_display()})'


class KeycloakIdentity(models.Model):
    """Привязка пользователя Langed к учётной записи Keycloak (claim sub)"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='keycloak_identity',
        verbose_name='Пользователь'
    )
    sub = models.CharField(
        max_length=255,
        unique=True,
        verbose_name='Keycloak ID (sub)'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата привязки')

    class Meta:
        verbose_name = 'Учётная запись Keycloak'
        verbose_name_plural = 'Учётные записи Keycloak'

    def __str__(self):
        return f'{self.user.username} ({self.sub})'


class VkAccount(models.Model):
    """
    VK ID пользователя. У заведённых заранее его указывает администратор, у остальных
    он запоминается при входе. По нему пользователь при первом входе получает свои объекты.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='vk_account',
        verbose_name='Пользователь'
    )
    vk_id = models.PositiveBigIntegerField(
        unique=True,
        verbose_name='VK ID',
        help_text='Число из адреса профиля: vk.com/id123456 → 123456'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата привязки')

    class Meta:
        verbose_name = 'Аккаунт ВКонтакте'
        verbose_name_plural = 'Аккаунты ВКонтакте'

    def __str__(self):
        return f'{self.user.username} (id{self.vk_id})'


# Регистрация моделей для аудита (логирование изменений)
auditlog.register(Region)
auditlog.register(City)
auditlog.register(Game, m2m_fields={'creators'})
auditlog.register(Convention, m2m_fields={'organizers'})
auditlog.register(ConventionLink)
auditlog.register(ConventionEvent, m2m_fields={'organizers'})
auditlog.register(Venue)
auditlog.register(Room)
auditlog.register(Run, m2m_fields={'masters', 'rooms'})
auditlog.register(CommonEvent)
auditlog.register(Registration)
auditlog.register(ConventionEventRegistration)
auditlog.register(VkAccount)
