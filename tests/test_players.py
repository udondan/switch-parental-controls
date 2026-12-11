"""Tests for Nintendo MCP player tools."""

import json
from unittest.mock import MagicMock

import pytest
from pynintendoparental.player import PlayerRegistry

from switch_parental_controls import server
from tests.conftest import (
    EVIL_NAME,
    SAFE_EVIL_NAME,
    assert_json_without_control_characters,
    make_mock_client,
    make_mock_device,
    make_mock_player,
    make_played_app,
)


@pytest.fixture
def mock_player():
    return make_mock_player(apps=[make_played_app()])


@pytest.fixture
def mock_device(mock_player):
    device = make_mock_device()
    device.players.add_player(mock_player)
    return device


@pytest.fixture
def mock_client(mock_device):
    return make_mock_client(devices={mock_device.device_id: mock_device})


@pytest.fixture(autouse=True)
def set_client(mock_client):
    server._state["client"] = mock_client


# --- switch_list_players ---


@pytest.mark.asyncio
async def test_list_players_markdown(mock_player):
    """Should return markdown list of players."""
    from switch_parental_controls.models import DeviceInput
    from switch_parental_controls.players import switch_list_players

    ctx = MagicMock()
    result = await switch_list_players(DeviceInput(device_id="device-001"), ctx)

    assert "TestKid" in result
    assert "player-001" in result
    assert "45" in result  # playing_time


@pytest.mark.asyncio
async def test_list_players_json(mock_player):
    """Should return JSON list of players."""
    from switch_parental_controls.models import DeviceInput, ResponseFormat
    from switch_parental_controls.players import switch_list_players

    ctx = MagicMock()
    result = await switch_list_players(DeviceInput(device_id="device-001", response_format=ResponseFormat.JSON), ctx)
    data = json.loads(result)

    assert data["count"] == 1
    assert data["players"][0]["player_id"] == "player-001"
    assert data["players"][0]["nickname"] == "TestKid"


@pytest.mark.asyncio
async def test_list_players_no_client():
    """Should return auth error when client is not set."""
    server._state["client"] = None
    from switch_parental_controls.models import DeviceInput
    from switch_parental_controls.players import switch_list_players

    ctx = MagicMock()
    result = await switch_list_players(DeviceInput(device_id="device-001"), ctx)
    assert "Error" in result


@pytest.mark.asyncio
async def test_list_players_device_not_found():
    """Should return error for unknown device ID."""
    from switch_parental_controls.models import DeviceInput
    from switch_parental_controls.players import switch_list_players

    ctx = MagicMock()
    result = await switch_list_players(DeviceInput(device_id="nonexistent"), ctx)
    assert "Error" in result
    assert "not found" in result


@pytest.mark.asyncio
async def test_list_players_empty(mock_device, mock_client):
    """Should return 'no players' message when device has no players."""
    mock_device.players = PlayerRegistry()
    from switch_parental_controls.models import DeviceInput
    from switch_parental_controls.players import switch_list_players

    ctx = MagicMock()
    result = await switch_list_players(DeviceInput(device_id="device-001"), ctx)
    assert "No players found" in result


# --- switch_get_player ---


@pytest.mark.asyncio
async def test_get_player_markdown(mock_player, mock_device):
    """Should return detailed player info in markdown."""
    from switch_parental_controls.models import PlayerInput
    from switch_parental_controls.players import switch_get_player

    ctx = MagicMock()
    result = await switch_get_player(PlayerInput(device_id="device-001", player_id="player-001"), ctx)

    assert "TestKid" in result
    assert "player-001" in result
    assert "45" in result


@pytest.mark.asyncio
async def test_get_player_not_found():
    """Should return error for unknown player ID."""
    from switch_parental_controls.models import PlayerInput
    from switch_parental_controls.players import switch_get_player

    ctx = MagicMock()
    result = await switch_get_player(PlayerInput(device_id="device-001", player_id="nonexistent"), ctx)
    assert "Error" in result
    assert "not found" in result


@pytest.mark.asyncio
async def test_get_player_json(mock_player):
    """Should return JSON player info."""
    from switch_parental_controls.models import PlayerInput, ResponseFormat
    from switch_parental_controls.players import switch_get_player

    ctx = MagicMock()
    result = await switch_get_player(
        PlayerInput(device_id="device-001", player_id="player-001", response_format=ResponseFormat.JSON),
        ctx,
    )
    data = json.loads(result)

    assert data["player"]["player_id"] == "player-001"
    assert data["player"]["nickname"] == "TestKid"
    assert data["player"]["apps_played_today"] == [
        {"application_id": "app-001", "name": "Test Game", "playing_time_minutes": 30}
    ]


