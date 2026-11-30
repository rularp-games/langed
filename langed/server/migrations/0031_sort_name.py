from django.db import migrations, models

from server.sorting import natural_sort_key


def fill_sort_name(apps, schema_editor):
    """Ключ естественной сортировки для уже сохранённых игр, конвентов и площадок"""
    for model_name in ('Game', 'Convention', 'Venue'):
        model = apps.get_model('server', model_name)
        objects = list(model.objects.only('pk', 'name'))
        for obj in objects:
            obj.sort_name = natural_sort_key(obj.name)
        model.objects.bulk_update(objects, ['sort_name'], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ('server', '0030_venue_created_by'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='convention',
            options={'ordering': ['sort_name'], 'verbose_name': 'Конвент', 'verbose_name_plural': 'Конвенты'},
        ),
        migrations.AlterModelOptions(
            name='venue',
            options={'ordering': ['sort_name'], 'verbose_name': 'Площадка', 'verbose_name_plural': 'Площадки'},
        ),
        migrations.AddField(
            model_name='convention',
            name='sort_name',
            field=models.CharField(blank=True, db_index=True, editable=False, max_length=255),
        ),
        migrations.AddField(
            model_name='game',
            name='sort_name',
            field=models.CharField(blank=True, db_index=True, editable=False, max_length=255),
        ),
        migrations.AddField(
            model_name='venue',
            name='sort_name',
            field=models.CharField(blank=True, db_index=True, editable=False, max_length=255),
        ),
        migrations.RunPython(fill_sort_name, migrations.RunPython.noop),
    ]
