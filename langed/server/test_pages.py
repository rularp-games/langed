"""
Тесты страниц SPA: статусы ответа, заголовок и описание страницы, Open Graph, экранирование
"""
import html
import re
import shutil
import tempfile
from datetime import date, datetime, timezone as dt_timezone
from pathlib import Path

from django.test import TestCase, override_settings

from .models import City, Convention, ConventionEvent, Game, Run, Venue
from .pages import format_date_range

INDEX_HTML = '''<!DOCTYPE html>
<html lang="ru">
  <head>
    <meta charset="utf-8" />
    <title>Langed — кабинетные ролевые игры</title>
    <meta
      name="description"
      content="Langed — каталог кабинетных ролевых игр, афиша прогонов, конвенты и площадки."
    />
    <script type="module" crossorigin src="/assets/index-abc.js"></script>
  </head>
  <body>
    <div id="app"></div>
  </body>
</html>
'''


def meta(response, attribute, name):
    """Значение content тега <meta attribute="name"> (None, если тега нет)"""
    text = response.content.decode()
    matches = re.findall(rf'<meta {attribute}="{re.escape(name)}" content="([^"]*)" />', text)
    if not matches:
        return None
    assert len(matches) == 1, f'{name} встречается {len(matches)} раз'
    return html.unescape(matches[0])


def title(response):
    matches = re.findall(r'<title>(.*?)</title>', response.content.decode(), re.S)
    assert len(matches) == 1, matches
    return html.unescape(matches[0])


