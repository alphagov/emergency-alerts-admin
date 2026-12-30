import shapely
from flask import abort, flash, redirect, render_template, request, url_for
from notifications_python_client.errors import HTTPError

from app.formatters import split_text_by_comma_and_newline, split_text_by_newline
from app.main import main
from app.main.forms import (
    BroadcastAreaForm,
    BroadcastAreaFormWithSelectAll,
    ChooseCoordinateTypeForm,
    FloodWarningBulkAreasForm,
    FloodWarningForm,
    LocalAuthorityBulkAreasForm,
    PostcodeForm,
    SearchByNameForm,
)
from app.main.views.broadcast import create_new_broadcast, update_broadcast
from app.main.views.templates import write_new_broadcast_from_template
from app.models.areas import Area, BroadcastAreaLibraries
from app.models.broadcast_message import BroadcastMessage
from app.models.template import Template
from app.notify_client.areas_api_client import areas_api_client
from app.utils import service_has_permission
from app.utils.broadcast import (
    _get_broadcast_sub_area_back_link,
    _get_choose_library_back_link,
    adding_invalid_coords_errors_to_form,
    all_coordinate_form_fields_empty,
    all_fields_empty,
    continue_button_clicked,
    coordinates_and_radius_entered,
    coordinates_entered_but_no_radius,
    create_area_from_wkt,
    create_postcode_area_polygon,
    create_postcode_db_id,
    has_permission_for_message_type,
    parse_coordinate_form_data,
    postcode_and_radius_entered,
    postcode_entered,
    render_coordinates_page,
    render_current_alert_page,
    render_postcode_page,
    select_coordinate_form,
    validate_form_based_on_fields_entered,
)
from app.utils.user import user_has_any_permissions


def get_message_type(message_type):
    return {
        "broadcast": BroadcastMessage,
        "templates": Template,
    }[message_type]


@main.route("/services/<uuid:service_id>/write-new-broadcast", methods=["GET", "POST"])
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def write_new_broadcast(service_id):
    # If message_id in request then pre-populate with any existing data
    message_id = request.args.get("message_id")

    # Likewise, if template_id in request then Template has already been created & can add
    # reference and content here
    template_id = request.args.get("template_id")

    if message_id:
        return update_broadcast(service_id=service_id, message_id=message_id)
    elif template_id:
        return write_new_broadcast_from_template(service_id=service_id, template_id=template_id)
    else:
        return create_new_broadcast(service_id)


@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries",
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries",
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def choose_library(service_id, message_type, message_id=None):
    libraries = BroadcastAreaLibraries()
    template_folder_id = request.args.get("template_folder_id")
    Message = get_message_type(message_type)

    if message_id:
        message = Message.from_id_or_403(message_id, service_id=service_id)
    else:
        message = None
    return render_template(
        "views/broadcast/libraries.html",
        libraries=libraries,
        message=message,
        back_link=_get_choose_library_back_link(
            service_id, message_type, template_folder_id=template_folder_id, message_id=message_id
        ),
        message_type=message_type,
        message_id=message_id,
        template_folder_id=template_folder_id,
    )


