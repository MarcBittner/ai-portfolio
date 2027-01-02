import pytest

from faultpart import readers


def test_a_recording_is_refused_when_the_prompt_changed():
    with pytest.raises(readers.NoRecording):
        readers.recorded("small", "a prompt that was never saved")
