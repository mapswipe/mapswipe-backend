import typing

from pyfirebase_mapswipe import extended_models as firebase_ext_models
from pyfirebase_mapswipe import models as firebase_models

from apps.project.models import ProjectTypeEnum
from apps.tutorial.models import Tutorial, TutorialTask
from project_types.tile_map_service.base import tutorial as tile_map_service_tutorial

from .project import (
    FALLBACK_RASTER_LAYER,
    CompletenessProjectProperty,
    OverlayLayerTypeEnum,
    get_tile_servers_for_firebase,
)


class CompletenessTutorialTaskProperty(tile_map_service_tutorial.TileMapServiceTutorialTaskProperty): ...


class CompletenessTutorial(
    tile_map_service_tutorial.TileMapServiceBaseTutorial[
        CompletenessProjectProperty,
        CompletenessTutorialTaskProperty,
    ],
):
    project_property_class = CompletenessProjectProperty
    tutorial_task_property_class = CompletenessTutorialTaskProperty

    def __init__(self, tutorial: Tutorial):
        super().__init__(tutorial)

    @typing.override
    def get_task_specifics_for_firebase(self, task: TutorialTask, index: int, screen: int):
        tsp = self.project_type_specifics.tile_server_property
        tsp_overlay = self.project_type_specifics.overlay_tile_server_property

        task_specifics = self.tutorial_task_property_class.model_validate(task.project_type_specifics)

        resp = super().get_task_specifics_for_firebase(task, index, screen)

        return firebase_ext_models.FbCompletenessTutorialTaskComplete(
            geometry=resp.geometry,
            groupId=resp.groupId,
            projectId=resp.projectId,
            referenceAnswer=resp.referenceAnswer,
            screen=resp.screen,
            taskId_real=resp.taskId_real,
            taskX=resp.taskX,
            taskY=resp.taskY,
            taskId=resp.taskId,
            url=tsp.generate_url(
                task_specifics.tile_x,
                task_specifics.tile_y,
                task_specifics.tile_z,
            ),
            urlB=tsp_overlay.raster.tile_server.generate_url(
                task_specifics.tile_x,
                task_specifics.tile_y,
                task_specifics.tile_z,
            )
            if tsp_overlay.type == OverlayLayerTypeEnum.RASTER_TILE and tsp_overlay.raster
            else FALLBACK_RASTER_LAYER,
        )

    @typing.override
    def get_tutorial_specifics_for_firebase(self):
        tile_servers = get_tile_servers_for_firebase(self.project_type_specifics)

        projectType = ProjectTypeEnum.COMPLETENESS.value
        assert projectType == 4, "Project Completeness should be 4"

        return firebase_models.FbCompletenessTutorial(
            zoomLevel=self.project_type_specifics.zoom_level,
            projectType=projectType,
            tileServer=tile_servers.tile_server,
            tileServerB=tile_servers.tile_server_b,
            overlayTileServer=tile_servers.overlay_tile_server,
        )
