"""
Заранее заведённые пользователи: создание по VK ID и передача объектов при первом входе.
Keycloak не вызывается — ответы Admin REST API подменяются.
"""
import datetime
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from server import keycloak, vk_accounts
from server.models import (
    City, Convention, ConventionEvent, ConventionEventRegistration, Game, KeycloakIdentity, Registration, Run, Venue,
    VkAccount,
)
from server.oidc import KeycloakOIDCAuthenticationBackend
from server.test_auth import fake_response, make_claims
from server.vk_accounts import OWNED_M2M, get_or_precreate, parse_vk_id

User = get_user_model()

VK_ID = 123456


class ParseVkIdTests(SimpleTestCase):
    def test_accepts_number_and_profile_links(self):
        for value in ('123456', ' id123456 ', 'vk.com/id123456', 'https://vk.com/id123456/', 'https://m.vk.com/id123456',
                      'https://vk.ru/id123456?from=search', 'HTTPS://VK.COM/ID123456', 123456):
            with self.subTest(value=value):
                self.assertEqual(parse_vk_id(value), VK_ID)

    def test_rejects_everything_else(self):
        for value in ('', None, 'durov', 'https://vk.com/durov', 'https://vk.com/club123', 'vk.com/123456', '0', '-5',
                      '9' * 19, '9' * 30, 'https://example.com/id123456', 'id123456x', '١٢٣'):
            with self.subTest(value=value):
                self.assertIsNone(parse_vk_id(value))


