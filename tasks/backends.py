from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model

class EmailOrUsernameBackend(ModelBackend):
    # Позволяет входить по email, сохраняя поддержку технического username.
    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        login_value = username or kwargs.get("email")
        if not login_value or not password:
            return None
        user = User.objects.filter(email__iexact=login_value).first()
        if user is None:
            user = User.objects.filter(username=login_value).first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