@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries/<library_slug>",
    methods=["GET", "POST"],
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries/<library_slug>",
    methods=["GET", "POST"],
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def choose_area(
    service_id,
    library_slug,
    message_type,
    message_id=None,
):
    if not has_permission_for_message_type(service_id=service_id, message_type=message_type):
        return abort(403)

    if library_slug in ["local_authority_districts", "counties_and_unitary_authorities"]:
        library_slug = "local_authorities"

    template_folder_id = request.args.get("template_folder_id")
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    libraries = BroadcastAreaLibraries()
    library = libraries.get(library_slug)

    def redirect_for_library_page(url, service_id, message_type, message_id, template_folder_id):
        return redirect(
            url_for(
                url,
                service_id=service_id,
                message_id=message_id,
                message_type=message_type,
                template_folder_id=template_folder_id,
            )
        )

    if library_slug == "coordinates":
        form = ChooseCoordinateTypeForm()
        if form.validate_on_submit():
            return redirect(
                url_for(
                    ".search_coordinates",
                    service_id=service_id,
                    message_id=message_id,
                    coordinate_type=form.content.data,
                    message_type=message_type,
                    template_folder_id=template_folder_id,
                )
            )

        return render_template(
            "views/broadcast/choose-coordinates-type.html",
            page_title="Choose coordinate type",
            form=form,
            back_link=url_for(
                ".choose_library",
                service_id=service_id,
                message_id=message_id,
                message_type=message_type,
                template_folder_id=template_folder_id,
            ),
        )

    elif library_slug == "postcodes":
        url = ".search_postcodes"
        return redirect_for_library_page(url, service_id, message_type, message_id, template_folder_id)

    if library_slug == "flood_warning_areas":
        url = ".search_flood_warning_areas"
        return redirect_for_library_page(url, service_id, message_type, message_id, template_folder_id)

    if library.is_group:
        return render_template(
            "views/broadcast/areas-with-sub-areas.html",
            search_form=SearchByNameForm(),
            show_search_form=(len(library.get_areas()) > 7),
            library=library,
            page_title=f"Choose a {library.name_singular.lower()}",
            message=message,
            message_type=message_type,
            template_folder_id=template_folder_id,
        )

    areas = library.get_areas()
    form = BroadcastAreaForm.from_library(areas)
    if form.validate_on_submit():
        if not message:
            message = Message.create(
                service_id=service_id, template_folder_id=template_folder_id, reference="", content=""
            )
        message.add_areas(message.id, message.service_id, [*form.areas.data], message_type)
        return redirect(
            url_for(
                ".preview_areas",
                service_id=service_id,
                message_id=message.id,
                message_type=message_type,
                template_folder_id=template_folder_id,
            )
        )
    return render_template(
        "views/broadcast/areas.html",
        form=form,
        search_form=SearchByNameForm(),
        show_search_form=(len(form.areas.choices) > 7),
        page_title=(
            f"Choose {library.name[0].lower()}{library.name[1:]}"
            if library.name != "REPPIR DEPZ sites"
            else "Choose REPPIR DEPZ sites"
        ),
        message=message,
        back_link=url_for(
            ".choose_library",
            service_id=service_id,
            message_id=message_id,
            message_type=message_type,
            template_folder_id=template_folder_id,
        ),
        message_type=message_type,
        template_folder_id=template_folder_id,
        render_checkboxes=any(child.is_selectable for child in areas),
        areas=areas,
        geography_type=library.route,
        library_slug=library_slug,
    )


@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries/<library_slug>/<area_slug>",  # noqa: E501
    methods=["GET", "POST"],
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries/<library_slug>/<area_slug>",  # noqa: E501
    methods=["GET", "POST"],
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def choose_sub_area(service_id, message_type, library_slug, area_slug, message_id=None):
    if not has_permission_for_message_type(service_id=service_id, message_type=message_type):
        return abort(403)

    template_folder_id = request.args.get("template_folder_id")
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    area = Area.from_id(area_slug)
    sub_areas = area.get_sub_areas()
    back_link = _get_broadcast_sub_area_back_link(service_id, message_id, library_slug, message_type)

    form = BroadcastAreaFormWithSelectAll.from_library(
        sub_areas,
        select_all_choice=(area.id, f"All of {area.name}"),
    )
    if form.validate_on_submit():
        if message:
            message.add_areas(message.id, message.service_id, [*form.selected_areas], message_type)
        else:
            message = Message.create(
                service_id=service_id, template_folder_id=template_folder_id, reference="", content=""
            )
            message.add_areas(message.id, message.service_id, [*form.selected_areas], message_type)
        return redirect(
            url_for(
                ".preview_areas",
                service_id=service_id,
                message_id=message.id,
                message_type=message_type,
            )
        )

    # area = county. sub_areas = districts. they have wards, so link to individual district pages
    return render_template(
        "views/broadcast/areas.html",
        form=form,
        search_form=SearchByNameForm(),
        show_search_form=(len(sub_areas) > 7),
        library_slug=library_slug,
        page_title=f"Choose an area of {area.name}",
        message=message,
        county=area,
        back_link=back_link,
        message_type=message_type,
        render_checkboxes=(
            any(child.is_selectable for child in sub_areas) and not any(child.has_children for child in sub_areas)
        ),
        areas=sub_areas,
        parent_area=area,
        geography_type=area.geography_type,
    )