@pytest.mark.asyncio
async def test_get_player_apps_played_today(mock_player):
    """Should list every app the player played today with its playtime."""
    from switch_parental_controls.models import PlayerInput
    from switch_parental_controls.players import switch_get_player

    mock_player.apps = [make_played_app(), make_played_app("app-002", "Other Game", 75)]
    result = await switch_get_player(PlayerInput(device_id="device-001", player_id="player-001"), MagicMock())

    lines = result.splitlines()
    assert "## Apps Played Today" in lines
    assert "- **Playtime**: 30m — **Application**: Test Game" in lines
    assert "- **Playtime**: 1h 15m — **Application**: Other Game" in lines


@pytest.mark.asyncio
async def test_list_players_json_apps_played_today():
    """The JSON of the player list carries the apps played today as plain data."""
    from switch_parental_controls.models import DeviceInput, ResponseFormat
    from switch_parental_controls.players import switch_list_players

    result = await switch_list_players(
        DeviceInput(device_id="device-001", response_format=ResponseFormat.JSON), MagicMock()
    )

    assert json.loads(result)["players"][0]["apps_played_today"] == [
        {"application_id": "app-001", "name": "Test Game", "playing_time_minutes": 30}
    ]


@pytest.mark.asyncio
async def test_get_player_without_apps_played_today(mock_player):
    """Should say so when the player has no apps played today."""
    from switch_parental_controls.models import PlayerInput
    from switch_parental_controls.players import switch_get_player

    mock_player.apps = []
    result = await switch_get_player(PlayerInput(device_id="device-001", player_id="player-001"), MagicMock())

    assert result.endswith("\nNo apps played today.")


# --- names from the Nintendo account are untrusted ---


@pytest.fixture
def evil_names(mock_device, mock_player):
    """Device, player and the app played today have names with control characters."""
    mock_device.name = EVIL_NAME
    mock_player.nickname = EVIL_NAME
    mock_player.apps = [make_played_app(name=EVIL_NAME)]


async def test_list_players_untrusted_names(evil_names):
    from switch_parental_controls.models import DeviceInput, ResponseFormat
    from switch_parental_controls.players import switch_list_players

    markdown = await switch_list_players(DeviceInput(device_id="device-001"), MagicMock())
    result = await switch_list_players(
        DeviceInput(device_id="device-001", response_format=ResponseFormat.JSON), MagicMock()
    )

    lines = markdown.splitlines()
    assert lines[:2] == ["# Players", f"**Device**: {SAFE_EVIL_NAME}"]
    assert f"## Player: {SAFE_EVIL_NAME}" in lines
    assert_json_without_control_characters(result)
    data = json.loads(result)
    assert data["device_name"] == SAFE_EVIL_NAME
    assert data["players"][0]["nickname"] == SAFE_EVIL_NAME


async def test_list_players_empty_untrusted_name(evil_names, mock_device):
    from switch_parental_controls.models import DeviceInput
    from switch_parental_controls.players import switch_list_players

    mock_device.players = PlayerRegistry()
    result = await switch_list_players(DeviceInput(device_id="device-001"), MagicMock())

    assert result == f"No players found on device '{SAFE_EVIL_NAME}'."


async def test_get_player_untrusted_names(evil_names):
    from switch_parental_controls.models import PlayerInput, ResponseFormat
    from switch_parental_controls.players import switch_get_player

    markdown = await switch_get_player(PlayerInput(device_id="device-001", player_id="player-001"), MagicMock())
    result = await switch_get_player(
        PlayerInput(device_id="device-001", player_id="player-001", response_format=ResponseFormat.JSON), MagicMock()
    )

    lines = markdown.splitlines()
    assert lines[0] == f"# Player: {SAFE_EVIL_NAME}"
    assert f"- **Playtime**: 30m — **Application**: {SAFE_EVIL_NAME}" in lines
    assert_json_without_control_characters(result)
    data = json.loads(result)
    assert data["device_name"] == SAFE_EVIL_NAME
    assert data["player"]["nickname"] == SAFE_EVIL_NAME
    assert data["player"]["apps_played_today"][0]["name"] == SAFE_EVIL_NAME
