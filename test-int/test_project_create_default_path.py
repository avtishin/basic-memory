"""Project creation without an explicit path defaults under project_root.

The web UI creates projects on hosted instances where the only sensible
location is the data volume (BASIC_MEMORY_PROJECT_ROOT). An explicit path
keeps working exactly as before.
"""

import pytest

pytestmark = pytest.mark.asyncio


async def test_create_project_without_path_defaults_under_project_root(
    client, app_config, tmp_path_factory
):
    # Outside the test-project tree: projects may not nest.
    root = tmp_path_factory.mktemp("volume")
    app_config.project_root = str(root)

    response = await client.post(
        "/v2/projects/", json={"name": "UI Created", "set_default": False}
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["new_project"]["path"] == str(root / "ui-created")


async def test_create_project_without_path_requires_project_root(client, app_config):
    app_config.project_root = None

    response = await client.post(
        "/v2/projects/", json={"name": "no-root", "set_default": False}
    )

    assert response.status_code == 400
    assert "path" in response.json()["detail"].lower()


async def test_create_project_with_explicit_path_unchanged(client, app_config, tmp_path_factory):
    explicit = tmp_path_factory.mktemp("explicit-place")
    response = await client.post(
        "/v2/projects/",
        json={"name": "explicit-path", "path": str(explicit), "set_default": False},
    )

    assert response.status_code == 201, response.text
    assert response.json()["new_project"]["path"] == str(explicit)