@main.route("/services/<uuid:service_id>/<message_type>/<uuid:message_id>/areas")
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def preview_areas(service_id, message_id, message_type):
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    if Message is BroadcastMessage:
        if message.status != "returned":
            try:
                message.check_can_update_status("draft")
            except HTTPError as e:
                flash(e.message)
                return render_current_alert_page(
                    message,
                )

        if message.duration:
            redirect_url = url_for(".preview_broadcast_message", service_id=service_id, broadcast_message_id=message_id)
        else:
            redirect_url = url_for(".choose_broadcast_duration", service_id=service_id, broadcast_message_id=message_id)
    else:
        redirect_url = url_for(".view_template", service_id=service_id, template_id=message_id)
    return render_template(
        "views/broadcast/preview-areas.html",
        message=message,
        back_link=request.referrer or url_for(".write_new_broadcast", service_id=service_id, message_id=message_id),
        redirect_url=redirect_url,  # The url for when 'Save and continue' button clicked
        message_type=message_type,
    )


@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries/postcodes",
    methods=["GET", "POST"],
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries/postcodes",
    methods=["GET", "POST"],
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def search_postcodes(service_id, message_type, message_id=None):
    if not has_permission_for_message_type(service_id=service_id, message_type=message_type):
        return abort(403)

    template_folder_id = request.args.get("template_folder_id")
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    form = PostcodeForm()
    # Initialising variables here that may be assigned values, to be then passed into jinja template.
    centroid, bleed, estimated_area, estimated_area_with_bleed, count_of_phones = (None, None, None, None, None)

    if all_fields_empty(request, form):
        """
        If no input fields have values then the request will use the button clicked
        to determine which fields to validate.
        """
        validate_form_based_on_fields_entered(request, form)
    elif postcode_entered(request, form):
        """
        Searches for the given postcode. Exception raised if postcode is invalid or not found, and
        an error is appended to the postcode field.
        """
        postcode = create_postcode_db_id(form)
        centroid, circle_wkt, area_id = create_postcode_area_polygon(form, postcode)
        form.pre_validate(form)
    elif postcode_and_radius_entered(request, form):
        """
        If postcode and radius entered, that are validated successfully,
        custom polygon is created using radius and centroid.
        """
        postcode = create_postcode_db_id(form)
        centroid, circle_wkt, area_id = create_postcode_area_polygon(form, postcode)
        form.pre_validate(form)
        if form.validate_on_submit():
            """
            If postcode is in database, i.e. creating the Polygon didn't generate an exception,
            then a dummy CustomBroadcastArea is created and used for the attributes that
            are required for the Leaflet map, key, number of phones to display etc.
            """
            bleed, estimated_area, estimated_area_with_bleed, count_of_phones = create_area_from_wkt(circle_wkt)
            if continue_button_clicked(request):
                """
                If 'Continue' button is clicked, area is added to Broadcast Message
                and message is updated.
                """
                if message:
                    message = message.add_custom_area(
                        message.id,
                        message.service_id,
                        area_id=area_id,
                        radius=float(form.data["radius"]),
                        message_type=message_type,
                    )
                elif Message is Template:
                    message = Message.create(
                        service_id=service_id, template_folder_id=template_folder_id, reference="", content=""
                    )
                    message = message.add_custom_area(
                        message.id,
                        message.service_id,
                        area_id=area_id,
                        radius=float(form.data["radius"]),
                        message_type=message_type,
                    )
                return redirect(
                    url_for(
                        ".preview_areas",
                        service_id=service_id,
                        message_id=message.id,
                        message_type=message_type,
                    )
                )
    return render_postcode_page(
        service_id,
        message,
        form,
        centroid,
        bleed,
        estimated_area,
        estimated_area_with_bleed,
        count_of_phones,
        message_type,
        template_folder_id,
    )


