import typing

from pyfirebase_mapswipe import utils as firebase_utils

from apps.project.factories import OrganizationFactory, ProjectFactory
from apps.project.models import Project, ProjectTypeEnum
from apps.tutorial.factories import TutorialFactory
from apps.user.factories import UserFactory
from main.tests import TestCase
from project_types.tile_map_service.compare.project import CompareProject
from project_types.tile_map_service.completeness.project import FALLBACK_RASTER_LAYER, CompletenessProject
from project_types.tile_map_service.completeness.tutorial import CompletenessTutorial
from project_types.tile_map_service.find.project import FindProject
from project_types.tile_map_service.locate.project import LocateProject

# NOTE: Both servers have a saved zoom range, which must still not be written
NAMED_TILE_SERVER_PROPERTY = {
    "name": "BING",
    "bing": {
        "credits": "Bing credits",
        "min_zoom": 1,
        "max_zoom": 19,
    },
}
CUSTOM_TILE_SERVER_PROPERTY = {
    "name": "CUSTOM",
    "custom": {
        "credits": "Custom credits",
        "url": "https://custom.example.com/{z}/{x}/{y}.png",
        "min_zoom": 2,
        "max_zoom": 18,
    },
}


class TestTileMapServiceFirebaseTileServers(TestCase):
    @typing.override
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = UserFactory.create()
        cls.user_resource_kwargs = dict(
            created_by=cls.user,
            modified_by=cls.user,
        )
        cls.organization = OrganizationFactory.create(**cls.user_resource_kwargs)

    def _create_project(self, project_type: ProjectTypeEnum, **extra_project_type_specifics: typing.Any) -> Project:
        return ProjectFactory.create(
            **self.user_resource_kwargs,
            requesting_organization=self.organization,
            project_type=project_type,
            project_type_specifics={
                "zoom_level": 18,
                "aoi_geometry": "1",
                **extra_project_type_specifics,
            },
        )

    def _assert_no_zoom_range(self, payload: dict[str, typing.Any], tile_server_keys: list[str]):
        for key in tile_server_keys:
            assert "minZoom" not in payload[key]
            assert "maxZoom" not in payload[key]

    def test_find_has_no_zoom_range(self):
        for tile_server_property in [NAMED_TILE_SERVER_PROPERTY, CUSTOM_TILE_SERVER_PROPERTY]:
            project = self._create_project(ProjectTypeEnum.FIND, tile_server_property=tile_server_property)
            payload = firebase_utils.serialize(FindProject(project).get_project_specifics_for_firebase())
            self._assert_no_zoom_range(payload, ["tileServer"])

    def test_compare_has_no_zoom_range(self):
        project = self._create_project(
            ProjectTypeEnum.COMPARE,
            tile_server_property=NAMED_TILE_SERVER_PROPERTY,
            tile_server_b_property=CUSTOM_TILE_SERVER_PROPERTY,
        )
        payload = firebase_utils.serialize(CompareProject(project).get_project_specifics_for_firebase())
        self._assert_no_zoom_range(payload, ["tileServer", "tileServerB"])

    def test_locate_has_no_zoom_range(self):
        for tile_server_property in [NAMED_TILE_SERVER_PROPERTY, CUSTOM_TILE_SERVER_PROPERTY]:
            project = self._create_project(
                ProjectTypeEnum.LOCATE,
                tile_server_property=tile_server_property,
                sub_grid_size="2x2",
                export_meta_key="building",
                export_meta_value="roof_top",
            )
            payload = firebase_utils.serialize(LocateProject(project).get_project_specifics_for_firebase())
            self._assert_no_zoom_range(payload, ["tileServer"])


BASE_TILE_SERVER = {
    "name": "custom",
    "credits": "Base credits",
    "url": "https://base.example.com/{z}/{x}/{y}.png",
    "apiKey": "",
    "wmtsLayerName": None,
}

OVERLAY_TILE_SERVER = {
    "name": "custom",
    "credits": "Overlay credits",
    "url": "https://overlay.example.com/{z}/{x}/{y}.png",
    "apiKey": "",
    "wmtsLayerName": None,
}

VECTOR_OVERLAY_TILE_SERVER_PROPERTY = {
    "type": "VECTOR_TILE",
    "vector": {
        "tile_server": {
            "name": "OPEN_STREET_MAP",
            "open_street_map": {
                "credits": "Map data from OpenStreetMap",
                "source_layer": "buildings",
            },
        },
        "fill_color": "#ffff00",
        "fill_opacity": 0.25,
        "line_color": "#ff00ff",
        "line_opacity": 0.5,
        "line_width": 1,
        "line_dasharray": [1, 1],
        "circle_color": "#0000ff",
        "circle_opacity": 1,
        "circle_radius": 10,
    },
}


