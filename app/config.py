import os
from dataclasses import dataclass

header_colors = {
    "local": "#FF8000",
    "development": "#81878b",
    "preview": "#F499BE",
    "staging": "#6F72AF",
    "production": "#1d70b8",
}


@dataclass
class BroadcastProviderDefinition:
    name: str
    human_name: str


class BroadcastProvider:
    EE = BroadcastProviderDefinition("ee", "EE")
    VODAFONE = BroadcastProviderDefinition("vodafone", "Vodafone")
    THREE = BroadcastProviderDefinition("three", "Three")
    O2 = BroadcastProviderDefinition("o2", "O2")

    PROVIDERS = [EE, O2, THREE, VODAFONE]


class Config(object):
    ADMIN_CLIENT_SECRET = os.environ.get("ADMIN_CLIENT_SECRET")

    SECRET_KEY = os.environ.get("SECRET_KEY")
    DANGEROUS_SALT = os.environ.get("DANGEROUS_SALT")

    ENCRYPTION_SECRET_KEY = os.environ.get("ENCRYPTION_SECRET_KEY")
    ENCRYPTION_DANGEROUS_SALT = os.environ.get("ENCRYPTION_DANGEROUS_SALT")

    API_HOST_NAME = os.environ.get("API_HOST_NAME", "http://localhost:6011")
    SERVICE_IS_NOT_LIVE_FLAG = None
    ADMIN_EXTERNAL_URL = os.environ.get("ADMIN_EXTERNAL_URL", "http://localhost:6012")
    ZENDESK_API_KEY = os.environ.get("ZENDESK_API_KEY")

    GEOJSON_BUCKET = os.environ.get("POSTCODE_BUCKET_NAME")

    TEMPLATE_PREVIEW_API_HOST = os.environ.get("TEMPLATE_PREVIEW_API_HOST", "http://localhost:6013")
    TEMPLATE_PREVIEW_API_KEY = os.environ.get("TEMPLATE_PREVIEW_API_KEY", "my-secret-key")

    # Logging
    DEBUG = True

    ADMIN_CLIENT_USER_NAME = "notify-admin"

    AWS_REGION = os.environ.get("AWS_REGION", "eu-west-2")

    EMAIL_EXPIRY_SECONDS = 3600  # 1 hour
    INVITATION_EXPIRY_SECONDS = 3600 * 24 * 2  # 2 days - also set on api
    EMAIL_2FA_EXPIRY_SECONDS = 1800  # 30 Minutes
    HEADER_COLOUR = "#81878b"  # mix(govuk-colour("dark-grey"), govuk-colour("mid-grey"))
    HTTP_PROTOCOL = "http"
    EAS_APP_NAME = "admin"
    NOTIFY_LOG_LEVEL = "DEBUG"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 6  # 6 hours - maximum duration for a session
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_NAME = "emergency_alerts_session"
    SESSION_COOKIE_SECURE = False
    SESSION_PROTECTION = None
    SESSION_COOKIE_SAMESITE = "Strict"
    # don't send back the cookie if it hasn't been modified by the request. this means that the expiry time won't be
    # updated unless the session is changed - but it's generally refreshed by `save_service_or_org_after_request`
    # every time anyway, except for specific endpoints (png/pdfs generally) where we've disabled that handler.
    SESSION_REFRESH_EACH_REQUEST = False
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None

    REPLY_TO_EMAIL_ADDRESS_VALIDATION_TIMEOUT = 45

    HOST = "local"
    ROUTE_SECRET_KEY_1 = os.environ.get("ROUTE_SECRET_KEY_1", "")
    ROUTE_SECRET_KEY_2 = os.environ.get("ROUTE_SECRET_KEY_2", "")
    CHECK_PROXY_HEADER = False

    ASSET_DOMAIN = ""
    ASSET_PATH = "/static/"

    # as defined in api db migration 0331_add_broadcast_org.py
    BROADCAST_ORGANISATION_ID = "38e4bf69-93b0-445d-acee-53ea53fe02df"

    INACTIVITY_WARNING_MINS = 30  # Number of minutes of inactivity before warning dialog displayed
    INACTIVITY_MINS = 58  # Number of minutes of inactivity before inactivity logout dialog displayed
    INACTIVITY_WARNING_DURATION = (
        2  # Number of minutes that inactivity logout dialog is displayed before auto logout, if inactivity persists
    )
    EXPIRY_WARNING_MINS = (
        5 * 60
    ) + 58  # 5 hours, 58 minutes, number of minutes of inactivity before session expiry dialog displayed

    ADMIN_ACTION_ALLOW_SELF_APPROVAL = os.environ.get("ADMIN_ACTION_ALLOW_SELF_APPROVAL", "false").lower() == "true"

    FUNCTIONAL_TEST_PERMANENT_SESSION_LIFETIME = 0.667 * 60
    FUNCTIONAL_TEST_INACTIVITY_MINS = 0.167
    FUNCTIONAL_TEST_INACTIVITY_WARNING_MINS = 0.1
    FUNCTIONAL_TEST_EXPIRY_WARNING_MINS = 0.5
    FUNCTIONAL_TEST_INACTIVITY_WARNING_DURATION = 0.167

    FUNCTIONAL_TEST_USER_ID = os.environ.get("FUNCTIONAL_TEST_USER_ID", "")
    FUNCTIONAL_TEST_IPS = os.environ.get("FUNCTIONAL_TEST_IPS", "").split(",")

    SLACK_WEBHOOK_ADMIN_ACTIVITY = os.environ.get("SLACK_WEBHOOK_ADMIN_ACTIVITY", "")

    ADMIN_ACTIVITY_ZENDESK_ENABLED = os.environ.get("ADMIN_ACTIVITY_ZENDESK_ENABLED", "false").lower() == "true"

    DEFAULT_DURATION_PERIODS = {
        "live": 81000,
        "training": 81000,
        "operator": 900,
    }  # Default alert durations for live, training or operator

    ESTIMATED_PHONE_COUNTS = {
        "lower_bound": 900_000,
        "upper_bound": 1_000_000,
    }  # Thresholds used by the format_estimated_phone_count formatter function to decide which
    # "estimated phones" message to show (Less than/Just under/More than 1 million phones)


