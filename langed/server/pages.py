"""
Страницы SPA: собранный index.html с заголовком, описанием и Open Graph конкретной страницы.

Адреса повторяют маршруты Vue Router (front/src/router/index.js). Если объекта нет или адрес
не совпадает ни с одним маршрутом, отдаётся та же SPA со статусом 404 — Vue покажет страницу
«не найдено» (или «Игра не найдена» и т. п. на странице объекта) с тем же заголовком вкладки.

Заголовки — как во frontend: «X — Langed» для просмотра, «Редактирование: X — Langed» для правки,
«Новая игра — Langed» для создания.
"""
import re
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from django.conf import settings
from django.http import HttpResponse
from django.utils.html import escape
from django.views.decorators.cache import never_cache

from .models import Convention, ConventionEvent, Game, Run, Venue
from .serializers import make_excerpt

SITE_NAME = 'Langed'
DEFAULT_TITLE = f'{SITE_NAME} — кабинетные ролевые игры'
DEFAULT_DESCRIPTION = 'Langed — каталог кабинетных ролевых игр, афиша прогонов, конвенты и площадки.'
NOT_FOUND_TITLE = 'Страница не найдена'

MONTHS_GENITIVE = (
    'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
    'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря',
)

TITLE_RE = re.compile(r'<title>.*?</title>', re.S | re.I)
DESCRIPTION_RE = re.compile(r'\s*<meta\s[^>]*name=["\']description["\'][^>]*>', re.S | re.I)
HEAD_END_RE = re.compile(r'</head>', re.I)


class PageNotFound(Exception):
    """Объекта страницы нет — ответ 404; title — заголовок вкладки («Игра не найдена»)"""

    def __init__(self, title=NOT_FOUND_TITLE):
        super().__init__(title)
        self.title = title


@dataclass
class PageMeta:
    title: str = ''
    description: str = ''
    image: str = ''


def format_title(title):
    """Заголовок вкладки — как formatTitle() во frontend (composables/usePageTitle.js)"""
    return f'{title} — {SITE_NAME}' if title else DEFAULT_TITLE


def format_date(value):
    """5 декабря 2026"""
    return f'{value.day} {MONTHS_GENITIVE[value.month - 1]} {value.year}'


def format_date_range(start, end):
    """Даты проведения — как formatDateRange() во frontend (utils/datetime.js)"""
    end = end or start
    if start == end:
        return format_date(start)
    if start.year != end.year:
        return f'{format_date(start)} – {format_date(end)}'
    if start.month != end.month:
        return f'{start.day} {MONTHS_GENITIVE[start.month - 1]} – {format_date(end)}'
    return f'{start.day}–{end.day} {MONTHS_GENITIVE[start.month - 1]} {start.year}'


def format_run_datetime(run):
    """Дата и время прогона в часовом поясе города: 5 декабря 2026, 19:00"""
    try:
        local = run.date.astimezone(ZoneInfo(run.city.timezone))
    except Exception:
        local = run.date
    return f'{format_date(local)}, {local:%H:%M}'


def describe(*parts):
    """Описание для превью: непустые части через пробел, без переносов, не длиннее ~200 символов"""
    return make_excerpt(' '.join(part for part in parts if part))


def poster_url(request, game):
    """Абсолютный адрес постера игры (или пустая строка)"""
    return request.build_absolute_uri(game.poster.url) if game.poster else ''


def get_or_not_found(queryset, pk, not_found_title):
    obj = queryset.filter(pk=pk).first()
    if obj is None:
        raise PageNotFound(not_found_title)
    return obj


def edit_title(title):
    """Заголовок страницы правки — как во frontend (usePageTitle на страницах редактирования)"""
    return f'Редактирование: {title}'


def game_page(request, pk, edit=False):
    game = get_or_not_found(Game.objects.all(), pk, 'Игра не найдена')
    if edit:
        return PageMeta(edit_title(game.name))
    kind = dict(Game.KIND_CHOICES).get(game.kind, '')
    return PageMeta(
        title=game.name,
        description=describe(game.announcement) or describe(f'{kind} «{game.name}» в каталоге {SITE_NAME}.'),
        image=poster_url(request, game),
    )


def run_page(request, pk, edit=False):
    run = get_or_not_found(Run.objects.select_related('game', 'city'), pk, 'Прогон не найден')
    if edit:
        return PageMeta(edit_title(run.game.name))
    when = format_run_datetime(run)
    return PageMeta(
        title=f'{"Отменён: " if run.cancelled_at else ""}{run.game.name} — {when}',
        description=describe(f'{when}, {run.city.name}.', run.game.announcement),
        image=poster_url(request, run.game),
    )


def convention_page(request, pk, edit=False):
    convention = get_or_not_found(Convention.objects.all(), pk, 'Конвент не найден')
    if edit:
        return PageMeta(edit_title(convention.name))
    return PageMeta(
        title=convention.name,
        description=describe(convention.description) or describe(f'Конвент «{convention.name}» на {SITE_NAME}.'),
    )


def event_page(request, pk, edit=False):
    event = get_or_not_found(
        ConventionEvent.objects.select_related('convention', 'city', 'venue'), pk, 'Проведение не найдено'
    )
    dates = format_date_range(event.date_start, event.date_end)
    if edit:
        return PageMeta(edit_title(f'{event.convention.name}, {dates}'))
    place = ', '.join(filter(None, [event.city.name, event.venue.name if event.venue else '']))
    return PageMeta(
        title=f'{event.convention.name}, {dates}',
        description=describe(f'{dates}, {place}.', event.convention.description),
    )


