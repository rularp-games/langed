"""Рабочее место мастера: счётчики заявок, роли в «моих» прогонах, мастера в расписании, авторы из текста"""
import datetime
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from server.management.commands.link_authors import parse_authors
from server.models import (
    City, Convention, ConventionEvent, ConventionEventRegistration, Game, Registration, Run, VkAccount,
)

User = get_user_model()


class MasterWorkflowTests(TestCase):
    def setUp(self):
        self.master, self.player, self.organizer, self.staff, *self.others = [
            User.objects.create_user(username=name) for name in ('master', 'player', 'organizer', 'staff', 'a', 'b', 'c')]
        self.staff.is_staff = True
        self.staff.save()
        self.city = City.objects.create(name='Пермь', timezone='Asia/Yekaterinburg')
        self.game = Game.objects.create(name='Игра', players_max=8)
        self.today = timezone.localdate()
        convention = Convention.objects.create(name='Конвент')
        convention.organizers.add(self.organizer)
        self.event = ConventionEvent.objects.create(
            convention=convention, city=self.city,
            date_start=self.today + datetime.timedelta(days=5), date_end=self.today + datetime.timedelta(days=6))
        self.run = self.make_run(days=3)
        self.run.masters.add(self.master)
        a, b, c = self.others
        Registration.objects.create(run=self.run, user=a, status='confirmed')
        Registration.objects.create(run=self.run, user=b, status='pending')
        Registration.objects.create(run=self.run, user=c, status='pending', is_technician=True)
        Registration.objects.create(run=self.run, user=self.player, status='rejected')

    def make_run(self, days, **kwargs):
        return Run.objects.create(
            game=self.game, city=self.city, date=timezone.now() + datetime.timedelta(days=days), **kwargs)

    def get(self, user, url, **params):
        self.client.logout()
        if user:
            self.client.force_login(user)
        response = self.client.get(url, params)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_counts_in_list_and_detail(self):
        for user, pending in ((self.master, 2), (self.staff, 2), (self.player, None), (None, None)):
            for data in (self.get(user, '/api/runs/')['results'][0], self.get(user, f'/api/runs/{self.run.pk}/')):
                with self.subTest(user=user, detail='registrations' in data):
                    self.assertEqual(data['registered_count'], 2)
                    self.assertEqual(data['confirmed_count'], 1)
                    self.assertEqual(data['pending_registrations_count'], pending)

    def test_pending_registrations_summary(self):
        past = self.make_run(days=-3)
        past.masters.add(self.master)
        Registration.objects.create(run=past, user=self.player)
        ConventionEventRegistration.objects.create(convention_event=self.event, user=self.player)

        self.assertEqual(self.get(self.master, '/api/pending-registrations/'), {'runs': 2, 'events': 0})
        self.assertEqual(self.get(self.organizer, '/api/pending-registrations/'), {'runs': 0, 'events': 1})
        self.assertEqual(self.get(self.staff, '/api/pending-registrations/'), {'runs': 0, 'events': 0})
        self.client.logout()
        self.assertEqual(self.client.get('/api/pending-registrations/').status_code, 403)

    def test_mine_by_role(self):
        played = self.make_run(days=4)
        Registration.objects.create(run=played, user=self.master)

        def ids(**params):
            return [run['id'] for run in self.get(self.master, '/api/runs/', mine=1, **params)['results']]

        self.assertEqual(ids(), [self.run.pk, played.pk])
        self.assertEqual(ids(role='master'), [self.run.pk])
        self.assertEqual(ids(role='player'), [played.pk])

    def schedule(self, action, method, **data):
        return getattr(self.client, method)(
            f'/api/convention-events/{self.event.pk}/{action}/', data, content_type='application/json')

    def test_masters_are_set_from_schedule(self):
        self.client.force_login(self.organizer)
        date = f'{self.event.date_start.isoformat()}T12:00:00'
        response = self.schedule('add_run', 'post', game_id=self.game.pk, date=date,
                                 master_ids=[self.master.pk, self.player.pk])
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual({m['id'] for m in response.json()['masters']}, {self.master.pk, self.player.pk})
        self.assertNotIn('master_ids', response.json())
        run_id = response.json()['id']

        # Без master_ids мастера не меняются
        self.schedule('update_run', 'patch', run_id=run_id, duration=60)
        self.assertEqual(Run.objects.get(pk=run_id).masters.count(), 2)
        self.schedule('update_run', 'patch', run_id=run_id, master_ids=[self.player.pk])
        self.assertEqual(list(Run.objects.get(pk=run_id).masters.all()), [self.player])

    def test_stranger_cannot_set_masters(self):
        run = self.make_run(days=5, convention_event=self.event)
        self.client.force_login(self.player)
        response = self.schedule('update_run', 'patch', run_id=run.pk, master_ids=[self.player.pk])
        self.assertEqual(response.status_code, 403)
        self.assertFalse(run.masters.exists())


