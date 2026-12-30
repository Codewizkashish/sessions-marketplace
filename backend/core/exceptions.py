from rest_framework.exceptions import APIException


class Conflict(APIException):
    status_code = 409
    default_code = "conflict"


class PaymentGatewayError(APIException):
    status_code = 502
    default_detail = "The payment provider could not be reached. Please try again."
    default_code = "payment_gateway_error"
