"""
Тесты каталога: естественная сортировка по названию у игр, конвентов и площадок
"""
from importlib import import_module

from django.apps import apps as django_apps
from django.test import TestCase
from rest_framework.test import APIClient

from .models import City, Convention, Game, Venue
from .sorting import natural_sort_key


def names(response):
    return [item['name'] for item in response.data['results']]


class NaturalSortKeyTests(TestCase):

    def test_key(self):
        self.assertEqual(natural_sort_key('1000 журавликов'), '00000001000 журавликов')
        self.assertEqual(natural_sort_key('«Ёлка», Часть 2'), '1елка часть 0000000002')
        self.assertEqual(natural_sort_key('Alpha'), '2alpha')
        self.assertEqual(natural_sort_key('  '), '3')
        self.assertEqual(natural_sort_key('Ω'), '3ω')
        self.assertLessEqual(len(natural_sort_key('1 ' * 300)), 255)

    def test_order(self):
        titles = [
            'Beta', '1000 журавликов', 'ёжик', 'Alpha', '100 лет одиночества', 'Игра 10', 'игра 2', 'Елка',
            '«Звёзды»', 'Ящик', '2 мира',
        ]
        self.assertEqual(sorted(titles, key=natural_sort_key), [
            '2 мира', '100 лет одиночества', '1000 журавликов', 'ёжик', 'Елка', '«Звёзды»', 'игра 2', 'Игра 10',
            'Ящик', 'Alpha', 'Beta',
        ])


class NaturalSortApiTests(TestCase):
    """Сортировка по названию в API — по ключу sort_name, с правильной пагинацией"""

    TITLES = ['Beta', '1000 журавликов', 'Alpha', '100 лет одиночества', 'Ёжик', 'игра 10', 'Игра 2', 'Ель']
    EXPECTED = ['100 лет одиночества', '1000 журавликов', 'Ёжик', 'Ель', 'Игра 2', 'игра 10', 'Alpha', 'Beta']

    @classmethod
    def setUpTestData(cls):
        cls.city = City.objects.create(name='Москва')
        for title in cls.TITLES:
            Game.objects.create(name=title)
            Convention.objects.create(name=title)
            Venue.objects.create(name=title, city=cls.city)

    def setUp(self):
        self.client = APIClient()

    def pages(self, url, **params):
        result = []
        for page in (1, 2, 3):
            response = self.client.get(url, {'page': page, 'page_size': 3, **params})
            self.assertEqual(response.status_code, 200)
            result += names(response)
        return result

    def test_games(self):
        self.assertEqual(self.pages('/api/games/', ordering='name'), self.EXPECTED)
        self.assertEqual(self.pages('/api/games/', ordering='-name'), self.EXPECTED[::-1])

    def test_venues(self):
        self.assertEqual(self.pages('/api/venues/'), self.EXPECTED)

    def test_conventions_without_events(self):
        # Конвенты без проведений идут по названию
        self.assertEqual(self.pages('/api/conventions/'), self.EXPECTED)

    def test_rename_updates_key(self):
        game = Game.objects.get(name='Beta')
        game.name = '0 Начало'
        game.save(update_fields=['name'])
        game.refresh_from_db()
        self.assertEqual(game.sort_name, natural_sort_key('0 Начало'))
        self.assertEqual(self.pages('/api/games/', ordering='name')[0], '0 Начало')

    def test_data_migration_fills_existing_rows(self):
        Game.objects.update(sort_name='')
        Convention.objects.update(sort_name='')
        Venue.objects.update(sort_name='')
        migration = import_module('server.migrations.0031_sort_name')
        migration.fill_sort_name(django_apps, None)
        for model in (Game, Convention, Venue):
            for obj in model.objects.all():
                self.assertEqual(obj.sort_name, natural_sort_key(obj.name))