@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries/coordinates/<coordinate_type>/",  # noqa: E501
    methods=["GET", "POST"],
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries/coordinates/<coordinate_type>/",  # noqa: E501
    methods=["GET", "POST"],
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def search_coordinates(service_id, coordinate_type, message_type, message_id=None):
    template_folder_id = request.args.get("template_folder_id")
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    (
        bleed,
        estimated_area,
        estimated_area_with_bleed,
        count_of_phones,
        marker,
    ) = (
        None,
        None,
        None,
        None,
        None,
    )
    form = select_coordinate_form(coordinate_type)

    if all_coordinate_form_fields_empty(request, form):
        """
        If no input fields have values then the request will use the button clicked
        to determine which fields to validate.
        """
        validate_form_based_on_fields_entered(request, form)
    elif coordinates_entered_but_no_radius(request, form):
        """
        If only coordinates are entered then they're checked to determine if within
        either UK or test area. If they are within test or UK, the coordinate point is created
        and converted accordingly into latitude, longitude format to be passed into jinja
        and displayed in Leaflet map.
        Otherwise, an error is displayed on the page.
        """
        first_coordinate = float(form.data["first_coordinate"])
        second_coordinate = float(form.data["second_coordinate"])
        if not areas_api_client.check_coordinates_valid(first_coordinate, second_coordinate, coordinate_type):
            adding_invalid_coords_errors_to_form(coordinate_type, form)
            form.pre_validate(form)
        else:
            centroid_coords = areas_api_client.get_coordinate_centroid(
                first_coordinate, second_coordinate, coordinate_type
            )
            centroid_point = shapely.wkt.loads(centroid_coords)
            marker = [centroid_point.y, centroid_point.x]
    elif coordinates_and_radius_entered(request, form):
        """
        If both radius and coordinates entered, then coordinates are checked to determine if within
        either UK or test area. If they are within test or UK, polygon is created using coordinates and
        radius. Then a CustomBroadcastArea is created and used for the attributes that
        are required for the Leaflet map, key, number of phones to display etc.
        """
        first_coordinate, second_coordinate, radius = parse_coordinate_form_data(form)
        if areas_api_client.check_coordinates_valid(first_coordinate, second_coordinate, coordinate_type):
            marker = [first_coordinate, second_coordinate]
            if form.validate_on_submit():
                circle_polygon = areas_api_client.create_coordinate_area(
                    first_coordinate, second_coordinate, radius, coordinate_type
                )
                bleed, estimated_area, estimated_area_with_bleed, count_of_phones = create_area_from_wkt(circle_polygon)

        else:
            adding_invalid_coords_errors_to_form(coordinate_type, form)
            form.validate_on_submit()
        if continue_button_clicked(request):
            """
            If 'Preview alert' button is clicked, area is added to Broadcast Message
            and message is updated.
            """
            if message:
                message = message.add_coordinate_area(
                    message.id,
                    service_id=message.service_id,
                    first_coordinate=first_coordinate,
                    second_coordinate=second_coordinate,
                    radius=float(form.data["radius"]),
                    coordinate_type=coordinate_type,
                    message_type=message_type,
                )
            elif Message is Template:
                # No existing template: create a new template
                message = Message.create(
                    service_id=service_id, template_folder_id=template_folder_id, reference="", content=""
                )
                message = message.add_coordinate_area(
                    message.id,
                    service_id=message.service_id,
                    first_coordinate=first_coordinate,
                    second_coordinate=second_coordinate,
                    radius=float(form.data["radius"]),
                    coordinate_type=coordinate_type,
                    message_type=message_type,
                )
            return redirect(
                url_for(
                    ".preview_areas",
                    service_id=service_id,
                    message_id=message.id,
                    message_type=message_type,
                )
            )
    return render_coordinates_page(
        service_id,
        coordinate_type,
        bleed,
        estimated_area,
        estimated_area_with_bleed,
        count_of_phones,
        marker,
        message,
        form,
        message_type,
    )


