"""Отмена прогона, массовое подтверждение заявок и скрытие почты в поиске людей"""
import datetime
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token

from server.models import (
    City, Convention, ConventionEvent, ConventionEventRegistration, Game, Registration, Run,
)

User = get_user_model()


class RunLifecycleTests(TestCase):
    def setUp(self):
        self.master = User.objects.create_user(username='master')
        self.players = [User.objects.create_user(username=f'p{i}@example.com') for i in range(5)]
        self.city = City.objects.create(name='Пермь')
        self.game = Game.objects.create(name='Игра', players_max=3)
        self.run = self.make_run()

    def make_run(self, days=3, **kwargs):
        run = Run.objects.create(
            game=self.game, city=self.city, date=timezone.now() + datetime.timedelta(days=days), **kwargs)
        run.masters.add(self.master)
        return run

    def post(self, user, action, run=None, **data):
        self.client.force_login(user)
        return self.client.post(f'/api/runs/{(run or self.run).pk}/{action}/', data, content_type='application/json')

    def list_ids(self, user=None, **params):
        self.client.logout()
        if user:
            self.client.force_login(user)
        return [run['id'] for run in self.client.get('/api/runs/', params).json()['results']]

    def register(self, index, status='pending', **kwargs):
        return Registration.objects.create(run=self.run, user=self.players[index], status=status, **kwargs)

    def test_cancel_keeps_registrations_and_hides_run_from_afisha(self):
        registration = self.register(0, 'confirmed')
        response = self.post(self.master, 'cancel', reason=' Заболел мастер ')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['cancel_reason'], 'Заболел мастер')
        registration.refresh_from_db()
        self.assertEqual(registration.status, 'confirmed')

        self.assertEqual(self.list_ids(), [])
        self.assertEqual(self.list_ids(self.master, mine=1), [self.run.pk])
        self.assertEqual(self.list_ids(self.players[0], mine=1), [self.run.pk])
        self.assertEqual(self.client.get(f'/api/runs/{self.run.pk}/').status_code, 200)

    def test_cancelled_run_takes_no_requests(self):
        self.register(1)
        self.post(self.master, 'cancel')
        response = self.post(self.players[0], 'register')
        self.assertEqual((response.status_code, response.json()['code']), (400, 'run_cancelled'))
        self.assertEqual(self.post(self.master, 'confirm_pending').status_code, 400)
        self.assertEqual(self.client.get('/api/pending-registrations/').json()['runs'], 0)

    def test_restore(self):
        self.post(self.master, 'cancel', reason='Ошибка')
        response = self.post(self.master, 'restore')
        self.assertEqual((response.json()['cancelled_at'], response.json()['cancel_reason']), (None, ''))
        self.assertEqual(self.list_ids(), [self.run.pk])
        self.assertEqual(self.post(self.players[0], 'register').status_code, 201)

    def test_only_managers(self):
        self.register(0)
        for action in ('cancel', 'restore', 'confirm_pending'):
            with self.subTest(action=action):
                self.assertEqual(self.post(self.players[0], action).status_code, 403)
        self.run.refresh_from_db()
        self.assertIsNone(self.run.cancelled_at)

    def test_past_run_and_long_reason(self):
        self.assertEqual(self.post(self.master, 'cancel', self.make_run(days=-1)).status_code, 400)
        self.assertEqual(self.post(self.master, 'cancel', reason='а' * 501).status_code, 400)

    def test_state_is_not_writable_by_patch(self):
        self.client.force_login(self.master)
        self.client.patch(f'/api/runs/{self.run.pk}/', {'cancelled_at': '2026-01-01T00:00:00Z'},
                          content_type='application/json')
        self.run.refresh_from_db()
        self.assertIsNone(self.run.cancelled_at)

    def test_confirm_pending_does_not_exceed_limit(self):
        self.register(0, 'confirmed')
        rows = [self.register(1), self.register(2), self.register(3)]
        technician = self.register(4, is_technician=True)

        response = self.post(self.master, 'confirm_pending')

        self.assertEqual(response.json()['confirmed'], 3)
        self.assertEqual(response.json()['run']['confirmed_count'], 3)
        for row in (*rows, technician):
            row.refresh_from_db()
        self.assertEqual([row.status for row in rows], ['confirmed', 'confirmed', 'pending'])
        self.assertEqual(technician.status, 'confirmed')

    def test_edit_does_not_undo_parallel_cancellation(self):
        """Прогон отменили, пока правка ждала блокировку: отмена остаётся"""
        def cancel(run):
            Run.objects.filter(pk=run.pk).update(cancelled_at=timezone.now(), cancel_reason='Болезнь')

        self.client.force_login(self.master)
        with mock.patch('server.views.lock_row', side_effect=cancel):
            response = self.client.patch(
                f'/api/runs/{self.run.pk}/', {'duration': 90}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.run.refresh_from_db()
        self.assertEqual((self.run.duration, self.run.cancel_reason), (90, 'Болезнь'))
        self.assertIsNotNone(self.run.cancelled_at)

    def test_register_rechecks_event_registration_under_lock(self):
        """Игрок снялся с конвента, пока запись на прогон ждала блокировку: заявка не создаётся"""
        event = ConventionEvent.objects.create(
            convention=Convention.objects.create(name='Конвент'), city=self.city,
            date_start=self.run.date.date(), date_end=self.run.date.date())
        Run.objects.filter(pk=self.run.pk).update(convention_event=event)
        ConventionEventRegistration.objects.create(convention_event=event, user=self.players[0], status='confirmed')
        locked = []

        def unregister(row):
            locked.append(type(row))
            ConventionEventRegistration.objects.all().delete()

        with mock.patch('server.views.lock_row', side_effect=unregister):
            response = self.post(self.players[0], 'register')
        self.assertEqual(response.json()['code'], 'event_registration_required')
        self.assertFalse(Registration.objects.exists())
        # Обратный порядок привёл бы к взаимной блокировке со снятием с конвента
        self.assertEqual(locked, [ConventionEvent, Run])

    def test_register_conflicts_when_run_is_moved(self):
        event = ConventionEvent.objects.create(
            convention=Convention.objects.create(name='Конвент'), city=self.city,
            date_start=self.run.date.date(), date_end=self.run.date.date())

        def move(run):
            Run.objects.filter(pk=self.run.pk).update(convention_event=event)

        with mock.patch('server.views.lock_row', side_effect=move):
            self.assertEqual(self.post(self.players[0], 'register').status_code, 409)
        self.assertFalse(Registration.objects.exists())

    def test_confirm_pending_for_event(self):
        today = timezone.localdate()
        convention = Convention.objects.create(name='Конвент')
        convention.organizers.add(self.master)
        event = ConventionEvent.objects.create(
            convention=convention, city=self.city, date_start=today, date_end=today, capacity=2)
        for player in self.players[:3]:
            ConventionEventRegistration.objects.create(convention_event=event, user=player)
        url = f'/api/convention-events/{event.pk}/confirm_pending/'
        self.client.force_login(self.players[0])
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.master)
        self.assertEqual(self.client.post(url).json(), {'confirmed': 2})
        self.assertEqual(event.event_registrations.filter(status='pending').count(), 1)

    def test_email_username_is_hidden(self):
        player = User.objects.create_user(username='secret@example.com', first_name='Анна', last_name='Ким')
        nameless = User.objects.create_user(username='hidden@example.com')
        self.run.masters.add(nameless)
        self.client.force_login(self.master)

        found = self.client.get('/api/users/search/', {'q': 'Анна'}).json()
        self.assertEqual(found, [{'id': player.pk, 'display_name': 'Анна Ким', 'is_pending': False}])
        self.assertEqual(self.client.get('/api/users/search/', {'q': 'secret@ex'}).json(), [])
        self.assertEqual(len(self.client.get('/api/users/search/', {'q': 'secret@example.com'}).json()), 1)
        self.assertNotIn('hidden@example.com', self.client.get(f'/api/runs/{self.run.pk}/').content.decode())

    def test_game_search_does_not_reveal_email(self):
        nameless = User.objects.create_user(username='hidden@example.com')
        plain = User.objects.create_user(username='nickname')
        self.game.creators.add(nameless, plain)
        for query, count in (('hidden@ex', 0), ('hidden@example.com', 0), ('nickna', 1)):
            with self.subTest(query=query):
                self.assertEqual(self.client.get('/api/games/', {'search': query}).json()['count'], count)

    def test_mcp_is_for_staff_only(self):
        body = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/list'}
        headers = {'Accept': 'application/json, text/event-stream'}
        statuses = {}
        for user in (self.master, User.objects.create_user(username='staff', is_staff=True)):
            token = Token.objects.create(user=user)
            response = self.client.post('/mcp', body, content_type='application/json',
                                        headers={**headers, 'Authorization': f'Token {token.key}'})
            statuses[user.username] = response.status_code
        self.assertIn(statuses['master'], (401, 403))
        self.assertEqual(statuses['staff'], 200)

    def test_add_master_by_id(self):
        response = self.post(self.master, 'add_master', user_id=self.players[0].pk)
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.players[0], self.run.masters.all())
        self.assertEqual(self.post(self.master, 'add_master', user_id=999999).status_code, 404)
        self.assertEqual(self.post(self.master, 'add_master').status_code, 400)
