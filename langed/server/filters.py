"""
Разбор параметров фильтрации списков и вспомогательные выражения для запросов
"""
from django.db.models import Count, Func, IntegerField, OuterRef, Q, Subquery, TextField, Value
from django.db.models.functions import Coalesce, Lower, Replace
from rest_framework.exceptions import ValidationError

TRUE_VALUES = {'1', 'true', 'yes', 'on'}

# Имя функции SQLite для SearchFold (регистрируется в server.apps при подключении к БД)
SQLITE_SEARCH_FOLD = 'langed_search_fold'


def int_param(request, name):
    """Целочисленный параметр запроса (None, если не передан)"""
    value = request.query_params.get(name)
    if value is None or value == '':
        return None
    try:
        return int(value)
    except ValueError:
        raise ValidationError({name: 'Ожидается целое число'})


def bool_param(request, name):
    """Параметр-флаг запроса (1/true/yes/on)"""
    return request.query_params.get(name, '').lower() in TRUE_VALUES


def choice_param(request, name, choices, default):
    """Параметр запроса с фиксированным набором значений"""
    value = request.query_params.get(name)
    if value is None or value == '':
        return default
    if value not in choices:
        raise ValidationError({name: f'Допустимые значения: {", ".join(choices)}'})
    return value


def choices_list_param(request, name, choices):
    """
    Параметр запроса — одно значение или список через запятую из фиксированного набора
    (?kind=larp,ttrpg). None, если не передан: фильтр не применяется.
    """
    value = request.query_params.get(name)
    if value is None:
        return None
    values = [item.strip() for item in value.split(',') if item.strip()]
    if not values:
        return None
    unknown = [item for item in values if item not in choices]
    if unknown:
        raise ValidationError({name: f'Допустимые значения: {", ".join(choices)}'})
    return values


def count_subquery(queryset, outer_field):
    """
    Счётчик связанных объектов подзапросом: не размножает строки основного
    запроса и не зависит от остальных фильтров.
    """
    return Coalesce(
        Subquery(
            queryset.filter(**{outer_field: OuterRef('pk')})
            .order_by()
            .values(outer_field)
            .annotate(total=Count('pk'))
            .values('total'),
            output_field=IntegerField(),
        ),
        0,
    )


def fold_search_text(value):
    """Текст для поиска: нижний регистр, ё → е («Звёзды» и «звезды» совпадают)"""
    return (value or '').lower().replace('ё', 'е')


class SearchFold(Func):
    """
    Поле в виде для поиска — как fold_search_text: LOWER и замена ё на е.
    В PostgreSQL — REPLACE(LOWER(поле), 'ё', 'е'). LOWER в SQLite меняет регистр только
    у латиницы, поэтому там вызывается функция на Python (см. server.apps).
    """
    arity = 1
    output_field = TextField()

    def as_sql(self, compiler, connection, **extra_context):
        expression = Replace(Lower(self.source_expressions[0]), Value('ё'), Value('е'))
        return compiler.compile(expression)

    def as_sqlite(self, compiler, connection, **extra_context):
        return super().as_sql(compiler, connection, function=SQLITE_SEARCH_FOLD, **extra_context)


def search_param(request):
    """Строка поиска из параметра search в виде для сравнения (пустая, если не передан)"""
    return fold_search_text(request.query_params.get('search', '').strip())


def search_condition(queryset, search, fields, prefix='_search'):
    """
    Условие «search входит хотя бы в одно из полей fields» без учёта регистра и разницы ё/е:
    (queryset с нужными alias, Q). Поле — имя или выражение, например Concat(...); для выражений
    имена alias строятся из prefix, поэтому при нескольких вызовах на одном queryset он разный.
    """
    condition = Q()
    for index, field in enumerate(fields):
        alias = f'{prefix}_{field}' if isinstance(field, str) else f'{prefix}_expr_{index}'
        queryset = queryset.alias(**{alias: SearchFold(field)})
        condition |= Q(**{f'{alias}__contains': search})
    return queryset, condition


def search_filter(queryset, request, fields):
    """
    Поиск по параметру search в полях fields: без учёта регистра и разницы ё/е.
    Без параметра queryset возвращается как есть.
    """
    search = search_param(request)
    if not search:
        return queryset
    queryset, condition = search_condition(queryset, search, fields)
    return queryset.filter(condition)