@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries/flood_warning_areas/",
    methods=["GET", "POST"],
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries/flood_warning_areas/",
    methods=["GET", "POST"],
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def search_flood_warning_areas(service_id, message_type, message_id=None):
    template_folder_id = request.args.get("template_folder_id")
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    form = FloodWarningForm()

    def get_redirect_url():
        request_url = ""
        if message:
            if Message is BroadcastMessage:
                request_url = url_for(
                    ".preview_broadcast_message",
                    service_id=service_id,
                    broadcast_message_id=message.id,
                )
            else:
                request_url = url_for(
                    ".view_template",
                    service_id=service_id,
                    template_id=message.id,
                )
        return request_url

    def render_search_flood_warning_areas_page():
        # Added this as an inner function here as it's only used within this
        # function and removes repeated code
        return render_template(
            "views/broadcast/search-flood-warning-areas.html",
            broadcast_message=message,
            page_title="Choose Flood Warning Target Areas (TA)",
            form=form,
            back_link=url_for(
                ".choose_library",
                service_id=service_id,
                message_id=message_id,
                message_type=message_type,
                template_folder_id=template_folder_id,
            ),
            template_folder_id=template_folder_id,
            message=message,
            message_type=message_type,
            redirect_url=get_redirect_url(),  # redirect URL for when an area is removed
        )

    if form.validate_on_submit():
        area_id = form.flood_warning_area.data

        if not message:
            message = Message.create(
                service_id=service_id, template_folder_id=template_folder_id, reference="", content=""
            )

        try:
            area_ids = areas_api_client.get_areas_by_geographic_ids_and_type([area_id], "flood_warning_areas")
            message = message.add_areas(message.id, message.service_id, area_ids, message_type)
        except Exception as e:
            form.flood_warning_area.errors.append(e.message)
            return render_search_flood_warning_areas_page()
        form.flood_warning_area.data = ""  # clear the form field on page after area added

    return render_search_flood_warning_areas_page()


@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries/flood_warning_areas_list/",
    methods=["GET", "POST"],
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries/flood_warning_areas_list/",
    methods=["GET", "POST"],
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def search_flood_warning_areas_as_a_list(service_id, message_type, message_id=None):
    template_folder_id = request.args.get("template_folder_id")
    labels = _get_geography_type_labels("flood_warning_areas")
    page_context = _get_bulk_add_page_context(labels)
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    form = FloodWarningBulkAreasForm()

    if form.validate_on_submit():
        ids = split_text_by_comma_and_newline(form.areas.data)
        if not message:
            message = Message.create(
                service_id=service_id, template_folder_id=template_folder_id, reference="", content=""
            )

        try:
            area_ids = areas_api_client.get_areas_by_geographic_ids_and_type(ids, "flood_warning_areas")
            message.add_areas(message.id, message.service_id, [*area_ids], message_type)
        except Exception as e:
            if e.message.startswith("duplicate_"):
                form.form_errors = [labels["bulk_add_duplicate_summary"]]
                dup_area = e.message.removeprefix("duplicate_")
                form.areas.errors.append(labels["bulk_add_duplicate_area"].format(area=dup_area))
            elif e.message == "missing_data":
                _set_bulk_add_missing_data_error(form, labels)
            elif e.message == "exceeds_limit":
                form.form_errors = [labels["bulk_add_limit"]]
                form.areas.errors.append(labels["bulk_add_limit"])
            else:
                area = _area_name_from_not_found_error(e.message, ids, "")
                form.form_errors = [labels["bulk_add_not_found_summary"]]
                form.areas.errors.append(labels["bulk_add_not_found_area"].format(area=area))

            return render_template(
                "views/broadcast/search-areas-list.html",
                broadcast_message=message,
                **page_context,
                back_link=url_for(
                    ".search_flood_warning_areas",
                    service_id=service_id,
                    message_id=message_id,
                    message_type=message_type,
                ),
                template_folder_id=template_folder_id,
                message=message,
                message_type=message_type,
                form=form,
            )
        return redirect(
            url_for(
                ".search_flood_warning_areas",
                service_id=service_id,
                message_id=message.id,
                message_type=message_type,
            )
        )

    if request.method == "POST" and not (form.areas.data or "").strip():
        _set_bulk_add_missing_data_error(form, labels)

    return render_template(
        "views/broadcast/search-areas-list.html",
        broadcast_message=message,
        **page_context,
        back_link=url_for(
            ".search_flood_warning_areas",
            service_id=service_id,
            message_id=message_id,
            message_type=message_type,
        ),
        template_folder_id=template_folder_id,
        message=message,
        message_type=message_type,
        form=form,
    )