@override_settings(VK_IDP_ALIAS='vkid')
class VkLoginTests(TestCase):
    def setUp(self):
        self.vk_ids = {}
        patcher = mock.patch('server.keycloak.federated_user_id', side_effect=lambda sub, alias: self.vk_ids.get(sub))
        self.federated = patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch('server.keycloak.find_user_id_by_idp', return_value=None)
        self.find_by_idp = patcher.start()
        self.addCleanup(patcher.stop)

    def login(self, **claims):
        claims = make_claims(**claims)
        backend = KeycloakOIDCAuthenticationBackend()
        with mock.patch.object(backend, 'get_userinfo', return_value=claims):
            return backend.get_or_create_user('access-token', 'id-token', {'sub': claims['sub']})

    def precreate(self):
        user, created = get_or_precreate(VK_ID, 'Анна', 'Смирнова')
        self.assertTrue(created)
        return user

    def give_everything(self, user):
        """Отдаёт пользователю по одному объекту каждого вида"""
        city = City.objects.create(name='Пермь')
        now = timezone.now()
        game = Game.objects.create(name='Игра')
        game.creators.add(user)
        convention = Convention.objects.create(name='Конвент')
        convention.organizers.add(user)
        event = ConventionEvent.objects.create(
            convention=convention, city=city, date_start=now.date(), date_end=now.date())
        event.organizers.add(user)
        run = Run.objects.create(game=game, city=city, date=now + datetime.timedelta(days=1))
        run.masters.add(user)
        venue = Venue.objects.create(name='Площадка', city=city, created_by=user)
        return game, convention, event, run, venue

    def assert_owner(self, user, objects):
        game, convention, event, run, venue = objects
        venue.refresh_from_db()
        self.assertEqual([user], list(game.creators.all()))
        self.assertEqual([user], list(convention.organizers.all()))
        self.assertEqual([user], list(event.organizers.all()))
        self.assertEqual([user], list(run.masters.all()))
        self.assertEqual(venue.created_by, user)

    def test_first_vk_login_gets_precreated_user(self):
        placeholder = self.precreate()
        objects = self.give_everything(placeholder)
        self.vk_ids['sub-1'] = str(VK_ID)

        user = self.login()

        self.assertEqual(user.pk, placeholder.pk)
        self.assertEqual(user.keycloak_identity.sub, 'sub-1')
        self.assertEqual(user.first_name, 'Иван')
        self.assertEqual(User.objects.count(), 1)
        self.assert_owner(user, objects)
        # Второй вход — тот же пользователь
        self.assertEqual(self.login().pk, placeholder.pk)

    def test_existing_user_takes_over_precreated_one(self):
        """Человек уже заходил через Google, а ВКонтакте привязал позже"""
        user = self.login()
        placeholder = self.precreate()
        objects = self.give_everything(placeholder)
        self.vk_ids['sub-1'] = str(VK_ID)

        self.assertEqual(self.login().pk, user.pk)

        self.assertFalse(User.objects.filter(pk=placeholder.pk).exists())
        self.assertEqual(VkAccount.objects.get().user, user)
        self.assert_owner(user, objects)

    def test_takeover_keeps_shared_ownership_and_registrations(self):
        user = self.login()
        placeholder = self.precreate()
        game, _, event, run, _ = self.give_everything(placeholder)
        game.creators.add(user)
        ConventionEventRegistration.objects.create(convention_event=event, user=placeholder)
        ConventionEventRegistration.objects.create(convention_event=event, user=user, status='confirmed')
        Registration.objects.create(run=run, user=placeholder)
        self.vk_ids['sub-1'] = str(VK_ID)

        self.login()

        self.assertEqual([user], list(game.creators.all()))
        self.assertEqual(ConventionEventRegistration.objects.get().status, 'confirmed')
        self.assertEqual(Registration.objects.get().user, user)

    def test_other_vk_id_does_not_get_objects(self):
        placeholder = self.precreate()
        self.vk_ids['sub-1'] = '999'

        user = self.login()

        self.assertNotEqual(user.pk, placeholder.pk)
        self.assertEqual(user.vk_account.vk_id, 999)

    def test_username_and_email_do_not_prove_vk_id(self):
        """Владение даёт только VK ID: совпавшие логин и подтверждённая почта — нет"""
        placeholder = self.precreate()

        User.objects.filter(pk=placeholder.pk).update(email='anna@example.com')

        user = self.login(preferred_username=placeholder.username, email='anna@example.com', email_verified=True)

        self.assertNotEqual(user.pk, placeholder.pk)
        self.assertFalse(KeycloakIdentity.objects.filter(user=placeholder).exists())

    def test_active_user_is_not_merged(self):
        """VK ID уже у того, кто входил: чужие объекты не переходят"""
        self.vk_ids['sub-1'] = str(VK_ID)
        first = self.login()
        objects = self.give_everything(first)
        self.vk_ids['sub-2'] = str(VK_ID)

        second = self.login(sub='sub-2', preferred_username='other', email='other@example.com')

        self.assertNotEqual(second.pk, first.pk)
        self.assert_owner(first, objects)

    def test_local_user_with_password_is_not_linked(self):
        admin = User.objects.create_superuser(username='admin', password='local-password')
        VkAccount.objects.create(user=admin, vk_id=VK_ID)
        self.vk_ids['sub-1'] = str(VK_ID)

        user = self.login()

        self.assertNotEqual(user.pk, admin.pk)
        self.assertTrue(User.objects.filter(pk=admin.pk).exists())

    def test_keycloak_failure_does_not_block_login_and_heals_later(self):
        placeholder = self.precreate()
        objects = self.give_everything(placeholder)
        self.federated.side_effect = keycloak.KeycloakUnavailable('down')
        user = self.login()
        self.assertNotEqual(user.pk, placeholder.pk)

        self.federated.side_effect = lambda sub, alias: str(VK_ID)
        self.assertEqual(self.login().pk, user.pk)
        self.assert_owner(user, objects)

    def test_changed_vk_account_takes_objects_of_the_new_one(self):
        """В Keycloak отвязали старый ВКонтакте и привязали новый"""
        self.vk_ids['sub-1'] = '999'
        user = self.login()
        objects = self.give_everything(self.precreate())

        self.vk_ids['sub-1'] = str(VK_ID)
        self.login()

        self.assertEqual(VkAccount.objects.get().vk_id, VK_ID)
        self.assert_owner(user, objects)

    def test_unlinked_vk_keeps_stored_id(self):
        self.vk_ids['sub-1'] = str(VK_ID)
        user = self.login()
        self.vk_ids.clear()
        self.login()
        self.assertEqual(VkAccount.objects.get().user, user)

    def test_precreated_during_login_is_merged(self):
        """Администратор завёл пользователя, пока тот впервые входил: привязка повторяется"""
        self.vk_ids['sub-1'] = str(VK_ID)
        objects = []
        real = vk_accounts._try_link

        def racing(user, vk_id):
            if not objects:
                placeholder = User.objects.create_user(username='vk123456')
                VkAccount.objects.create(user=placeholder, vk_id=vk_id)
                objects.extend(self.give_everything(placeholder))
                raise IntegrityError('duplicate vk_id')
            return real(user, vk_id)

        with mock.patch('server.vk_accounts._try_link', side_effect=racing):
            user = self.login()

        self.assertEqual(User.objects.count(), 1)
        self.assert_owner(user, objects)

    def test_precreate_returns_user_known_to_keycloak(self):
        """Входил через ВКонтакте до появления привязки: второй пользователь не заводится"""
        user = User.objects.create_user(username='anna')
        KeycloakIdentity.objects.create(user=user, sub='sub-1')
        self.find_by_idp.return_value = 'sub-1'

        self.assertEqual(get_or_precreate(VK_ID, 'Анна', ''), (user, False))
        self.assertEqual(user.vk_account.vk_id, VK_ID)

    def test_every_user_relation_is_transferred(self):
        """Новая связь с пользователем должна попасть в transfer_ownership"""
        handled = {(model, field) for model, field in OWNED_M2M} | {
            (Venue, 'created_by'), (Registration, 'user'), (ConventionEventRegistration, 'user'),
            (KeycloakIdentity, 'user'), (VkAccount, 'user'),
        }
        relations = {
            (relation.related_model, relation.field.name)
            for relation in User._meta.related_objects if relation.related_model._meta.app_label == 'server'
        }
        self.assertEqual(relations, handled)


