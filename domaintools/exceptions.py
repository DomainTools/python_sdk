"""Defines the Exceptions that can be raised from the DomainTools API"""


class ServiceException(Exception):

    def __init__(self, code, reason):
        self.code = code
        self.reason = reason
        super(ServiceException, self).__init__(self._extract_message(reason))

    @staticmethod
    def _extract_message(reason):
        if isinstance(reason, dict):
            error = reason.get("error")
            if isinstance(error, dict):
                msg = error.get("message")
                if msg:
                    return msg
            elif isinstance(error, str) and error:
                return error
            detail = reason.get("detail")
            if detail:
                return str(detail)
        return str(reason)

    @property
    def message(self):
        return self._extract_message(self.reason)


class BadRequestException(ServiceException):
    pass


class InternalServerErrorException(ServiceException):
    pass


class NotAuthorizedException(ServiceException):
    pass


class NotFoundException(ServiceException):
    pass


class ServiceUnavailableException(ServiceException):
    pass


class IncompleteResponseException(ServiceException):
    pass


class RequestUriTooLongException(ServiceException):
    pass


class NotAcceptableException(ServiceException):
    pass


class UnsupportedFormatOperation(TypeError):
    pass


class RateLimitConfigurationError(ServiceException):
    pass


class RateLimitWaitTooLongError(ServiceException):
    pass
