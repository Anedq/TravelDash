from django.conf import settings
from whitenoise.middleware import WhiteNoiseMiddleware


class DeploymentStaticMiddleware(WhiteNoiseMiddleware):
    def __init__(self, get_response):
        super().__init__(get_response)
        # Serve the bundled catalog pictures alongside collected CSS, JS and admin assets.
        self.add_files(settings.BASE_DIR / "media" / "demo", prefix="media/demo/")