class PrecreateApiTests(TestCase):
    URL = '/api/users/precreate/'

    def setUp(self):
        self.staff = User.objects.create_user(username='staff', is_staff=True)
        self.master = User.objects.create_user(username='master')

    def post(self, user, **data):
        if user:
            self.client.force_login(user)
        payload = {'vk': 'https://vk.com/id123456', 'first_name': 'Анна', 'last_name': 'Смирнова', **data}
        return self.client.post(self.URL, payload, content_type='application/json')

    def test_only_staff(self):
        self.assertEqual(self.post(None).status_code, 403)
        self.assertEqual(self.post(self.master).status_code, 403)
        self.assertFalse(VkAccount.objects.exists())

    def test_creates_once(self):
        response = self.post(self.staff)
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['display_name'], 'Анна Смирнова')
        self.assertTrue(data['created'] and data['is_pending'])
        user = User.objects.get(pk=data['id'])
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.vk_account.vk_id, VK_ID)

        again = self.post(self.staff, first_name='Другое')
        self.assertEqual(again.status_code, 200)
        self.assertEqual((again.json()['id'], again.json()['created']), (user.pk, False))

    def test_validation(self):
        response = self.post(self.staff, vk='vk.com/durov', first_name=' ')
        self.assertEqual(response.status_code, 400)
        self.assertIn('vk', response.json())
        self.assertIn('first_name', response.json())

    def test_search_finds_by_vk_and_marks_pending(self):
        user, _ = get_or_precreate(VK_ID, 'Анна', 'Смирнова')
        self.client.force_login(self.master)
        for query in ('Смирн', 'vk.com/id123456', '123456'):
            with self.subTest(query=query):
                found = self.client.get('/api/users/search/', {'q': query}).json()
                self.assertEqual([(item['id'], item['is_pending']) for item in found], [(user.pk, True)])

    def test_precreated_user_can_own_game(self):
        user, _ = get_or_precreate(VK_ID, 'Анна', 'Смирнова')
        game = Game.objects.create(name='Игра')
        self.client.force_login(self.staff)
        response = self.client.post(
            f'/api/games/{game.pk}/add_creator/', {'username': user.username}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(game.creators.all()), [user])


class VenueOwnerTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='staff', is_staff=True)
        self.master = User.objects.create_user(username='master')
        self.city = City.objects.create(name='Пермь')
        self.venue = Venue.objects.create(name='Площадка', city=self.city, created_by=self.master)

    def patch(self, user, owner):
        self.client.force_login(user)
        return self.client.patch(
            f'/api/venues/{self.venue.pk}/', {'owner_id': owner.pk}, content_type='application/json')

    def test_staff_transfers_venue(self):
        response = self.patch(self.staff, self.staff)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['owner']['id'], self.staff.pk)

    def test_owner_cannot_transfer_and_does_not_see_owner(self):
        self.assertEqual(self.patch(self.master, self.staff).status_code, 400)
        self.venue.refresh_from_db()
        self.assertEqual(self.venue.created_by, self.master)
        self.assertIsNone(self.client.get(f'/api/venues/{self.venue.pk}/').json()['owner'])

    def test_staff_creates_venue_for_other(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            '/api/venues/', {'name': 'Новая', 'city_id': self.city.pk, 'owner_id': self.master.pk},
            content_type='application/json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Venue.objects.get(name='Новая').created_by, self.master)


class KeycloakLookupTests(TestCase):
    @mock.patch('server.keycloak.service_token', return_value='token')
    @mock.patch('server.keycloak.requests.request')
    def test_foreign_user_is_ignored(self, request, service_token):
        """Keycloak не понял параметры поиска и вернул первого попавшегося"""
        request.side_effect = [
            fake_response(200, [{'id': 'sub-1'}]),
            fake_response(200, [{'identityProvider': 'vkid', 'userId': '999'}]),
        ]
        self.assertIsNone(keycloak.find_user_id_by_idp('vkid', '123456'))

    @mock.patch('server.keycloak.service_token', return_value='token')
    @mock.patch('server.keycloak.requests.request')
    def test_federated_user_id(self, request, service_token):
        request.return_value = fake_response(200, [
            {'identityProvider': 'google', 'userId': '1'}, {'identityProvider': 'vkid', 'userId': '123456'}])
        self.assertEqual(keycloak.federated_user_id('sub-1', 'vkid'), '123456')
        self.assertIsNone(keycloak.federated_user_id('sub-1', 'telegram'))