def _custom_tile_server_property(name: str, **zoom_range: int) -> dict[str, typing.Any]:
    return {
        "name": "CUSTOM",
        "custom": {
            "credits": f"{name.title()} credits",
            "url": f"https://{name}.example.com/{{z}}/{{x}}/{{y}}.png",
            **zoom_range,
        },
    }


def _raster_overlay_tile_server_property(tile_server_property: dict[str, typing.Any]) -> dict[str, typing.Any]:
    return {
        "type": "RASTER_TILE",
        "raster": {
            "tile_server": tile_server_property,
            "opacity": 0.5,
        },
    }


class TestCompletenessFirebaseTileServers(TestCase):
    @typing.override
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = UserFactory.create()
        cls.user_resource_kwargs = dict(
            created_by=cls.user,
            modified_by=cls.user,
        )
        cls.organization = OrganizationFactory.create(**cls.user_resource_kwargs)

    def _get_payloads(
        self,
        tile_server_property: dict[str, typing.Any],
        overlay_tile_server_property: dict[str, typing.Any],
    ) -> list[dict[str, typing.Any]]:
        project = ProjectFactory.create(
            **self.user_resource_kwargs,
            requesting_organization=self.organization,
            project_type=ProjectTypeEnum.COMPLETENESS,
            project_type_specifics={
                "zoom_level": 18,
                "aoi_geometry": "1",
                "tile_server_property": tile_server_property,
                "overlay_tile_server_property": overlay_tile_server_property,
            },
        )
        tutorial = TutorialFactory.create(**self.user_resource_kwargs, project=project)
        return [
            firebase_utils.serialize(CompletenessProject(project).get_project_specifics_for_firebase()),
            firebase_utils.serialize(CompletenessTutorial(tutorial).get_tutorial_specifics_for_firebase()),
        ]

    def test_zoom_range_of_raster_overlay(self):
        payloads = self._get_payloads(
            _custom_tile_server_property("base", min_zoom=2, max_zoom=18),
            _raster_overlay_tile_server_property(_custom_tile_server_property("overlay", max_zoom=17)),
        )

        for payload in payloads:
            assert payload["tileServer"] == {**BASE_TILE_SERVER, "minZoom": 2, "maxZoom": 18}
            assert payload["tileServerB"] == {**OVERLAY_TILE_SERVER, "maxZoom": 17}
            assert payload["overlayTileServer"]["raster"]["tileServer"] == {**OVERLAY_TILE_SERVER, "maxZoom": 17}

    def test_zoom_range_of_named_server(self):
        payloads = self._get_payloads(
            {"name": "BING", "bing": {"credits": "Bing credits", "min_zoom": 1, "max_zoom": 19}},
            _raster_overlay_tile_server_property({"name": "ESRI", "esri": {"credits": "ESRI credits", "max_zoom": 17}}),
        )

        for payload in payloads:
            assert payload["tileServer"]["minZoom"] == 1
            assert payload["tileServer"]["maxZoom"] == 19
            for tile_server in [payload["tileServerB"], payload["overlayTileServer"]["raster"]["tileServer"]]:
                assert "minZoom" not in tile_server
                assert tile_server["maxZoom"] == 17

    def test_named_server_without_zoom_range(self):
        # NOTE: The default zoom range of a named server is not written
        payloads = self._get_payloads(
            {"name": "BING", "bing": {"credits": "Bing credits"}},
            _raster_overlay_tile_server_property({"name": "ESRI", "esri": {"credits": "ESRI credits"}}),
        )

        for payload in payloads:
            for tile_server in [
                payload["tileServer"],
                payload["tileServerB"],
                payload["overlayTileServer"]["raster"]["tileServer"],
            ]:
                assert "minZoom" not in tile_server
                assert "maxZoom" not in tile_server

    def test_vector_overlay_fallback_has_no_zoom_range(self):
        payloads = self._get_payloads(
            _custom_tile_server_property("base", min_zoom=2, max_zoom=18),
            VECTOR_OVERLAY_TILE_SERVER_PROPERTY,
        )

        for payload in payloads:
            assert payload["tileServer"] == {**BASE_TILE_SERVER, "minZoom": 2, "maxZoom": 18}
            assert payload["tileServerB"] == {
                "name": "custom",
                "credits": "n/a",
                "url": FALLBACK_RASTER_LAYER,
                "apiKey": "",
                "wmtsLayerName": None,
            }
            assert payload["overlayTileServer"]["raster"] is None
