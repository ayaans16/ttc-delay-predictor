from ttc.clean import clean_line, clean_station


def test_station_suffixes_and_aliases():
    assert clean_station("UNION STATION") == "UNION"
    assert clean_station("Bloor Station") == "BLOOR-YONGE"
    assert clean_station("YONGE BD STATION") == "BLOOR-YONGE"
    assert clean_station("ST GEORGE YUS STATION") == "ST GEORGE"
    assert clean_station("KENNEDY BD STATION") == "KENNEDY"
    assert clean_station("VAUGHAN MC STATION") == "VAUGHAN METROPOLITAN CENTRE"


def test_station_segments_use_first_station():
    assert clean_station("FINCH TO EGLINTON STATION") == "FINCH"


def test_non_stations_dropped():
    assert clean_station("GREENWOOD YARD") is None
    assert clean_station("LINE 2 BLOOR DANFORTH") is None
    assert clean_station("DAVISVILLE BUILD UP") is None
    assert clean_station("SCARBOROUGH CTR STATION") is None


def test_platform_suffixes_and_renames():
    assert clean_station("KIPLING - PLAT") == "KIPLING"
    assert clean_station("KENNEDY BD PLA") == "KENNEDY"
    assert clean_station("UNION TOWARDS KING") == "UNION"
    assert clean_station("TMU STATION") == "DUNDAS (TMU)"
    assert clean_station("ST. ANDREW STATION") == "ST ANDREW"


def test_station_empty_values():
    assert clean_station(None) is None
    assert clean_station("   ") is None


def test_lines():
    assert clean_line("YU") == "YU"
    assert clean_line("B/D") == "BD"
    assert clean_line("YU/BD") == "MULTI"
    assert clean_line(None) == "OTHER"
    assert clean_line(2.0) == "BD"
