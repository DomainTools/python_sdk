import re

from domaintools.auth.dt_auth import AuthMode
from domaintools.clients.base import BaseClient
from domaintools.constants import RTTF_PRODUCTS_CMD_MAPPING, RTTF_PRODUCTS_LIST


class AccountsAPI(BaseClient):
    DEFAULT_AUTH_MODE = AuthMode.HMAC

    def account_information(self, **kwargs):
        """Provides a snapshot of your accounts current API usage"""
        return self._results("account-information", "/v1/account", items_path=("products",), **kwargs)

    def available_api_calls(self):
        """Provides a list of api calls that you can use based on your account information."""
        from domaintools.clients import METHOD_REGISTRY

        def snakecase(string):
            string = re.sub(r"[\-\.\s]", "_", str(string))
            if not string:
                return string
            return str(string[0]).lower() + re.sub(
                r"[A-Z]",
                lambda matched: "_" + str(matched.group(0)).lower(),
                string[1:],
            )

        api_calls = tuple(METHOD_REGISTRY.keys())

        available_calls = set()
        for product in self.account_information():
            product_id = product["id"]
            if product_id in RTTF_PRODUCTS_LIST:
                if rttf_api_command := RTTF_PRODUCTS_CMD_MAPPING.get(product_id):
                    available_calls.add(rttf_api_command)

            snakecase_pid = snakecase(product_id)
            if snakecase_pid in api_calls:
                available_calls.add(snakecase_pid)

        return sorted(available_calls)
