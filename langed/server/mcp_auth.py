"""Доступ к MCP"""
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class StaffTokenAuthentication(TokenAuthentication):
    """
    Токен администратора. Инструменты MCP строят запросы к моделям сами и доходят до любых
    связанных полей (creators__email), поэтому обычным пользователям их давать нельзя.
    """

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if not user.is_staff:
            raise AuthenticationFailed('MCP доступен только администраторам')
        return user, token
