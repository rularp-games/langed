"""Контакт в заявке: его указывает сам участник, видят только те, кто на заявку отвечает"""
import datetime
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from server.models import City, Convention, ConventionEvent, ConventionEventRegistration, Game, Registration, Run

User = get_user_model()


class ContactTests(TestCase):
    def setUp(self):
        self.master = User.objects.create_user(username='master')
        self.player = User.objects.create_user(username='anna@example.com', first_name='Анна')
        self.other = User.objects.create_user(username='other')
        city = City.objects.create(name='Пермь')
        date = timezone.now() + datetime.timedelta(days=3)
        self.run = Run.objects.create(game=Game.objects.create(name='Игра'), city=city, date=date)
        self.run.masters.add(self.master)
        convention = Convention.objects.create(name='Конвент')
        convention.organizers.add(self.master)
        self.event = ConventionEvent.objects.create(
            convention=convention, city=city, date_start=date.date(), date_end=date.date(), registration_open=True)
        self.urls = (f'/api/runs/{self.run.pk}/', f'/api/convention-events/{self.event.pk}/')

    def post(self, user, url, **data):
        self.client.force_login(user)
        return self.client.post(url, data, content_type='application/json')

    def test_contact_is_seen_by_managers_only(self):
        for url in self.urls:
            with self.subTest(url=url):
                self.assertEqual(self.post(self.player, f'{url}register/', contact=' vk.com/anna ').status_code, 201)
                own = self.client.get(url).json()['current_user_registration']
                self.assertEqual(own['contact'], 'vk.com/anna')

                self.client.force_login(self.master)
                rows = self.client.get(f'{url}registrations/').json()
                self.assertEqual(rows[0]['contact'], 'vk.com/anna')
                self.assertNotIn('username', rows[0]['user'])
                self.assertNotIn('anna@example.com', self.client.get(url).content.decode())

                for user in (self.other, None):
                    self.client.logout()
                    if user:
                        self.client.force_login(user)
                    self.assertNotIn('vk.com/anna', self.client.get(url).content.decode())

    def test_username_stays_only_for_old_requests(self):
        ConventionEventRegistration.objects.create(convention_event=self.event, user=self.player)
        self.client.force_login(self.master)
        url = f'{self.urls[1]}registrations/'
        self.assertEqual(self.client.get(url).json()[0]['user']['username'], 'anna@example.com')
        self.post(self.player, f'{self.urls[1]}my_contact/', contact='')
        self.client.force_login(self.master)
        self.assertNotIn('username', self.client.get(url).json()[0]['user'])

    def test_change_own_contact(self):
        for url, model in zip(self.urls, (Registration, ConventionEventRegistration)):
            with self.subTest(url=url):
                self.post(self.player, f'{url}register/', contact='1')
                self.assertEqual(self.post(self.player, f'{url}my_contact/', contact='2').json(), {'contact': '2'})
                self.assertEqual(self.post(self.other, f'{url}my_contact/', contact='3').status_code, 404)
                self.assertEqual(self.post(self.player, f'{url}my_contact/').status_code, 400)
                self.assertEqual(self.post(self.player, f'{url}my_contact/', contact='x' * 201).status_code, 400)
                self.assertEqual(model.objects.get().contact, '2')

    def test_guest_is_refused_not_failed(self):
        self.client.logout()
        for url in self.urls:
            for action in ('my_contact', 'register', 'unregister', 'confirm_pending', 'update_registration'):
                with self.subTest(url=url, action=action):
                    response = self.client.post(f'{url}{action}/', {'contact': '1'}, content_type='application/json')
                    self.assertEqual(response.status_code, 403)
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_contact_is_changed_under_row_lock(self):
        for url, model in zip(self.urls, (Run, ConventionEvent)):
            self.post(self.player, f'{url}register/', contact='1')
            with mock.patch('server.views.lock_row') as lock:
                self.post(self.player, f'{url}my_contact/', contact='2')
            self.assertEqual([type(call.args[0]) for call in lock.call_args_list], [model])

    def test_last_contact_is_suggested(self):
        self.client.force_login(self.player)
        self.assertEqual(self.client.get('/api/auth/user/').json()['last_contact'], '')
        self.post(self.player, f'{self.urls[0]}register/', contact='@anna')
        self.post(self.player, f'{self.urls[1]}register/', contact='')
        self.assertEqual(self.client.get('/api/auth/user/').json()['last_contact'], '@anna')

    def test_participant_does_not_see_organizer_note(self):
        ConventionEventRegistration.objects.create(
            convention_event=self.event, user=self.player, comment='Приеду', admin_comment='Проверить оплату')
        self.client.force_login(self.player)
        for url in (self.urls[1], f'{self.urls[1]}schedule/', '/api/convention-events/?mine=1'):
            with self.subTest(url=url):
                body = self.client.get(url).content.decode()
                self.assertIn('Приеду', body)
                self.assertNotIn('Проверить оплату', body)
