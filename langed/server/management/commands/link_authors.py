"""
Привязывает к играм авторов из поля «Авторы (текстом)» по ссылкам ВКонтакте. Кого на портале
ещё нет — заводит заранее: войдя через VK ID, человек сразу станет владельцем своих игр.

    python manage.py link_authors            # только показать, что будет сделано
    python manage.py link_authors --apply    # сделать

Берутся только строки «Автор:» / «Авторы:» и ссылки с числовым ID (vk.com/id123). Ведущие
на конвентах авторами не считаются. Поле с текстом не меняется, повторный запуск безопасен.
"""
import re

from django.core.management.base import BaseCommand

from server.models import Game, VkAccount
from server.vk_accounts import get_or_precreate, parse_vk_id

AUTHORS_LINE = re.compile(r'^\s*авторы?\s*:\s*(.+)$', re.IGNORECASE)
# Дальше в строке уже не авторы: «…; Ведущие на Уикенде: …», «…, звук: …»
OTHER_ROLE = re.compile(r'\bведущ|[а-яё]\s*:', re.IGNORECASE)
# «Имя Фамилия (https://vk.com/id1)» или «Имя Фамилия (Ник) (https://vk.com/id1)»
PERSON = re.compile(r'([^,;()/]*[^\W\d_][^,;()/]*(?:\([^()/]*\)\s*)?)\(\s*((?:https?://)?(?:www\.|m\.)?vk\.(?:com|ru)/[\w.]+)/?\s*\)', re.IGNORECASE)


def parse_authors(text):
    """[(имя, ссылка)] из строк «Авторы:»"""
    people = []
    for line in (text or '').splitlines():
        match = AUTHORS_LINE.match(line)
        if match:
            body = OTHER_ROLE.split(match.group(1), maxsplit=1)[0]
            # «А (ссылка) и Б (ссылка)» — союз не часть имени
            people += [(re.sub(r'^\s*и\s+', '', name).strip(), link) for name, link in PERSON.findall(body)]
    return people


class Command(BaseCommand):
    help = 'Привязывает к играм авторов из текстового поля по VK ID (без --apply только показывает)'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Внести изменения')

    def handle(self, *args, **options):
        apply = options['apply']
        names, links, skipped = {}, [], {}
        for game in Game.objects.exclude(authors_text='').prefetch_related('creators__vk_account').order_by('id'):
            linked = {c.vk_account.vk_id for c in game.creators.all() if hasattr(c, 'vk_account')}
            for name, link in parse_authors(game.authors_text):
                vk_id = parse_vk_id(link)
                if vk_id is None:
                    skipped.setdefault(link, name)
                    continue
                names.setdefault(vk_id, name)
                if vk_id not in linked:
                    linked.add(vk_id)
                    links.append((game, vk_id))

        known = set(VkAccount.objects.filter(vk_id__in=names).values_list('vk_id', flat=True))
        needed = {vk_id for _, vk_id in links}
        for game, vk_id in links:
            mark = '' if vk_id in known else ' [новый]'
            self.stdout.write(f'{game.name} (id {game.pk}) ← {names[vk_id]}, vk.com/id{vk_id}{mark}')
        for link, name in skipped.items():
            self.stdout.write(self.style.WARNING(f'Пропущен, нет числового ID: {name}, {link}'))

        games = len({game.pk for game, _ in links})
        summary = f'игр: {games}, авторов: {len(needed)}, из них завести: {len(needed - known)}'
        if not apply:
            self.stdout.write(f'Будет привязано — {summary}. Для выполнения добавьте --apply')
            return

        users, created = {}, 0
        for vk_id in needed:
            first_name, _, last_name = names[vk_id].partition(' ')
            users[vk_id], is_new = get_or_precreate(vk_id, first_name[:150], last_name.strip()[:150])
            created += is_new
        for game, vk_id in links:
            game.creators.add(users[vk_id])
        self.stdout.write(self.style.SUCCESS(f'Привязано — игр: {games}, авторов: {len(needed)}, заведено: {created}'))
