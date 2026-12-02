"""Tests for python-opendata-transport."""

import pytest

from opendata_transport import (
    OpendataTransport,
    OpendataTransportLocation,
    OpendataTransportStationboard,
    exceptions,
)


class DummyResponse:
    """A dummy response to simulate aiohttp.ClientResponse."""

    def __init__(self, status, json_data):
        """Initialize with a status code and JSON data."""
        self.status = status
        self._json_data = json_data

    async def json(self):
        """Simulate the json() method of aiohttp.ClientResponse."""
        return self._json_data


class DummySession:
    """A dummy session to simulate aiohttp.ClientSession."""

    def __init__(self, response):
        """Initialize with a predefined response."""
        self._response = response

    async def get(self, url, raise_for_status=True):
        """Simulate an HTTP GET request."""
        self.url = url
        return self._response


@pytest.mark.asyncio
async def test_location_success():
    """Test successful retrieval of location data."""
    dummy_json = {
        "stations": [
            {
                "name": "Bern",
                "score": 10,
                "coordinate": {"type": "WGS84", "x": 7.439, "y": 46.948},
                "distance": 0,
            }
        ]
    }
    session = DummySession(DummyResponse(200, dummy_json))
    location = OpendataTransportLocation(session, query="Bern")
    await location.async_get_data()
    assert location.locations[0]["name"] == "Bern"


@pytest.mark.asyncio
async def test_location_keyerror():
    """Test handling of missing keys in location data."""
    session = DummySession(DummyResponse(200, {}))
    location = OpendataTransportLocation(session, query="Bern")
    with pytest.raises(exceptions.OpendataTransportError):
        await location.async_get_data()


@pytest.mark.asyncio
async def test_stationboard_success():
    """Test successful retrieval of stationboard data."""
    dummy_json = {
        "stationboard": [
            {
                "stop": {
                    "departure": "2024-01-01T12:00:00+01:00",
                    "delay": 0,
                    "platform": "1",
                },
                "name": "IC 1",
                "category": "IC",
                "number": "1",
                "to": "Geneva",
            }
        ]
    }
    session = DummySession(DummyResponse(200, dummy_json))
    stationboard = OpendataTransportStationboard("Bern", session)
    await stationboard.async_get_data()
    assert stationboard.journeys[0]["name"] == "IC 1"
    assert stationboard.journeys[0]["pass_list"] == []
    assert stationboard.journeys[0]["cancelled"] is None
    assert stationboard.journeys[0]["capacity_1st"] is None
    assert stationboard.journeys[0]["capacity_2nd"] is None
    assert stationboard.journeys[0]["trip"] is None
    assert "showCancelled" not in session.url


@pytest.mark.asyncio
async def test_stationboard_cancelled_capacity_trip():
    """Test the cancellation, the occupancy and the trip of a journey."""
    dummy_json = {
        "stationboard": [
            {
                "stop": {
                    "departure": "2024-01-01T12:00:00+01:00",
                    "delay": 0,
                    "platform": "1",
                },
                "name": "IC 1",
                "category": "IC",
                "number": "1",
                "to": "Geneva",
                "cancelled": True,
                "capacity1st": 1,
                "capacity2nd": 3,
                "trip": {"id": "91-1-D.1.TA.2440.j26", "date": "2024-01-01"},
            }
        ]
    }
    session = DummySession(DummyResponse(200, dummy_json))
    stationboard = OpendataTransportStationboard("Bern", session, show_cancelled=True)
    await stationboard.async_get_data()
    assert stationboard.journeys[0]["cancelled"] is True
    assert stationboard.journeys[0]["capacity_1st"] == 1
    assert stationboard.journeys[0]["capacity_2nd"] == 3
    assert stationboard.journeys[0]["trip"] == {
        "id": "91-1-D.1.TA.2440.j26",
        "date": "2024-01-01",
    }
    assert "showCancelled=1" in session.url


@pytest.mark.asyncio
async def test_stationboard_pass_list():
    """Test the stops a journey passes are returned."""
    dummy_json = {
        "stationboard": [
            {
                "stop": {
                    "departure": "2024-01-01T12:00:00+01:00",
                    "delay": 0,
                    "platform": "1",
                },
                "name": "IC 1",
                "category": "IC",
                "number": "1",
                "to": "Geneva",
                "passList": [
                    {
                        "station": {"id": "8507000", "name": "Bern"},
                        "arrival": None,
                        "departure": "2024-01-01T12:00:00+01:00",
                        "delay": 0,
                        "platform": "1",
                    },
                    {
                        "station": {"id": "8504100", "name": "Fribourg/Freiburg"},
                        "arrival": "2024-01-01T12:21:00+01:00",
                        "departure": "2024-01-01T12:23:00+01:00",
                        "delay": 2,
                        "platform": None,
                    },
                ],
            }
        ]
    }
    session = DummySession(DummyResponse(200, dummy_json))
    stationboard = OpendataTransportStationboard("Bern", session)
    await stationboard.async_get_data()
    assert stationboard.journeys[0]["pass_list"] == [
        {
            "id": "8507000",
            "name": "Bern",
            "arrival": None,
            "departure": "2024-01-01T12:00:00+01:00",
            "delay": 0,
            "platform": "1",
        },
        {
            "id": "8504100",
            "name": "Fribourg/Freiburg",
            "arrival": "2024-01-01T12:21:00+01:00",
            "departure": "2024-01-01T12:23:00+01:00",
            "delay": 2,
            "platform": None,
        },
    ]


