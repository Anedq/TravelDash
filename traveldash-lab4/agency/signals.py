from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from .models import UserAction


def log_action(request, action, user=None):
    owner = user if user is not None else request.user
    UserAction.objects.create(user=owner, action=action, page=request.path[:180])


@receiver(user_logged_in)
def track_login(sender, request, user, **kwargs):
    if request is not None:
        log_action(request, UserAction.Kind.LOGIN, user)


@receiver(user_logged_out)
def track_logout(sender, request, user, **kwargs):
    if user is not None and request is not None:
        log_action(request, UserAction.Kind.LOGOUT, user)