@main.route(
    "/services/<uuid:service_id>/<message_type>/<uuid:message_id>/libraries/local_authority_areas_list/",
    methods=["GET", "POST"],
)
@main.route(
    "/services/<uuid:service_id>/<message_type>/libraries/local_authority_areas_list/",
    methods=["GET", "POST"],
)
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def search_local_authority_areas_as_a_list(service_id, message_type, message_id=None):
    template_folder_id = request.args.get("template_folder_id")
    labels = _get_geography_type_labels("local_authorities")
    page_context = _get_bulk_add_page_context(labels)
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    form = LocalAuthorityBulkAreasForm()

    if form.validate_on_submit():
        ids = split_text_by_newline(form.areas.data)
        try:
            area_ids = areas_api_client.get_local_authorities_by_names(ids)
        except Exception as e:
            if e.message.startswith("duplicate_"):
                form.form_errors = [labels["bulk_add_duplicate_summary"]]
                dup_area = e.message.removeprefix("duplicate_")
                form.areas.errors.append(labels["bulk_add_duplicate_area"].format(area=dup_area))
            elif e.message == "missing_data":
                _set_bulk_add_missing_data_error(form, labels)
            elif e.message == "exceeds_limit":
                form.form_errors = [labels["bulk_add_limit"]]
                form.areas.errors.append(labels["bulk_add_limit"])
            else:
                area = _area_name_from_not_found_error(e.message, ids, "Local authority ")
                form.form_errors = [labels["bulk_add_not_found_summary"]]
                form.areas.errors.append(labels["bulk_add_not_found_area"].format(area=area))

            return render_template(
                "views/broadcast/search-areas-list.html",
                broadcast_message=message,
                **page_context,
                back_link=url_for(
                    ".choose_area",
                    service_id=service_id,
                    message_id=message_id,
                    message_type=message_type,
                    library_slug="local_authorities",
                ),
                template_folder_id=template_folder_id,
                message=message,
                message_type=message_type,
                form=form,
            )

        if not message:
            message = Message.create(
                service_id=service_id, template_folder_id=template_folder_id, reference="", content=""
            )
        message.add_areas(message.id, message.service_id, [*area_ids], message_type)
        return redirect(
            url_for(
                ".preview_areas",
                service_id=service_id,
                message_id=message.id,
                message_type=message_type,
                template_folder_id=template_folder_id,
            )
        )

    if request.method == "POST" and not (form.areas.data or "").strip():
        _set_bulk_add_missing_data_error(form, labels)

    return render_template(
        "views/broadcast/search-areas-list.html",
        broadcast_message=message,
        **page_context,
        back_link=url_for(
            ".choose_area",
            service_id=service_id,
            message_id=message_id,
            message_type=message_type,
            library_slug="local_authorities",
        ),
        template_folder_id=template_folder_id,
        message=message,
        message_type=message_type,
        form=form,
    )


def _get_geography_type_labels(route):
    library = BroadcastAreaLibraries().get(route)
    return {label["fieldname"]: label["fieldvalue"] for label in library.labels}


def _get_bulk_add_page_context(labels):
    return {
        "page_title": labels["bulk_add_page_title"],
        "button_text": labels["bulk_add_button_text"],
        "hint_emphasis": labels.get("bulk_add_hint_emphasis"),
        "hint_text": [labels["bulk_add_hint_1"], labels["bulk_add_hint_2"]],
    }


def _set_bulk_add_missing_data_error(form, labels):
    form.form_errors = [labels["bulk_add_missing_summary"]]
    form.areas.errors = [labels["bulk_add_required_field"]]


def _area_name_from_not_found_error(error_message, area_names, prefix):
    for area_name in area_names:
        if error_message == f"{prefix}'{area_name}' not found":
            return area_name
    raise ValueError(f"Unexpected area lookup error: {error_message}")


@main.route("/services/<uuid:service_id>/<message_type>/<uuid:message_id>/remove/<area_slug>")
@service_has_permission("broadcast")
@user_has_any_permissions(["create_broadcasts", "manage_templates"], restrict_admin_usage=True)
def remove_area(service_id, message_id, area_slug, message_type):
    Message = get_message_type(message_type)
    message = Message.from_id_or_403(message_id, service_id=service_id) if message_id else None
    message = message.remove_area(message_id, service_id, area_slug, message_type)

    if len(message.areas) == 0:
        url = ".choose_library"
    else:
        url = ".preview_areas"
    return redirect(
        url_for(
            url,
            service_id=service_id,
            message_id=message_id,
            message_type=message_type,
        )
    )