@pytest.mark.asyncio
async def test_stationboard_datetime():
    """Test the date and time of the departures is sent."""
    session = DummySession(DummyResponse(200, {"stationboard": []}))
    stationboard = OpendataTransportStationboard(
        "Bern", session, datetime="2024-01-01 12:00"
    )
    await stationboard.async_get_data()
    assert "datetime=2024-01-01+12%3A00" in session.url


@pytest.mark.asyncio
async def test_stationboard_keyerror():
    """Test handling of missing keys in stationboard data."""
    session = DummySession(DummyResponse(200, {}))
    stationboard = OpendataTransportStationboard("Bern", session)
    with pytest.raises(exceptions.OpendataTransportError):
        await stationboard.async_get_data()


@pytest.mark.asyncio
async def test_connection_success():
    """Test successful retrieval of connection data."""
    dummy_json = {
        "from": {"id": "8507000", "name": "Bern"},
        "to": {"id": "8503000", "name": "Geneva"},
        "connections": [
            {
                "from": {
                    "departure": "2024-01-01T12:00:00+01:00",
                    "delay": 0,
                    "platform": "1",
                },
                "duration": "01:00:00",
                "transfers": 0,
                "sections": [
                    {"journey": {"name": "IC 1", "category": "IC", "number": "1"}}
                ],
            }
        ],
    }
    session = DummySession(DummyResponse(200, dummy_json))
    connection = OpendataTransport("Bern", "Geneva", session)
    await connection.async_get_data()
    assert connection.connections[0]["departure"] == "2024-01-01T12:00:00+01:00"
    assert connection.connections[0]["capacity_1st"] is None
    assert connection.connections[0]["capacity_2nd"] is None
    assert connection.connections[0]["trip"] is None


@pytest.mark.asyncio
async def test_connection_capacity_trip():
    """Test the occupancy of a connection and the trip of its first journey."""
    dummy_json = {
        "from": {"id": "8507000", "name": "Bern"},
        "to": {"id": "8503000", "name": "Geneva"},
        "connections": [
            {
                "from": {
                    "departure": "2024-01-01T12:00:00+01:00",
                    "delay": 0,
                    "platform": "1",
                },
                "duration": "01:00:00",
                "transfers": 0,
                "capacity1st": 1,
                "capacity2nd": 2,
                "sections": [
                    {"journey": None},
                    {
                        "journey": {
                            "name": "IC 1",
                            "category": "IC",
                            "number": "1",
                            "trip": {
                                "id": "91-1-D.1.TA.2440.j26",
                                "date": "2024-01-01",
                            },
                        }
                    },
                ],
            }
        ],
    }
    session = DummySession(DummyResponse(200, dummy_json))
    connection = OpendataTransport("Bern", "Geneva", session)
    await connection.async_get_data()
    assert connection.connections[0]["capacity_1st"] == 1
    assert connection.connections[0]["capacity_2nd"] == 2
    assert connection.connections[0]["trip"] == {
        "id": "91-1-D.1.TA.2440.j26",
        "date": "2024-01-01",
    }


@pytest.mark.asyncio
async def test_list_parameters():
    """Test parameters with several values are sent with brackets."""
    session = DummySession(DummyResponse(200, {"stationboard": []}))
    stationboard = OpendataTransportStationboard(
        "Bern",
        session,
        transportations=["train", "bus"],
        fields=["stationboard/name"],
    )
    await stationboard.async_get_data()
    assert "transportations%5B%5D=train&transportations%5B%5D=bus" in session.url
    assert "fields%5B%5D=stationboard%2Fname" in session.url
    assert "station=Bern" in session.url

    session = DummySession(
        DummyResponse(
            200,
            {
                "from": {"id": "8507000", "name": "Bern"},
                "to": {"id": "8503000", "name": "Geneva"},
                "connections": [],
            },
        )
    )
    connection = OpendataTransport(
        "Bern", "Geneva", session, via=["Fribourg/Freiburg", "Lausanne", "Nyon"]
    )
    await connection.async_get_data()
    assert "via%5B%5D=Fribourg%2FFreiburg&via%5B%5D=Lausanne" in session.url
    assert "Nyon" not in session.url


@pytest.mark.asyncio
async def test_connection_keyerror():
    """Test handling of missing keys in connection data."""
    session = DummySession(DummyResponse(200, {}))
    connection = OpendataTransport("Bern", "Geneva", session)
    with pytest.raises(exceptions.OpendataTransportError):
        await connection.async_get_data()


@pytest.mark.asyncio
async def test_rate_limit_stats_disabled_by_default():
    """Test that no stats are recorded unless enabled."""
    session = DummySession(DummyResponse(200, {"stations": []}))
    location = OpendataTransportLocation(session, query="Bern")
    await location.async_get_data()
    assert location.rate_limit_stats == {}


@pytest.mark.asyncio
async def test_rate_limit_stats_enabled():
    """Test that stats are recorded when enabled."""
    session = DummySession(DummyResponse(200, {"stations": []}))
    location = OpendataTransportLocation(
        session, query="Bern", enable_rate_limit_stats=True
    )
    await location.async_get_data()
    await location.async_get_data()
    (stats,) = location.rate_limit_stats.values()
    assert stats["count"] == 2
    assert stats["errors"] == 0
    assert len(stats["timestamps_success"]) == 2
