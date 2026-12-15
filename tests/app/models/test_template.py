from app.models.template import Template
from tests import template_json
from tests.conftest import SERVICE_ONE_ID


def test_create_template_from_content(mocker, fake_uuid, mock_create_template):
    Template.create(service_id=SERVICE_ONE_ID, reference="Test Reference", content="Test Content")
    mock_create_template.assert_called_once_with(
        service_id=SERVICE_ONE_ID,
        reference="Test Reference",
        content="Test Content",
        template_folder_id=None,
        areas=[],
    )


def test_update_template_from_content(mocker, fake_uuid, mock_update_template):
    Template.update_from_content(
        service_id=SERVICE_ONE_ID, template_id=fake_uuid, content="Test New Content", reference="Test New Reference"
    )
    mock_update_template.assert_called_once_with(
        service_id=SERVICE_ONE_ID,
        id_=fake_uuid,
        data={"reference": "Test New Reference", "content": "Test New Content"},
    )


def test_get_template_from_id(mocker, fake_uuid, mock_get_template_from_id):
    Template.from_id(template_id=fake_uuid, service_id=SERVICE_ONE_ID)
    mock_get_template_from_id.assert_called_once_with(template_id=fake_uuid, service_id=SERVICE_ONE_ID)


def test_add_postcode_area_to_template(mocker, fake_uuid):
    template = Template(template_json(SERVICE_ONE_ID, fake_uuid, areas={}))

    mock_add_custom_area = mocker.patch(
        "app.models.base_broadcast.areas_api_client.add_custom_area",
        return_value=template._dict,
    )

    template.add_postcode_area(
        template.id,
        template.service_id,
        area_id="123e4567-e89b-12d3-a456-426614174000",
        radius=2.0,
        message_type="templates",
    )

    mock_add_custom_area.assert_called_once_with(
        fake_uuid,
        SERVICE_ONE_ID,
        "123e4567-e89b-12d3-a456-426614174000",
        2.0,
        "templates",
    )


def test_add_coordinate_area_to_template(mocker, fake_uuid):
    template = Template(template_json(SERVICE_ONE_ID, fake_uuid, areas={}))

    mock_add_coordinate_area = mocker.patch(
        "app.models.base_broadcast.areas_api_client.add_coordinate_area",
        return_value=template._dict,
    )

    template.add_coordinate_area(
        template.id,
        template.service_id,
        first_coordinate=54.0,
        second_coordinate=-1.7,
        radius=5.0,
        coordinate_type="latitude_longitude",
        message_type="templates",
    )

    mock_add_coordinate_area.assert_called_once_with(
        fake_uuid,
        SERVICE_ONE_ID,
        54.0,
        -1.7,
        5.0,
        "latitude_longitude",
        "templates",
    )


def test_get_template_version(mocker, fake_uuid, mock_get_template_version):
    template = Template(
        template_json(
            SERVICE_ONE_ID,
            fake_uuid,
        ),
    )
    template.get_template_version(service_id=SERVICE_ONE_ID, version=2)
    mock_get_template_version.assert_called_once_with(SERVICE_ONE_ID, template.id, 2)


def test_get_template_versions(mocker, fake_uuid, mock_get_template_versions):
    template = Template(
        template_json(
            SERVICE_ONE_ID,
            fake_uuid,
        ),
    )
    template.get_template_versions(service_id=SERVICE_ONE_ID)
    mock_get_template_versions.assert_called_once_with(SERVICE_ONE_ID, template.id)
