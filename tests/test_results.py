import math

import numpy as np
import pytest

from mvbaseline.results import read_results, results_path, write_results


def test_round_trip_converts_numpy_scalars(tmp_path):
    write_results("demo", {"share": np.float64(38.3), "rank": 11, "label": "x"}, reports=tmp_path)
    back = read_results("demo", reports=tmp_path)
    assert back == {"share": 38.3, "rank": 11, "label": "x"}
    assert isinstance(back["rank"], int)


def test_non_finite_values_are_refused(tmp_path):
    with pytest.raises(ValueError, match="not finite"):
        write_results("demo", {"p": math.nan}, reports=tmp_path)


def test_missing_file_fails_loudly(tmp_path):
    with pytest.raises(FileNotFoundError, match=r"make\.ps1 nb"):
        read_results("never_written", reports=tmp_path)


def test_name_must_be_an_identifier(tmp_path):
    with pytest.raises(ValueError):
        results_path("../escape", reports=tmp_path)