class ParseAuthorsTests(SimpleTestCase):
    def test_only_authors_line(self):
        text = (
            'Авторы: Анна Смирнова (https://vk.com/id1), Иван, Пётр Попов (vk.com/petr) и Ольга Ким (https://vk.ru/id3/)\n'
            'Ведущие на Уикенде: Глеб Иванов (https://vk.com/id4) (КУ-14, 2026)\n'
            'Спасибо Вере (https://vk.com/id5)'
        )
        self.assertEqual(parse_authors(text), [
            ('Анна Смирнова', 'https://vk.com/id1'), ('Пётр Попов', 'vk.com/petr'), ('Ольга Ким', 'https://vk.ru/id3')])
        self.assertEqual(parse_authors(''), [])

    def test_other_roles_in_the_same_line_are_not_authors(self):
        for tail in ('; Ведущие на Уикенде: Борис (https://vk.com/id2)', ', звук: Борис (vk.com/id2), Ким (vk.com/id3)',
                     '. Ведущий Борис (vk.com/id2)'):
            with self.subTest(tail=tail):
                self.assertEqual(
                    parse_authors(f'Авторы: Анна (https://vk.com/id1){tail}'), [('Анна', 'https://vk.com/id1')])

    def test_nickname_and_nameless_link(self):
        self.assertEqual(parse_authors('Автор: Иван Иванов (Лис) (vk.com/id1)'), [('Иван Иванов (Лис)', 'vk.com/id1')])
        self.assertEqual(parse_authors('Авторы: (vk.com/id1), Анна (vk.com/id2)'), [('Анна', 'vk.com/id2')])


class LinkAuthorsTests(TestCase):
    def setUp(self):
        self.first = Game.objects.create(name='Первая', authors_text='Авторы: Анна Смирнова (https://vk.com/id1)')
        self.second = Game.objects.create(
            name='Вторая', authors_text='Авторы: Анна Смирнова (vk.com/id1), Пётр (vk.com/id2), Кто (vk.com/kto)')

    def run_command(self, *args):
        out = StringIO()
        call_command('link_authors', *args, stdout=out)
        return out.getvalue()

    def test_preview_changes_nothing(self):
        output = self.run_command()
        self.assertIn('игр: 2, авторов: 2, из них завести: 2', output)
        self.assertIn('vk.com/kto', output)
        self.assertFalse(User.objects.exists())

    def test_apply_is_idempotent_and_keeps_owners(self):
        owner = User.objects.create_user(username='owner')
        self.first.creators.add(owner)
        self.run_command('--apply')
        self.run_command('--apply')
        self.assertEqual(VkAccount.objects.count(), 2)
        anna = VkAccount.objects.get(vk_id=1).user
        self.assertEqual((anna.first_name, anna.last_name), ('Анна', 'Смирнова'))
        self.assertEqual(set(self.first.creators.all()), {owner, anna})
        self.assertEqual(self.second.creators.count(), 2)
        self.assertIn('игр: 0', self.run_command())
