"""Opt-in check with the real AutoCAD, only on temporary drawings.

PowerShell: $env:XAYDUNGSO_TEST_AUTOCAD = '1'; uv run pytest tests/test_autocad_native.py
"""

import hashlib
import os

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("XAYDUNGSO_TEST_AUTOCAD") != "1",
    reason="needs a licensed AutoCAD; set XAYDUNGSO_TEST_AUTOCAD=1",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_open_draw_zoom_without_saving(tmp_path):
    from test_autocad import FLAT, POINTS

    from xaydungso.domain.coordinates import to_cad
    from xaydungso.infrastructure.autocad import AutoCADService, _doubles

    coordinates = to_cad(POINTS)
    path = tmp_path / "bản đồ thử.dwg"
    writable = tmp_path / "đang mở.dwg"
    opened = []
    with AutoCADService() as service:
        service.connect()
        documents = service._get(service._app, "Documents")

        def copies(file):
            total = 0
            for index in range(service._get(documents, "Count")):
                document = service._call(documents, "Item", index)
                total += service._get(document, "Name").lower() == file.name.lower()
            return total

        try:
            # Test data only: two drawings, each with a rectangle around the parcel.
            new = service._call(documents, "Add")
            opened.append(new)
            space = service._get(new, "ModelSpace")
            frame = [407000, 2314000, 408000, 2314000, 408000, 2315000, 407000, 2315000]
            line = service._call(
                space, "AddLightWeightPolyline", _doubles([float(v) for v in frame])
            )
            service._put(line, "Closed", True)
            service._call(new, "SetVariable", "INSUNITS", 6)
            service._call(new, "SaveAs", str(path))
            service._call(new, "SaveAs", str(writable))
            hashes = digest(path), digest(writable)

            # Already open (writable): reused, not opened twice.
            result = service.open_document(str(writable).upper())
            assert result.already_open and not result.read_only
            assert copies(writable) == 1

            # Not open: opened for writing, then reused.
            result = service.open_document(path)
            opened.append(service._document)
            assert not result.already_open and not result.read_only
            assert copies(path) == 1
            assert service.open_document(path).already_open
            assert copies(path) == 1

            assert service.check_location(coordinates) == []
            swapped = [(y, x) for x, y in coordinates]
            assert "đổi trục" in service.check_location(swapped)[0]

            handle = service.draw_polygon(coordinates)
            line = service._call(service._document, "HandleToObject", handle)
            assert service._get(line, "ObjectName") == "AcDbPolyline"
            assert service._get(line, "Closed") is True
            assert list(service._get(line, "Coordinates")) == pytest.approx(
                FLAT, abs=1e-9
            )
            assert service._get(line, "Area") == pytest.approx(77.72, abs=0.01)

            service.zoom_to_coordinates(coordinates)
            centre = service._variable("VIEWCTR")
            assert centre[0] == pytest.approx(407193.19, abs=0.01)
            assert centre[1] == pytest.approx(2314211.115, abs=0.01)
            assert 17.41 <= service._variable("VIEWSIZE") < 60
            assert service._get(service._app, "Visible") is True
        finally:
            service._document = None
            for document in reversed(opened):
                service._call(document, "Close", False)
        assert copies(path) == copies(writable) == 0
    assert (digest(path), digest(writable)) == hashes
