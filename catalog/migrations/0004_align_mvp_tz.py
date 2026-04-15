from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0003_cart_page_order_orderitem_pageblock_cartitem"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="config_json",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.RemoveField(
            model_name="page",
            name="meta_description",
        ),
        migrations.RemoveField(
            model_name="page",
            name="meta_title",
        ),
        migrations.RenameField(
            model_name="pageblock",
            old_name="block_type",
            new_name="type",
        ),
        migrations.RenameField(
            model_name="pageblock",
            old_name="body",
            new_name="content",
        ),
    ]
