from flask import Flask

from app import load_service_is_not_live_flag
from app.utils.labels import LABELS


def test_service_not_live_banner_displayed(
    client_request,
    notify_admin,
):
    notify_admin.config["SERVICE_IS_NOT_LIVE_FLAG"] = {
        "is_enabled": True,
        "display_html": "Service not production",
    }

    client_request.logout()
    page = client_request.get("main.sign_in")

    assert "Service not production" in page.text


def test_service_not_live_banner_not_displayed(
    client_request,
    notify_admin,
):
    notify_admin.config["SERVICE_IS_NOT_LIVE_FLAG"] = {
        "is_enabled": False,
        "display_html": "Service not production",
    }

    client_request.logout()
    page = client_request.get("main.sign_in")

    assert "Service not production" not in page.text


def test_training_banner_not_displayed(
    client_request,
    notify_admin,
    mocker,
):
    notify_admin.config["SERVICE_IS_NOT_LIVE_FLAG"] = {
        "is_enabled": False,
        "display_html": "Service not production",
    }

    mocker.patch(
        "app.current_service",
        mocker.Mock(trial_mode=False),
    )

    page = client_request.get(".support")

    assert "Service not production" not in page.text
    assert LABELS.service.training_service_status not in page.text


def test_training_banner_displayed(
    client_request,
    notify_admin,
    mocker,
):
    notify_admin.config["SERVICE_IS_NOT_LIVE_FLAG"] = {
        "is_enabled": False,
        "display_html": "Service not production",
    }

    mocker.patch(
        "app.current_service",
        mocker.Mock(trial_mode=True),
    )

    page = client_request.get(".support")

    assert "Service not production" not in page.text
    assert LABELS.service.training_service_status in page.text


def test_service_not_live_flag_is_loaded_once_on_startup(mocker):
    service_is_not_live_flag = {
        "is_enabled": True,
        "display_html": "Service not production",
    }
    mock_get_feature_toggle = mocker.patch(
        "app.feature_toggle_api_client.get_feature_toggle",
        return_value=service_is_not_live_flag,
    )
    application = Flask("test")

    load_service_is_not_live_flag(application)
    load_service_is_not_live_flag(application)

    assert application.config["SERVICE_IS_NOT_LIVE_FLAG"] == service_is_not_live_flag
    mock_get_feature_toggle.assert_called_once_with("service_is_not_live")
