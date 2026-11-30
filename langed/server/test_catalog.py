"""
Тесты каталога: поиск игр по названию, авторам и анонсу, счётчик всех типов,
естественная сортировка по названию у игр, конвентов и площадок
"""
from importlib import import_module

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import City, Convention, Game, Venue
from .sorting import natural_sort_key

User = get_user_model()


def ids(response):
    return [item['id'] for item in response.data['results']]


def names(response):
    return [item['name'] for item in response.data['results']]


class GameSearchTests(TestCase):
    """Поиск игр: название, затем авторы и создатели, затем анонс"""

    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create(username='mokhov', first_name='Леонид', last_name='Мохов')
        cls.nameless = User.objects.create(username='Звездочёт')
        cls.by_name = Game.objects.create(name='Мохов и сыновья', kind='ttrpg')
        cls.by_announcement = Game.objects.create(name='Подземка', announcement='По мотивам рассказов Мохова')
        cls.by_text = Game.objects.create(name='Солнце', authors_text='Авторы: Леонид Мохов (https://vk.com/id1)')
        cls.by_creator = Game.objects.create(name='Тёмный лес')
        cls.by_creator.creators.add(cls.author)
        cls.by_username = Game.objects.create(name='Обсерватория')
        cls.by_username.creators.add(cls.nameless)
        cls.unrelated = Game.objects.create(name='Другая игра', announcement='Ничего общего')

    def setUp(self):
        self.client = APIClient()

    def search(self, query, **params):
        return self.client.get('/api/games/', {'search': query, **params})

    def test_matches_authors_creators_and_announcement(self):
        response = self.search('мохов')
        self.assertEqual(response.data['count'], 4)
        self.assertNotIn(self.unrelated.id, ids(response))

    def test_rank_name_then_authors_then_announcement(self):
        response = self.search('МОХОВ')
        found = ids(response)
        self.assertEqual(found[0], self.by_name.id)
        self.assertEqual(set(found[1:3]), {self.by_text.id, self.by_creator.id})
        self.assertEqual(found[3], self.by_announcement.id)

    def test_rank_keeps_requested_order_inside_groups(self):
        response = self.search('мохов', ordering='name')
        self.assertEqual(
            ids(response), [self.by_name.id, self.by_text.id, self.by_creator.id, self.by_announcement.id]
        )
        response = self.search('мохов', ordering='-name')
        self.assertEqual(
            ids(response), [self.by_name.id, self.by_creator.id, self.by_text.id, self.by_announcement.id]
        )

    def test_creator_full_name_and_yo(self):
        self.assertEqual(set(ids(self.search('леонид мохов'))), {self.by_text.id, self.by_creator.id})
        self.assertEqual(ids(self.search('темный')), [self.by_creator.id])

    def test_username_only_when_name_is_empty(self):
        self.assertEqual(ids(self.search('звездочет')), [self.by_username.id])
        # У создателя с именем логин не ищется: на сайте показывается имя
        self.assertNotIn(self.by_creator.id, ids(self.search('mokhov')))

    def test_creator_match_does_not_duplicate_games(self):
        coauthor = User.objects.create(username='co', first_name='Анна', last_name='Мохова')
        self.by_creator.creators.add(coauthor)
        response = self.search('мохов')
        self.assertEqual(response.data['count'], 4)
        self.assertEqual(len(ids(response)), 4)

    def test_total_all_with_kind_filter(self):
        response = self.search('мохов', kind='larp')
        self.assertEqual(response.data['count'], 3)
        self.assertEqual(response.data['total_all'], 4)
        response = self.client.get('/api/games/', {'kind': 'ttrpg'})
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['total_all'], Game.objects.count())

    def test_no_total_all_without_kind_filter(self):
        response = self.client.get('/api/games/')
        self.assertNotIn('total_all', response.data)
        self.assertEqual(response.data['count'], Game.objects.count())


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