class SpaPagesTests(TestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.frontend_dir = Path(tempfile.mkdtemp())
        index = cls.frontend_dir / 'index.html'
        index.write_text(INDEX_HTML, encoding='utf-8')
        cls.settings_override = override_settings(SPA_INDEX_FILES=[cls.frontend_dir / 'missing.html', index])
        cls.settings_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.settings_override.disable()
        shutil.rmtree(cls.frontend_dir, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        cls.city = City.objects.create(name='Москва', timezone='Europe/Moscow')
        cls.game = Game.objects.create(
            name='Звёзды, огонь и лёд',
            announcement='Анонс   игры\nв несколько строк. ' + 'слово ' * 100,
            poster='games/posters/stars.png',
        )
        cls.game_plain = Game.objects.create(name='Без анонса', kind='ttrpg')
        cls.game_run = Run.objects.create(
            game=cls.game, city=cls.city, date=datetime(2026, 12, 5, 16, 0, tzinfo=dt_timezone.utc),
        )
        cls.convention = Convention.objects.create(name='Кабинетко-Уикенд', description='Фестиваль камерных игр')
        cls.venue = Venue.objects.create(
            name='Лофт', address='ул. Ленина, 1', city=cls.city, description='Два зала',
        )
        cls.event = ConventionEvent.objects.create(
            convention=cls.convention, city=cls.city, venue=cls.venue,
            date_start=date(2026, 12, 4), date_end=date(2026, 12, 6),
        )

    def test_status_codes(self):
        ok = [
            '/', '/games', '/games/', '/Games', '/games/new', f'/games/{self.game.id}',
            f'/games/{self.game.id}/edit', '/runs/new', f'/runs/{self.game_run.id}', f'/runs/{self.game_run.id}/edit',
            '/conventions', '/conventions/new', f'/conventions/{self.convention.id}',
            f'/conventions/{self.convention.id}/edit', f'/events/{self.event.id}', f'/events/{self.event.id}/edit',
            f'/schedule/{self.event.id}', f'/schedule/{self.event.id}/edit',
            '/venues', '/venues/new', f'/venues/{self.venue.id}', f'/venues/{self.venue.id}/edit',
            '/cities', '/profile', '/roadmap', '/games?search=звезды',
        ]
        for path in ok:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response['Content-Type'].startswith('text/html'))
                self.assertIn('no-cache', response['Cache-Control'])
        not_found = [
            '/games/999999', '/games/999999/edit', '/runs/999999', '/conventions/999999',
            '/events/999999', '/schedule/999999', '/venues/999999', '/venues/999999/edit',
            '/games/abc', '/games/1/2', '/nothing', '/games/new/edit', '/games/99999999999999999999',
        ]
        for path in not_found:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)
                self.assertIn('no-cache', response['Cache-Control'])

    def test_not_found_renders_spa(self):
        response = self.client.get('/nothing')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(title(response), 'Страница не найдена — Langed')
        response = self.client.get('/games/999999')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(title(response), 'Игра не найдена — Langed')
        content = response.content.decode()
        self.assertIn('<div id="app"></div>', content)
        self.assertIn('/assets/index-abc.js', content)

    def test_entity_not_found_titles(self):
        cases = {
            '/games/999999': 'Игра не найдена',
            '/games/999999/edit': 'Игра не найдена',
            '/runs/999999': 'Прогон не найден',
            '/conventions/999999': 'Конвент не найден',
            '/events/999999': 'Проведение не найдено',
            '/schedule/999999': 'Проведение не найдено',
            '/venues/999999/edit': 'Площадка не найдена',
            '/games/99999999999999999999': 'Страница не найдена',
        }
        for path, expected in cases.items():
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(title(response), f'{expected} — Langed')

    def test_game_meta(self):
        response = self.client.get(f'/games/{self.game.id}', HTTP_HOST='langed.example')
        self.assertEqual(title(response), 'Звёзды, огонь и лёд — Langed')
        self.assertEqual(meta(response, 'property', 'og:title'), 'Звёзды, огонь и лёд')
        description = meta(response, 'name', 'description')
        self.assertTrue(description.startswith('Анонс игры в несколько строк. слово'))
        self.assertLessEqual(len(description), 201)
        self.assertEqual(meta(response, 'property', 'og:description'), description)
        self.assertEqual(meta(response, 'property', 'og:image'), 'http://langed.example/media/games/posters/stars.png')
        self.assertEqual(meta(response, 'property', 'og:url'), f'http://langed.example/games/{self.game.id}')
        self.assertEqual(meta(response, 'property', 'og:type'), 'website')
        self.assertEqual(meta(response, 'name', 'twitter:card'), 'summary_large_image')
        # Исходные заголовок и описание index.html заменены
        self.assertNotIn('кабинетные ролевые игры</title>', response.content.decode())
        self.assertNotIn('каталог кабинетных ролевых игр, афиша', response.content.decode())

    def test_absolute_urls_follow_proxy_headers(self):
        response = self.client.get(
            f'/games/{self.game.id}?utm=1', HTTP_X_FORWARDED_PROTO='https', HTTP_X_FORWARDED_HOST='langed.example',
        )
        self.assertEqual(meta(response, 'property', 'og:url'), f'https://langed.example/games/{self.game.id}')
        self.assertEqual(meta(response, 'property', 'og:image'), 'https://langed.example/media/games/posters/stars.png')

    def test_game_without_poster_and_announcement(self):
        response = self.client.get(f'/games/{self.game_plain.id}')
        self.assertIsNone(meta(response, 'property', 'og:image'))
        self.assertEqual(meta(response, 'name', 'twitter:card'), 'summary')
        self.assertEqual(meta(response, 'name', 'description'), 'НРИ «Без анонса» в каталоге Langed.')

    def test_run_meta(self):
        response = self.client.get(f'/runs/{self.game_run.id}')
        # 16:00 UTC — 19:00 в Москве
        self.assertEqual(title(response), 'Звёзды, огонь и лёд — 5 декабря 2026, 19:00 — Langed')
        self.assertTrue(meta(response, 'name', 'description').startswith('5 декабря 2026, 19:00, Москва. Анонс игры'))
        self.assertTrue(meta(response, 'property', 'og:image').endswith('/media/games/posters/stars.png'))

    def test_convention_event_and_venue_meta(self):
        response = self.client.get(f'/conventions/{self.convention.id}')
        self.assertEqual(title(response), 'Кабинетко-Уикенд — Langed')
        self.assertEqual(meta(response, 'name', 'description'), 'Фестиваль камерных игр')
        self.assertEqual(meta(response, 'name', 'twitter:card'), 'summary')

        response = self.client.get(f'/events/{self.event.id}')
        self.assertEqual(title(response), 'Кабинетко-Уикенд, 4–6 декабря 2026 — Langed')
        self.assertEqual(
            meta(response, 'name', 'description'), '4–6 декабря 2026, Москва, Лофт. Фестиваль камерных игр'
        )

        response = self.client.get(f'/venues/{self.venue.id}')
        self.assertEqual(title(response), 'Лофт — Langed')
        self.assertEqual(meta(response, 'name', 'description'), 'Москва, ул. Ленина, 1. Два зала')

    def test_edit_and_list_titles(self):
        cases = {
            f'/games/{self.game.id}/edit': 'Редактирование: Звёзды, огонь и лёд — Langed',
            f'/runs/{self.game_run.id}/edit': 'Редактирование: Звёзды, огонь и лёд — Langed',
            f'/conventions/{self.convention.id}/edit': 'Редактирование: Кабинетко-Уикенд — Langed',
            f'/events/{self.event.id}/edit': 'Редактирование: Кабинетко-Уикенд, 4–6 декабря 2026 — Langed',
            f'/venues/{self.venue.id}/edit': 'Редактирование: Лофт — Langed',
            '/runs/new': 'Новый прогон — Langed',
            '/venues/new': 'Новая площадка — Langed',
            '/': 'Афиша — Langed',
            '/games': 'Игры — Langed',
            '/conventions': 'Конвенты — Langed',
            '/venues': 'Площадки — Langed',
            '/games/new': 'Новая игра — Langed',
        }
        for path, expected in cases.items():
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(title(response), expected)
                self.assertIsNotNone(meta(response, 'name', 'description'))
                self.assertIsNotNone(meta(response, 'property', 'og:title'))

    def test_injected_values_are_escaped(self):
        game = Game.objects.create(
            name='</title><script>alert(1)</script>',
            announcement='"><img src=x onerror=alert(2)> & \\1 \\g<0>',
        )
        response = self.client.get(f'/games/{game.id}')
        content = response.content.decode()
        self.assertNotIn('<script>alert(1)</script>', content)
        self.assertNotIn('<img src=x', content)
        self.assertIn('&lt;/title&gt;&lt;script&gt;alert(1)&lt;/script&gt; — Langed</title>', content)
        self.assertIn('&quot;&gt;&lt;img src=x onerror=alert(2)&gt; &amp; \\1 \\g&lt;0&gt;', content)
        self.assertEqual(title(response), '</title><script>alert(1)</script> — Langed')
        self.assertEqual(meta(response, 'property', 'og:title'), '</title><script>alert(1)</script>')

    def test_api_and_service_paths_are_not_spa(self):
        self.assertEqual(self.client.get(f'/api/games/{self.game.id}/').status_code, 200)
        self.assertEqual(self.client.get('/api/games/999999/').status_code, 404)
        self.assertNotIn('text/html', self.client.get('/api/games/999999/')['Content-Type'])
        self.assertEqual(self.client.get('/admin/').status_code, 302)

    @override_settings(SPA_INDEX_FILES=[Path('/nonexistent/index.html')])
    def test_frontend_not_built(self):
        self.assertEqual(self.client.get('/games').status_code, 503)


class DateRangeFormatTests(TestCase):
    """Даты проведения — как formatDateRange() во frontend"""

    def test_format_date_range(self):
        self.assertEqual(format_date_range(date(2026, 12, 4), date(2026, 12, 4)), '4 декабря 2026')
        self.assertEqual(format_date_range(date(2026, 12, 4), date(2026, 12, 6)), '4–6 декабря 2026')
        self.assertEqual(format_date_range(date(2026, 11, 30), date(2026, 12, 2)), '30 ноября – 2 декабря 2026')
        self.assertEqual(
            format_date_range(date(2026, 12, 31), date(2027, 1, 2)), '31 декабря 2026 – 2 января 2027'
        )
