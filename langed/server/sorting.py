"""
Естественная сортировка по названию: ключ sort_name хранится в модели и считается при сохранении.

«100 лет одиночества» идёт раньше «1000 журавликов» (числа — по значению), кириллица — раньше
латиницы, регистр и разница ё/е не учитываются, кавычки и знаки препинания не мешают.
"""
import re

from django.db.models import CharField, F, Func

# Длина ключа — как у названия; хвост длинного названия на порядок почти не влияет
SORT_NAME_LENGTH = 255
# Числа дополняются нулями до этой длины, чтобы сравнивались по значению
NUMBER_WIDTH = 10

NUMBER_RE = re.compile(r'[0-9]+')
# Всё, кроме букв и цифр (знаки препинания, кавычки, пробелы), — один пробел
SEPARATOR_RE = re.compile(r'[\W_]+')

# Группы по первому символу: числа, кириллица, латиница, остальное
GROUP_NUMBER = '0'
GROUP_CYRILLIC = '1'
GROUP_LATIN = '2'
GROUP_OTHER = '3'


def _group(char):
    if '0' <= char <= '9':
        return GROUP_NUMBER
    if 'а' <= char <= 'я':
        return GROUP_CYRILLIC
    if 'a' <= char <= 'z':
        return GROUP_LATIN
    return GROUP_OTHER


def natural_sort_key(name):
    """
    Ключ сортировки названия: группа первого символа (числа, кириллица, латиница, прочее),
    затем название в нижнем регистре, ё → е, без знаков препинания, числа — с нулями впереди.
        «1000 журавликов» → «00000001000 журавликов»
    """
    text = (name or '').lower().replace('ё', 'е')
    text = SEPARATOR_RE.sub(' ', text).strip()
    text = NUMBER_RE.sub(lambda match: match.group().rjust(NUMBER_WIDTH, '0'), text)
    group = _group(text[0]) if text else GROUP_OTHER
    return (group + text)[:SORT_NAME_LENGTH]


class CodepointOrder(Func):
    """
    Поле в порядке кодовых точек — независимо от правил сравнения (collation) базы данных,
    которые могут ставить латиницу раньше кириллицы и пропускать пробелы. В PostgreSQL —
    COLLATE "C", в SQLite сравнение и так побайтовое.
    """
    template = '%(expressions)s'
    output_field = CharField()

    def as_postgresql(self, compiler, connection, **extra_context):
        return self.as_sql(compiler, connection, template='%(expressions)s COLLATE "C"', **extra_context)


def by_sort_name(descending=False, field='sort_name'):
    """Выражение для order_by: по ключу естественной сортировки"""
    expression = CodepointOrder(F(field))
    return expression.desc() if descending else expression.asc()


class SortNameMixin:
    """Модель с полями name и sort_name: ключ сортировки обновляется при каждом сохранении"""

    def save(self, *args, **kwargs):
        self.sort_name = natural_sort_key(self.name)
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and 'name' in update_fields and 'sort_name' not in update_fields:
            kwargs['update_fields'] = [*update_fields, 'sort_name']
        super().save(*args, **kwargs)