class Hosted(Config):
    HOST = "hosted"
    TENANT = f"{os.environ.get('TENANT')}." if os.environ.get("TENANT") is not None else ""
    SUBDOMAIN = (
        "dev."
        if os.environ.get("ENVIRONMENT") == "development"
        else f"{os.environ.get('ENVIRONMENT')}." if os.environ.get("ENVIRONMENT") != "production" else ""
    )
    API_HOST_NAME = os.environ.get("API_HOST_NAME", f"http://api.{TENANT}ecs.local:6011")
    HEADER_COLOUR = header_colors.get(os.environ.get("ENVIRONMENT"), "#81878b")
    ADMIN_EXTERNAL_URL = os.environ.get(
        "ADMIN_EXTERNAL_URL", f"https://{TENANT}admin.{SUBDOMAIN}emergency-alerts.service.gov.uk"
    )
    TEMPLATE_PREVIEW_API_HOST = f"http://api.{TENANT}ecs.local:6013"

    HTTPS_PROXY = os.environ.get("HTTPS_PROXY")
    NO_PROXY = os.environ.get("NO_PROXY")

    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SESSION_PROTECTION = "strong"


class Test(Config):
    DEBUG = True
    TESTING = True
    SERVICE_IS_NOT_LIVE_FLAG = {}
    WTF_CSRF_ENABLED = False
    HOST = "test"
    API_HOST_NAME = "http://you-forgot-to-mock-an-api-call-to"
    TEMPLATE_PREVIEW_API_HOST = "http://localhost:9999"
    TENANT = f"{os.environ.get('TENANT')}." if os.environ.get("TENANT") is not None else ""
    SUBDOMAIN = (
        "dev."
        if os.environ.get("ENVIRONMENT") == "development"
        else f"{os.environ.get('ENVIRONMENT')}." if os.environ.get("ENVIRONMENT") != "production" else ""
    )
    ADMIN_EXTERNAL_URL = f"https://{TENANT}admin.{SUBDOMAIN}emergency-alerts.service.gov.uk"
    ASSET_DOMAIN = "static.example.com"
    ASSET_PATH = "https://static.example.com/"


configs = {
    "local": Config,
    "hosted": Hosted,
    "test": Test,
}
