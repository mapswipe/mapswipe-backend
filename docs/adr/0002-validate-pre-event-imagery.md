---
status: accepted
date: 2026-12-22
deciders: [tnagorra]
---

# 0002. Write Validate pre-event imagery behind a flag, and save a zoom range on each imagery layer

## Context and Problem Statement

A Validate project has one imagery layer. The backend stores it in `tile_server_property` and writes it to Firebase as `tileServer`.

We need to show imagery from before an event next to imagery from after it. This helps contributors check a damage footprint when the buildings are completely gone after the event. There should be no new project type, and no change to how validate project works today.

These facts limit how we can write this to Firebase:

- Installed mobile apps read only `tileServer` for a Validate project. The apps choose which projects to list by project type. So older apps will list a project that has pre-event imagery, and contributors can answer it there.
- A Validate project without pre-event imagery must be synced to Firebase as it does today. Existing projects and older apps must not change.
- The project form cannot clear a pre-event layer after it is set.

The apps now show Validate using map clients (MapLibre on mobile, OpenLayers on web), not as fixed tile images. So the zoom range of each layer decides which tiles the map asks for.

Esri and Bing send a placeholder tile above a certain zoom. This zoom depends on the place. On 5 November 2026:

| Server | Most land | Kathmandu | New York |
| -- | -- | -- | -- |
| Esri | 17 | 19 | 20 |
| Bing | 19 | not checked | 20 |

Above that zoom, the map shows the placeholder. It does not enlarge the last tile that has imagery. The old backend default was 21 for both servers. That was too high.

## Considered Options

For the imagery layers:

- Option 1: Keep `tileServer` as the post-event imagery. Add `preEventTileServer` next to it.
- Option 2: Add a `hasPreImagery` flag. When the flag is on, write the imagery to `preEventTileServer` and `postEventTileServer`. Point `tileServer` at a fallback image that tells contributors to update the app.
- Option 3: Rename `tile_server_property` to `post_event_tile_server_property`. Decide by whether a pre-event layer exists.

For the zoom range:

- Option A: Write the backend default range of each named server to Firebase.
- Option B: Save an optional `min_zoom` and `max_zoom` on each layer, named or custom. The named server default only fills the form as a starting value. Firebase gets only saved values.
- Option C: Like B, and also limit the map view to the highest `maxZoom` of the layers.

## Decision Outcome

We chose Option 2 and Option B.

### Imagery layers

`tile_server_property` is the post-event imagery. The project gets two new fields:

- `has_pre_imagery`, default `false`
- `pre_event_tile_server_property`, optional

Rules:

- If the flag is on and there is no pre-event layer, the backend refuses the project.
- If the flag is off, the backend drops any pre-event layer when it saves the project.
- Existing projects have neither field. They load with the flag off. We do not need a migration.

The backend writes the Validate project and tutorial to Firebase like this:

| `hasPreImagery` | `tileServer` | `postEventTileServer` | `preEventTileServer` |
| -- | -- | -- | -- |
| `false` | post-event imagery | not written | not written |
| `true` | Validate fallback image | post-event imagery | pre-event imagery |

We want the fallback image in `tileServer`. Older apps draw it instead of imagery. The contributor sees "Update the app to see this imagery." Without it, they would see only the post-event map. They might then answer about a destroyed building from one image.

New apps check `hasPreImagery`. When it is `true`, they never draw `tileServer`. If either event layer is missing, they show a message that the project cannot be shown. They show no map and no answer buttons.

Why we rejected the other options:

- Option 1: Older apps would show only the post-event imagery. They would collect answers that need the pre-event imagery, and nothing on screen would warn the contributor.
- Option 3: The rename needs a data migration and a breaking GraphQL change. It gives no new behavior.
- Deciding by whether a pre-event layer exists: The form cannot clear that layer. Also, a separate flag lets the apps tell a broken setup apart from a project without pre-event imagery.

### Zoom range

Each imagery layer, named or custom, can have a `min_zoom` and a `max_zoom`. Both are optional.

- Each value is a whole number, 0 or more.
- There is no upper limit, because drone imagery can go above zoom 22.
- `min_zoom` must not be bigger than `max_zoom`.

The `tileServers` query returns a default range for each named server. The dashboard uses it as a starting value in the form.

| Server | Default range |
| -- | -- |
| Esri, Esri Clarity Beta | 0 to 17 |
| Bing | 1 to 19 |
| Mapbox, Maxar | 0 to 21 |

Firebase gets `minZoom` and `maxZoom` only when they are saved on the layer.

- Validate layers have them now.
- Completeness imagery layers render on a map client on web and in the dashboard. They will follow the same rule later. The mobile app shows Completeness as fixed tile images.
- Find, Compare and Locate show fixed tile images. They get neither value.

The apps give a layer's range only to that layer's map source. The map view has its own zoom limit: 0 to 24, on every Validate map and dashboard preview. Above a layer's `maxZoom`, the map enlarges that layer's highest tiles. Another layer can still show more detail at the same zoom.

The view can zoom to 24, so a task on a point feature would start at zoom 24. To avoid this, the apps start a task with at least 20 m of ground around a small feature.

Why we rejected the other options:

- Option A: One default per server cannot match a maximum zoom that changes by place. The project manager knows the area, so they set the value.
- Option C: It stops the view at the imagery limit. Then users cannot enlarge a small feature past it. It also ties the view to the layer with more detail.

## Consequences

- Good: Older apps cannot show a project with pre-event imagery as a normal one-image Validate project.
- Good: A Validate project without pre-event imagery keeps its imagery in `tileServer`. Its Firebase data only gains `hasPreImagery: false` and any saved zoom range.
- Good: When the project manager sets the range, the map enlarges imagery above its maximum zoom. It does not show a placeholder tile.
- Bad: For a Validate project, `tileServer` is not always imagery now. Any new code that reads Firebase must check `hasPreImagery` first.
- Bad: Older apps still accept answers on a project with pre-event imagery while they show the fallback image. We count those answers.
- Bad: An existing named layer has no zoom range until the project manager sets one. Until then, the map asks for tiles at the map library's default range.
- Bad: The fallback image URL points at the `main` branch of `mapswipe-assets`. If someone changes the image on `main`, live projects change right away.
- Good: A project can use a tutorial made for another project. The backend refuses a project and tutorial that have different `has_pre_imagery` values.
- Revisit if: The apps get a minimum app version per project. Then older apps could hide such a project instead of showing the fallback image. Also revisit if Esri or Bing change the zoom where their placeholder tiles start.
