from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from agency.models import Category, Manufacturer, Product, ProductImage, ProductProperty


TOURS = [
    (
        "santorini", "Санторини: острова мечты", "Греция", "greece", "santorini",
        89900, "7 ночей", "Эгейское море, белые дома и закаты над кальдерой.",
        "Прогуляйся по белым улицам Ии, проведи день на пляже с вулканическим песком и встреть закат над кальдерой. В тур входят перелёт, трансфер и семь ночей в отеле.",
    ),
    (
        "bali", "Бали: время для себя", "Индонезия", "indonesia", "bali",
        124900, "10 ночей", "Рисовые террасы Убуда и побережье Индийского океана.",
        "Десять ночей на Бали: знакомство с храмами Убуда, поездка к рисовым террасам, отдых у океана. Перелёт, трансфер и проживание включены.",
    ),
    (
        "cappadocia", "Каппадокия на рассвете", "Турция", "turkey", "cappadocia",
        64900, "5 ночей", "Скальные долины, пещерные города и утро с воздушными шарами.",
        "Маршрут по долинам Каппадокии и пещерным городам с местным гидом. В стоимость входят перелёт, трансфер и отель. Полёт на воздушном шаре — по желанию и по погоде.",
    ),
    (
        "istanbul", "Выходные в Стамбуле", "Турция", "turkey", "istanbul",
        45900, "4 ночи", "Старый город, рынки и прогулка по Босфору.",
        "Четыре ночи в Стамбуле: прогулка по историческому центру, свободное время и вечерний Босфор. Включены перелёт и отель.",
    ),
    (
        "dubai", "Дубай: город будущего", "ОАЭ", "uae", "dubai",
        99900, "6 ночей", "Пляжи Персидского залива и небоскрёбы Дубая.",
        "Шесть ночей в Дубае с проживанием в отеле, обзорной экскурсией и отдыхом у моря. Включены перелёт и трансфер.",
    ),
    (
        "turkey-tour", "Большое путешествие по Турции", "Турция", "turkey", "istanbul",
        79900, "8 ночей", "Из Стамбула к тихим долинам Каппадокии.",
        "Восемь ночей в Турции: несколько дней в Стамбуле, переезд в Каппадокию и экскурсии с гидом. Включены проживание и переезды по маршруту.",
    ),
]


class Command(BaseCommand):
    help = "Добавить шесть демонстрационных туров; существующие записи не изменяются."

    @transaction.atomic
    def handle(self, *args, **options):
        operator, _ = Manufacturer.objects.get_or_create(name="TravelDash")
        added = 0
        for alias, name, country, category_alias, photo, price, nights, short, description in TOURS:
            category, _ = Category.objects.get_or_create(alias=category_alias, defaults={"name": country})
            product, created = Product.objects.get_or_create(alias=alias, defaults={
                "manufacturer": operator, "category": category, "name": name,
                "short_description": short, "description": description, "price": Decimal(price),
                "image": f"demo/{photo}.jpg", "available": True, "meta_keywords": f"туры, {country}",
                "meta_description": short, "meta_title": name,
            })
            if created:
                added += 1
                ProductProperty.objects.create(product=product, property_name="Продолжительность", property_value=nights)
                ProductProperty.objects.create(product=product, property_name="Вылет", property_value="Из Москвы")
                ProductImage.objects.create(product=product, image=f"demo/{photo}.jpg", title=country)
        self.stdout.write(self.style.SUCCESS(f"Добавлено туров: {added}. Всего в каталоге: {Product.objects.count()}."))