def venue_page(request, pk, edit=False):
    venue = get_or_not_found(Venue.objects.select_related('city'), pk, 'Площадка не найдена')
    if edit:
        return PageMeta(edit_title(venue.name))
    place = ', '.join(filter(None, [venue.city.name, venue.address.strip()]))
    return PageMeta(title=venue.name, description=describe(f'{place}.', venue.description))


def static_page(title, description=''):
    return lambda request: PageMeta(title, description)


def edit_page(handler):
    return lambda request, pk: handler(request, pk, edit=True)


ID = r'(?P<pk>[0-9]{1,18})'

# Маршруты Vue Router: регулярное выражение пути → функция, возвращающая PageMeta.
# Vue Router по умолчанию не различает регистр и допускает слэш в конце — здесь так же.
ROUTES = [
    (r'', static_page('Афиша', 'Афиша прогонов кабинетных ролевых игр и конвентов: ближайшие игры, '
                               'регистрация и расписание.')),
    (r'runs/new', static_page('Новый прогон')),
    (rf'runs/{ID}', run_page),
    (rf'runs/{ID}/edit', edit_page(run_page)),
    (r'games', static_page('Игры', 'Каталог кабинетных ролевых игр: анонсы, состав, авторы и прогоны.')),
    (r'games/new', static_page('Новая игра')),
    (rf'games/{ID}', game_page),
    (rf'games/{ID}/edit', edit_page(game_page)),
    (r'conventions', static_page('Конвенты', 'Конвенты кабинетных ролевых игр: проведения, '
                                             'расписание и регистрация.')),
    (r'conventions/new', static_page('Новый конвент')),
    (rf'conventions/{ID}', convention_page),
    (rf'conventions/{ID}/edit', edit_page(convention_page)),
    (rf'events/{ID}', event_page),
    (rf'events/{ID}/edit', edit_page(event_page)),
    (r'venues', static_page('Площадки', 'Площадки для кабинетных ролевых игр: адреса, помещения '
                                        'и вместимость.')),
    (r'venues/new', static_page('Новая площадка')),
    (rf'venues/{ID}', venue_page),
    (rf'venues/{ID}/edit', edit_page(venue_page)),
    (r'cities', static_page('Города')),
    (r'profile', static_page('Профиль')),
    (r'roadmap', static_page('Планы развития')),
    # Старые адреса расписания: SPA перенаправляет на страницы проведения
    (rf'schedule/{ID}', event_page),
    (rf'schedule/{ID}/edit', edit_page(event_page)),
]
ROUTES = [(re.compile(rf'/{pattern}/?', re.I), handler) for pattern, handler in ROUTES]


def resolve_page(request):
    """PageMeta страницы и статус ответа (200 или 404)"""
    for pattern, handler in ROUTES:
        match = pattern.fullmatch(request.path)
        if match:
            try:
                return handler(request, **match.groupdict()), 200
            except PageNotFound as error:
                return PageMeta(error.title), 404
    return PageMeta(NOT_FOUND_TITLE), 404


def meta_tags(request, page):
    """Теги head страницы; все значения экранируются"""
    title = format_title(page.title)
    description = page.description or DEFAULT_DESCRIPTION
    tags = [
        ('title', title),
        ('meta name="description"', description),
        ('meta property="og:type"', 'website'),
        ('meta property="og:site_name"', SITE_NAME),
        ('meta property="og:locale"', 'ru_RU'),
        ('meta property="og:title"', page.title or DEFAULT_TITLE),
        ('meta property="og:description"', description),
        ('meta property="og:url"', request.build_absolute_uri(request.path)),
    ]
    if page.image:
        tags.append(('meta property="og:image"', page.image))
    tags.append(('meta name="twitter:card"', 'summary_large_image' if page.image else 'summary'))

    lines = []
    for tag, value in tags:
        if tag == 'title':
            lines.append(f'<title>{escape(value)}</title>')
        else:
            lines.append(f'<{tag} content="{escape(value)}" />')
    return '\n    '.join(lines)


def render_index(html, tags):
    """index.html с тегами страницы вместо исходных <title> и описания"""
    html = DESCRIPTION_RE.sub('', html)
    if TITLE_RE.search(html):
        # Функция вместо строки замены: в тегах могут быть обратные слэши
        return TITLE_RE.sub(lambda match: tags, html, count=1)
    if HEAD_END_RE.search(html):
        return HEAD_END_RE.sub(lambda match: f'{tags}\n  </head>', html, count=1)
    return tags + html


def read_index():
    """Содержимое собранного index.html (None, если frontend не собран)"""
    for path in settings.SPA_INDEX_FILES:
        try:
            with open(path, encoding='utf-8') as file:
                return file.read()
        except FileNotFoundError:
            continue
    return None


@never_cache
def spa_page(request):
    """Отдаёт Vue.js SPA index.html с метаданными страницы"""
    html = read_index()
    if html is None:
        return HttpResponse(
            '<h1>Vue.js не собран</h1>'
            '<p>Выполните: <code>cd front && npm run build</code></p>',
            content_type='text/html',
            status=503
        )
    page, status = resolve_page(request)
    return HttpResponse(
        render_index(html, meta_tags(request, page)), content_type='text/html; charset=utf-8', status=status
    )
